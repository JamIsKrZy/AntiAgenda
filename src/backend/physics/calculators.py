"""Deterministic Physics Metric Calculators (Stage 3)

Parses quantitative physical metrics (Joules, Velocity, Reach) from extracted feats
using dual-strategy:
1. Exact regex parsing from canonical raw statement strings.
2. Deterministic enum baseline fallback from EnergyScaleEnum, SpeedScaleEnum, RangeScaleEnum.
"""

import math
import re
from typing import Optional, Tuple

from src.backend.models.feat import (
    EnergyScaleEnum,
    ExtractedFeat,
    RangeScaleEnum,
    SpeedScaleEnum,
)
from src.backend.physics.constants import (
    ASTRONOMICAL_UNIT_METERS,
    EARTH_DIAMETER_METERS,
    ENERGY_SCALE_THRESHOLDS,
    KEYWORD_ENERGY_BENCHMARKS,
    LIGHT_YEAR_METERS,
    PARSEC_METERS,
    RANGE_SCALE_THRESHOLDS,
    SPEED_OF_LIGHT,
    SPEED_OF_SOUND,
    SPEED_SCALE_THRESHOLDS,
    TNT_JOULES_PER_GIGATON,
    TNT_JOULES_PER_KILOTON,
    TNT_JOULES_PER_MEGATON,
    TNT_JOULES_PER_PETATON,
    TNT_JOULES_PER_TERATON,
    TNT_JOULES_PER_TON,
)


# ==============================================================================
# Helper Numerical Parsers
# ==============================================================================

def _parse_scientific_or_float(val_str: str) -> Optional[float]:
    """Parse float, scientific notation (e.g. 1.5e15 or 1.5 x 10^15), or comma-separated numbers."""
    if not val_str:
        return None
    s = val_str.strip().replace(",", "")
    # Check for "x 10^" or "* 10^" pattern (e.g. 2.24 x 10^32 or 2.24*10^32)
    sci_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:[xX*]|times)\s*10\s*[\^eE]\s*([+-]?\d+)", s)
    if sci_match:
        try:
            base_str = sci_match.group(1)
            exp_int = int(sci_match.group(2))
            return float(f"{base_str}e{exp_int}")
        except (ValueError, OverflowError):
            pass

    try:
        return float(s)
    except ValueError:
        return None


# ==============================================================================
# 1. Energy Calculator (compute_joules)
# ==============================================================================

# Regex patterns for TNT yields (ordered longest to shortest match)
_TNT_PATTERNS = [
    (re.compile(r"(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*(?:petatons?|pt)(?:\s*(?:of\s*)?tnt)?", re.IGNORECASE), TNT_JOULES_PER_PETATON),
    (re.compile(r"(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*(?:teratons?|tt)(?:\s*(?:of\s*)?tnt)?", re.IGNORECASE), TNT_JOULES_PER_TERATON),
    (re.compile(r"(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*(?:gigatons?|gt)(?:\s*(?:of\s*)?tnt)?", re.IGNORECASE), TNT_JOULES_PER_GIGATON),
    (re.compile(r"(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*(?:megatons?|mt)(?:\s*(?:of\s*)?tnt)?", re.IGNORECASE), TNT_JOULES_PER_MEGATON),
    (re.compile(r"(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*(?:kilotons?|kt)(?:\s*(?:of\s*)?tnt)?", re.IGNORECASE), TNT_JOULES_PER_KILOTON),
    (re.compile(r"(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*tons?(?:\s*(?:of\s*)?tnt)?", re.IGNORECASE), TNT_JOULES_PER_TON),
]

# Regex patterns for SI Joules
_JOULES_PATTERNS = [
    (re.compile(r"(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*(?:yottajoules?|yj)", re.IGNORECASE), 1.0e24),
    (re.compile(r"(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*(?:zettajoules?|zj)", re.IGNORECASE), 1.0e21),
    (re.compile(r"(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*(?:exajoules?|ej)", re.IGNORECASE), 1.0e18),
    (re.compile(r"(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*(?:petajoules?|pj)", re.IGNORECASE), 1.0e15),
    (re.compile(r"(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*(?:terajoules?|tj)", re.IGNORECASE), 1.0e12),
    (re.compile(r"(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*(?:gigajoules?|gj)", re.IGNORECASE), 1.0e9),
    (re.compile(r"(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*(?:megajoules?|mj)", re.IGNORECASE), 1.0e6),
    (re.compile(r"(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*(?:kilojoules?|kj)", re.IGNORECASE), 1.0e3),
    (re.compile(r"(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*(?:joules?|j)\b", re.IGNORECASE), 1.0),
]


