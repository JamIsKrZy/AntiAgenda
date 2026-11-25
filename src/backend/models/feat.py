"""Pydantic Extraction Models for 10-Category Powerscaling Feats & Equipment

Adheres strictly to AntiAgenda Architecture Specification V3 (Stage 2).
"""

from enum import Enum
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class FeatCategoryEnum(str, Enum):
    """The 10 unified powerscaling feat categories."""

    Strength = "Strength"
    Speed = "Speed"
    Durability = "Durability"
    Power_AP = "Power_AP"
    Hax_Abilities = "Hax_Abilities"
    Combat_I2Q = "Combat_I2Q"
    Endurance_Stamina = "Endurance_Stamina"
    Range = "Range"
    Agility_Mobility = "Agility_Mobility"
    Weaknesses_AntiFeats = "Weaknesses_AntiFeats"


class EquipmentItem(BaseModel):
    """Weapons, armor, artifacts, or equipment possessed by the character version."""

    name: str = Field(description="Name of the weapon, armor, artifact, or gear")
    type: str = Field(description="E.g. 'Weapon', 'Armor', 'Divine Artifact', 'Accessory'")
    is_standard: bool = Field(
        True,
        description="Whether this item is part of the character's standard combat loadout",
    )
    can_be_disarmed: bool = Field(
        True,
        description="Whether the item can be separated, broken, or dropped in combat",
    )
    description: str = Field(
        description="Summary of the gear and what capabilities it provides"
    )
    grants: List[str] = Field(
        default_factory=list,
        description="Abilities or stat boosts granted by this equipment",
    )


class FeatMetadata(BaseModel):
    """Metadata regarding feat source, chapter, or special conditions."""

    chapter_or_source: Optional[str] = Field(
        None, description="Chapter, episode, issue, or date of the feat"
    )
    scan_or_clip_url: Optional[str] = Field(
        None, description="Link or scan receipt if mentioned"
    )
    notes: Optional[str] = Field(
        None, description="Context, environment, or conditions"
    )


class EnergyScaleEnum(str, Enum):
    """Standardized destructive and energy benchmarks for deterministic physics calculation."""

    Below_Human = "Below_Human"
    Human = "Human"
    Street = "Street"
    Wall = "Wall"
    Small_Building = "Small_Building"
    Building = "Building"
    Large_Building = "Large_Building"
    City_Block = "City_Block"
    Multi_City_Block = "Multi_City_Block"
    Town = "Town"
    City = "City"
    Mountain = "Mountain"
    Island = "Island"
    Country = "Country"
    Continent = "Continent"
    Moon = "Moon"
    Planet = "Planet"
    Large_Planet = "Large_Planet"
    Star = "Star"
    Solar_System = "Solar_System"
    Multi_Solar_System = "Multi_Solar_System"
    Galaxy = "Galaxy"
    Multi_Galaxy = "Multi_Galaxy"
    Universe = "Universe"
    Multiverse = "Multiverse"
    Complex_Multiverse = "Complex_Multiverse"
    Outerverse = "Outerverse"


class SpeedScaleEnum(str, Enum):
    """Standardized speed and velocity benchmarks for deterministic physics calculation."""

    Below_Average_Human = "Below_Average_Human"
    Normal_Human = "Normal_Human"
    Athletic_Human = "Athletic_Human"
    Peak_Human = "Peak_Human"
    Superhuman = "Superhuman"
    Subsonic = "Subsonic"
    Transonic = "Transonic"
    Supersonic = "Supersonic"
    Hypersonic = "Hypersonic"
    High_Hypersonic = "High_Hypersonic"
    Massively_Hypersonic = "Massively_Hypersonic"
    Sub_Relativistic = "Sub_Relativistic"
    Relativistic = "Relativistic"
    Speed_of_Light = "Speed_of_Light"
    FTL = "FTL"
    Massively_FTL = "Massively_FTL"
    Infinite = "Infinite"
    Immeasurable = "Immeasurable"
    Irrelevant = "Irrelevant"


