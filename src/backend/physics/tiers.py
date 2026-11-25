"""Deterministic Powerscaling Tier Classifier (Stage 3)

Calculates character powerscaling tier from verified physical feats (Joules, Speed, Range, Hax)
adhering to standard VS Battles / CSAP powerscaling conventions and AntiAgenda V3 Spec.
"""

from enum import Enum
import math
from typing import List, Optional, Tuple
from pydantic import BaseModel, Field

from src.backend.models.feat import ExtractedFeat, FeatCategoryEnum
from src.backend.physics.calculators import evaluate_feat_physics
from src.backend.physics.constants import (
    ASTRONOMICAL_UNIT_METERS,
    EARTH_DIAMETER_METERS,
    LIGHT_YEAR_METERS,
    SPEED_OF_LIGHT,
    SPEED_OF_SOUND,
    TNT_JOULES_PER_GIGATON,
    TNT_JOULES_PER_KILOTON,
    TNT_JOULES_PER_MEGATON,
    TNT_JOULES_PER_PETATON,
    TNT_JOULES_PER_TERATON,
    TNT_JOULES_PER_TON,
)


class PowerTierEnum(str, Enum):
    """Unified powerscaling tier classifications based on objective energy thresholds."""

    Tier_10_C = "Tier 10-C (Below Human)"
    Tier_10_B = "Tier 10-B (Human)"
    Tier_10_A = "Tier 10-A (Athlete)"

    Tier_9_C = "Tier 9-C (Street)"
    Tier_9_B = "Tier 9-B (Wall)"
    Tier_9_A = "Tier 9-A (Small Building)"

    Tier_8_C = "Tier 8-C (Building)"
    Tier_8_B = "Tier 8-B (City Block)"
    Tier_8_A = "Tier 8-A (Multi-City Block)"

    Tier_7_C = "Tier 7-C (Town)"
    Tier_7_B = "Tier 7-B (City)"
    Tier_7_A = "Tier 7-A (Mountain)"

    Tier_6_C = "Tier 6-C (Island)"
    Tier_6_B = "Tier 6-B (Country)"
    Tier_6_A = "Tier 6-A (Continent)"

    Tier_5_C = "Tier 5-C (Moon)"
    Tier_5_B = "Tier 5-B (Planet)"
    Tier_5_A = "Tier 5-A (Large Planet)"

    Tier_4_C = "Tier 4-C (Star)"
    Tier_4_B = "Tier 4-B (Solar System)"
    Tier_4_A = "Tier 4-A (Multi-Solar System)"

    Tier_3_C = "Tier 3-C (Galaxy)"
    Tier_3_B = "Tier 3-B (Multi-Galaxy)"
    Tier_3_A = "Tier 3-A (Universe)"

    Tier_2_C = "Tier 2-C (Low Multiverse)"
    Tier_2_B = "Tier 2-B (Multiverse)"
    Tier_2_A = "Tier 2-A (Multiverse+)"

    Tier_1_C = "Tier 1-C (Complex Multiverse)"
    Tier_1_B = "Tier 1-B (Hyperverse)"
    Tier_1_A = "Tier 1-A (Outerverse)"

    Tier_0 = "Tier 0 (Boundless)"
    Unknown = "Unknown / Unrated"


# Ordered energy tier thresholds: (minimum_joules, PowerTierEnum)
_ENERGY_TIER_TABLE: List[Tuple[float, PowerTierEnum]] = [
    (1.0e150, PowerTierEnum.Tier_1_A),
    (1.0e100, PowerTierEnum.Tier_1_C),
    (1.0e90, PowerTierEnum.Tier_2_A),
    (1.0e80, PowerTierEnum.Tier_2_B),
    (1.0e75, PowerTierEnum.Tier_2_C),
    (1.0e68, PowerTierEnum.Tier_3_A),
    (1.0e62, PowerTierEnum.Tier_3_B),
    (1.0e59, PowerTierEnum.Tier_3_C),
    (1.0e48, PowerTierEnum.Tier_4_A),
    (1.0e44, PowerTierEnum.Tier_4_B),
    (1.0e41, PowerTierEnum.Tier_4_C),
    (1.0e34, PowerTierEnum.Tier_5_A),
    (2.24e32, PowerTierEnum.Tier_5_B),
    (1.0e29, PowerTierEnum.Tier_5_C),
    (1.0e24, PowerTierEnum.Tier_6_A),
    (1.0e22, PowerTierEnum.Tier_6_B),
    (1.0e20, PowerTierEnum.Tier_6_C),
    (4.184e18, PowerTierEnum.Tier_7_A),
    (4.184e15, PowerTierEnum.Tier_7_B),
    (1.0e15, PowerTierEnum.Tier_7_C),
    (1.0e13, PowerTierEnum.Tier_8_A),
    (1.0e11, PowerTierEnum.Tier_8_B),
    (1.0e8, PowerTierEnum.Tier_8_C),
    (1.0e7, PowerTierEnum.Tier_9_A),
    (1.5e4, PowerTierEnum.Tier_9_B),
    (1500.0, PowerTierEnum.Tier_9_C),
    (300.0, PowerTierEnum.Tier_10_A),
    (100.0, PowerTierEnum.Tier_10_B),
    (0.0, PowerTierEnum.Tier_10_C),
]


