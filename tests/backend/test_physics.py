"""Unit Tests for Deterministic Physics Engine & Tier Classifier (Stage 3)

Validates 100% deterministic physics calculation, dual regex/enum parsing,
Powerscaling tier classification, and graceful edge-case handling adhering to TICKET-005.
"""

import json
import pytest

from src.backend.models.feat import (
    EnergyScaleEnum,
    ExtractedFeat,
    FeatCategoryEnum,
    RangeScaleEnum,
    SpeedScaleEnum,
)
from src.backend.physics.constants import (
    ASTRONOMICAL_UNIT_METERS,
    EARTH_GRAVITATIONAL_BINDING_ENERGY,
    LIGHT_YEAR_METERS,
    SPEED_OF_LIGHT,
    SPEED_OF_SOUND,
    TNT_JOULES_PER_GIGATON,
    TNT_JOULES_PER_KILOTON,
    TNT_JOULES_PER_MEGATON,
    TNT_JOULES_PER_TON,
)
from src.backend.physics.calculators import (
    compute_joules,
    compute_range_meters,
    compute_speed_ms,
    evaluate_feat_physics,
)
from src.backend.physics.tiers import (
    CharacterTierResult,
    PowerTierEnum,
    classify_character_tier,
    format_energy_descriptor,
    format_range_descriptor,
    format_speed_descriptor,
)


class TestPhysicsConstants:
    """Verify scientific constants and conversion factors."""

    def test_scientific_constants(self):
        assert SPEED_OF_LIGHT == 299_792_458.0
        assert SPEED_OF_SOUND == 343.0
        assert EARTH_GRAVITATIONAL_BINDING_ENERGY == 2.24e32

    def test_tnt_equivalents(self):
        assert TNT_JOULES_PER_TON == 4.184e9
        assert TNT_JOULES_PER_KILOTON == 4.184e12
        assert TNT_JOULES_PER_MEGATON == 4.184e15
        assert TNT_JOULES_PER_GIGATON == 4.184e18


class TestEnergyCalculator:
    """Verify compute_joules with regex parsing, keyword benchmarks, and enum fallbacks."""

    def test_megatons_regex(self):
        feat = ExtractedFeat(
            category=FeatCategoryEnum.Power_AP,
            title="Nuclear attack",
            raw_proof="Detonated a 10 megaton warhead",
            raw_energy_statement="10 megatons (TNT yield)",
        )
        assert compute_joules(feat) == 10.0 * 4.184e15

    def test_kilotons_regex(self):
        feat = ExtractedFeat(
            category=FeatCategoryEnum.Power_AP,
            title="Explosion",
            raw_proof="Proof",
            raw_energy_statement="50 kilotons (blast yield)",
        )
        assert compute_joules(feat) == 50.0 * 4.184e12

    def test_gigatons_regex(self):
        feat = ExtractedFeat(
            category=FeatCategoryEnum.Power_AP,
            title="Continental strike",
            raw_proof="Proof",
            raw_energy_statement="2.5 gigatons (kinetic yield)",
        )
        assert compute_joules(feat) == 2.5 * 4.184e18

    def test_joules_scientific_notation(self):
        feat = ExtractedFeat(
            category=FeatCategoryEnum.Power_AP,
            title="Laser Cannon",
            raw_proof="Proof",
            raw_energy_statement="1.5e15 Joules (laser beam energy)",
        )
        assert compute_joules(feat) == 1.5e15

    def test_joules_times_ten_power(self):
        feat = ExtractedFeat(
            category=FeatCategoryEnum.Power_AP,
            title="Planet buster",
            raw_proof="Proof",
            raw_energy_statement="2.24 x 10^32 Joules (gravitational binding energy)",
        )
        assert compute_joules(feat) == 2.24e32

    def test_keyword_benchmark_fallback(self):
        feat = ExtractedFeat(
            category=FeatCategoryEnum.Power_AP,
            title="Pulverizes Mount Fuji",
            raw_proof="Proof",
            raw_energy_statement="pulverized a mountain into dust",
        )
        assert compute_joules(feat) == 4.184e18  # Mountain threshold

    def test_enum_fallback_when_statement_has_no_number(self):
        feat = ExtractedFeat(
            category=FeatCategoryEnum.Power_AP,
            title="City destruction",
            raw_proof="Proof",
            raw_energy_statement=None,
            energy_scale=EnergyScaleEnum.City_Block,
        )
        assert compute_joules(feat) == 1.0e11

    def test_empty_energy_returns_none(self):
        feat = ExtractedFeat(
            category=FeatCategoryEnum.Combat_I2Q,
            title="Tactical mastery",
            raw_proof="Analyzed enemy moves",
        )
        assert compute_joules(feat) is None