class RangeScaleEnum(str, Enum):
    """Standardized combat reach and distance benchmarks for deterministic physics calculation."""

    Melee = "Melee"
    Extended_Melee = "Extended_Melee"
    Tens_of_Meters = "Tens_of_Meters"
    Hundreds_of_Meters = "Hundreds_of_Meters"
    Kilometers = "Kilometers"
    Tens_of_Kilometers = "Tens_of_Kilometers"
    Hundreds_of_Kilometers = "Hundreds_of_Kilometers"
    Planetary = "Planetary"
    Interplanetary = "Interplanetary"
    Stellar = "Stellar"
    Interstellar = "Interstellar"
    Galactic = "Galactic"
    Intergalactic = "Intergalactic"
    Universal = "Universal"
    Multiversal = "Multiversal"
    Interdimensional = "Interdimensional"


class ExtractedFeat(BaseModel):
    """Normalized feat extracted by the LLM from respect thread content."""

    category: FeatCategoryEnum = Field(
        description="One of the 10 unified feat categories"
    )
    title: str = Field(description="Concise description of the feat")
    raw_proof: str = Field(
        description="Direct narrative quote or receipt evidence from the source text"
    )

    # Standardized Physical Statements & Scale Enums for Deterministic Physics Engine
    raw_energy_statement: Optional[str] = Field(
        None,
        description=(
            "Standardized energy/destruction statement. Format: '<Value> <Unit> (<Context>)' "
            "or '<Benchmark> (<Context>)'. E.g. '50 megatons (TNT yield)', 'Mountain (pulverized Mount Fuji)'"
        ),
    )
    energy_scale: Optional[EnergyScaleEnum] = Field(
        None,
        description="Standardized destructive/energy benchmark tier from EnergyScaleEnum",
    )

    raw_speed_statement: Optional[str] = Field(
        None,
        description=(
            "Standardized speed statement. Format: '<Value> <Unit> (<Context>)' "
            "or '<Benchmark> (<Context>)'. E.g. 'Mach 25 (reaction dodging lightning)', '1500 m/s (bullet velocity)', '3x FTL (flight)'"
        ),
    )
    speed_scale: Optional[SpeedScaleEnum] = Field(
        None,
        description="Standardized velocity/speed benchmark rating from SpeedScaleEnum",
    )
    speed_type: Optional[Literal["Combat_Reaction", "Travel_Flight"]] = Field(
        None,
        description="Combat_Reaction (reaction time, dodging, close-quarters combat speed) or Travel_Flight (long-distance flight, travel propulsion)",
    )

    raw_range_statement: Optional[str] = Field(
        None,
        description=(
            "Standardized range statement. Format: '<Value> <Unit> (<Context>)' "
            "or '<Benchmark> (<Context>)'. E.g. '10 km (domain expansion radius)', '500 meters (sniper shot)', 'Planetary (Earth-wide)'"
        ),
    )
    range_scale: Optional[RangeScaleEnum] = Field(
        None,
        description="Standardized combat reach/distance benchmark rating from RangeScaleEnum",
    )

    # Hax, Speedblitz, and Categorical Metadata
    activation_type: Optional[Literal["Active", "Passive", "Triggered"]] = Field(
        None,
        description="Active (requires conscious action/gesture/chant), Passive (always-on, automatic), or Triggered (activates upon condition like death)",
    )
    activation_speed: Optional[str] = Field(
        None,
        description="Timeframe or speed required to trigger: 'Instant / Speed of thought', 'Human neural reaction (~100ms)', 'Requires 3-second chant', 'Passive / Constant'",
    )
    durability_bypass: Optional[bool] = Field(
        None,
        description="Whether this hax or ability ignores conventional physical durability (e.g. matter decay, soul damage, reality manipulation)",
    )
    is_equipment: bool = Field(
        False,
        description="True if this feat is executed using a weapon, suit, or external gear",
    )
    equipment_name: Optional[str] = Field(
        None,
        description="Name of the associated equipment if is_equipment is True",
    )
    metadata: FeatMetadata = Field(
        default_factory=FeatMetadata,
        description="Additional context, citations, chapter numbers, or source links",
    )


class CharacterFeatExtractionResult(BaseModel):
    """Structured output expected from LLM Stage 2 parsing."""

    version_name: str = Field(
        description="Name of the character version or form being parsed"
    )
    equipment: List[EquipmentItem] = Field(
        default_factory=list,
        description="List of weapons and equipment associated with this version",
    )
    feats: List[ExtractedFeat] = Field(
        description="All extracted feats categorized into the 10 unified categories"
    )
    narrative_summary: str = Field(
        description="Brief summary of the character's overall combat profile, win conditions, and key limitations"
    )
