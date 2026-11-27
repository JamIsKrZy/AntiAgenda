# TICKET-FE-001: Frontend Character Profile & 10-Point Stat Matrix UI

- **Status:** Completed
- **Priority:** P0 (Frontend Core)
- **Component:** Frontend UI / Streamlit Character Pages
- **Target Files:**
  - `src/final_proj_chatbot/models/Character.py`
  - `src/final_proj_chatbot/pages/character_detail.py`
  - `src/final_proj_chatbot/pages/templates/character_ui.py`
  - `src/final_proj_chatbot/styles/style.py`
- **Backend Dependency:** [TICKET-006: JSONB Aggregator & Atomic Commit Pipeline](file:///mnt/data/Workspaces/Projects/AntiAgenda/tickets/TICKET-006-jsonb-aggregator-and-commit-pipeline.md)
- **Assignee:** Frontend Developer

---

## 1. Objective
Upgrade the Streamlit frontend character data model and profile page to fully utilize the backend powerscaling engine's `aggregated_stats` JSONB payload. Currently, the frontend only renders a plain list of raw text descriptions. This ticket upgrades the UI to display the calculated **Power Tier Badge**, **10-Point Stat Matrix**, **Segregated Speed & Energy Metrics**, **Equipment Inventory**, and **Verified Feat Receipts**.

---

## 2. Technical Requirements

### 2.1 Character Data Model Upgrade (`src/final_proj_chatbot/models/Character.py`)
Add fields to `Character` dataclass with safe defaults to ensure backwards compatibility with existing browser `LocalStorage` records:

```python
@dataclass
class Character:
    name: str
    origin: str
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    image: str = ""
    power_ups: list[str] = field(default_factory=list)
    feats: list[CharacterFeat] = field(default_factory=list)
    
    # NEW POWERSCALING BACKEND FIELDS (from aggregated_stats)
    tier: str = ""                                  # e.g. "Tier 5-C (Moon) [Durability-Bypass Hax]"
    summary: str = ""                               # Narrative powerscaling profile summary
    metrics: dict[str, Any] = field(default_factory=dict)
    # metrics contains:
    #   - peak_joules: float | None
    #   - peak_joules_descriptor: str               (e.g. "Moon Level (1.00e+29 Joules)")
    #   - peak_reaction_speed_ms: float | None      (e.g. 299792458.0)
    #   - peak_reaction_speed_descriptor: str       (e.g. "Speed of Light (1.0 c)")
    #   - peak_travel_speed_ms: float | None        (e.g. 2.99e10)
    #   - peak_travel_speed_descriptor: str         (e.g. "Massively FTL (100.0x c)")
    #   - peak_speed_ms: float | None
    #   - peak_speed_descriptor: str
    #   - peak_range_m: float | None
    #   - peak_range_descriptor: str
    stat_matrix_10: dict[str, Any] = field(default_factory=dict)
    # stat_matrix_10 contains keys:
    #   Strength, Speed, Durability, Power_AP, Hax_Abilities,
    #   Combat_I2Q, Endurance_Stamina, Range, Agility_Mobility, Weaknesses_AntiFeats
    equipment: list[dict[str, Any]] = field(default_factory=list)
    best_feats_summary: list[dict[str, Any]] = field(default_factory=list)
```

Ensure `Character.from_dict()` and `Character.to_dict()` continue to work dynamically using `inspect.signature`.

---

### 2.2 Profile View UI Upgrades (`src/final_proj_chatbot/pages/character_detail.py`)

#### A. Power Tier Badge & Key Metrics Bar
- Display a prominent, styled badge directly under the character name:
  ```html
  <div class="pw-tier-badge">Tier 5-C (Moon) [Durability-Bypass Hax]</div>
  ```
- Render a 4-card metric strip:
  1. **Peak Attack Potency (AP):** `peak_joules_descriptor` (e.g. "Moon Level")
  2. **Combat Reaction Speed:** `peak_reaction_speed_descriptor` (e.g. "Speed of Light (1.0 c)")
  3. **Travel / Flight Speed:** `peak_travel_speed_descriptor` (e.g. "Massively FTL (100.0x c)")
  4. **Combat Reach:** `peak_range_descriptor` (e.g. "Interplanetary")

#### B. 10-Point Powerscaling Matrix (`stat_matrix_10`)
Replace or augment the raw feats card with a structured 10-category breakdown:
- **Physical Categories (Strength, Speed, Durability, AP):** Show category rating chip, verified feat count, and key highlight receipt.
- **Hax & Special Abilities (`Hax_Abilities`):** Show `hax_tier` badge (`Cosmic`, `High`, `Medium`, `Low`) and a sub-list of abilities showing `activation_type` (Active vs Passive), `activation_speed`, and `durability_bypass: true/false`.
- **Combat IQ & Endurance (`Combat_I2Q`, `Endurance_Stamina`):** Rating (e.g. "Master", "Godly / Limitless") with highlighted combat feats.
- **Weaknesses & Anti-Feats (`Weaknesses_AntiFeats`):** A dedicated warning card listing explicit weaknesses and anti-feats (crucial for matchup balance).

#### C. Equipment Inventory
Render the character's gear (`equipment`):
- Equipment item name, type (Weapon, Armor, Utility).
- Disarmable indicator (`can_be_disarmed: True/False`).
- Granted powers/perks tags.

#### D. Verified Feats Receipts (`best_feats_summary` & Archive)
- In the right-hand panel, render the top peak receipts:
  - Feat title, verified metric (`1.00e+29 Joules`), and proof citation.
- Include `st.expander("🔍 View All Verified Feat Receipts")` to view all feats without cluttering the main profile.

---

## 3. Acceptance Criteria
- [x] `Character` dataclass successfully deserializes backend `aggregated_stats` JSON without crashing or losing fields.
- [x] Power Tier badge is displayed prominently with distinct styling in `character_detail.py`.
- [x] Distinct **Reaction Speed** vs. **Travel Speed** descriptors are shown separately in the UI.
- [x] 10-Point Stat Matrix cards display all 10 categories, including Hax tier breakdown and Weaknesses.
- [x] Equipment items display disarm status and granted traits.
- [x] Existing local storage characters without `aggregated_stats` render gracefully with fallback states ("Unverified").