class TestSpeedCalculator:
    """Verify compute_speed_ms with Mach, FTL, % c, metric velocities, and enum fallbacks."""

    def test_mach_integer(self):
        feat = ExtractedFeat(
            category=FeatCategoryEnum.Speed,
            title="Dodges artillery",
            raw_proof="Proof",
            raw_speed_statement="Mach 20 (reaction speed)",
        )
        assert compute_speed_ms(feat) == 20.0 * 343.0

    def test_mach_decimal(self):
        feat = ExtractedFeat(
            category=FeatCategoryEnum.Speed,
            title="Intercepts projectile",
            raw_proof="Proof",
            raw_speed_statement="Mach 3.5 (combat reaction speed)",
        )
        assert compute_speed_ms(feat) == 3.5 * 343.0

    def test_ftl_multiples(self):
        feat = ExtractedFeat(
            category=FeatCategoryEnum.Speed,
            title="Interstellar flight",
            raw_proof="Proof",
            raw_speed_statement="10x FTL (hyperdrive speed)",
        )
        assert compute_speed_ms(feat) == 10.0 * 299_792_458.0

    def test_percentage_speed_of_light(self):
        feat = ExtractedFeat(
            category=FeatCategoryEnum.Speed,
            title="Relativistic particle beam dodging",
            raw_proof="Proof",
            raw_speed_statement="50% speed of light (travel speed)",
        )
        assert compute_speed_ms(feat) == 0.5 * 299_792_458.0

    def test_fraction_of_c(self):
        feat = ExtractedFeat(
            category=FeatCategoryEnum.Speed,
            title="Sub-relativistic dash",
            raw_proof="Proof",
            raw_speed_statement="0.5 c (combat acceleration)",
        )
        assert compute_speed_ms(feat) == 0.5 * 299_792_458.0

    def test_meters_per_second(self):
        feat = ExtractedFeat(
            category=FeatCategoryEnum.Speed,
            title="Bullet catch",
            raw_proof="Proof",
            raw_speed_statement="1500 m/s (bullet velocity)",
        )
        assert compute_speed_ms(feat) == 1500.0

    def test_km_per_hour(self):
        feat = ExtractedFeat(
            category=FeatCategoryEnum.Speed,
            title="Train chase",
            raw_proof="Proof",
            raw_speed_statement="360 km/h (running speed)",
        )
        assert pytest.approx(compute_speed_ms(feat), 0.01) == 100.0

    def test_enum_fallback_for_speed(self):
        feat = ExtractedFeat(
            category=FeatCategoryEnum.Speed,
            title="Supersonic burst",
            raw_proof="Proof",
            raw_speed_statement=None,
            speed_scale=SpeedScaleEnum.Supersonic,
        )
        assert compute_speed_ms(feat) == 343.0


class TestRangeCalculator:
    """Verify compute_range_meters with meters, km, AU, light-years, and enum fallbacks."""

    def test_kilometers(self):
        feat = ExtractedFeat(
            category=FeatCategoryEnum.Range,
            title="Sniper shot",
            raw_proof="Proof",
            raw_range_statement="4 km (distance to target)",
        )
        assert compute_range_meters(feat) == 4000.0

    def test_meters(self):
        feat = ExtractedFeat(
            category=FeatCategoryEnum.Range,
            title="Domain Expansion",
            raw_proof="Proof",
            raw_range_statement="200 meters (domain boundary)",
        )
        assert compute_range_meters(feat) == 200.0

    def test_astronomical_units(self):
        feat = ExtractedFeat(
            category=FeatCategoryEnum.Range,
            title="Solar beam",
            raw_proof="Proof",
            raw_range_statement="1.5 AU (interplanetary beam)",
        )
        assert compute_range_meters(feat) == 1.5 * ASTRONOMICAL_UNIT_METERS

    def test_light_years(self):
        feat = ExtractedFeat(
            category=FeatCategoryEnum.Range,
            title="Galactic signal",
            raw_proof="Proof",
            raw_range_statement="4 light-years (transmission range)",
        )
        assert compute_range_meters(feat) == 4.0 * LIGHT_YEAR_METERS

    def test_enum_fallback_for_range(self):
        feat = ExtractedFeat(
            category=FeatCategoryEnum.Range,
            title="Extended Melee sword",
            raw_proof="Proof",
            raw_range_statement=None,
            range_scale=RangeScaleEnum.Extended_Melee,
        )
        assert compute_range_meters(feat) == 5.0


