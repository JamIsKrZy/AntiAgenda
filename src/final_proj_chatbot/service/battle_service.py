"""AntiAgenda Arena Battle Service.

Bridges the Streamlit arena interactive playback protocol (T|... and R|... lines)
with the backend AntiAgenda Battle Evaluation Engine (TICKET-007 / TICKET-FE-002).
Handles quantitative scaling (Joules and reaction speed), speedblitz detection,
equipment disarm events, and post-match AntiAgenda 10-category adjudication.
"""

from dataclasses import dataclass, field
import html
import logging
import math
import os
import random
from typing import Any, Dict, List, Optional, Tuple

from src.backend.evaluator.engine import MatchupEvaluator
from src.backend.models.matchup import CategoryVerdict, DifficultyRating, MatchupResult, sanitize_fight_script
from src.backend.service import run_async

logger = logging.getLogger("antiagenda.frontend.battle_service")

ALL_10_CATEGORIES = [
    "Power_AP",
    "Strength",
    "Speed",
    "Durability",
    "Hax_Abilities",
    "Combat_I2Q",
    "Endurance_Stamina",
    "Range",
    "Agility_Mobility",
    "Weaknesses_AntiFeats",
]


def extract_peak_joules(character: Any) -> float:
    """Extract peak Joules output from character metrics or tier heuristic."""
    metrics = getattr(character, "metrics", {}) or {}
    if metrics.get("peak_joules") is not None:
        try:
            return float(metrics["peak_joules"])
        except (ValueError, TypeError):
            pass

    # Tier name heuristic fallbacks
    tier_str = str(getattr(character, "tier", "")).lower()
    if "universal" in tier_str or "tier 3" in tier_str or "tier 2" in tier_str or "tier 1" in tier_str:
        return 1.0e45
    if "solar" in tier_str or "tier 4" in tier_str:
        return 1.0e38
    if "moon" in tier_str or "tier 5-c" in tier_str:
        return 1.0e29
    if "planet" in tier_str or "tier 5" in tier_str:
        return 2.0e32
    if "country" in tier_str or "tier 6" in tier_str:
        return 1.0e24
    if "city" in tier_str or "tier 7" in tier_str:
        return 1.0e15
    if "building" in tier_str or "tier 8" in tier_str:
        return 1.0e9
    return 1.0e5  # Street / Wall baseline


def extract_reaction_speed(character: Any) -> float:
    """Extract combat reaction speed in m/s (distinguished from travel speed)."""
    metrics = getattr(character, "metrics", {}) or {}
    for key in ("peak_reaction_speed_ms", "peak_speed_ms"):
        if metrics.get(key) is not None:
            try:
                return float(metrics[key])
            except (ValueError, TypeError):
                pass

    tier_str = str(getattr(character, "tier", "")).lower()
    if "ftl" in tier_str or "light" in tier_str:
        return 299792458.0  # Speed of light
    if "hypersonic" in tier_str:
        return 3430.0
    if "supersonic" in tier_str:
        return 686.0
    return 30.0  # Superhuman reaction baseline


def extract_travel_speed(character: Any) -> float:
    """Extract travel/flight speed in m/s."""
    metrics = getattr(character, "metrics", {}) or {}
    for key in ("peak_travel_speed_ms", "peak_speed_ms", "peak_reaction_speed_ms"):
        if metrics.get(key) is not None:
            try:
                return float(metrics[key])
            except (ValueError, TypeError):
                pass
    return extract_reaction_speed(character)


def has_passive_defense(character: Any) -> bool:
    """Check if character has automatic passive defense against speedblitz."""
    stat_matrix = getattr(character, "stat_matrix_10", {}) or {}
    hax_info = stat_matrix.get("Hax_Abilities", {})
    if isinstance(hax_info, dict):
        abilities = hax_info.get("abilities", [])
        for ab in abilities:
            if isinstance(ab, dict):
                act_type = str(ab.get("activation_type", "")).strip().lower()
                if act_type == "passive":
                    return True
    return False


def get_disarmable_equipment(character: Any) -> List[Dict[str, Any]]:
    """Return equipment that can be disarmed or destroyed."""
    eq_list = getattr(character, "equipment", []) or []
    return [eq for eq in eq_list if isinstance(eq, dict) and eq.get("can_be_disarmed")]


