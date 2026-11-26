"""Unit Tests for Deterministic Tier Classification Engine (TICKET-009).

Tests:
1. Exact tier boundary classification across Joules scales (Street to High Multiverse).
2. Durability-Bypass Hax qualification rules (spatial manipulation, reality warping).
3. Separation of combat/reaction tempo from travel speed.
4. Handling of empty or minimal feat sets.
"""

import pytest

from src.backend.models.feat import (
    EnergyScaleEnum,
    ExtractedFeat,
    FeatCategoryEnum,
    FeatMetadata,
    SpeedScaleEnum,
)
from src.backend.physics.tiers import classify_character_tier


def test_tier_derivation_from_joules():
    """Verify standard tier boundaries matching VSBattles / AntiAgenda benchmarks."""
    # City Block: Tier 8-B (1.0e11 to 1.0e13 J)
    feat_city_block = [
        ExtractedFeat(
            category=FeatCategoryEnum.Strength,
            title="Shattered City Block",
            raw_proof="Shockwave shattered buildings.",
            energy_scale=EnergyScaleEnum.City_Block,
            raw_energy_statement="2.0e12 Joules",
            metadata=FeatMetadata(confidence=0.9),
        )
    ]
    res_cb = classify_character_tier(feat_city_block)
    assert "8-B" in res_cb.tier

    # Mountain: Tier 7-A (>= 4.184e18 J)
    feat_mountain = [
        ExtractedFeat(
            category=FeatCategoryEnum.Power_AP,
            title="Vaporized Mount Everest",
            raw_proof="Blast cleaved the mountain range.",
            energy_scale=EnergyScaleEnum.Mountain,
            raw_energy_statement="5.0e18 Joules",
            metadata=FeatMetadata(confidence=0.9),
        )
    ]
    res_mt = classify_character_tier(feat_mountain)
    assert "7-A" in res_mt.tier

    # Planet: Tier 5-B (>= 2.24e32 J)
    feat_planet = [
        ExtractedFeat(
            category=FeatCategoryEnum.Power_AP,
            title="Planet Shattering Blast",
            raw_proof="Obliterated an Earth-sized rocky world.",
            energy_scale=EnergyScaleEnum.Planet,
            raw_energy_statement="5.0e32 Joules",
            metadata=FeatMetadata(confidence=0.95),
        )
    ]
    res_pl = classify_character_tier(feat_planet)
    assert "5-B" in res_pl.tier


def test_durability_bypass_hax_tag():
    """Verify durability-bypass hax adds modifier tag to final tier."""
    feats = [
        # Physical tier is Building (8-C)
        ExtractedFeat(
            category=FeatCategoryEnum.Power_AP,
            title="Shattered Concrete Bunker",
            raw_proof="Destroyed small bunker.",
            energy_scale=EnergyScaleEnum.Building,
            raw_energy_statement="1.0e10 Joules",
            metadata=FeatMetadata(confidence=0.8),
        ),
        # Hax with durability bypass
        ExtractedFeat(
            category=FeatCategoryEnum.Hax_Abilities,
            title="Limitless Void Infinitesimal Information Injection",
            raw_proof="Floods target's mind with infinite information bypassing all physical armor.",
            durability_bypass=True,
            metadata=FeatMetadata(confidence=0.99),
        ),
    ]

    tier_res = classify_character_tier(feats)
    assert "Durability-Bypass Hax" in tier_res.tier


def test_empty_feats_fallback():
    """Verify characters with empty feats fallback to Unknown tier safely."""
    res = classify_character_tier([])
    assert "Unknown" in res.tier
    assert res.peak_joules is None
    assert res.peak_speed_ms is None


def test_reaction_speed_vs_travel_speed():
    """Verify reaction tempo is distinguished from travel speed in tier results."""
    feats = [
        ExtractedFeat(
            category=FeatCategoryEnum.Speed,
            title="Interstellar Hyperspace Flight",
            raw_proof="Flew across star system in hyperspace.",
            speed_scale=SpeedScaleEnum.Massively_FTL,
            speed_type="Travel_Flight",
            raw_speed_statement="100c",
            metadata=FeatMetadata(confidence=0.9),
        ),
        ExtractedFeat(
            category=FeatCategoryEnum.Speed,
            title="Close Quarters Bullet Parrying",
            raw_proof="Deflected hypersonic sniper bullets with knife.",
            speed_scale=SpeedScaleEnum.Supersonic,
            speed_type="Combat_Reaction",
            raw_speed_statement="Mach 5",
            metadata=FeatMetadata(confidence=0.9),
        ),
    ]

    res = classify_character_tier(feats)
    assert res.peak_travel_speed_ms == pytest.approx(100 * 299_792_458.0)
    assert res.peak_reaction_speed_ms == pytest.approx(5 * 343.0)
