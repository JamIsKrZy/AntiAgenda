"""Unit tests for AntiAgenda Battle Service and Arena protocol integration (TICKET-FE-002)."""

import pytest
from final_proj_chatbot.models.Character import Character
from final_proj_chatbot.service.battle_service import (
    calculate_speed_indices,
    evaluate_deterministic_matchup,
    execute_matchup_simulation,
    extract_peak_joules,
    extract_reaction_speed,
    has_passive_defense,
    scale_power_to_int,
)
from src.backend.models.matchup import DifficultyRating


def test_power_scaling_calibration():
    """Verify Joules scale properly to integer ranges matching TICKET-FE-002 §2.2."""
    street_pwr = scale_power_to_int(1.0e5)      # Street/Wall: ~100-500
    assert 100 <= street_pwr <= 500

    city_pwr = scale_power_to_int(1.0e14)       # Building/City: 10,000 - 50,000
    assert 10_000 <= city_pwr <= 50_000

    planet_pwr = scale_power_to_int(2.24e32)    # Planetary: 1,000,000+
    assert planet_pwr >= 1_000_000

    univ_pwr = scale_power_to_int(1.0e50)       # Universal: 100,000,000+
    assert univ_pwr >= 100_000_000


def test_speedblitz_timing_rule_without_passive_defense():
    """Verify >= 10x speed differential triggers speedblitz when target lacks passive defense."""
    # Fighter 1: Light speed (3.0e8 m/s), Fighter 2: Bullet timing (1.0e3 m/s) -> 300,000x differential
    s1, s2, speedblitz, details = calculate_speed_indices(
        speed_1=3.0e8,
        speed_2=1.0e3,
        passive_def_1=False,
        passive_def_2=False,
    )
    assert speedblitz is True
    assert s1 >= 90
    assert s2 <= 25
    assert details is not None
    assert "speed advantage" in details


def test_passive_defense_prevents_speedblitz():
    """Verify passive defense prevents speedblitz despite >= 10x speed differential."""
    s1, s2, speedblitz, details = calculate_speed_indices(
        speed_1=3.0e8,
        speed_2=1.0e3,
        passive_def_1=False,
        passive_def_2=True,  # Passive barrier / acausality
    )
    assert speedblitz is False
    assert s2 > 25  # Maintained viable defense tempo index


def test_deterministic_matchup_speedblitz_execution():
    """Verify evaluate_deterministic_matchup produces speedblitz script and adjudication."""
    f1 = Character(
        name="The Flash",
        origin="DC Comics",
        tier="Tier 4-A (Massively FTL+)",
        metrics={
            "peak_joules": 1.0e20,
            "peak_reaction_speed_ms": 3.0e10,  # 100x FTL
        },
    )
    f2 = Character(
        name="Street Fighter",
        origin="Earth",
        tier="Tier 8-C (Building)",
        metrics={
            "peak_joules": 1.0e9,
            "peak_reaction_speed_ms": 30.0,    # Subsonic
        },
    )

    result = evaluate_deterministic_matchup(f1, f2)

    assert result.victor_slug == "The Flash"
    assert result.speedblitz_occurred is True
    assert result.difficulty == DifficultyRating.NEG_DIFF
    assert len(result.category_breakdown) == 10
    assert "speedblitz" in result.fight_script.lower()
    assert "T|" in result.fight_script
    assert "R|1|" in result.fight_script


def test_equipment_disarm_evaluation():
    """Verify equipment disarm events are factored into turns when can_be_disarmed is True."""
    f1 = Character(
        name="Hercules",
        origin="Marvel Comics",
        tier="Tier 5-A (Planetary)",
        metrics={
            "peak_joules": 2.0e32,
            "peak_reaction_speed_ms": 50000.0,
        },
    )
    f2 = Character(
        name="Armed Fighter",
        origin="Sci-Fi Verse",
        tier="Tier 5-B (Planetary)",
        metrics={
            "peak_joules": 1.5e32,
            "peak_reaction_speed_ms": 40000.0,
        },
        equipment=[
            {
                "name": "Super Cannon",
                "type": "Weapon",
                "can_be_disarmed": True,
                "grants": ["Beam Attack"],
            }
        ],
    )

    result = evaluate_deterministic_matchup(f1, f2)

    assert result.victor_slug == "Hercules"
    # Should note disarm factor
    assert any("disarmed" in f.lower() for f in result.deciding_factors)
    assert "disarm" in result.fight_script.lower()


def test_execute_matchup_simulation_contract():
    """Verify execute_matchup_simulation produces script and MatchupResult."""
    f1 = Character(name="Fighter Alpha", origin="Verse A", tier="Tier 6-A")
    f2 = Character(name="Fighter Beta", origin="Verse B", tier="Tier 6-B")

    script, res = execute_matchup_simulation(f1, f2)

    assert script is not None and len(script) > 0
    assert "T|" in script
    assert "R|" in script
    assert res.victor_slug in ("Fighter Alpha", "Fighter Beta", "DRAW")
    assert len(res.category_breakdown) == 10


def test_build_fight_prompt_with_powerscaling_profiles():
    """Verify build_fight_prompt passes full aggregated_stats fields into prompt."""
    from final_proj_chatbot.pages.arena import build_fight_prompt

    f1 = Character(
        name="Son Goku",
        origin="Dragon Ball",
        tier="Tier 5-C (Moon)",
        metrics={
            "peak_joules_descriptor": "Moon Level (1.25e+29 Joules)",
            "peak_reaction_speed_descriptor": "Speed of Light (1.0 c)",
            "peak_travel_speed_descriptor": "Relativistic (0.1 c)",
            "peak_range_descriptor": "Planetary Reach",
        },
        equipment=[{"name": "Power Pole", "can_be_disarmed": True}],
    )
    f2 = Character(
        name="Superman",
        origin="DC Comics",
        tier="Tier 4-B (Solar System)",
        metrics={
            "peak_joules_descriptor": "Solar System Level",
            "peak_reaction_speed_descriptor": "Massively FTL (1000x c)",
            "peak_travel_speed_descriptor": "Massively FTL (10000x c)",
            "peak_range_descriptor": "Interstellar",
        },
    )

    prompt = build_fight_prompt(f1, f2)

    assert "Son Goku" in prompt
    assert "Tier 5-C (Moon)" in prompt
    assert "Moon Level (1.25e+29 Joules)" in prompt
    assert "Speed of Light (1.0 c)" in prompt
    assert "Relativistic (0.1 c)" in prompt
    assert "Power Pole" in prompt

    assert "Superman" in prompt
    assert "Tier 4-B (Solar System)" in prompt
    assert "Solar System Level" in prompt
    assert "Massively FTL (1000x c)" in prompt