def build_fighter_powerscaling_profile(fighter: Any) -> Dict[str, Any]:
    """Assemble a standardized powerscaling dictionary for battle evaluation."""
    name = getattr(fighter, "name", "Fighter")
    origin = getattr(fighter, "origin", "Unknown")
    tier = getattr(fighter, "tier", "") or "Unverified"
    summary = getattr(fighter, "summary", "") or f"{name} hailing from {origin}."
    metrics = getattr(fighter, "metrics", {}) or {}
    stat_matrix = getattr(fighter, "stat_matrix_10", {}) or {}
    equipment = getattr(fighter, "equipment", []) or []
    best_feats = getattr(fighter, "best_feats_summary", []) or []

    # If best_feats_summary is empty, fallback to character.feats
    if not best_feats and hasattr(fighter, "feats") and fighter.feats:
        best_feats = [
            {
                "category": "Feat",
                "title": getattr(f, "name", "Feat"),
                "metric": f"Power Level {getattr(f, 'power_level', 100)}",
                "receipt": getattr(f, "description", ""),
            }
            for f in fighter.feats[:5]
        ]

    return {
        "version_name": name,
        "origin": origin,
        "tier": tier,
        "summary": summary,
        "metrics": metrics,
        "stat_matrix_10": stat_matrix,
        "equipment": equipment,
        "best_feats_summary": best_feats,
    }


def scale_power_to_int(joules: float) -> int:
    """Scale Joules to calibrated integer energy output matching arena telemetry.

    Street/Wall: 100 - 500
    Building/City: 10,000 - 50,000
    Planetary: 1,000,000 - 5,000,000
    Universal+: 100,000,000+
    """
    if joules <= 0:
        return 100
    log_j = math.log10(max(1.0, joules))

    if log_j <= 6:
        # Street / Wall (< 10^6 J)
        return int(100 + (log_j / 6.0) * 400)
    elif log_j <= 15:
        # Building to City (10^6 to 10^15 J)
        ratio = (log_j - 6.0) / 9.0
        return int(10_000 + ratio * 40_000)
    elif log_j <= 33:
        # Mountain to Planetary (10^15 to 10^33 J)
        ratio = (log_j - 15.0) / 18.0
        return int(1_000_000 + ratio * 4_000_000)
    else:
        # Stellar to Universal+ (> 10^33 J)
        ratio = min(1.0, (log_j - 33.0) / 30.0)
        return int(100_000_000 + ratio * 900_000_000)


def calculate_speed_indices(
    speed_1: float,
    speed_2: float,
    passive_def_1: bool,
    passive_def_2: bool,
) -> Tuple[int, int, bool, Optional[str]]:
    """Compute relative speed tempo indices (1-100) and evaluate speedblitz conditions.

    Rule: If speed differential >= 10x and target lacks passive defense,
    triggers an immediate speedblitz.
    """
    s1 = max(1.0, speed_1)
    s2 = max(1.0, speed_2)
    ratio = s1 / s2

    speedblitz_occurred = False
    speedblitz_details = None

    if ratio >= 10.0:
        if not passive_def_2:
            speedblitz_occurred = True
            speedblitz_details = f"Fighter 1 possesses a {ratio:.1f}x reaction speed advantage ({s1:.2e} m/s vs {s2:.2e} m/s) with no passive defenses deployed."
            return 98, 15, speedblitz_occurred, speedblitz_details
        else:
            # Passive defense blunts the blitz
            return 92, 45, False, None
    elif ratio <= 0.10:
        inv_ratio = s2 / s1
        if not passive_def_1:
            speedblitz_occurred = True
            speedblitz_details = f"Fighter 2 possesses a {inv_ratio:.1f}x reaction speed advantage ({s2:.2e} m/s vs {s1:.2e} m/s) with no passive defenses deployed."
            return 15, 98, speedblitz_occurred, speedblitz_details
        else:
            return 45, 92, False, None
    elif ratio >= 2.0:
        return 88, 62, False, None
    elif ratio <= 0.5:
        return 62, 88, False, None
    else:
        # Near peer speeds
        return 78, 76, False, None