def compute_joules(feat: ExtractedFeat) -> Optional[float]:
    """Calculate deterministic energy in Joules from an ExtractedFeat.

    Dual-strategy:
    1. Parse canonical raw_energy_statement for explicit numerical units (Megatons TNT, Joules, etc.).
    2. Check raw_energy_statement for target destruction keywords (e.g. 'mountain', 'planet').
    3. Fall back directly to ENERGY_SCALE_THRESHOLDS[feat.energy_scale].
    """
    statement = (feat.raw_energy_statement or "").strip()

    if statement:
        # Check scientific notation with "x 10^" or "* 10^" followed by Joules
        sci_joule_match = re.search(
            r"(\d+(?:\.\d+)?)\s*(?:[xX*]|times)\s*10\s*[\^eE]\s*([+-]?\d+)\s*(?:joules?|j\b)",
            statement,
            re.IGNORECASE,
        )
        if sci_joule_match:
            try:
                base_str = sci_joule_match.group(1)
                exp_int = int(sci_joule_match.group(2))
                return float(f"{base_str}e{exp_int}")
            except (ValueError, OverflowError):
                pass

        # Check TNT Yields
        for pattern, multiplier in _TNT_PATTERNS:
            match = pattern.search(statement)
            if match:
                val = _parse_scientific_or_float(match.group(1))
                if val is not None and val > 0:
                    return val * multiplier

        # Check SI Joules
        for pattern, multiplier in _JOULES_PATTERNS:
            match = pattern.search(statement)
            if match:
                val = _parse_scientific_or_float(match.group(1))
                if val is not None and val > 0:
                    return val * multiplier

        # Check Keyword Benchmarks in raw_energy_statement (e.g. "pulverized Mount Fuji" -> mountain)
        statement_lower = statement.lower()
        for kw, joules in sorted(KEYWORD_ENERGY_BENCHMARKS.items(), key=lambda x: -len(x[0])):
            if kw in statement_lower:
                return joules

    # Fallback to standard EnergyScaleEnum baseline
    if feat.energy_scale is not None:
        if feat.energy_scale in ENERGY_SCALE_THRESHOLDS:
            return ENERGY_SCALE_THRESHOLDS[feat.energy_scale]

    return None


# ==============================================================================
# 2. Speed Calculator (compute_speed_ms)
# ==============================================================================

def compute_speed_ms(feat: ExtractedFeat) -> Optional[float]:
    """Calculate deterministic velocity in meters per second (m/s) from an ExtractedFeat.

    Dual-strategy:
    1. Parse canonical raw_speed_statement for explicit numerical units (Mach, % c, FTL, m/s, km/h, mph).
    2. Fall back directly to SPEED_SCALE_THRESHOLDS[feat.speed_scale].
    """
    statement = (feat.raw_speed_statement or "").strip()

    if statement:
        # FTL Multiples: "10x FTL", "10 FTL", "10x speed of light", "10 times faster than light"
        ftl_match = re.search(
            r"(\d+(?:\.\d+)?)\s*(?:x\s*)?(?:ftl|times?\s*(?:the\s*)?speed\s*of\s*light|times?\s*faster\s*than\s*light)",
            statement,
            re.IGNORECASE,
        )
        if ftl_match:
            multiplier = _parse_scientific_or_float(ftl_match.group(1))
            if multiplier is not None and multiplier > 0:
                return multiplier * SPEED_OF_LIGHT

        # Sub-light percentage of c: "50% speed of light", "20% c"
        c_pct_match = re.search(
            r"(\d+(?:\.\d+)?)\s*%\s*(?:(?:the\s*)?speed\s*of\s*light|c\b)",
            statement,
            re.IGNORECASE,
        )
        if c_pct_match:
            pct = _parse_scientific_or_float(c_pct_match.group(1))
            if pct is not None and pct > 0:
                return (pct / 100.0) * SPEED_OF_LIGHT

        # Fraction of c: "0.5 c", "0.99 c", "1 c"
        c_match = re.search(r"(\d+(?:\.\d+)?)\s*c\b", statement, re.IGNORECASE)
        if c_match:
            c_val = _parse_scientific_or_float(c_match.group(1))
            if c_val is not None and c_val > 0:
                return c_val * SPEED_OF_LIGHT

        # Mach Ratings: "Mach 25", "Mach 3.5", "20 Mach"
        mach_match = re.search(r"mach\s*(\d+(?:\.\d+)?)", statement, re.IGNORECASE) or re.search(
            r"(\d+(?:\.\d+)?)\s*mach", statement, re.IGNORECASE
        )
        if mach_match:
            mach = _parse_scientific_or_float(mach_match.group(1))
            if mach is not None and mach > 0:
                return mach * SPEED_OF_SOUND

        # km/s: "1500 km/s"
        kms_match = re.search(
            r"(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*(?:km/s|kms|kilometers?\s*per\s*second)",
            statement,
            re.IGNORECASE,
        )
        if kms_match:
            kms_val = _parse_scientific_or_float(kms_match.group(1))
            if kms_val is not None and kms_val > 0:
                return kms_val * 1000.0

        # m/s: "1500 m/s", "1500 meters per second"
        ms_match = re.search(
            r"(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*(?:m/s|mps|meters?\s*per\s*second)",
            statement,
            re.IGNORECASE,
        )
        if ms_match:
            ms_val = _parse_scientific_or_float(ms_match.group(1))
            if ms_val is not None and ms_val > 0:
                return ms_val

        # km/h, kph: "300 km/h" -> m/s
        kmh_match = re.search(
            r"(\d+(?:\.\d+)?)\s*(?:km/h|kph|kilometers?\s*per\s*hour)",
            statement,
            re.IGNORECASE,
        )
        if kmh_match:
            kmh_val = _parse_scientific_or_float(kmh_match.group(1))
            if kmh_val is not None and kmh_val > 0:
                return kmh_val / 3.6

        # mph: "100 mph" -> m/s (1 mph = 0.44704 m/s)
        mph_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:mph|miles?\s*per\s*hour)", statement, re.IGNORECASE)
        if mph_match:
            mph_val = _parse_scientific_or_float(mph_match.group(1))
            if mph_val is not None and mph_val > 0:
                return mph_val * 0.44704

        # Keyword checks: "lightning" -> High Hypersonic/Massively Hypersonic baseline
        if "lightning" in statement.lower():
            return 8575.0  # Mach 25
        if "bullet" in statement.lower():
            return 343.0  # Supersonic (Mach 1)

    # Fallback to standard SpeedScaleEnum baseline
    if feat.speed_scale is not None:
        if feat.speed_scale in SPEED_SCALE_THRESHOLDS:
            return SPEED_SCALE_THRESHOLDS[feat.speed_scale]

    return None


