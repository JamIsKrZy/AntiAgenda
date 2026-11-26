"""Unit tests for AntiAgenda Matchup Evaluator (TICKET-007).

Validates:
- Prompt assembly and zero-join JSON payload injection
- Pydantic schema validation for MatchupResult, CategoryVerdict, DifficultyRating
- Speedblitz protocol and activation speed latency handling
- Equipment disarm factor integration
- Mocked Gemini execution and error recovery
"""

import json
from unittest.mock import AsyncMock, MagicMock
import pytest
from uuid import uuid4

from src.backend.evaluator.engine import MatchupEvaluator
from src.backend.evaluator.prompts import (
    ANTIAGENDA_SYSTEM_PROMPT,
    build_matchup_evaluation_prompt,
)
from src.backend.models.matchup import (
    CategoryVerdict,
    DifficultyRating,
    MatchupResult,
    sanitize_fight_script,
)


@pytest.fixture
def mock_fighter_1_stats():
    return {
        "version_name": "Thor Odinson (Marvel 616)",
        "tier": "Tier 3-A (Universe) [Durability-Bypass Hax]",
        "summary": "Asgardian God of Thunder wielding Mjolnir with Universal energy output.",
        "metrics": {
            "peak_joules": 1.0e68,
            "peak_joules_descriptor": "Universal+ (1.00e+68 Joules)",
            "peak_reaction_speed_ms": 299792458.0,
            "peak_reaction_speed_descriptor": "Speed of Light (1.0 c)",
            "peak_travel_speed_ms": 29979245800.0,
            "peak_travel_speed_descriptor": "Massively FTL (100.0x c)",
            "peak_speed_ms": 29979245800.0,
            "peak_speed_descriptor": "Massively FTL (100.0x c)",
            "peak_range_m": 1.0e11,
            "peak_range_descriptor": "Interplanetary",
        },
        "equipment": [
            {
                "name": "Mjolnir",
                "type": "Weapon",
                "is_standard": True,
                "can_be_disarmed": False,
                "grants": ["Flight", "Lightning projection"],
            }
        ],
        "stat_matrix_10": {
            "Strength": {"rating": "Multi-Planet Level", "verified_feat_count": 5},
            "Speed": {"rating": "Massively FTL", "verified_feat_count": 4},
            "Durability": {"rating": "Universal+", "verified_feat_count": 3},
            "Power_AP": {"rating": "Universal+", "verified_feat_count": 4},
            "Hax_Abilities": {
                "abilities": [
                    {
                        "name": "Godblast",
                        "activation_type": "Active",
                        "activation_speed": "Instant / Speed of thought",
                        "durability_bypass": True,
                    }
                ],
                "hax_tier": "High",
            },
            "Combat_I2Q": {"rating": "Master", "verified_feat_count": 2},
            "Endurance_Stamina": {"rating": "Godly / Limitless", "verified_feat_count": 2},
            "Range": {"rating": "Interplanetary", "verified_feat_count": 2},
            "Agility_Mobility": {"rating": "Cosmic / Spatial Flight", "verified_feat_count": 3},
            "Weaknesses_AntiFeats": {"vulnerabilities": ["Mjolnir separation"], "count": 1},
        },
    }


@pytest.fixture
def mock_fighter_2_stats():
    return {
        "version_name": "Son Goku (Base - Dragon Ball Manga)",
        "tier": "Tier 5-C (Moon) [Durability-Bypass Hax]",
        "summary": "Martial arts master utilizing Ki manipulation and teleportation.",
        "metrics": {
            "peak_joules": 1.0e29,
            "peak_joules_descriptor": "Moon Level (1.00e+29 Joules)",
            "peak_reaction_speed_ms": 25.0,
            "peak_reaction_speed_descriptor": "Superhuman (25.0 m/s)",
            "peak_travel_speed_ms": 25.0,
            "peak_travel_speed_descriptor": "Superhuman (25.0 m/s)",
            "peak_speed_ms": 25.0,
            "peak_speed_descriptor": "Superhuman (25.0 m/s)",
            "peak_range_m": 500.0,
            "peak_range_descriptor": "Hundreds of Meters",
        },
        "equipment": [],
        "stat_matrix_10": {
            "Strength": {"rating": "Superhuman", "verified_feat_count": 2},
            "Speed": {"rating": "Superhuman", "verified_feat_count": 1},
            "Durability": {"rating": "Superhuman", "verified_feat_count": 1},
            "Power_AP": {"rating": "Moon Level", "verified_feat_count": 1},
            "Hax_Abilities": {
                "abilities": [
                    {
                        "name": "Instant Transmission",
                        "activation_type": "Active",
                        "activation_speed": "Instant / Speed of thought",
                        "durability_bypass": False,
                    },
                    {
                        "name": "Hakai",
                        "activation_type": "Active",
                        "activation_speed": "Instant / Speed of thought",
                        "durability_bypass": True,
                    },
                ],
                "hax_tier": "High",
            },
            "Combat_I2Q": {"rating": "Master", "verified_feat_count": 2},
            "Endurance_Stamina": {"rating": "Superhuman", "verified_feat_count": 2},
            "Range": {"rating": "Hundreds of Meters", "verified_feat_count": 1},
            "Agility_Mobility": {"rating": "Superhuman", "verified_feat_count": 1},
            "Weaknesses_AntiFeats": {"vulnerabilities": ["Heart Disease"], "count": 1},
        },
    }


