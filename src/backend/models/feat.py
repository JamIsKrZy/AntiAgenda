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


class ExtractedFeat(BaseModel):
    """Normalized feat extracted by the LLM from respect thread content."""

    category: FeatCategoryEnum = Field(
        description="One of the 10 unified feat categories"
    )
    title: str = Field(description="Concise description of the feat")
    raw_proof: str = Field(
        description="Direct narrative quote or receipt evidence from the source text"
    )
    raw_energy_statement: Optional[str] = Field(
        None,
        description="Raw energy/destructive statement, e.g. 'destroyed a mountain', '50 megatons', 'split clouds'",
    )
    raw_speed_statement: Optional[str] = Field(
        None,
        description="Raw speed statement, e.g. 'dodged lightning', 'Mach 5', 'faster than light', 'hypersonic'",
    )
    raw_range_statement: Optional[str] = Field(
        None,
        description="Raw range statement, e.g. 'planetary reach', '10 meters', 'multiverse-wide'",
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