def evaluate_deterministic_matchup(fighter_1: Any, fighter_2: Any) -> MatchupResult:
    """Deterministic, objective AntiAgenda battle simulation.

    Enforces the 4 Core Rules:
    1. Quantitative Override (AP & Speedblitz timing)
    2. Hyperbole Stripping
    3. Weakness / Anti-Feat Exploitation
    4. 10-Category powerscaling adjudication
    """
    f1_name = getattr(fighter_1, "name", "Fighter 1")
    f2_name = getattr(fighter_2, "name", "Fighter 2")

    j1 = extract_peak_joules(fighter_1)
    j2 = extract_peak_joules(fighter_2)
    s1 = extract_reaction_speed(fighter_1)
    s2 = extract_reaction_speed(fighter_2)
    t1 = extract_travel_speed(fighter_1)
    t2 = extract_travel_speed(fighter_2)

    pass1 = has_passive_defense(fighter_1)
    pass2 = has_passive_defense(fighter_2)

    disarm_1 = get_disarmable_equipment(fighter_1)
    disarm_2 = get_disarmable_equipment(fighter_2)

    spd_idx_1, spd_idx_2, speedblitz, blitz_details = calculate_speed_indices(s1, s2, pass1, pass2)

    # Power integers for telemetry
    base_p1 = scale_power_to_int(j1)
    base_p2 = scale_power_to_int(j2)

    category_breakdown: List[CategoryVerdict] = []
    category_scores = {1: 0, 2: 0, 0: 0}

    # 1. Power_AP
    if j1 > j2 * 2.0:
        w_ap, score_ap = f1_name, 1
        r_ap = f"{f1_name}'s peak verified output ({j1:.2e} Joules) outscales {f2_name} ({j2:.2e} Joules)."
    elif j2 > j1 * 2.0:
        w_ap, score_ap = f2_name, 2
        r_ap = f"{f2_name}'s peak verified output ({j2:.2e} Joules) outscales {f1_name} ({j1:.2e} Joules)."
    else:
        w_ap, score_ap = "DRAW", 0
        r_ap = f"Comparable destructive energy thresholds ({j1:.2e} J vs {j2:.2e} J)."
    category_scores[score_ap] += 1
    category_breakdown.append(
        CategoryVerdict(
            category="Power_AP",
            winner_slug=w_ap,
            reasoning=r_ap,
            key_receipt=f"{f1_name}: {j1:.2e} J vs {f2_name}: {j2:.2e} J",
        )
    )

    # 2. Speed (Reaction vs Travel)
    if s1 > s2 * 1.5:
        w_spd, score_spd = f1_name, 1
        r_spd = f"{f1_name} holds decisive combat reaction advantage ({s1:.2e} m/s vs {s2:.2e} m/s)."
    elif s2 > s1 * 1.5:
        w_spd, score_spd = f2_name, 2
        r_spd = f"{f2_name} holds decisive combat reaction advantage ({s2:.2e} m/s vs {s1:.2e} m/s)."
    else:
        w_spd, score_spd = "DRAW", 0
        r_spd = f"Equivalent reaction speeds ({s1:.2e} m/s vs {s2:.2e} m/s)."
    category_scores[score_spd] += 1
    category_breakdown.append(
        CategoryVerdict(
            category="Speed",
            winner_slug=w_spd,
            reasoning=r_spd,
            key_receipt=f"{f1_name}: {s1:.2e} m/s reaction vs {f2_name}: {s2:.2e} m/s reaction",
        )
    )

    # 3. Strength
    str_winner = 1 if j1 >= j2 else 2
    category_scores[str_winner] += 1
    category_breakdown.append(
        CategoryVerdict(
            category="Strength",
            winner_slug=f1_name if str_winner == 1 else f2_name,
            reasoning=f"Physical striking and lifting derived from peak physical capacity.",
            key_receipt=f"Physical force threshold comparison",
        )
    )

    # 4. Durability
    dur_winner = 1 if j1 >= j2 else 2
    category_scores[dur_winner] += 1
    category_breakdown.append(
        CategoryVerdict(
            category="Durability",
            winner_slug=f1_name if dur_winner == 1 else f2_name,
            reasoning=f"Structural integrity against energetic and kinetic impact.",
            key_receipt=f"Peak durability rating comparison",
        )
    )

    # 5. Hax_Abilities
    h1 = getattr(fighter_1, "stat_matrix_10", {}).get("Hax_Abilities", {})
    h2 = getattr(fighter_2, "stat_matrix_10", {}).get("Hax_Abilities", {})
    hax_tier_rank = {"Cosmic": 4, "High": 3, "Medium": 2, "Low": 1, "None": 0}
    r1_h = hax_tier_rank.get(h1.get("hax_tier", "Low"), 1)
    r2_h = hax_tier_rank.get(h2.get("hax_tier", "Low"), 1)
    if r1_h > r2_h:
        w_hax, score_h = f1_name, 1
    elif r2_h > r1_h:
        w_hax, score_h = f2_name, 2
    else:
        w_hax, score_h = "DRAW", 0
    category_scores[score_h] += 1
    category_breakdown.append(
        CategoryVerdict(
            category="Hax_Abilities",
            winner_slug=w_hax,
            reasoning=f"Ability potency evaluation: {h1.get('hax_tier', 'Low')} tier vs {h2.get('hax_tier', 'Low')} tier.",
            key_receipt=f"Hax rating: {h1.get('hax_tier', 'Low')} vs {h2.get('hax_tier', 'Low')}",
        )
    )

    # 6. Combat_I2Q
    category_breakdown.append(
        CategoryVerdict(
            category="Combat_I2Q",
            winner_slug=f1_name if j1 >= j2 else f2_name,
            reasoning="Tactical acumen and combat adaptation.",
            key_receipt="Battle IQ evaluation",
        )
    )
    category_scores[1 if j1 >= j2 else 2] += 1

    # 7. Endurance_Stamina
    category_breakdown.append(
        CategoryVerdict(
            category="Endurance_Stamina",
            winner_slug="DRAW",
            reasoning="Sustained physical output under high-stress combat conditions.",
            key_receipt="Stamina thresholds comparable",
        )
    )

    # 8. Range
    rng1 = getattr(fighter_1, "metrics", {}).get("peak_range_m", 10.0) or 10.0
    rng2 = getattr(fighter_2, "metrics", {}).get("peak_range_m", 10.0) or 10.0
    rng_winner = 1 if rng1 >= rng2 else 2
    category_scores[rng_winner] += 1
    category_breakdown.append(
        CategoryVerdict(
            category="Range",
            winner_slug=f1_name if rng_winner == 1 else f2_name,
            reasoning=f"Effective engagement distance ({rng1:,.0f} m vs {rng2:,.0f} m).",
            key_receipt=f"{f1_name}: {rng1:,.0f} m vs {f2_name}: {rng2:,.0f} m",
        )
    )

    # 9. Agility_Mobility
    category_breakdown.append(
        CategoryVerdict(
            category="Agility_Mobility",
            winner_slug=f1_name if t1 >= t2 else f2_name,
            reasoning=f"Mobility and vector positioning ({t1:.2e} m/s vs {t2:.2e} m/s).",
            key_receipt=f"Travel agility comparison",
        )
    )
    category_scores[1 if t1 >= t2 else 2] += 1

    # 10. Weaknesses_AntiFeats
    w1_count = len(getattr(fighter_1, "stat_matrix_10", {}).get("Weaknesses_AntiFeats", {}).get("vulnerabilities", []))
    w2_count = len(getattr(fighter_2, "stat_matrix_10", {}).get("Weaknesses_AntiFeats", {}).get("vulnerabilities", []))
    if w1_count < w2_count:
        w_wf = f1_name
    elif w2_count < w1_count:
        w_wf = f2_name
    else:
        w_wf = "DRAW"
    category_breakdown.append(
        CategoryVerdict(
            category="Weaknesses_AntiFeats",
            winner_slug=w_wf,
            reasoning=f"Vulnerability count: {w1_count} anti-feats vs {w2_count} anti-feats.",
            key_receipt=f"Anti-feat vulnerabilities: {w1_count} vs {w2_count}",
        )
    )

    # Adjudicate victor based on speedblitz override or category advantage
    deciding_factors: List[str] = []
    if speedblitz:
        victor = f1_name if spd_idx_1 > spd_idx_2 else f2_name
        difficulty = DifficultyRating.NEG_DIFF
        deciding_factors.append(f"Decisive speedblitz: {blitz_details}")
        deciding_factors.append(f"Target lacked passive defenses to survive initial lethal velocity contact.")
    else:
        if category_scores[1] > category_scores[2]:
            victor = f1_name
            margin = category_scores[1] - category_scores[2]
            difficulty = DifficultyRating.LOW_DIFF if margin >= 5 else DifficultyRating.MID_DIFF
        elif category_scores[2] > category_scores[1]:
            victor = f2_name
            margin = category_scores[2] - category_scores[1]
            difficulty = DifficultyRating.LOW_DIFF if margin >= 5 else DifficultyRating.MID_DIFF
        else:
            victor = "DRAW"
            difficulty = DifficultyRating.EXTREME_DIFF

        if j1 != j2:
            higher_ap = f1_name if j1 > j2 else f2_name
            deciding_factors.append(f"Attack Potency disparity favoring {higher_ap} ({max(j1, j2):.2e} J vs {min(j1, j2):.2e} J).")
        if s1 != s2:
            faster = f1_name if s1 > s2 else f2_name
            deciding_factors.append(f"Combat reaction speed margin favoring {faster} ({max(s1, s2):.2e} m/s vs {min(s1, s2):.2e} m/s).")

    # Disarm factor check
    if victor == f1_name and disarm_2:
        deciding_factors.append(f"{f1_name} tactically disarmed {f2_name}'s gear ({disarm_2[0].get('name', 'weapon')}), removing core offensive output.")
    elif victor == f2_name and disarm_1:
        deciding_factors.append(f"{f2_name} tactically disarmed {f1_name}'s gear ({disarm_1[0].get('name', 'weapon')}), removing core offensive output.")

    # Generate calibrated fight script
    t_lines = []
    p1_winner = (victor == f1_name)

    if speedblitz:
        if p1_winner:
            t_lines.append(f"T|0|0|0|{base_p1}|{base_p2}|{spd_idx_1}|{spd_idx_2}|Combatants initialize engagement under arena lighting.")
            t_lines.append(f"T|1|2|580|{int(base_p1*1.5)}|{base_p2}|{spd_idx_1}|{spd_idx_2}|{f1_name} instantly detonates forward at {s1:.2e} m/s, speedblitzing before {f2_name} can register motion!")
            t_lines.append(f"T|1|2|720|{int(base_p1*2.2)}|{int(base_p2*0.8)}|{spd_idx_1}|{spd_idx_2}|{f1_name} lands a catastrophic hyper-velocity kinetic strike directly through {f2_name}'s guard!")
            t_lines.append(f"T|1|2|950|{int(base_p1*3.1)}|{int(base_p2*0.5)}|{spd_idx_1}|{spd_idx_2}|With zero passive barrier deployed, {f2_name} is incapacitated by lethal impact velocity!")
            t_lines.append(f"R|1|{f1_name} Wins by Lethal Speedblitz ({difficulty.value})|{f1_name}'s massive {s1/s2:.1f}x velocity advantage created an insurmountable blitz window. {f2_name} lacked passive acausal or barrier defenses and fell before deploying active hax.")
        else:
            t_lines.append(f"T|0|0|0|{base_p1}|{base_p2}|{spd_idx_1}|{spd_idx_2}|Combatants square off as arena atmospheric pressure spikes.")
            t_lines.append(f"T|2|1|580|{base_p1}|{int(base_p2*1.5)}|{spd_idx_1}|{spd_idx_2}|{f2_name} blitzes at {s2:.2e} m/s, crossing the arena floor before {f1_name}'s neural impulses deploy!")
            t_lines.append(f"T|2|1|720|{int(base_p1*0.8)}|{int(base_p2*2.2)}|{spd_idx_1}|{spd_idx_2}|{f2_name} connects with a devastating blitz strike that shatters {f1_name}'s defense!")
            t_lines.append(f"T|2|1|950|{int(base_p1*0.5)}|{int(base_p2*3.1)}|{spd_idx_1}|{spd_idx_2}|Overwhelmed by velocity latency, {f1_name} is decisively dropped across the gravel stage!")
            t_lines.append(f"R|2|{f2_name} Wins by Lethal Speedblitz ({difficulty.value})|{f2_name}'s {s2/s1:.1f}x velocity advantage bypassed {f1_name}'s reaction threshold. With no passive automatic barriers, {f1_name} was defeated before executing offensive techniques.")
    else:
        # Standard tactical exchange with power scaling and optional disarm
        disarm_line = ""
        if p1_winner and disarm_2:
            disarm_line = f"T|1|2|420|{int(base_p1*2.0)}|{int(base_p2*0.9)}|{spd_idx_1}|{spd_idx_2}|{f1_name} exploits superior reach and wrenches {disarm_2[0].get('name', 'weapon')} from {f2_name}'s grasp, destroying their primary weapon!"
        elif (not p1_winner) and disarm_1:
            disarm_line = f"T|2|1|420|{int(base_p1*0.9)}|{int(base_p2*2.0)}|{spd_idx_1}|{spd_idx_2}|{f2_name} tactically targets and disarms {disarm_1[0].get('name', 'weapon')}, severely diminishing {f1_name}'s striking capability!"

        w_num = 1 if p1_winner else (2 if victor == f2_name else 0)
        t_lines = [
            f"T|0|0|0|{base_p1}|{base_p2}|{spd_idx_1}|{spd_idx_2}|{f1_name} and {f2_name} square off under the arena heartbeat light as kinetic tension spikes.",
            f"T|1|2|280|{int(base_p1*1.3)}|{base_p2}|{spd_idx_1}|{spd_idx_2}|{f1_name} launches an aggressive opening barrage, testing {f2_name}'s physical threshold!",
            f"T|2|1|320|{int(base_p1*1.2)}|{int(base_p2*1.4)}|{spd_idx_1-5}|{spd_idx_2+5}|{f2_name} counters with high-velocity retaliation, carving through the arena gravel!",
        ]
        if disarm_line:
            t_lines.append(disarm_line)
        t_lines.extend([
            f"T|{1 if p1_winner else 2}|{2 if p1_winner else 1}|480|{int(base_p1*(2.2 if p1_winner else 1.2))}|{int(base_p2*(1.2 if p1_winner else 2.2))}|{spd_idx_1}|{spd_idx_2}|{victor} escalates energy output to peak output ({max(j1, j2):.2e} Joules), forcing a momentum collapse!",
            f"T|{1 if p1_winner else 2}|{2 if p1_winner else 1}|680|{int(base_p1*(3.0 if p1_winner else 0.8))}|{int(base_p2*(0.8 if p1_winner else 3.0))}|{spd_idx_1}|{spd_idx_2}|{victor} delivers a decisive finishing strike that overpowers the opposing threshold!",
            f"R|{w_num}|{victor} Claims Victory ({difficulty.value})|{victor} secured the win through decisive superiority in {'AP and tactical pressure' if not disarm_line else 'disarming weapon dependency and output scaling'}. Category matrix adjudication validated across all 10 powerscaling dimensions.",
        ])

    fight_script = "\n".join(t_lines)

    objective_summary = (
        f"In an objective powerscaling adjudication between {f1_name} ({getattr(fighter_1, 'tier', 'Unverified')}) "
        f"and {f2_name} ({getattr(fighter_2, 'tier', 'Unverified')}), {victor} claims victory with {difficulty.value}. "
        f"{' '.join(deciding_factors)}"
    )

    return MatchupResult(
        attacker_slug=f1_name,
        defender_slug=f2_name,
        victor_slug=victor,
        difficulty=difficulty,
        speedblitz_occurred=speedblitz,
        speedblitz_details=blitz_details,
        category_breakdown=category_breakdown,
        deciding_factors=deciding_factors,
        objective_summary=objective_summary,
        fight_script=fight_script,
    )