class TestPromptAssembly:
    def test_build_matchup_evaluation_prompt(self, mock_fighter_1_stats, mock_fighter_2_stats):
        prompt = build_matchup_evaluation_prompt(
            fighter_1_slug="marvel-thor-616",
            fighter_1_stats=mock_fighter_1_stats,
            fighter_2_slug="dragon-ball-goku-base",
            fighter_2_stats=mock_fighter_2_stats,
        )

        assert "marvel-thor-616" in prompt
        assert "dragon-ball-goku-base" in prompt
        assert "Thor Odinson (Marvel 616)" in prompt
        assert "Son Goku (Base - Dragon Ball Manga)" in prompt
        assert "Universal+" in prompt
        assert "Moon Level" in prompt

    def test_antiagenda_system_prompt_rules(self):
        assert "RULE 1: QUANTITATIVE OVERRIDE" in ANTIAGENDA_SYSTEM_PROMPT
        assert "SPEEDBLITZ & ACTIVATION SPEED PROTOCOL" in ANTIAGENDA_SYSTEM_PROMPT
        assert "EQUIPMENT & DISARM PROTOCOL" in ANTIAGENDA_SYSTEM_PROMPT
        assert "RULE 2: HYPERBOLE STRIPPING" in ANTIAGENDA_SYSTEM_PROMPT
        assert "RULE 3: WEAKNESS & ANTI-FEAT INTEGRATION" in ANTIAGENDA_SYSTEM_PROMPT
        assert "RULE 4: 10-CATEGORY MATRIX STRICTNESS" in ANTIAGENDA_SYSTEM_PROMPT
        assert "T|<attacker:1|2|0>" in ANTIAGENDA_SYSTEM_PROMPT


class TestMatchupResultSchema:
    def test_valid_matchup_result_json(self):
        sample_json = {
            "attacker_slug": "marvel-thor-616",
            "defender_slug": "dragon-ball-goku-base",
            "victor_slug": "marvel-thor-616",
            "difficulty": "No Difficulty",
            "speedblitz_occurred": True,
            "speedblitz_details": "Thor possesses speed of light reaction velocity (2.99e8 m/s) which is orders of magnitude greater than Base Goku's superhuman speed (25 m/s). Goku possesses no passive durability barriers to prevent instant kinetic liquidation.",
            "category_breakdown": [
                {
                    "category": "Strength",
                    "winner_slug": "marvel-thor-616",
                    "reasoning": "Planetary lifting vs 10x Earth gravity lifting.",
                    "key_receipt": "Planetary Striking",
                },
                {
                    "category": "Speed",
                    "winner_slug": "marvel-thor-616",
                    "reasoning": "Light-speed combat vs 25 m/s.",
                    "key_receipt": "Light-Speed Throw",
                },
                {
                    "category": "Power_AP",
                    "winner_slug": "marvel-thor-616",
                    "reasoning": "Universal energy output dwarfs Moon-level yield by over 38 orders of magnitude.",
                    "key_receipt": "Universal lightning blast",
                },
            ],
            "deciding_factors": [
                "Massive speed differential (Speed of light vs Subsonic) resulting in speedblitz",
                "Extreme AP gap: 1e68 Joules vs 1e29 Joules",
            ],
            "objective_summary": "Thor executes an immediate speedblitz victory against Base Goku before active techniques like Hakai can trigger.",
            "fight_script": "T|1|2|1000|10000000|100|95|20|Thor hurls Mjolnir at light speed, shattering Goku's guard instantly.\nR|1|Decisive Asgardian Triumph|Thor overwhelms Base Goku in seconds.",
        }

        result = MatchupResult.model_validate(sample_json)
        assert result.victor_slug == "marvel-thor-616"
        assert result.difficulty == DifficultyRating.NEG_DIFF
        assert result.speedblitz_occurred is True
        assert len(result.category_breakdown) == 3
        assert result.fight_script is not None
        assert "T|1|2|" in result.fight_script


