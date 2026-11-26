"""AntiAgenda Battle Evaluation Models.

Defines Pydantic schemas for matchup results, 10-category verdicts,
difficulty ratings, and arena fight script events.
"""

import re
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, field_validator


def sanitize_fight_script(script: Optional[str]) -> Optional[str]:
    """Sanitize and normalize low-token fight script into clean newline-separated lines.

    Ensures that any space-delimited T| or R| lines emitted on a single line
    are split into proper newline-delimited entries, strips code fences,
    and removes extraneous empty lines.
    """
    if script is None or not isinstance(script, str):
        return None

    cleaned = script.strip()
    if not cleaned:
        return None

    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```[a-zA-Z]*\n?", "", cleaned)
        cleaned = re.sub(r"\n?```$", "", cleaned)
    cleaned = re.sub(r"(?<=[^\n])\s+(?=[TR]\|\d+\|)", "\n", cleaned)
    lines = [line.strip() for line in cleaned.splitlines() if line.strip()]
    return "\n".join(lines) if lines else None


class DifficultyRating(str, Enum):
    NEG_DIFF = "No Difficulty"
    LOW_DIFF = "Low Difficulty"
    MID_DIFF = "Mid Difficulty"
    HIGH_DIFF = "High Difficulty"
    EXTREME_DIFF = "Extreme Difficulty"


class CategoryVerdict(BaseModel):
    category: str = Field(
        description="One of the 10 powerscaling categories (Strength, Speed, Durability, Power_AP, Hax_Abilities, Combat_I2Q, Endurance_Stamina, Range, Agility_Mobility, Weaknesses_AntiFeats)"
    )
    winner_slug: str = Field(
        description="Slug/name of the winning fighter in this category, or 'DRAW'"
    )
    reasoning: str = Field(
        description="Strict physical and tactical reasoning. MUST explicitly reference and compare the specific named feats, metrics, and receipts from both fighters' profiles (e.g. citing feat titles and proof directly)."
    )
    key_receipt: Optional[str] = Field(
        None,
        description="The decisive feat title and metric citation comparing the receipts (e.g. \"Fighter 1: 'Feat Title' (Metric) vs Fighter 2: 'Feat Title' (Metric)\"). Must be populated whenever feats exist for this category.",
    )


class FightTurnEvent(BaseModel):
    turn: int = Field(description="Turn number (1 to N)")
    attacker: int = Field(description="1 = Fighter 1, 2 = Fighter 2, 0 = neutral/clash")
    target: int = Field(description="1 = Fighter 1, 2 = Fighter 2, 0 = neutral")
    damage: int = Field(description="Damage dealt (integer >= 0)")
    p1_power: int = Field(description="Fighter 1 instantaneous power output (integer)")
    p2_power: int = Field(description="Fighter 2 instantaneous power output (integer)")
    p1_speed: int = Field(description="Fighter 1 combat tempo/speed index (1 to 100)")
    p2_speed: int = Field(description="Fighter 2 combat tempo/speed index (1 to 100)")
    narration: str = Field(description="Punchy, vivid 1-sentence action narration (max 25 words)")


class MatchupResult(BaseModel):
    attacker_slug: str = Field(description="Identifier / slug of Fighter 1 (Attacker)")
    defender_slug: str = Field(description="Identifier / slug of Fighter 2 (Defender)")
    victor_slug: str = Field(description="Slug or name of the winning fighter, or 'DRAW'")
    difficulty: DifficultyRating = Field(description="Difficulty rating for the victor")
    speedblitz_occurred: bool = Field(
        False,
        description="True if a decisive speedblitz occurred where one fighter incapacitated the other before active abilities could deploy",
    )
    speedblitz_details: Optional[str] = Field(
        None,
        description="Specific breakdown of velocity differential and activation speed latency if speedblitz occurred",
    )
    category_breakdown: List[CategoryVerdict] = Field(
        description="Breakdown of winner and receipts across the 10 powerscaling matrix categories"
    )
    deciding_factors: List[str] = Field(
        description="The primary decisive quantitative or tactical factors that determined the winner"
    )
    objective_summary: str = Field(
        description="A concise 2-3 paragraph objective powerscaling breakdown of how the battle plays out"
    )
    fight_script: Optional[str] = Field(
        None,
        description="Low-token pipe-delimited battle simulation script (T|... and R|... lines) matching arena.py protocol",
    )

    @field_validator("fight_script", mode="before")
    @classmethod
    def normalize_fight_script(cls, v: Optional[str]) -> Optional[str]:
        return sanitize_fight_script(v)