class EvaluatedFeat(BaseModel):
    """An ExtractedFeat enriched with quantitative physical calculations."""

    feat: ExtractedFeat
    min_joules: Optional[float] = None
    min_speed_ms: Optional[float] = None
    min_range_m: Optional[float] = None


class CharacterTierResult(BaseModel):
    """Overall derived physical tier and statistical summary for a character version."""

    tier: str = Field(description="Formatted tier string, e.g. 'Tier 8-A (Multi-City Block)'")
    tier_enum: PowerTierEnum
    peak_joules: Optional[float] = Field(None, description="Maximum verified energy across offensive/defensive feats")
    peak_joules_descriptor: str = Field(description="Human-readable energy benchmark description")

    # Distinct Speed Metrics: Reaction Speed vs Travel Speed
    peak_reaction_speed_ms: Optional[float] = Field(
        None, description="Peak close-quarters combat reaction and dodging velocity in m/s"
    )
    peak_reaction_speed_descriptor: str = Field(
        description="Human-readable reaction/combat speed bracket (Mach, c, etc.)"
    )
    peak_travel_speed_ms: Optional[float] = Field(
        None, description="Peak long-distance propulsion/flight velocity in m/s"
    )
    peak_travel_speed_descriptor: str = Field(
        description="Human-readable travel/flight speed bracket"
    )
    peak_speed_ms: Optional[float] = Field(None, description="Overall maximum speed (travel or combat) in m/s")
    peak_speed_descriptor: str = Field(description="Overall maximum speed bracket")

    peak_range_m: Optional[float] = Field(None, description="Maximum verified combat reach in meters")
    peak_range_descriptor: str = Field(description="Human-readable range bracket (Melee, km, Planetary, etc.)")
    has_durability_bypass: bool = Field(False, description="True if character possesses verified durability-bypassing hax")
    hax_qualifiers: List[str] = Field(default_factory=list, description="Notable hax mechanisms influencing match outcomes")
    evaluated_feats: List[EvaluatedFeat] = Field(default_factory=list)


def format_energy_descriptor(joules: Optional[float]) -> str:
    """Format numerical Joules into human-readable powerscaling benchmark descriptor."""
    if joules is None:
        return "Unknown Energy Output"
    if joules >= 1.0e68:
        return f"Universal+ ({joules:.2e} Joules)"
    if joules >= 1.0e59:
        return f"Galactic ({joules:.2e} Joules)"
    if joules >= 1.0e44:
        return f"Solar System ({joules:.2e} Joules)"
    if joules >= 1.0e41:
        return f"Star Level ({joules:.2e} Joules)"
    if joules >= 2.24e32:
        return f"Planet Level ({joules / 2.24e32:.2f}x Earth GBE)"
    if joules >= 1.0e29:
        return f"Moon Level ({joules:.2e} Joules)"
    if joules >= 1.0e24:
        return f"Continent Level ({joules / TNT_JOULES_PER_PETATON:.2f} Petatons TNT)"
    if joules >= 1.0e20:
        return f"Island Level ({joules / TNT_JOULES_PER_TERATON:.2f} Teratons TNT)"
    if joules >= 4.184e18:
        return f"Mountain Level ({joules / TNT_JOULES_PER_GIGATON:.2f} Gigatons TNT)"
    if joules >= 4.184e15:
        return f"City Level ({joules / TNT_JOULES_PER_MEGATON:.2f} Megatons TNT)"
    if joules >= 1.0e15:
        return f"Town Level ({joules / TNT_JOULES_PER_KILOTON:.2f} Kilotons TNT)"
    if joules >= 1.0e13:
        return f"Multi-City Block ({joules / TNT_JOULES_PER_KILOTON:.2f} Kilotons TNT)"
    if joules >= 1.0e11:
        return f"City Block ({joules / TNT_JOULES_PER_TON:.2f} Tons TNT)"
    if joules >= 1.0e8:
        return f"Building Level ({joules / 1.0e6:.1f} MJ)"
    if joules >= 1.5e4:
        return f"Wall Level ({joules / 1.0e3:.1f} kJ)"
    if joules >= 300.0:
        return f"Street Level ({joules:.0f} Joules)"
    return f"Human Level ({joules:.0f} Joules)"