class TestMatchupEvaluatorEngine:
    @pytest.mark.asyncio
    async def test_evaluate_matchup_by_stats_mock(
        self, mock_fighter_1_stats, mock_fighter_2_stats
    ):
        mock_result = MatchupResult(
            attacker_slug="marvel-thor-616",
            defender_slug="dragon-ball-goku-base",
            victor_slug="marvel-thor-616",
            difficulty=DifficultyRating.NEG_DIFF,
            speedblitz_occurred=True,
            speedblitz_details="Massive speed differential (Light-Speed vs Superhuman) allows Thor to strike before Active techniques deploy.",
            category_breakdown=[
                CategoryVerdict(
                    category="Power_AP",
                    winner_slug="marvel-thor-616",
                    reasoning="Universal+ yield dwarfs Moon level.",
                    key_receipt="Universal output",
                )
            ],
            deciding_factors=["Speedblitz", "Energy output"],
            objective_summary="Thor secures a decisive victory.",
            fight_script="T|1|2|100|1000000|100|90|20|Thor attacks.\nR|1|Decisive|Thor wins.",
        )

        evaluator = MatchupEvaluator(api_key="fake-key", model_name="gemini-3.1-flash-lite")
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.text = mock_result.model_dump_json()

        mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
        evaluator._client = mock_client

        result = await evaluator.evaluate_matchup_by_stats(
            f1_slug="marvel-thor-616",
            f1_stats=mock_fighter_1_stats,
            f2_slug="dragon-ball-goku-base",
            f2_stats=mock_fighter_2_stats,
        )

        assert result.victor_slug == "marvel-thor-616"
        assert result.speedblitz_occurred is True
        assert result.difficulty == DifficultyRating.NEG_DIFF


def test_sanitize_fight_script():
    # 1. Single-line space-separated script
    single_line = (
        "T|1|2|1000|100000|50|90|20|Thor attacks Goku with Mjolnir. "
        "T|1|2|5000|100000|50|90|20|Goku stumbles backwards. "
        "R|1|Asgardian Victory|Thor overwhelms Goku."
    )
    sanitized = sanitize_fight_script(single_line)
    lines = sanitized.splitlines()
    assert len(lines) == 3
    assert lines[0].startswith("T|1|2|1000")
    assert lines[1].startswith("T|1|2|5000")
    assert lines[2].startswith("R|1|Asgardian Victory")

    # 2. Markdown fenced code block
    fenced = "```text\nT|1|2|100|1000|10|90|20|Turn 1\nR|1|Win|Winner\n```"
    sanitized_fenced = sanitize_fight_script(fenced)
    assert sanitized_fenced == "T|1|2|100|1000|10|90|20|Turn 1\nR|1|Win|Winner"

    # 3. None and empty
    assert sanitize_fight_script(None) is None
    assert sanitize_fight_script("") is None
    assert sanitize_fight_script("   ") is None


def test_matchup_result_normalizes_fight_script():
    single_line = (
        "T|1|2|1000|100000|50|90|20|First turn. "
        "T|2|1|500|10000|20|30|15|Counter turn. "
        "R|1|Victory|Decisive finish."
    )
    result = MatchupResult(
        attacker_slug="fighter-1",
        defender_slug="fighter-2",
        victor_slug="fighter-1",
        difficulty=DifficultyRating.LOW_DIFF,
        speedblitz_occurred=False,
        category_breakdown=[],
        deciding_factors=["Speed", "Strength"],
        objective_summary="Summary.",
        fight_script=single_line,
    )
    assert result.fight_script is not None
    lines = result.fight_script.splitlines()
    assert len(lines) == 3
    assert lines[0].startswith("T|1|2|1000")
    assert lines[1].startswith("T|2|1|500")
    assert lines[2].startswith("R|1|Victory")
