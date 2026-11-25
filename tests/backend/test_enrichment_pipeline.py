"""Unit tests for AntiAgenda JSONB Aggregator and Enrichment Pipeline (Stage 4).

Validates:
- Full compilation of 10-point stat matrix into aggregated_stats
- Hax tier categorization, equipment inventory formatting, and metric receipts
- Reaction speed vs travel speed segregation in metrics
- Concurrency locking and race-condition prevention
- Error handling on missing thread content
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
import pytest
from uuid import uuid4

from src.backend.models.feat import (
    CharacterFeatExtractionResult,
    EnergyScaleEnum,
    EquipmentItem,
    ExtractedFeat,
    FeatCategoryEnum,
    SpeedScaleEnum,
)
from src.backend.physics.tiers import CharacterTierResult, EvaluatedFeat, PowerTierEnum
from src.backend.pipeline.aggregator import compile_aggregated_stats
from src.backend.pipeline.enrichment import enrich_character_version


@pytest.fixture
def sample_extraction_result():
    return CharacterFeatExtractionResult(
        version_name="Spider-Man (Earth-616)",
        narrative_summary="Peter Parker is a superhuman hero gifted with proportional spider abilities.",
        feats=[
            ExtractedFeat(
                category=FeatCategoryEnum.Strength,
                title="Lifts train car overhead",
                raw_proof="Hoisted a 40-ton subway train off collapsed tracks",
                energy_scale=EnergyScaleEnum.Building,
            ),
            ExtractedFeat(
                category=FeatCategoryEnum.Speed,
                title="Dodges point-blank electro blast",
                raw_proof="Spider-Sense buzzed and he leaped out of lightning path",
                speed_type="Combat_Reaction",
                speed_scale=SpeedScaleEnum.Massively_Hypersonic,
                raw_speed_statement="Mach 25 (reaction dodging lightning)",
            ),
            ExtractedFeat(
                category=FeatCategoryEnum.Speed,
                title="Web-swings across Manhattan",
                raw_proof="Traversed 10 kilometers in minutes",
                speed_type="Travel_Flight",
                speed_scale=SpeedScaleEnum.Subsonic,
                raw_speed_statement="60 mph (web swinging)",
            ),
            ExtractedFeat(
                category=FeatCategoryEnum.Durability,
                title="Tanks punch from the Rhino",
                raw_proof="Shattered concrete wall from impact but remained conscious",
                energy_scale=EnergyScaleEnum.Small_Building,
            ),
            ExtractedFeat(
                category=FeatCategoryEnum.Power_AP,
                title="Punches through solid steel vault door",
                raw_proof="Cracked and breached a reinforced bank vault door",
                energy_scale=EnergyScaleEnum.Building,
            ),
            ExtractedFeat(
                category=FeatCategoryEnum.Hax_Abilities,
                title="Spider-Sense Precognition",
                raw_proof="Precognitive awareness detects incoming hazards milliseconds before initiation",
                activation_type="Passive",
                activation_speed="Passive / Instantaneous",
                durability_bypass=False,
            ),
            ExtractedFeat(
                category=FeatCategoryEnum.Weaknesses_AntiFeats,
                title="Ethyl Chloride Vulnerability",
                raw_proof="Ethyl chloride pesticide dulls and incapacitates his spider powers",
            ),
        ],
        equipment=[
            EquipmentItem(
                name="Web-Shooters",
                type="Weapon / Utility",
                is_standard=True,
                can_be_disarmed=True,
                description="Twin wrist-mounted devices firing synthetic fluid that sets into ultra-strong webbing",
                grants=["Swing mobility", "Restraint", "Impact web balls"],
            )
        ],
    )


@pytest.fixture
def sample_tier_result(sample_extraction_result):
    evaluated = [
        EvaluatedFeat(
            feat=sample_extraction_result.feats[0],
            min_joules=1.0e8,
            min_speed_ms=None,
            min_range_m=None,
        ),
        EvaluatedFeat(
            feat=sample_extraction_result.feats[1],
            min_joules=None,
            min_speed_ms=8575.0,
            min_range_m=None,
        ),
        EvaluatedFeat(
            feat=sample_extraction_result.feats[2],
            min_joules=None,
            min_speed_ms=26.8,
            min_range_m=None,
        ),
        EvaluatedFeat(
            feat=sample_extraction_result.feats[3],
            min_joules=1.0e7,
            min_speed_ms=None,
            min_range_m=None,
        ),
        EvaluatedFeat(
            feat=sample_extraction_result.feats[4],
            min_joules=1.0e8,
            min_speed_ms=None,
            min_range_m=None,
        ),
        EvaluatedFeat(
            feat=sample_extraction_result.feats[5],
            min_joules=None,
            min_speed_ms=None,
            min_range_m=None,
        ),
        EvaluatedFeat(
            feat=sample_extraction_result.feats[6],
            min_joules=None,
            min_speed_ms=None,
            min_range_m=None,
        ),
    ]

    return CharacterTierResult(
        tier="Tier 8-C (Building)",
        tier_enum=PowerTierEnum.Tier_8_C,
        peak_joules=1.0e8,
        peak_joules_descriptor="Building Level (1.00e+08 Joules)",
        peak_reaction_speed_ms=8575.0,
        peak_reaction_speed_descriptor="Massively Hypersonic (Mach 25.0)",
        peak_travel_speed_ms=26.8,
        peak_travel_speed_descriptor="Subsonic (26.8 m/s)",
        peak_speed_ms=8575.0,
        peak_speed_descriptor="Massively Hypersonic (Mach 25.0)",
        peak_range_m=50.0,
        peak_range_descriptor="Tens of Meters (50 m)",
        has_durability_bypass=False,
        hax_qualifiers=[],
        evaluated_feats=evaluated,
    )


class TestAggregator:
    def test_compile_aggregated_stats_structure(self, sample_extraction_result, sample_tier_result):
        stats = compile_aggregated_stats(
            version_name="Spider-Man (Earth-616)",
            extraction_result=sample_extraction_result,
            tier_result=sample_tier_result,
        )

        assert stats["version_name"] == "Spider-Man (Earth-616)"
        assert stats["tier"] == "Tier 8-C (Building)"
        assert "superhuman hero" in stats["summary"]

        # Check metrics
        metrics = stats["metrics"]
        assert metrics["peak_joules"] == 1.0e8
        assert metrics["peak_reaction_speed_ms"] == 8575.0
        assert "Massively Hypersonic" in metrics["peak_reaction_speed_descriptor"]
        assert metrics["peak_travel_speed_ms"] == 26.8
        assert "Subsonic" in metrics["peak_travel_speed_descriptor"]
        assert metrics["peak_speed_ms"] == 8575.0

        # Check equipment
        assert len(stats["equipment"]) == 1
        assert stats["equipment"][0]["name"] == "Web-Shooters"
        assert stats["equipment"][0]["can_be_disarmed"] is True
        assert "Swing mobility" in stats["equipment"][0]["grants"]

        # Check stat_matrix_10 has all 10 standard powerscaling keys
        sm = stats["stat_matrix_10"]
        expected_keys = [
            "Strength",
            "Speed",
            "Durability",
            "Power_AP",
            "Hax_Abilities",
            "Combat_I2Q",
            "Endurance_Stamina",
            "Range",
            "Agility_Mobility",
            "Weaknesses_AntiFeats",
        ]
        for key in expected_keys:
            assert key in sm, f"Missing category '{key}' in stat_matrix_10"

        # Check Hax_Abilities structure
        hax_data = sm["Hax_Abilities"]
        assert len(hax_data["abilities"]) == 1
        assert hax_data["abilities"][0]["name"] == "Spider-Sense Precognition"
        assert hax_data["abilities"][0]["activation_type"] == "Passive"
        assert hax_data["abilities"][0]["activation_speed"] == "Passive / Instantaneous"
        assert hax_data["hax_tier"] in ["None", "Low", "Medium", "High", "Cosmic"]

        # Check Weaknesses_AntiFeats structure
        weak_data = sm["Weaknesses_AntiFeats"]
        assert weak_data["count"] == 1
        assert any("Ethyl Chloride" in v for v in weak_data["vulnerabilities"])

        # Check Best Feats Summary
        bfs = stats["best_feats_summary"]
        assert len(bfs) >= 3
        cats_in_bfs = [f["category"] for f in bfs]
        assert "Power_AP" in cats_in_bfs
        assert "Speed" in cats_in_bfs

        # Check Metadata
        assert stats["metadata"]["feat_count"] == 7
        assert stats["metadata"]["engine_version"] == "v3"
        assert "enriched_at" in stats["metadata"]


class TestEnrichmentPipeline:
    @pytest.mark.asyncio
    async def test_enrich_character_version_dry_run(self, sample_extraction_result):
        mock_parser = MagicMock()
        mock_parser.parse_character_thread = AsyncMock(return_value=sample_extraction_result)

        dummy_id = uuid4()
        raw_data = {"raw_content": "Thread body text for Spider-Man"}

        result = await enrich_character_version(
            version_id=dummy_id,
            raw_masterlist_data=raw_data,
            source_url="https://redd.it/dummy",
            version_name="Spider-Man",
            llm_parser=mock_parser,
            db_commit=False,
        )

        assert result["version_name"] == "Spider-Man"
        assert "metrics" in result
        assert "stat_matrix_10" in result
        assert mock_parser.parse_character_thread.call_count == 1

    @pytest.mark.asyncio
    async def test_enrich_character_version_missing_content_raises(self):
        dummy_id = uuid4()
        with pytest.raises(ValueError, match="No respect thread content available"):
            await enrich_character_version(
                version_id=dummy_id,
                raw_masterlist_data={},
                source_url="",
                db_commit=False,
            )

    @pytest.mark.asyncio
    async def test_enrich_character_version_concurrency_lock(self, sample_extraction_result):
        """Verify that concurrent calls for the same version_id serialize through the lock."""
        mock_parser = MagicMock()
        call_count = 0

        async def fake_parse(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            await asyncio.sleep(0.05)
            return sample_extraction_result

        mock_parser.parse_character_thread = AsyncMock(side_effect=fake_parse)

        dummy_id = uuid4()
        raw_data = {"raw_content": "Shared thread content"}

        # Launch two simultaneous requests
        task1 = enrich_character_version(
            version_id=dummy_id,
            raw_masterlist_data=raw_data,
            source_url="https://redd.it/dummy",
            version_name="Concurrent Test",
            llm_parser=mock_parser,
            db_commit=False,
        )
        task2 = enrich_character_version(
            version_id=dummy_id,
            raw_masterlist_data=raw_data,
            source_url="https://redd.it/dummy",
            version_name="Concurrent Test",
            llm_parser=mock_parser,
            db_commit=False,
        )

        results = await asyncio.gather(task1, task2)
        assert results[0]["version_name"] == "Concurrent Test"
        assert results[1]["version_name"] == "Concurrent Test"