class TestTierClassifier:
    """Verify powerscaling tier assignment and statistical aggregation."""

    def test_city_block_tier(self):
        feats = [
            ExtractedFeat(
                category=FeatCategoryEnum.Power_AP,
                title="Explodes City Block",
                raw_proof="Proof",
                raw_energy_statement="1.0e11 Joules (City block leveled)",
                energy_scale=EnergyScaleEnum.City_Block,
            )
        ]
        result = classify_character_tier(feats)
        assert result.tier_enum == PowerTierEnum.Tier_8_B
        assert "Tier 8-B (City Block)" in result.tier

    def test_multi_city_block_tier(self):
        feats = [
            ExtractedFeat(
                category=FeatCategoryEnum.Power_AP,
                title="Hollow Purple Shinjuku Trench",
                raw_proof="Proof",
                energy_scale=EnergyScaleEnum.Multi_City_Block,
            )
        ]
        result = classify_character_tier(feats)
        assert result.tier_enum == PowerTierEnum.Tier_8_A
        assert "Tier 8-A (Multi-City Block)" in result.tier

    def test_mountain_tier(self):
        feats = [
            ExtractedFeat(
                category=FeatCategoryEnum.Power_AP,
                title="Mountain buster",
                raw_proof="Proof",
                raw_energy_statement="1 gigaton of TNT",
            )
        ]
        result = classify_character_tier(feats)
        assert result.tier_enum == PowerTierEnum.Tier_7_A
        assert "Tier 7-A (Mountain)" in result.tier

    def test_planet_tier(self):
        feats = [
            ExtractedFeat(
                category=FeatCategoryEnum.Power_AP,
                title="Earth Destruction",
                raw_proof="Proof",
                raw_energy_statement="2.24e32 Joules (shattered Earth)",
            )
        ]
        result = classify_character_tier(feats)
        assert result.tier_enum == PowerTierEnum.Tier_5_B
        assert "Tier 5-B (Planet)" in result.tier

    def test_durability_bypass_hax_qualification(self):
        feats = [
            ExtractedFeat(
                category=FeatCategoryEnum.Power_AP,
                title="Small building strike",
                raw_proof="Proof",
                raw_energy_statement="1.0e7 Joules",
            ),
            ExtractedFeat(
                category=FeatCategoryEnum.Hax_Abilities,
                title="Unlimited Void Reality Overload",
                raw_proof="Floods brain with infinite knowledge",
                durability_bypass=True,
            ),
        ]
        result = classify_character_tier(feats)
        assert result.tier_enum == PowerTierEnum.Tier_9_A
        assert "Durability-Bypass Hax" in result.tier
        assert result.has_durability_bypass is True

    def test_empty_feats_returns_unknown(self):
        result = classify_character_tier([])
        assert result.tier_enum == PowerTierEnum.Unknown
        assert result.tier == PowerTierEnum.Unknown.value
        assert result.peak_joules is None
        assert result.peak_speed_ms is None

    def test_reaction_speed_vs_travel_speed_distinction(self):
        feats = [
            ExtractedFeat(
                category=FeatCategoryEnum.Speed,
                title="Dodges lightning attack",
                raw_proof="Reacted and stepped aside after lightning was discharged",
                raw_speed_statement="Mach 25 (reaction dodging lightning)",
                speed_scale=SpeedScaleEnum.Massively_Hypersonic,
                speed_type="Combat_Reaction",
            ),
            ExtractedFeat(
                category=FeatCategoryEnum.Speed,
                title="Flies across interstellar space with Mjolnir",
                raw_proof="Traversed multiple star systems in minutes",
                raw_speed_statement="100x FTL (interstellar flight)",
                speed_scale=SpeedScaleEnum.Massively_FTL,
                speed_type="Travel_Flight",
            ),
        ]
        result = classify_character_tier(feats)
        assert result.peak_reaction_speed_ms == 25.0 * 343.0
        assert "Massively Hypersonic" in result.peak_reaction_speed_descriptor
        assert result.peak_travel_speed_ms == 100.0 * 299_792_458.0
        assert "Massively FTL" in result.peak_travel_speed_descriptor
        assert result.peak_speed_ms == 100.0 * 299_792_458.0

    def test_evaluate_feat_physics_all_three_metrics(self):
        feat = ExtractedFeat(
            category=FeatCategoryEnum.Power_AP,
            title="Combined Feat",
            raw_proof="Proof",
            raw_energy_statement="50 megatons (blast yield)",
            raw_speed_statement="Mach 25 (reaction dodging)",
            raw_range_statement="10 km (reach)",
        )
        j, s, r = evaluate_feat_physics(feat)
        assert j == 50.0 * 4.184e15
        assert s == 25.0 * 343.0
        assert r == 10000.0


class TestLiveExtractedGojoTier:
    """Verify tier derivation on real extracted Gojo feats from temp_results."""

    def test_gojo_extracted_json_tier(self):
        with open("temp_results/2_llm_extracted_feats_output.json") as f:
            data = json.load(f)

        raw_feats = [ExtractedFeat.model_validate(item) for item in data.get("all_feats", [])]
        assert len(raw_feats) > 0

        tier_res = classify_character_tier(raw_feats)
        # Satoru Gojo in Shinjuku Showdown achieves City (Malevolent Shrine durability)
        # or Multi-City Block (Hollow Purple) with Durability-Bypass Hax (Unlimited Void)
        assert tier_res.peak_joules is not None
        assert tier_res.peak_speed_ms is not None
        assert tier_res.has_durability_bypass is True
        assert "Durability-Bypass Hax" in tier_res.tier
        assert tier_res.tier_enum in {
            PowerTierEnum.Tier_8_A,
            PowerTierEnum.Tier_7_B,
            PowerTierEnum.Tier_8_B,
        }