def format_speed_descriptor(speed_ms: Optional[float]) -> str:
    """Format numerical speed (m/s) into standard speed rating."""
    if speed_ms is None:
        return "Unknown Speed"
    if speed_ms >= SPEED_OF_LIGHT * 10.0:
        return f"Massively FTL ({speed_ms / SPEED_OF_LIGHT:.1f}x c)"
    if speed_ms > SPEED_OF_LIGHT:
        return f"FTL ({speed_ms / SPEED_OF_LIGHT:.2f}x c)"
    if speed_ms == SPEED_OF_LIGHT:
        return "Speed of Light (1.0 c)"
    if speed_ms >= SPEED_OF_LIGHT * 0.05:
        return f"Relativistic ({speed_ms / SPEED_OF_LIGHT * 100:.1f}% c)"
    if speed_ms >= SPEED_OF_LIGHT * 0.01:
        return f"Sub-Relativistic ({speed_ms / SPEED_OF_LIGHT * 100:.1f}% c)"

    mach = speed_ms / SPEED_OF_SOUND
    if mach >= 25.0:
        return f"Massively Hypersonic (Mach {mach:.1f})"
    if mach >= 10.0:
        return f"High Hypersonic (Mach {mach:.1f})"
    if mach >= 5.0:
        return f"Hypersonic (Mach {mach:.1f})"
    if mach >= 1.0:
        return f"Supersonic (Mach {mach:.1f})"
    if mach >= 0.8:
        return f"Transonic (Mach {mach:.2f})"
    if speed_ms >= 34.3:
        return f"Subsonic ({speed_ms:.1f} m/s)"
    if speed_ms >= 12.5:
        return f"Superhuman ({speed_ms:.1f} m/s)"
    if speed_ms >= 10.0:
        return f"Peak Human ({speed_ms:.1f} m/s)"
    if speed_ms >= 7.7:
        return f"Athletic Human ({speed_ms:.1f} m/s)"
    return f"Normal Human ({speed_ms:.1f} m/s)"


def format_range_descriptor(range_m: Optional[float]) -> str:
    """Format reach in meters into standard distance bracket."""
    if range_m is None:
        return "Unknown Range"
    if range_m >= 8.8e26:
        return "Universal Range"
    if range_m >= LIGHT_YEAR_METERS * 100_000.0:
        return f"Galactic ({range_m / LIGHT_YEAR_METERS:.1e} ly)"
    if range_m >= LIGHT_YEAR_METERS:
        return f"Interstellar ({range_m / LIGHT_YEAR_METERS:.2f} ly)"
    if range_m >= ASTRONOMICAL_UNIT_METERS:
        return f"Interplanetary ({range_m / ASTRONOMICAL_UNIT_METERS:.2f} AU)"
    if range_m >= EARTH_DIAMETER_METERS:
        return f"Planetary ({range_m / 1000.0:.0f} km)"
    if range_m >= 1000.0:
        return f"{range_m / 1000.0:.2f} km"
    if range_m >= 10.0:
        return f"{range_m:.1f} meters"
    if range_m >= 2.0:
        return f"Extended Melee ({range_m:.1f} m)"
    return f"Standard Melee ({range_m:.1f} m)"


