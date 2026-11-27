"""Unit tests for character UI components and template rendering (TICKET-FE-001)."""

import pytest
from final_proj_chatbot.models.Character import Character, CharacterFeat
from final_proj_chatbot.pages.templates.character_ui import (
    best_feats_html,
    equipment_html,
    granular_feats_html,
    metrics_strip_html,
    stat_matrix_html,
    tier_badge_html,
)


def test_tier_badge_rendering():
    """Verify Power Tier Badge renders prominent styling or unverified fallback."""
    # When tier is specified
    badge_html = tier_badge_html("Tier 5-C (Moon) [Durability-Bypass Hax]")
    assert "pw-tier-badge" in badge_html
    assert "Tier 5-C (Moon) [Durability-Bypass Hax]" in badge_html
    assert "pw-tier-badge--unverified" not in badge_html

    # When tier is empty or whitespace
    empty_badge = tier_badge_html("")
    assert "pw-tier-badge--unverified" in empty_badge
    assert "Tier: Unverified" in empty_badge

    none_badge = tier_badge_html(None)
    assert "pw-tier-badge--unverified" in none_badge


def test_metrics_strip_segregation():
    """Verify 4 metrics cards render, with distinct Reaction Speed vs Travel Speed."""
    metrics_data = {
        "peak_joules": 1.00e29,
        "peak_joules_descriptor": "Moon Level (1.00e+29 Joules)",
        "peak_reaction_speed_ms": 299792458.0,
        "peak_reaction_speed_descriptor": "Speed of Light (1.0 c)",
        "peak_travel_speed_ms": 2.99792458e10,
        "peak_travel_speed_descriptor": "Massively FTL (100.0x c)",
        "peak_range_m": 384400000.0,
        "peak_range_descriptor": "Planetary Reach",
    }
    strip_html = metrics_strip_html(metrics_data)

    assert "pw-metrics-strip" in strip_html
    assert "Attack Potency (AP)" in strip_html
    assert "Moon Level (1.00e+29 Joules)" in strip_html

    # Segregated speeds check
    assert "Reaction Speed" in strip_html
    assert "Speed of Light (1.0 c)" in strip_html
    assert "Travel / Flight Speed" in strip_html
    assert "Massively FTL (100.0x c)" in strip_html

    assert "Combat Reach" in strip_html
    assert "Planetary Reach" in strip_html

    # Fallback state when metrics empty
    fallback_html = metrics_strip_html({})
    assert "pw-metrics-strip" in fallback_html
    assert fallback_html.count("Unverified") >= 4


def test_stat_matrix_10_rendering():
    """Verify all 10 categories, Hax tier breakdown, and Weaknesses card render."""
    stat_matrix = {
        "Power_AP": {"rating": "Moon Level", "highlight": "Vaporized moon", "verified_feat_count": 2},
        "Strength": {"rating": "Class T", "highlight": "Lifted mountain", "verified_feat_count": 1},
        "Speed": {"rating": "Relativistic+", "highlight": "Dodged laser", "verified_feat_count": 3},
        "Durability": {"rating": "Moon Level", "highlight": "Tanked energy beam", "verified_feat_count": 2},
        "Combat_I2Q": {"rating": "Grandmaster", "highlight": "Centuries of martial arts", "verified_feat_count": 4},
        "Endurance_Stamina": {"rating": "Limitless", "highlight": "Fought non-stop for 10 days", "verified_feat_count": 1},
        "Range": {"rating": "Interplanetary", "highlight": "Struck targets across orbit", "verified_feat_count": 2},
        "Agility_Mobility": {"rating": "Spatial Flight", "highlight": "Instant warp maneuver", "verified_feat_count": 3},
        "Hax_Abilities": {
            "hax_tier": "High",
            "abilities": [
                {
                    "name": "Soul Sever",
                    "activation_type": "Active",
                    "activation_speed": "Speed of thought",
                    "durability_bypass": True,
                    "range_limit": "50 meters",
                    "description": "Cuts directly through the spiritual essence bypassing physical durability.",
                }
            ],
        },
        "Weaknesses_AntiFeats": {
            "count": 2,
            "vulnerabilities": [
                "Extreme energy depletion after using full power form.",
                "Incapacitated by high-frequency sound resonance.",
            ],
        },
    }

    matrix_html = stat_matrix_html(stat_matrix)

    # Standard categories
    assert "Attack Potency (AP)" in matrix_html
    assert "Vaporized moon" in matrix_html
    assert "Combat IQ" in matrix_html
    assert "Grandmaster" in matrix_html

    # Hax tier & abilities
    assert "pw-hax-section" in matrix_html
    assert "High Tier Hax" in matrix_html
    assert "Soul Sever" in matrix_html
    assert "Durability Bypass" in matrix_html
    assert "Speed of thought" in matrix_html

    # Weaknesses warning card
    assert "pw-weakness-card" in matrix_html
    assert "Extreme energy depletion" in matrix_html
    assert "high-frequency sound" in matrix_html


