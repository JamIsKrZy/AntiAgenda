"""AntiAgenda Deterministic Physics Engine & Tier Derivation (Stage 3)"""

from src.backend.physics.constants import (
    SPEED_OF_LIGHT,
    SPEED_OF_SOUND,
    EARTH_GRAVITATIONAL_BINDING_ENERGY,
    EARTH_DIAMETER_METERS,
    ASTRONOMICAL_UNIT_METERS,
    LIGHT_YEAR_METERS,
    PARSEC_METERS,
    TNT_JOULES_PER_TON,
    TNT_JOULES_PER_KILOTON,
    TNT_JOULES_PER_MEGATON,
    TNT_JOULES_PER_GIGATON,
    TNT_JOULES_PER_TERATON,
    TNT_JOULES_PER_PETATON,
    ENERGY_SCALE_THRESHOLDS,
    SPEED_SCALE_THRESHOLDS,
    RANGE_SCALE_THRESHOLDS,
    KEYWORD_ENERGY_BENCHMARKS,
)
from src.backend.physics.calculators import (
    compute_joules,
    compute_speed_ms,
    compute_range_meters,
    evaluate_feat_physics,
)
from src.backend.physics.tiers import (
    PowerTierEnum,
    EvaluatedFeat,
    CharacterTierResult,
    classify_character_tier,
    format_energy_descriptor,
    format_speed_descriptor,
    format_range_descriptor,
)

__all__ = [
    # Scientific Constants & Thresholds
    "SPEED_OF_LIGHT",
    "SPEED_OF_SOUND",
    "EARTH_GRAVITATIONAL_BINDING_ENERGY",
    "EARTH_DIAMETER_METERS",
    "ASTRONOMICAL_UNIT_METERS",
    "LIGHT_YEAR_METERS",
    "PARSEC_METERS",
    "TNT_JOULES_PER_TON",
    "TNT_JOULES_PER_KILOTON",
    "TNT_JOULES_PER_MEGATON",
    "TNT_JOULES_PER_GIGATON",
    "TNT_JOULES_PER_TERATON",
    "TNT_JOULES_PER_PETATON",
    "ENERGY_SCALE_THRESHOLDS",
    "SPEED_SCALE_THRESHOLDS",
    "RANGE_SCALE_THRESHOLDS",
    "KEYWORD_ENERGY_BENCHMARKS",
    # Calculators
    "compute_joules",
    "compute_speed_ms",
    "compute_range_meters",
    "evaluate_feat_physics",
    # Tier Classification
    "PowerTierEnum",
    "EvaluatedFeat",
    "CharacterTierResult",
    "classify_character_tier",
    "format_energy_descriptor",
    "format_speed_descriptor",
    "format_range_descriptor",
]
