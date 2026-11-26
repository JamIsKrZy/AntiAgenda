"""Unit Tests for Deterministic Physics Engine Conversion Constants & Calculators (TICKET-009).

Acceptance Criterion 2:
"Physics engine tests verify exact conversion constants for energy and velocity."
"""

import pytest

from src.backend.models.feat import (
    EnergyScaleEnum,
    ExtractedFeat,
    FeatCategoryEnum,
    FeatMetadata,
    RangeScaleEnum,
    SpeedScaleEnum,
)
from src.backend.physics.constants import (
    ASTRONOMICAL_UNIT_METERS,
    LIGHT_YEAR_METERS,
    PARSEC_METERS,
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


def _make_feat(
    raw_energy: str = None,
    energy_scale: EnergyScaleEnum = None,
    raw_speed: str = None,
    speed_scale: SpeedScaleEnum = None,
    raw_range: str = None,
    range_scale: RangeScaleEnum = None,
) -> ExtractedFeat:
    return ExtractedFeat(
        category=FeatCategoryEnum.Strength,
        title="Test Feat",
        raw_proof="Test proof statement.",
        raw_energy_statement=raw_energy,
        energy_scale=energy_scale,
        raw_speed_statement=raw_speed,
        speed_scale=speed_scale,
        raw_range_statement=raw_range,
        range_scale=range_scale,
        metadata=FeatMetadata(confidence=0.95),
    )


# ---------------------------------------------------------------------------
# 1. Physical Constants Verification
# ---------------------------------------------------------------------------

def test_speed_of_light_constant():
    """Verify exact speed of light in vacuum c = 299,792,458 m/s."""
    assert SPEED_OF_LIGHT == 299_792_458.0


def test_speed_of_sound_constant():
    """Verify standard sea-level Mach 1 speed of sound = 343 m/s."""
    assert SPEED_OF_SOUND == 343.0


def test_tnt_joule_conversion_constants():
    """Verify exact scientific TNT explosive yield conversion constants."""
    assert TNT_JOULES_PER_TON == 4.184e9
    assert TNT_JOULES_PER_KILOTON == 4.184e12
    assert TNT_JOULES_PER_MEGATON == 4.184e15
    assert TNT_JOULES_PER_GIGATON == 4.184e18


def test_astronomical_range_constants():
    """Verify exact astronomical distance units in meters."""
    assert ASTRONOMICAL_UNIT_METERS == 1.495978707e11
    assert LIGHT_YEAR_METERS == 9.4607304725808e15
    assert PARSEC_METERS == pytest.approx(3.085677581e16, rel=1e-5)


# ---------------------------------------------------------------------------
# 2. Energy Calculator Conversions
# ---------------------------------------------------------------------------

def test_energy_regex_conversions():
    """Verify parsing of megatons, kilotons, gigatons, and scientific joules."""
    feat_mt = _make_feat(raw_energy="100 Megatons of TNT", energy_scale=EnergyScaleEnum.City)
    assert compute_joules(feat_mt) == pytest.approx(100 * 4.184e15, rel=1e-3)

    feat_kt = _make_feat(raw_energy="50 Kilotons", energy_scale=EnergyScaleEnum.Town)
    assert compute_joules(feat_kt) == pytest.approx(50 * 4.184e12, rel=1e-3)

    feat_gt = _make_feat(raw_energy="1.5 Gigatons", energy_scale=EnergyScaleEnum.Island)
    assert compute_joules(feat_gt) == pytest.approx(1.5 * 4.184e18, rel=1e-3)

    feat_j = _make_feat(raw_energy="Calculated at 3.5e38 Joules", energy_scale=EnergyScaleEnum.Star)
    assert compute_joules(feat_j) == pytest.approx(3.5e38)


def test_energy_enum_fallback_benchmarks():
    """Verify enum baseline fallbacks when text contains no numeric metric."""
    feat_moon = _make_feat(raw_energy="Destroyed a moon", energy_scale=EnergyScaleEnum.Moon)
    assert compute_joules(feat_moon) == pytest.approx(1.0e29)

    feat_planet = _make_feat(raw_energy="Obliterated a rocky planet", energy_scale=EnergyScaleEnum.Planet)
    assert compute_joules(feat_planet) == pytest.approx(2.24e32)

    feat_ss = _make_feat(raw_energy="Solar system devastation", energy_scale=EnergyScaleEnum.Solar_System)
    assert compute_joules(feat_ss) == pytest.approx(1.0e44)


# ---------------------------------------------------------------------------
# 3. Speed Calculator Conversions
# ---------------------------------------------------------------------------

def test_speed_mach_and_ftl_conversions():
    """Verify exact velocity derivations for Mach numbers and FTL multipliers."""
    feat_mach1 = _make_feat(raw_speed="Mach 1", speed_scale=SpeedScaleEnum.Transonic)
    assert compute_speed_ms(feat_mach1) == pytest.approx(343.0)

    feat_mach5000 = _make_feat(raw_speed="Moving at Mach 5000", speed_scale=SpeedScaleEnum.Massively_Hypersonic)
    assert compute_speed_ms(feat_mach5000) == pytest.approx(1_715_000.0)

    feat_ftl = _make_feat(raw_speed="10x FTL", speed_scale=SpeedScaleEnum.FTL)
    assert compute_speed_ms(feat_ftl) == pytest.approx(2_997_924_580.0)

    feat_half_c = _make_feat(raw_speed="50% the speed of light", speed_scale=SpeedScaleEnum.Sub_Relativistic)
    assert compute_speed_ms(feat_half_c) == pytest.approx(149_896_229.0)


# ---------------------------------------------------------------------------
# 4. Range Calculator Conversions
# ---------------------------------------------------------------------------

def test_range_metric_and_astronomical_conversions():
    """Verify conversions for kilometers, meters, AU, and Light Years."""
    feat_km = _make_feat(raw_range="Distance of 500 kilometers", range_scale=RangeScaleEnum.Kilometers)
    assert compute_range_meters(feat_km) == pytest.approx(500_000.0)

    feat_au = _make_feat(raw_range="Spanned 2.5 AU across the solar system", range_scale=RangeScaleEnum.Interplanetary)
    assert compute_range_meters(feat_au) == pytest.approx(2.5 * 1.495978707e11)

    feat_ly = _make_feat(raw_range="Beamed across 3 light-years", range_scale=RangeScaleEnum.Interstellar)
    assert compute_range_meters(feat_ly) == pytest.approx(3 * 9.4607304725808e15)


# ---------------------------------------------------------------------------
# 5. Composite Feat Physics Evaluation
# ---------------------------------------------------------------------------

def test_evaluate_feat_physics_composite():
    """Verify end-to-end physics calculation on ExtractedFeat model."""
    feat = ExtractedFeat(
        category=FeatCategoryEnum.Power_AP,
        title="Supernova Kamehameha",
        raw_proof="Vaporized planetary system.",
        energy_scale=EnergyScaleEnum.Solar_System,
        raw_energy_statement="1.0e44 Joules",
        speed_scale=SpeedScaleEnum.Massively_FTL,
        raw_speed_statement="100c",
        range_scale=RangeScaleEnum.Interstellar,
        raw_range_statement="2 light-years",
        metadata=FeatMetadata(confidence=0.99),
    )

    joules, speed_ms, range_m = evaluate_feat_physics(feat)
    assert joules == pytest.approx(1.0e44)
    assert speed_ms == pytest.approx(100 * 299_792_458.0)
    assert range_m == pytest.approx(2 * 9.4607304725808e15)