def test_stat_matrix_graceful_fallback():
    """Verify stat_matrix_html renders cleanly when empty or None."""
    matrix_html = stat_matrix_html(None)
    assert "pw-matrix-grid" in matrix_html
    assert "Unverified" in matrix_html
    assert "No special hax abilities verified." in matrix_html
    assert "No notable weaknesses or anti-feats verified." in matrix_html


def test_equipment_inventory_rendering():
    """Verify equipment items show disarm status and granted traits."""
    equipment_data = [
        {
            "name": "Mjolnir",
            "type": "Enchanted Hammer",
            "can_be_disarmed": True,
            "grants": ["Flight", "Lightning Manipulation", "Dimensional Travel"],
            "description": "Forged from Uru metal in the heart of a dying star.",
        },
        {
            "name": "Vibranium Cybernetic Arm",
            "type": "Cybernetic Prosthetic",
            "can_be_disarmed": False,
            "grants": ["Superhuman Strength", "Kinetic Absorption"],
            "description": "Permanently bonded to the nervous system.",
        },
    ]

    eq_html = equipment_html(equipment_data)

    assert "Mjolnir" in eq_html
    assert "⚠️ Disarmable" in eq_html
    assert "Lightning Manipulation" in eq_html

    assert "Vibranium Cybernetic Arm" in eq_html
    assert "🛡️ Inherent / Bound" in eq_html
    assert "Kinetic Absorption" in eq_html

    # Empty equipment fallback
    assert "No standard gear recorded" in equipment_html([])
    assert "No standard gear recorded" in equipment_html(None)


def test_best_feats_receipts_rendering():
    """Verify peak receipts display title, metric, and raw proof citation."""
    best_feats = [
        {
            "category": "Power_AP",
            "title": "Shattered the World Tree Root",
            "metric": "1.00e+34 Joules (Planetary+)",
            "receipt": "Struck with full Godforce, severing the roots connecting dimensions.",
        }
    ]

    receipts_html = best_feats_html(best_feats)

    assert "pw-receipt-card" in receipts_html
    assert "Shattered the World Tree Root" in receipts_html
    assert "1.00e+34 Joules (Planetary+)" in receipts_html
    assert "Struck with full Godforce" in receipts_html

    # Fallback
    assert "No verified peak feat receipts available" in best_feats_html([])


def test_granular_feats_archive_rendering():
    """Verify deep-dive expander feats list renders dicts or CharacterFeat objects."""
    dict_feats = [
        {
            "title": "Laser Dodge",
            "category": "Speed",
            "speed_scale": "Relativistic",
            "raw_proof": "Evaded point-blank beam weapon after it fired.",
        }
    ]
    cf_feats = [CharacterFeat(name="Boulder Toss", description="Hurled 50-ton boulder", power_level=500)]

    df_html = granular_feats_html(dict_feats)
    assert "Laser Dodge" in df_html
    assert "Relativistic" in df_html
    assert "Evaded point-blank beam weapon" in df_html

    cf_html = granular_feats_html(cf_feats)
    assert "Hurled 50-ton boulder" in cf_html

    # Fallback
    assert "No granular feat receipts recorded." in granular_feats_html([])