def classify_character_tier(feats: List[ExtractedFeat]) -> CharacterTierResult:
    """Classify character powerscaling Tier from extracted feats deterministically."""
    if not feats:
        return CharacterTierResult(
            tier=PowerTierEnum.Unknown.value,
            tier_enum=PowerTierEnum.Unknown,
            peak_joules=None,
            peak_joules_descriptor="No verified feats",
            peak_reaction_speed_ms=None,
            peak_reaction_speed_descriptor="No verified reaction speed",
            peak_travel_speed_ms=None,
            peak_travel_speed_descriptor="No verified travel speed",
            peak_speed_ms=None,
            peak_speed_descriptor="No verified speed",
            peak_range_m=None,
            peak_range_descriptor="No verified range",
            has_durability_bypass=False,
            hax_qualifiers=[],
            evaluated_feats=[],
        )

    evaluated_list: List[EvaluatedFeat] = []
    peak_joules: Optional[float] = None
    peak_reaction_speed: Optional[float] = None
    peak_travel_speed: Optional[float] = None
    peak_speed: Optional[float] = None
    peak_range: Optional[float] = None

    has_bypass = False
    hax_qualifiers: List[str] = []

    # Categories considered for physical tier destructive capacity
    ap_categories = {FeatCategoryEnum.Power_AP, FeatCategoryEnum.Strength, FeatCategoryEnum.Durability}
    speed_categories = {FeatCategoryEnum.Speed, FeatCategoryEnum.Agility_Mobility}
    range_categories = {FeatCategoryEnum.Range, FeatCategoryEnum.Power_AP}

    for f in feats:
        j, s, r = evaluate_feat_physics(f)
        evaluated_list.append(EvaluatedFeat(feat=f, min_joules=j, min_speed_ms=s, min_range_m=r))

        if j is not None and f.category in ap_categories:
            if peak_joules is None or j > peak_joules:
                peak_joules = j

        if s is not None and f.category in speed_categories:
            if peak_speed is None or s > peak_speed:
                peak_speed = s

            # Determine whether feat is Combat_Reaction or Travel_Flight
            stype = f.speed_type
            if not stype:
                title_and_proof = (f.title + " " + f.raw_proof + " " + (f.raw_speed_statement or "")).lower()
                if any(w in title_and_proof for w in ["flight", "travel", "flew", "interstellar", "propulsion", "hyperdrive", "hyperspace"]):
                    stype = "Travel_Flight"
                else:
                    stype = "Combat_Reaction"

            if stype == "Combat_Reaction":
                if peak_reaction_speed is None or s > peak_reaction_speed:
                    peak_reaction_speed = s
            else:
                if peak_travel_speed is None or s > peak_travel_speed:
                    peak_travel_speed = s

        if r is not None and f.category in range_categories:
            if peak_range is None or r > peak_range:
                peak_range = r

        # Evaluate Hax
        if f.durability_bypass:
            has_bypass = True
            hax_qualifiers.append(f"Durability Bypass: {f.title}")

        if f.category == FeatCategoryEnum.Hax_Abilities:
            title_lower = f.title.lower()
            proof_lower = f.raw_proof.lower()
            if any(term in title_lower or term in proof_lower for term in ["concept", "reality warp", "erasure", "acausal"]):
                hax_qualifiers.append(f"High-Tier Hax: {f.title}")

    # Fallback cross-fill: if only one speed type was found, set baseline
    if peak_reaction_speed is None and peak_travel_speed is not None:
        # If only travel speed exists (e.g. MFTL flight), reaction speed defaults to peak if unspecified
        peak_reaction_speed = peak_travel_speed
    elif peak_travel_speed is None and peak_reaction_speed is not None:
        peak_travel_speed = peak_reaction_speed

    # Map peak_joules to standard PowerTierEnum
    assigned_tier = PowerTierEnum.Tier_10_C
    if peak_joules is not None:
        for threshold, tier_val in _ENERGY_TIER_TABLE:
            if peak_joules >= threshold:
                assigned_tier = tier_val
                break
    else:
        # If no energy feats exist, fall back based on category presence or Unknown
        assigned_tier = PowerTierEnum.Tier_10_B if feats else PowerTierEnum.Unknown

    tier_str = assigned_tier.value
    if has_bypass and assigned_tier.value != PowerTierEnum.Unknown.value:
        # Qualify tier with hax indication
        tier_str += " [Durability-Bypass Hax]"

    return CharacterTierResult(
        tier=tier_str,
        tier_enum=assigned_tier,
        peak_joules=peak_joules,
        peak_joules_descriptor=format_energy_descriptor(peak_joules),
        peak_reaction_speed_ms=peak_reaction_speed,
        peak_reaction_speed_descriptor=format_speed_descriptor(peak_reaction_speed),
        peak_travel_speed_ms=peak_travel_speed,
        peak_travel_speed_descriptor=format_speed_descriptor(peak_travel_speed),
        peak_speed_ms=peak_speed,
        peak_speed_descriptor=format_speed_descriptor(peak_speed),
        peak_range_m=peak_range,
        peak_range_descriptor=format_range_descriptor(peak_range),
        has_durability_bypass=has_bypass,
        hax_qualifiers=list(set(hax_qualifiers)),
        evaluated_feats=evaluated_list,
    )