# ==============================================================================
# 3. Range Calculator (compute_range_meters)
# ==============================================================================

def compute_range_meters(feat: ExtractedFeat) -> Optional[float]:
    """Calculate deterministic reach/range in meters from an ExtractedFeat.

    Dual-strategy:
    1. Parse canonical raw_range_statement for explicit distance units (Light-years, AU, km, miles, meters).
    2. Fall back directly to RANGE_SCALE_THRESHOLDS[feat.range_scale].
    """
    statement = (feat.raw_range_statement or "").strip()

    if statement:
        # Light-years: "4 light-years", "10 ly"
        ly_match = re.search(r"(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*(?:light-?years?|ly\b)", statement, re.IGNORECASE)
        if ly_match:
            ly_val = _parse_scientific_or_float(ly_match.group(1))
            if ly_val is not None and ly_val > 0:
                return ly_val * LIGHT_YEAR_METERS

        # Astronomical Units: "1.5 AU", "2 astronomical units"
        au_match = re.search(r"(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*(?:au\b|astronomical\s*units?)", statement, re.IGNORECASE)
        if au_match:
            au_val = _parse_scientific_or_float(au_match.group(1))
            if au_val is not None and au_val > 0:
                return au_val * ASTRONOMICAL_UNIT_METERS

        # Kilometers: "4 km", "10 kilometers"
        km_match = re.search(r"(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*(?:km\b|kilometers?)", statement, re.IGNORECASE)
        if km_match:
            km_val = _parse_scientific_or_float(km_match.group(1))
            if km_val is not None and km_val > 0:
                return km_val * 1000.0

        # Miles: "50 miles"
        miles_match = re.search(r"(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*miles?\b", statement, re.IGNORECASE)
        if miles_match:
            miles_val = _parse_scientific_or_float(miles_match.group(1))
            if miles_val is not None and miles_val > 0:
                return miles_val * 1609.344

        # Meters: "200 meters", "500 m"
        meters_match = re.search(r"(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*(?:meters?|m\b)", statement, re.IGNORECASE)
        if meters_match:
            meters_val = _parse_scientific_or_float(meters_match.group(1))
            if meters_val is not None and meters_val > 0:
                return meters_val

        # Feet: "100 feet", "50 ft"
        feet_match = re.search(r"(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*(?:feet|ft\b)", statement, re.IGNORECASE)
        if feet_match:
            feet_val = _parse_scientific_or_float(feet_match.group(1))
            if feet_val is not None and feet_val > 0:
                return feet_val * 0.3048

        # Keyword checks in statement
        st_lower = statement.lower()
        if "planetary" in st_lower or "earth" in st_lower:
            return EARTH_DIAMETER_METERS
        if "interplanetary" in st_lower or "solar system" in st_lower:
            return ASTRONOMICAL_UNIT_METERS
        if "interstellar" in st_lower:
            return LIGHT_YEAR_METERS
        if "melee" in st_lower:
            return 1.5

    # Fallback to standard RangeScaleEnum baseline
    if feat.range_scale is not None:
        if feat.range_scale in RANGE_SCALE_THRESHOLDS:
            return RANGE_SCALE_THRESHOLDS[feat.range_scale]

    return None


# ==============================================================================
# 4. Feat Evaluation Pipeline Function
# ==============================================================================

def evaluate_feat_physics(feat: ExtractedFeat) -> Tuple[Optional[float], Optional[float], Optional[float]]:
    """Evaluate an ExtractedFeat and calculate quantitative (min_joules, min_speed_ms, min_range_m).

    Returns:
        Tuple of (min_joules, min_speed_ms, min_range_m), where each element is float or None.
    """
    joules = compute_joules(feat)
    speed_ms = compute_speed_ms(feat)
    range_m = compute_range_meters(feat)
    return (joules, speed_ms, range_m)
