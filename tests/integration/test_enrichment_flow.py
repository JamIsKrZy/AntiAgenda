"""Integration Tests for End-to-End Enrichment Flow without Paid External APIs (TICKET-009).

Acceptance Criterion 3:
"Mocked enrichment integration tests verify complete roundtrip without calling external paid APIs."
"""

from unittest.mock import AsyncMock, patch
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
from src.backend.parser.llm_parser import LLMFeatParser
from src.backend.pipeline.enrichment import enrich_character_version


@pytest.mark.asyncio
async def test_enrichment_flow_roundtrip_mocked_llm(goku_thread_text):
    """Verify complete Stage 2 -> 3 -> 4 pipeline without calling paid APIs."""
    vid = uuid4()

    # Create mock LLM parser
    mock_parser = LLMFeatParser(api_key="test-mock-key")
    mock_extraction = CharacterFeatExtractionResult(
        version_name="Super Saiyan 4",
        narrative_summary="Primal ultimate Saiyan form combining great ape ferocity and martial discipline.",
        equipment=[
            EquipmentItem(
                name="Power Pole",
                type="Weapon",
                is_standard=False,
                can_be_disarmed=True,
                description="Mystic staff",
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
                raw_proof="Engaged in high velocity melee against Super 17.",
                speed_scale=SpeedScaleEnum.Massively_FTL,
                speed_type="Combat_Reaction",
                raw_speed_statement="100c",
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
                energy_scale=EnergyScaleEnum.Star,
                raw_energy_statement="2.5e35 Joules",
                metadata=FeatMetadata(confidence=0.99),
            ),
            ExtractedFeat(
                category=FeatCategoryEnum.Range,
                title="Interplanetary Ki Blast Reach",
                raw_proof="Fired blast spanning 1.5e11 meters across the system.",
                range_scale=RangeScaleEnum.Interplanetary,
                raw_range_statement="1.5e11 meters",
                metadata=FeatMetadata(confidence=0.94),
            ),
            ExtractedFeat(
                category=FeatCategoryEnum.Hax_Abilities,
                title="Instant Transmission Dimensional Step",
                raw_proof="Teleports across interstellar distances.",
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
    mock_parser.parse_character_thread = AsyncMock(return_value=mock_extraction)

    raw_masterlist_data = {
        "author": "kryptonianpride",
        "raw_content": goku_thread_text,
    }

    # Execute end-to-end enrichment with db_commit=False (dry run)
    stats = await enrich_character_version(
        version_id=vid,
        raw_masterlist_data=raw_masterlist_data,
        source_url="https://reddit.com/r/respectthreads/test",
        version_name="Super Saiyan 4",
        llm_parser=mock_parser,
        db_commit=False,
    )

    # Verify Stage 4 JSONB Aggregation Structure
    assert isinstance(stats, dict)
    assert stats["version_name"] == "Super Saiyan 4"
    assert "tier" in stats
    assert "metrics" in stats
    assert "stat_matrix_10" in stats
    assert "best_feats_summary" in stats

    # Verify Physics Derivation
    assert stats["metrics"]["peak_joules"] == pytest.approx(2.5e35)
    assert stats["metrics"]["peak_reaction_speed_ms"] == pytest.approx(100 * 299_792_458.0)
    assert stats["metrics"]["peak_range_m"] == pytest.approx(1.5e11)

    # Verify 10-Point Stat Matrix
    sm = stats["stat_matrix_10"]
    assert "Strength" in sm
    assert "Speed" in sm
    assert "Durability" in sm
    assert "Power_AP" in sm
    assert "Hax_Abilities" in sm
    assert "Weaknesses_AntiFeats" in sm

    # Verify no real external API call occurred
    mock_parser.parse_character_thread.assert_called_once()
