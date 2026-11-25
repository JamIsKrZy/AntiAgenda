"""Physics Constants, Unit Multipliers, and Baseline Threshold Tables (Stage 3)

100% deterministic physical constants and threshold mappings adhering to
AntiAgenda Architecture Specification V3 (Stage 3) and TICKET-005.
"""

from typing import Dict
from src.backend.models.feat import EnergyScaleEnum, RangeScaleEnum, SpeedScaleEnum

# Standard Scientific Constants (SI Units)
SPEED_OF_LIGHT = 299_792_458.0  # m/s (c)
SPEED_OF_SOUND = 343.0  # m/s (Mach 1 at sea level 20°C)
EARTH_GRAVITATIONAL_BINDING_ENERGY = 2.24e32  # Joules (Earth GBE)
EARTH_DIAMETER_METERS = 12_742_000.0  # meters (~12,742 km)
ASTRONOMICAL_UNIT_METERS = 1.495978707e11  # meters (1 AU)
LIGHT_YEAR_METERS = 9.4607304725808e15  # meters (1 ly)
PARSEC_METERS = 3.08567758149137e16  # meters (1 pc)

# TNT Explosive Yield Equivalents (Joules)
TNT_JOULES_PER_TON = 4.184e9  # 1 ton TNT = 4.184 GJ
TNT_JOULES_PER_KILOTON = 4.184e12  # 1 kt TNT = 4.184 TJ
TNT_JOULES_PER_MEGATON = 4.184e15  # 1 Mt TNT = 4.184 PJ
TNT_JOULES_PER_GIGATON = 4.184e18  # 1 Gt TNT = 4.184 EJ
TNT_JOULES_PER_TERATON = 4.184e21  # 1 Tt TNT = 4.184 ZJ
TNT_JOULES_PER_PETATON = 4.184e24  # 1 Pt TNT = 4.184 YJ

# Energy Scale Baseline Dictionary mapping EnergyScaleEnum directly to baseline Joules
ENERGY_SCALE_THRESHOLDS: Dict[EnergyScaleEnum, float] = {
    EnergyScaleEnum.Below_Human: 50.0,
    EnergyScaleEnum.Human: 100.0,
    EnergyScaleEnum.Street: 600.0,
    EnergyScaleEnum.Wall: 1.5e4,
    EnergyScaleEnum.Small_Building: 1.0e7,
    EnergyScaleEnum.Building: 1.0e8,
    EnergyScaleEnum.Large_Building: 1.0e9,
    EnergyScaleEnum.City_Block: 1.0e11,
    EnergyScaleEnum.Multi_City_Block: 1.0e13,
    EnergyScaleEnum.Town: 1.0e15,
    EnergyScaleEnum.City: 4.184e15,  # 1 Megaton TNT
    EnergyScaleEnum.Mountain: 4.184e18,  # 1 Gigaton TNT
    EnergyScaleEnum.Island: 1.0e20,
    EnergyScaleEnum.Country: 1.0e22,
    EnergyScaleEnum.Continent: 1.0e24,
    EnergyScaleEnum.Moon: 1.0e29,
    EnergyScaleEnum.Planet: 2.24e32,  # Earth GBE
    EnergyScaleEnum.Large_Planet: 1.0e34,
    EnergyScaleEnum.Star: 1.0e41,
    EnergyScaleEnum.Solar_System: 1.0e44,
    EnergyScaleEnum.Multi_Solar_System: 1.0e48,
    EnergyScaleEnum.Galaxy: 1.0e59,
    EnergyScaleEnum.Multi_Galaxy: 1.0e62,
    EnergyScaleEnum.Universe: 1.0e68,
    EnergyScaleEnum.Multiverse: 1.0e75,
    EnergyScaleEnum.Complex_Multiverse: 1.0e100,
    EnergyScaleEnum.Outerverse: 1.0e150,
}