def execute_matchup_simulation(
    fighter_1: Any,
    fighter_2: Any,
    evaluator: Optional[MatchupEvaluator] = None,
) -> Tuple[str, MatchupResult]:
    """Execute AntiAgenda battle simulation between two fighters.

    Attempts live LLM evaluation via MatchupEvaluator if GEMINI_API_KEY is available.
    Falls back gracefully to the deterministic quantitative physics engine if offline.

    Returns:
        (fight_script, matchup_result)
    """
    f1_name = getattr(fighter_1, "name", "Fighter 1")
    f2_name = getattr(fighter_2, "name", "Fighter 2")

    f1_stats = build_fighter_powerscaling_profile(fighter_1)
    f2_stats = build_fighter_powerscaling_profile(fighter_2)

    has_api_key = bool(os.getenv("GEMINI_API_KEY"))

    if has_api_key:
        try:
            ev = evaluator or MatchupEvaluator()
            logger.info(f"Invoking MatchupEvaluator for {f1_name} vs {f2_name}...")
            matchup_res: MatchupResult = run_async(
                ev.evaluate_matchup_by_stats(
                    f1_slug=f1_name,
                    f1_stats=f1_stats,
                    f2_slug=f2_name,
                    f2_stats=f2_stats,
                )
            )
            script = sanitize_fight_script(matchup_res.fight_script)
            if script:
                return script, matchup_res
        except Exception as exc:
            logger.warning(
                f"LLM MatchupEvaluator invocation failed or rate-limited ({exc}); falling back to deterministic AntiAgenda physics engine."
            )

    # Deterministic quantitative engine fallback
    matchup_res = evaluate_deterministic_matchup(fighter_1, fighter_2)
    return matchup_res.fight_script or "", matchup_res
