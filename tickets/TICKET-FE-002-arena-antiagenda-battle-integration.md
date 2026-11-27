# TICKET-FE-002: Arena AntiAgenda Battle & Animation Protocol Integration

- **Status:** Completed
- **Priority:** P0 (Arena Core)
- **Component:** Frontend UI / Streamlit Arena (`arena.py`)
- **Target Files:**
  - `src/final_proj_chatbot/pages/arena.py`
  - `src/final_proj_chatbot/service/battle_service.py`
- **Backend Dependency:** [TICKET-007: AntiAgenda Prompt Assembly & Battle Evaluation Engine](file:///mnt/data/Workspaces/Projects/AntiAgenda/tickets/TICKET-007-antiagenda-prompt-assembly-and-matchup-evaluator.md)
- **Assignee:** Frontend Developer

---

## 1. Objective
Upgrade `arena.py` to bridge the low-token interactive battle animation protocol (`T|...`, `R|...`) with the backend's objective **AntiAgenda Battle Engine (TICKET-007)**. Currently, `arena.py` constructs a prompt with only 1 line of plain text per fighter containing up to 5 unverified feats and no physical metrics. This ticket integrates the backend's full 10-point stat matrices, quantitative physical overrides, speedblitz rules, and displays the post-fight AntiAgenda adjudication breakdown.

---

## 2. Technical Requirements

### 2.1 Battle Input Enhancement
Currently, `arena.py` uses:
```python
def _summarize(c: Any) -> str:
    name = getattr(c, "name", "Unknown")
    origin = getattr(c, "origin", "Unknown")
    power_ups = ", ".join(getattr(c, "power_ups", []) or []) or "None"
    feats = "; ".join((getattr(c, "feats", []) or [])[:5]) or "None listed"
    return f"{name} ({origin}) | Power-ups: {power_ups} | Feats: {feats}"
```
**Upgrade Required:**
When characters have backend `aggregated_stats`:
- Pass their actual **Power Tier**, **Peak Joules**, **Peak Combat Reaction Speed**, **Peak Range**, **Equipment Inventory** (with disarm tags), and **Hax Abilities** (with activation types) into the fight engine.
- Call the backend evaluation service `evaluate_powerscaling_matchup(attacker_slug, defender_slug)` or pass the assembled AntiAgenda profile.

---

### 2.2 Telemetry & Animation Protocol Calibration
The `arena.py` animation loop consumes:
```text
T|<attacker:1|2|0>|<target:1|2|0>|<dmg:int>|<p1_pwr:int>|<p2_pwr:int>|<p1_spd:int>|<p2_spd:int>|<1-sentence narration>
R|<winner:1|2|0>|<short verdict title>|<2-3 sentence summary paragraph>
```

#### Calibration to Backend Physical Units:
1. **Power Output Curve (`p1_pwr`, `p2_pwr`):**
   - Must scale relative to the fighters' `peak_joules` / destructive tier:
     - Street/Wall: $10^3 - 10^5$
     - Building/City: $10^8 - 10^{15}$
     - Planetary: $10^{32}$
     - Solar System / Universal: $10^{44} - 10^{68}$
   - Peak power spikes on decisive turns must reflect signature feats (e.g. Thor's Godblast, Goku's Kamehameha).
2. **Speed & Tempo Index (`p1_spd`, `p2_spd`):**
   - Scaled from $1$ to $100$ based on relative `peak_reaction_speed_ms`.
   - If Fighter 1 has a $\ge 10\times$ speed advantage over Fighter 2:
     - Fighter 1 speed index is capped at $90 - 100$.
     - Fighter 2 speed index drops to $10 - 25$.
     - Triggers an immediate speedblitz exchange unless Fighter 2 possesses `activation_type: "Passive"` defenses.
3. **Equipment Disarm Events:**
   - If a fighter relies on gear with `can_be_disarmed: true` (e.g., Mjolnir, Web-Shooters), turns can model tactical disarming or gear destruction.

---

### 2.3 Post-Match AntiAgenda Adjudication Card
After the battle animation completes and the charts render:
- Render a new **AntiAgenda Decision Matrix** container displaying:
  1. **Match Difficulty Rating:** `No Difficulty`, `Low Difficulty`, `Mid Difficulty`, `High Difficulty`, or `Extreme Difficulty`.
  2. **10-Category Comparison Table:**
     | Category | Winner | Decisive Factor / Feat Receipt |
     | :--- | :--- | :--- |
     | Strength | Fighter 1 | Shifted Midgard Serpent ($1.00\times 10^{32}\text{ J}$) |
     | Speed | Fighter 1 | Massively FTL reaction vs Subsonic |
     | Durability | Fighter 1 | Tanked solar core |
     | Power AP | Fighter 1 | Universal Godblast |
     | Hax | Draw | Passive resistance counters Active hax |
     | ... | ... | ... |
  3. **Deciding Factors Summary:** Bullet points highlighting speed differential, AP differential, and exploited anti-feats.

---

## 3. Acceptance Criteria
- [x] `arena.py` passes the full `aggregated_stats` profile to the combat engine when available.
- [x] Turn power outputs and speed indices are scaled to the fighters' physical metrics rather than arbitrary placeholders.
- [x] Speedblitz conditions ($\ge 10\times$ speed differential without passive defense) are correctly animated and reflected in the verdict.
- [x] Equipment disarm status (`can_be_disarmed`) is factored into weapon-dependent fighter turns.
- [x] AntiAgenda 10-category verdict table renders cleanly below the telemetry graphs.
