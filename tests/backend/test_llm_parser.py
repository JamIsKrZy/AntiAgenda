"""Unit Tests for LLM Feat Parser, Pydantic Models, and Thread Fetcher (Stage 2)"""

import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from pydantic import ValidationError

from src.backend.models.feat import (
    CharacterFeatExtractionResult,
    EquipmentItem,
    ExtractedFeat,
    FeatCategoryEnum,
)
from src.backend.parser.thread_fetcher import ThreadFetcher
from src.backend.parser.llm_parser import LLMFeatParser


class TestFeatModels:
    """Test Pydantic model validation and constraints."""

    def test_all_10_categories_present(self):
        """Verify the 10 unified powerscaling categories exist."""
        expected = {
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
        }
        actual = {c.value for c in FeatCategoryEnum}
        assert actual == expected

    def test_extracted_feat_valid(self):
        """Verify ExtractedFeat instantiates with required and optional metadata."""
        feat = ExtractedFeat(
            category=FeatCategoryEnum.Power_AP,
            title="Hollow Purple vaporizes matter",
            raw_proof="Gojo combines Red and Blue to create an imaginary mass that erases anything in its path.",
            raw_energy_statement="Vaporized several city blocks",
            raw_range_statement="4 kilometers",
            activation_type="Active",
            activation_speed="Instant / Speed of thought",
            durability_bypass=True,
            is_equipment=False,
        )
        assert feat.category == FeatCategoryEnum.Power_AP
        assert feat.durability_bypass is True
        assert feat.activation_type == "Active"

    def test_invalid_category_raises(self):
        """Verify invalid category raises Pydantic validation error."""
        with pytest.raises(ValidationError):
            ExtractedFeat(
                category="Destructive_Capacity",  # Invalid, not in 10 enums
                title="Invalid Feat",
                raw_proof="Proof text",
            )

    def test_character_extraction_result_serialization(self):
        """Verify CharacterFeatExtractionResult roundtrip JSON serialization."""
        result = CharacterFeatExtractionResult(
            version_name="Satoru Gojo",
            equipment=[
                EquipmentItem(
                    name="Blindfold",
                    type="Accessory",
                    is_standard=True,
                    can_be_disarmed=True,
                    description="Reduces visual sensory overload from Six Eyes.",
                )
            ],
            feats=[
                ExtractedFeat(
                    category=FeatCategoryEnum.Weaknesses_AntiFeats,
                    title="Domain Burnout",
                    raw_proof="Cannot immediately cast another Domain Expansion without brain healing.",
                    raw_energy_statement=None,
                )
            ],
            narrative_summary="Special grade sorcerer possessing Limitless and Six Eyes.",
        )

        data = result.model_dump()
        json_str = result.model_dump_json()
        assert "Satoru Gojo" in json_str
        assert "Blindfold" in json_str
        assert "Weaknesses_AntiFeats" in json_str

        restored = CharacterFeatExtractionResult.model_validate_json(json_str)
        assert len(restored.feats) == 1
        assert restored.feats[0].category == FeatCategoryEnum.Weaknesses_AntiFeats


class TestThreadFetcher:
    """Test ThreadFetcher URL resolution and fallback behaviors."""

    @pytest.mark.asyncio
    async def test_empty_url_returns_none(self):
        fetcher = ThreadFetcher()
        result = await fetcher.fetch("")
        assert result is None

    def test_clean_content_formatting(self):
        fetcher = ThreadFetcher()
        messy = "Header\r\n\r\n\r\n\r\nParagraph\r\n\r\n\r\nEnd"
        cleaned = fetcher._clean_content(messy)
        assert cleaned == "Header\n\nParagraph\n\nEnd"


