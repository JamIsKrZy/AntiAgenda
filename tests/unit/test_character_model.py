"""Unit tests for Character and CharacterFeat data models (TICKET-FE-001)."""

import pytest
from final_proj_chatbot.models.Character import Character, CharacterFeat


def test_character_defaults_and_backwards_compatibility():
    """Ensure characters without aggregated_stats have safe fallback defaults."""
    data = {
        "name": "Son Goku",
        "origin": "Dragon Ball",
        "power_ups": ["Super Saiyan", "Kaioken"],
        "feats": [
            {"name": "Meteor Smash", "description": "Smashed through mountains", "power_level": 9000}
        ],
    }
    char = Character.from_dict(data)

    assert char.name == "Son Goku"
    assert char.origin == "Dragon Ball"
    assert char.power_ups == ["Super Saiyan", "Kaioken"]
    assert len(char.feats) == 1
    assert char.feats[0].name == "Meteor Smash"
    assert char.tier == ""
    assert char.summary == ""
    assert char.metrics == {}
    assert char.stat_matrix_10 == {}
    assert char.equipment == []
    assert char.best_feats_summary == []
    assert not char.has_aggregated_stats


def test_character_deserialization_from_backend_aggregated_stats():
    """Ensure Character deserializes nested aggregated_stats from backend / Supabase."""
    sample_aggregated_stats = {
        "tier": "Tier 5-C (Moon) [Durability-Bypass Hax]",
        "summary": "Master martial artist capable of relativistic combat and moon-shattering AP.",
        "metrics": {
            "peak_joules": 1.25e29,
            "peak_joules_descriptor": "Moon Level (1.25e+29 Joules)",
            "peak_reaction_speed_ms": 299792458.0,
            "peak_reaction_speed_descriptor": "Speed of Light (1.0 c)",
            "peak_travel_speed_ms": 29979245.8,
            "peak_travel_speed_descriptor": "Relativistic (0.10c)",
            "peak_range_descriptor": "Planetary",
        },
        "stat_matrix_10": {
            "Strength": {"rating": "Moon Level", "highlight": "Broke moon", "verified_feat_count": 3},
            "Speed": {"rating": "Speed of Light", "highlight": "Dodged laser", "verified_feat_count": 5},
            "Durability": {"rating": "Moon Level", "highlight": "Tanked blast", "verified_feat_count": 2},
            "Power_AP": {"rating": "Moon Level", "highlight": "Moon Buster Kamehameha", "verified_feat_count": 4},
            "Combat_I2Q": {"rating": "Grandmaster", "highlight": "Mastered Ultra Instinct", "verified_feat_count": 6},
            "Endurance_Stamina": {"rating": "Godly / Limitless", "highlight": "Fought for days", "verified_feat_count": 3},
            "Range": {"rating": "Planetary", "highlight": "Crossed solar system", "verified_feat_count": 2},
            "Agility_Mobility": {"rating": "Flight", "highlight": "Instant transmission flight", "verified_feat_count": 4},
            "Hax_Abilities": {
                "hax_tier": "High",
                "abilities": [
                    {
                        "name": "Hakai",
                        "activation_type": "Active",
                        "activation_speed": "Instant",
                        "durability_bypass": True,
                        "description": "Erases physical and spiritual matter from existence.",
                    }
                ],
            },
            "Weaknesses_AntiFeats": {
                "count": 1,
                "vulnerabilities": ["Vulnerable to guard drop attacks when relaxed."],
            },
        },
        "equipment": [
            {
                "name": "Power Pole",
                "type": "Weapon",
                "can_be_disarmed": True,
                "grants": ["Extended Reach", "Blunt Impact"],
            }
        ],
        "best_feats_summary": [
            {
                "category": "Power_AP",
                "title": "Moon Vaporization",
                "metric": "1.25e+29 Joules (Moon Level)",
                "receipt": "Vaporized the moon cleanly to revert Great Ape transformation.",
            }
        ],
    }

    raw_backend_record = {
        "id": "char-version-uuid-001",
        "version_name": "Son Goku (Late Dragon Ball)",
        "verse_name": "Dragon Ball",
        "slug": "son-goku-late-db",
        "aggregated_stats": sample_aggregated_stats,
    }

    char = Character.from_dict(raw_backend_record)

    assert char.name == "Son Goku (Late Dragon Ball)"
    assert char.origin == "Dragon Ball"
    assert char.slug == "son-goku-late-db"
    assert char.tier == "Tier 5-C (Moon) [Durability-Bypass Hax]"
    assert "Master martial artist" in char.summary
    assert char.metrics["peak_reaction_speed_descriptor"] == "Speed of Light (1.0 c)"
    assert char.metrics["peak_travel_speed_descriptor"] == "Relativistic (0.10c)"
    assert char.stat_matrix_10["Hax_Abilities"]["hax_tier"] == "High"
    assert char.stat_matrix_10["Hax_Abilities"]["abilities"][0]["durability_bypass"] is True
    assert char.equipment[0]["can_be_disarmed"] is True
    assert len(char.best_feats_summary) == 1
    assert char.has_aggregated_stats


def test_character_serialization_round_trip():
    """Ensure to_dict() and from_dict() round trip preserves all fields."""
    char = Character(
        name="Thor Odinson",
        origin="Marvel Comics",
        tier="Tier 3-A (Universal)",
        summary="Asgardian God of Thunder.",
        metrics={"peak_joules_descriptor": "Universal"},
        equipment=[{"name": "Mjolnir", "type": "Weapon", "can_be_disarmed": True, "grants": ["Lightning"]}],
    )

    data = char.to_dict()
    reconstituted = Character.from_dict(data)

    assert reconstituted.name == char.name
    assert reconstituted.origin == char.origin
    assert reconstituted.tier == char.tier
    assert reconstituted.summary == char.summary
    assert reconstituted.metrics == char.metrics
    assert reconstituted.equipment == char.equipment
