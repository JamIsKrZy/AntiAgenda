"""Shared Pytest Configuration, Fixtures, and Mock Factories.

Provides realistic respect thread fixtures, mocked Gemini client factories,
deterministic physics output fixtures, and mock database pool fixtures for
testing AntiAgenda without hitting external APIs or incurring network latency.
"""

import json
import os
from pathlib import Path
from typing import Any, Dict, List
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from src.backend.models.feat import (
    CharacterFeatExtractionResult,
    EnergyScaleEnum,
    EquipmentItem,
    ExtractedFeat,
    FeatCategoryEnum,
    FeatMetadata,
    RangeScaleEnum,
    SpeedScaleEnum,
)

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def test_environment_vars(monkeypatch):
    """Ensure consistent test environment variables across all test modules."""
    monkeypatch.setenv("GEMINI_API_KEY", os.getenv("GEMINI_API_KEY") or "test-dummy-api-key")
    monkeypatch.setenv("SUPABASE_DB_URL", os.getenv("SUPABASE_DB_URL") or "postgresql://postgres:test@localhost:5432/postgres")
    monkeypatch.setenv("DB_POOL_MIN_SIZE", "1")
    monkeypatch.setenv("DB_POOL_MAX_SIZE", "2")


@pytest.fixture
def sample_masterlist() -> List[Dict[str, Any]]:
    """Loads realistic sample master list skeletons."""
    with open(FIXTURES_DIR / "sample_masterlist.json", "r", encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture
def goku_thread_text() -> str:
    """Reads realistic Super Saiyan 4 Goku markdown respect thread."""
    with open(FIXTURES_DIR / "goku_ssj4_thread.md", "r", encoding="utf-8") as f:
        return f.read()


@pytest.fixture
def superman_thread_text() -> str:
    """Reads realistic Post-Crisis Superman markdown respect thread."""
    with open(FIXTURES_DIR / "superman_postcrisis.md", "r", encoding="utf-8") as f:
        return f.read()


@pytest.fixture
def sample_extracted_feats() -> CharacterFeatExtractionResult:
    """Constructs a realistic CharacterFeatExtractionResult with 10-category feats."""
    return CharacterFeatExtractionResult(
        version_name="Super Saiyan 4",
        narrative_summary="Primal ultimate Saiyan form mastering the Great Ape power.",
        equipment=[
            EquipmentItem(
                name="Power Pole",
                type="Weapon",
                is_standard=False,
                can_be_disarmed=True,
                description="Indestructible extendable mystic bo staff.",
            )
        ],
        feats=[
            ExtractedFeat(
                category=FeatCategoryEnum.Strength,
                title="Lifting Skyscraper Mass",
                raw_proof="Hurled a 50,000 ton skyscraper during his duel with Baby Vegeta.",
                energy_scale=EnergyScaleEnum.City,
                raw_energy_statement="1.2e28 Joules",
                metadata=FeatMetadata(confidence=0.95),
            ),
            ExtractedFeat(
                category=FeatCategoryEnum.Speed,
                title="Mach 85 Million Combat Tempo",
                raw_proof="Engaged in high velocity melee at Mach 85,000,000 against Super 17.",
                speed_scale=SpeedScaleEnum.MFTL,
                speed_type="Reaction/Combat",
                raw_speed_statement="95c",
                metadata=FeatMetadata(confidence=0.98),
            ),
            ExtractedFeat(
                category=FeatCategoryEnum.Durability,
                title="Tanked Revenge Death Ball",
                raw_proof="Directly withstood Baby's planetary implosion sphere without KO.",
                energy_scale=EnergyScaleEnum.Planet,
                raw_energy_statement="4.5e32 Joules",
                metadata=FeatMetadata(confidence=0.96),
            ),
            ExtractedFeat(
                category=FeatCategoryEnum.Power_AP,
                title="10x Crimson Kamehameha",
                raw_proof="Unleashed 10x Kamehameha yielding dwarf star destructive output.",
                energy_scale=EnergyScaleEnum.DwarfStar,
                raw_energy_statement="2.5e35 Joules",
                metadata=FeatMetadata(confidence=0.99),
            ),
            ExtractedFeat(
                category=FeatCategoryEnum.Hax_Abilities,
                title="Instant Transmission Dimensional Step",
                raw_proof="Teleports across interstellar distances by sensing familiar ki signatures.",
                activation_type="Active",
                activation_speed="Instantaneous",
                range_scale=RangeScaleEnum.Interstellar,
                raw_range_statement="1.5e11 meters",
                metadata=FeatMetadata(confidence=0.92),
            ),
            ExtractedFeat(
                category=FeatCategoryEnum.Weaknesses_AntiFeats,
                title="Stamina Drainage Time Limit",
                raw_proof="Maintaining SSJ4 rapidly depletes mortal stamina reserves.",
                metadata=FeatMetadata(confidence=0.90),
            ),
        ],
    )


@pytest.fixture
def sample_aggregated_stats() -> Dict[str, Any]:
    """Provides a realistic pre-computed aggregated_stats JSONB payload."""
    return {
        "version_name": "Super Saiyan 4",
        "tier": "Tier 4-C (Star)",
        "summary": "Primal ultimate Saiyan form combining great ape ferocity and martial discipline.",
        "metrics": {
            "peak_joules": 2.5e35,
            "peak_joules_descriptor": "Dwarf Star Level",
            "peak_reaction_speed_ms": 2.85e10,
            "peak_reaction_speed_descriptor": "95x FTL (MFTL)",
            "peak_travel_speed_ms": 2.85e10,
            "peak_travel_speed_descriptor": "95x FTL (MFTL)",
            "peak_speed_ms": 2.85e10,
            "peak_speed_descriptor": "95x FTL (MFTL)",
            "peak_range_m": 1.5e11,
            "peak_range_descriptor": "Interplanetary",
        },
        "stat_matrix_10": {
            "Strength": {"rating": "Planet Level", "highlight": "Hurled skyscraper and foundation"},
            "Speed": {"rating": "95x FTL", "highlight": "Mach 85 Million Combat Tempo"},
            "Durability": {"rating": "Large Planet", "highlight": "Tanked Revenge Death Ball"},
            "Power_AP": {"rating": "Dwarf Star", "highlight": "10x Crimson Kamehameha"},
            "Hax_Abilities": {
                "abilities": [
                    {
                        "name": "Instant Transmission",
                        "activation_type": "Active",
                        "activation_speed": "Instantaneous",
                        "durability_bypass": False,
                        "range_limit": "Interstellar",
                        "is_equipment_dependent": False,
                    }
                ],
                "hax_tier": "Medium",
            },
            "Combat_I2Q": {"rating": "Master", "highlight": "Lifelong martial arts mastery"},
            "Endurance_Stamina": {"rating": "High", "highlight": "Fought multi-stage battles"},
            "Range": {"rating": "Interstellar", "highlight": "Ki blasts span star systems"},
            "Agility_Mobility": {"rating": "High", "highlight": "Full 3D aerial combat"},
            "Weaknesses_AntiFeats": {
                "vulnerabilities": ["Stamina drainage under extended transformations"],
                "count": 1,
            },
        },
        "best_feats_summary": [
            {
                "category": "Power_AP",
                "title": "10x Crimson Kamehameha",
                "metric": "2.5e35 Joules",
                "receipt": "Dwarf star destructive energy output.",
            }
        ],
        "equipment": [],
        "metadata": {
            "feat_count": 6,
            "engine_version": "v3",
        },
    }