# Velocity Scale Baseline Dictionary mapping SpeedScaleEnum directly to baseline m/s
SPEED_SCALE_THRESHOLDS: Dict[SpeedScaleEnum, float] = {
    SpeedScaleEnum.Below_Average_Human: 3.0,
    SpeedScaleEnum.Normal_Human: 6.0,
    SpeedScaleEnum.Athletic_Human: 8.5,
    SpeedScaleEnum.Peak_Human: 11.0,
    SpeedScaleEnum.Superhuman: 25.0,
    SpeedScaleEnum.Subsonic: 150.0,  # Mach 0.44
    SpeedScaleEnum.Transonic: 300.0,  # Mach 0.87
    SpeedScaleEnum.Supersonic: 343.0,  # Mach 1.0
    SpeedScaleEnum.Hypersonic: 1715.0,  # Mach 5.0
    SpeedScaleEnum.High_Hypersonic: 3430.0,  # Mach 10.0
    SpeedScaleEnum.Massively_Hypersonic: 8575.0,  # Mach 25.0
    SpeedScaleEnum.Sub_Relativistic: 3.0e6,  # 1% c
    SpeedScaleEnum.Relativistic: 1.5e7,  # 5% c
    SpeedScaleEnum.Speed_of_Light: SPEED_OF_LIGHT,  # 1.0 c
    SpeedScaleEnum.FTL: SPEED_OF_LIGHT * 1.5,  # 1.5 c
    SpeedScaleEnum.Massively_FTL: SPEED_OF_LIGHT * 100.0,  # 100 c
    SpeedScaleEnum.Infinite: 1.0e15,  # Non-physical infinite/instantaneous travel
    SpeedScaleEnum.Immeasurable: 1.0e18,
    SpeedScaleEnum.Irrelevant: 1.0e21,
}

# Range Scale Baseline Dictionary mapping RangeScaleEnum directly to baseline meters
RANGE_SCALE_THRESHOLDS: Dict[RangeScaleEnum, float] = {
    RangeScaleEnum.Melee: 1.5,
    RangeScaleEnum.Extended_Melee: 5.0,
    RangeScaleEnum.Tens_of_Meters: 25.0,
    RangeScaleEnum.Hundreds_of_Meters: 250.0,
    RangeScaleEnum.Kilometers: 2500.0,
    RangeScaleEnum.Tens_of_Kilometers: 25000.0,
    RangeScaleEnum.Hundreds_of_Kilometers: 250000.0,
    RangeScaleEnum.Planetary: EARTH_DIAMETER_METERS,
    RangeScaleEnum.Interplanetary: ASTRONOMICAL_UNIT_METERS,
    RangeScaleEnum.Stellar: ASTRONOMICAL_UNIT_METERS * 40.0,  # Solar system scale (~Pluto orbit)
    RangeScaleEnum.Interstellar: LIGHT_YEAR_METERS,
    RangeScaleEnum.Galactic: LIGHT_YEAR_METERS * 100_000.0,  # Milky Way diameter (~100k ly)
    RangeScaleEnum.Intergalactic: LIGHT_YEAR_METERS * 2_500_000.0,  # Distance to Andromeda
    RangeScaleEnum.Universal: 8.8e26,  # Observable universe diameter (~93 billion ly)
    RangeScaleEnum.Multiversal: 1.0e30,
    RangeScaleEnum.Interdimensional: 1.0e35,
}

# Common Target Destruction Keyword Benchmarks (Joules)
KEYWORD_ENERGY_BENCHMARKS = {
    "wall": 1.5e4,
    "room": 1.0e7,
    "small building": 1.0e7,
    "house": 3.0e7,
    "building": 1.0e8,
    "skyscraper": 1.0e9,
    "large building": 1.0e9,
    "city block": 1.0e11,
    "multi-city block": 1.0e13,
    "multi city block": 1.0e13,
    "town": 1.0e15,
    "city": 4.184e15,
    "large city": 1.0e17,
    "mountain": 4.184e18,
    "large mountain": 1.0e19,
    "island": 1.0e20,
    "large island": 1.0e21,
    "country": 1.0e22,
    "large country": 1.0e23,
    "continent": 1.0e24,
    "multi-continent": 1.0e26,
    "moon": 1.0e29,
    "small planet": 5.0e31,
    "planet": 2.24e32,
    "large planet": 1.0e34,
    "dwarf star": 1.0e39,
    "star": 1.0e41,
    "large star": 1.0e42,
    "solar system": 1.0e44,
    "multi-solar system": 1.0e48,
    "galaxy": 1.0e59,
    "multi-galaxy": 1.0e62,
    "universe": 1.0e68,
    "multiverse": 1.0e75,
}