class TestLLMFeatParser:
    """Test LLMFeatParser behavior, empty input handling, and structured mock parsing."""

    @pytest.mark.asyncio
    async def test_empty_text_returns_empty_result_without_llm_call(self):
        parser = LLMFeatParser(api_key="mock_key")
        result = await parser.parse_character_thread("Gojo", "   ", "https://redd.it/test")
        assert result.version_name == "Gojo"
        assert len(result.feats) == 0
        assert len(result.equipment) == 0
        assert "No substantive" in result.narrative_summary

    @pytest.mark.asyncio
    async def test_mock_llm_structured_parsing(self):
        """Verify parser converts model output into CharacterFeatExtractionResult."""
        mock_payload = {
            "version_name": "Satoru Gojo (Jujutsu Kaisen)",
            "equipment": [
                {
                    "name": "Black Blindfold",
                    "type": "Accessory",
                    "is_standard": True,
                    "can_be_disarmed": True,
                    "description": "Limits energy input to manage Six Eyes stamina.",
                    "grants": ["Stamina conservation"],
                }
            ],
            "feats": [
                {
                    "category": "Speed",
                    "title": "Kills 1000 transfigured humans in 299 seconds",
                    "raw_proof": "Gojo moved through the crowd killing 1,000 modified humans in 0.2 seconds.",
                    "raw_speed_statement": "Mach 3.5 combat speed",
                    "raw_energy_statement": None,
                    "raw_range_statement": None,
                    "activation_type": "Active",
                    "activation_speed": "Instant / Speed of thought",
                    "durability_bypass": False,
                    "is_equipment": False,
                    "equipment_name": None,
                    "metadata": {},
                },
                {
                    "category": "Hax_Abilities",
                    "title": "Infinity (Limitless)",
                    "raw_proof": "Slows objects down infinitely as they approach him.",
                    "raw_speed_statement": None,
                    "raw_energy_statement": None,
                    "raw_range_statement": "Infinitesimal defensive aura",
                    "activation_type": "Passive",
                    "activation_speed": "Passive / Constant",
                    "durability_bypass": True,
                    "is_equipment": False,
                    "equipment_name": None,
                    "metadata": {},
                },
                {
                    "category": "Weaknesses_AntiFeats",
                    "title": "Space-Cleaving Dismantle vulnerable",
                    "raw_proof": "Can be bypassed by attacks targeting the fabric of space itself rather than Gojo.",
                    "raw_speed_statement": None,
                    "raw_energy_statement": None,
                    "raw_range_statement": None,
                    "activation_type": None,
                    "activation_speed": None,
                    "durability_bypass": None,
                    "is_equipment": False,
                    "equipment_name": None,
                    "metadata": {},
                },
            ],
            "narrative_summary": "Pinnacle Jujutsu sorcerer with automated spatial defense and destructive matter erasure.",
        }

        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.text = json.dumps(mock_payload)
        mock_client.models.generate_content.return_value = mock_response

        parser = LLMFeatParser(api_key="dummy_key", client=mock_client)
        result = await parser.parse_character_thread(
            version_name="Satoru Gojo (Jujutsu Kaisen)",
            thread_text="Full mock respect thread content text here that is sufficiently long for analysis.",
            source_url="https://redd.it/16qr5qe",
        )

        assert result.version_name == "Satoru Gojo (Jujutsu Kaisen)"
        assert len(result.equipment) == 1
        assert result.equipment[0].name == "Black Blindfold"
        assert len(result.feats) == 3

        # Check categorization
        speed_feat = next(f for f in result.feats if f.category == FeatCategoryEnum.Speed)
        assert speed_feat.raw_speed_statement == "Mach 3.5 combat speed"

        hax_feat = next(f for f in result.feats if f.category == FeatCategoryEnum.Hax_Abilities)
        assert hax_feat.activation_type == "Passive"
        assert hax_feat.durability_bypass is True

        anti_feat = next(f for f in result.feats if f.category == FeatCategoryEnum.Weaknesses_AntiFeats)
        assert "Space-Cleaving" in anti_feat.title
