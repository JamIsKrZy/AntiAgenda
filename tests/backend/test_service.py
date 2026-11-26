"""Unit and integration tests for AntiAgenda Service Facade (TICKET-008).

Tests:
1. `run_async` asyncio execution safely handles both running and non-running event loop environments.
2. `get_or_process_character` cached lookup vs on-demand enrichment vs force_recompute.
3. `search_characters` fuzzy trigram lookup and slug standardization.
4. `evaluate_powerscaling_matchup` invocation and delegation to MatchupEvaluator.
5. `get_character_feats` lookup with category filtering.
6. Synchronous `_sync` wrapper methods and frontend service bridge parity.
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from src.backend.models.feat import FeatCategoryEnum
from src.backend.models.matchup import CategoryVerdict, DifficultyRating, MatchupResult
from src.backend.service import (
    evaluate_powerscaling_matchup,
    evaluate_powerscaling_matchup_sync,
    get_character_feats,
    get_character_feats_sync,
    get_or_process_character,
    get_or_process_character_sync,
    run_async,
    search_characters,
    search_characters_sync,
)
import src.final_proj_chatbot.service.backend_service as frontend_service


# ---------------------------------------------------------------------------
# 1. run_async Concurrency Tests
# ---------------------------------------------------------------------------

def test_run_async_outside_event_loop():
    """Verify run_async executes successfully when no loop is running in thread."""
    async def sample_coro(x: int) -> int:
        await asyncio.sleep(0.01)
        return x * 2

    res = run_async(sample_coro(21))
    assert res == 42


def test_run_async_inside_running_event_loop():
    """Verify run_async safely avoids 'event loop is already running' deadlocks/errors."""
    async def inner_coro(text: str) -> str:
        await asyncio.sleep(0.01)
        return f"Echo: {text}"

    async def outer_context():
        # Calling run_async inside an already active event loop
        return run_async(inner_coro("StreamlitWorkerThread"))

    res = asyncio.run(outer_context())
    assert res == "Echo: StreamlitWorkerThread"


def test_run_async_exception_propagation():
    """Verify exceptions inside coroutines are correctly raised to caller."""
    async def failing_coro():
        await asyncio.sleep(0.01)
        raise ValueError("Simulated pipeline failure")

    with pytest.raises(ValueError, match="Simulated pipeline failure"):
        run_async(failing_coro())


# ---------------------------------------------------------------------------
# 2. get_or_process_character Tests
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_get_or_process_character_not_found():
    """Returns None when character version slug does not exist in DB."""
    with patch("src.backend.service.get_version_by_slug", new_callable=AsyncMock) as mock_get:
        mock_get.return_value = None
        result = await get_or_process_character("nonexistent-slug")
        assert result is None
        mock_get.assert_called_once_with("nonexistent-slug")


@pytest.mark.asyncio
async def test_get_or_process_character_cached_hit():
    """Returns profile immediately when aggregated_stats is already enriched (<15ms)."""
    vid = uuid4()
    cached_record = {
        "id": vid,
        "slug": "goku-base",
        "version_name": "Base Goku",
        "tier": "Tier 5-C",
        "aggregated_stats": {
            "tier": "Tier 5-C",
            "stat_matrix_10": {
                "strength": {"stat_tier": "5-C", "physical_metric": "1.0e20 J"}
            },
        },
    }

    with patch("src.backend.service.get_version_by_slug", new_callable=AsyncMock) as mock_get_slug, \
         patch("src.backend.service.enrich_character_version", new_callable=AsyncMock) as mock_enrich:
        mock_get_slug.return_value = cached_record

        result = await get_or_process_character("goku-base")

        assert result == cached_record
        mock_get_slug.assert_called_once_with("goku-base")
        mock_enrich.assert_not_called()


@pytest.mark.asyncio
async def test_get_or_process_character_triggers_enrichment():
    """Triggers on-demand enrichment when aggregated_stats is empty (skeleton record)."""
    vid = uuid4()
    skeleton_record = {
        "id": vid,
        "slug": "superman-pre-crisis",
        "version_name": "Pre-Crisis Superman",
        "tier": "Unknown",
        "aggregated_stats": {},
    }
    enriched_stats = {
        "tier": "Tier 2-C",
        "stat_matrix_10": {
            "strength": {"stat_tier": "2-C", "physical_metric": "1.0e45 J"}
        },
    }
    updated_record = {
        **skeleton_record,
        "tier": "Tier 2-C",
        "aggregated_stats": enriched_stats,
    }

    with patch("src.backend.service.get_version_by_slug", new_callable=AsyncMock) as mock_get_slug, \
         patch("src.backend.service.enrich_character_version", new_callable=AsyncMock) as mock_enrich, \
         patch("src.backend.service.get_version_by_id", new_callable=AsyncMock) as mock_get_id:

        mock_get_slug.return_value = skeleton_record
        mock_enrich.return_value = enriched_stats
        mock_get_id.return_value = updated_record

        result = await get_or_process_character("superman-pre-crisis")

        assert result == updated_record
        assert result["tier"] == "Tier 2-C"
        mock_enrich.assert_called_once_with(version_id=vid, force_recompute=False)
        mock_get_id.assert_called_once_with(vid)


@pytest.mark.asyncio
async def test_get_or_process_character_force_recompute():
    """Forces enrichment pipeline run when force_recompute=True even if cached."""
    vid = uuid4()
    cached_record = {
        "id": vid,
        "slug": "saitama-opm",
        "version_name": "Saitama",
        "tier": "Tier 4-C",
        "aggregated_stats": {"stat_matrix_10": {"tier": "4-C"}},
    }
    fresh_stats = {
        "tier": "Tier 4-B",
        "stat_matrix_10": {"tier": "4-B"},
    }
    updated_record = {
        **cached_record,
        "tier": "Tier 4-B",
        "aggregated_stats": fresh_stats,
    }

    with patch("src.backend.service.get_version_by_slug", new_callable=AsyncMock) as mock_get_slug, \
         patch("src.backend.service.enrich_character_version", new_callable=AsyncMock) as mock_enrich, \
         patch("src.backend.service.get_version_by_id", new_callable=AsyncMock) as mock_get_id:

        mock_get_slug.return_value = cached_record
        mock_enrich.return_value = fresh_stats
        mock_get_id.return_value = updated_record

        result = await get_or_process_character("saitama-opm", force_recompute=True)

        assert result == updated_record
        mock_enrich.assert_called_once_with(version_id=vid, force_recompute=True)


# ---------------------------------------------------------------------------
# 3. search_characters Tests
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_search_characters_empty_query():
    """Returns empty list immediately on whitespace or empty query."""
    res1 = await search_characters("")
    res2 = await search_characters("   ")
    assert res1 == []
    assert res2 == []


@pytest.mark.asyncio
async def test_search_characters_standardizes_slug():
    """Standardizes slug key access from version_slug."""
    mock_db_results = [
        {
            "version_id": uuid4(),
            "version_name": "Son Goku (Super Saiyan)",
            "version_slug": "dbz-goku-ssj",
            "character_name": "Goku",
            "verse_name": "Dragon Ball",
            "tier": "Tier 5-B",
            "is_enriched": True,
            "match_score": 0.95,
        }
    ]

    with patch("src.backend.service.search_characters_fuzzy", new_callable=AsyncMock) as mock_search:
        mock_search.return_value = mock_db_results
        results = await search_characters("Goku", limit=5)

        assert len(results) == 1
        assert results[0]["slug"] == "dbz-goku-ssj"
        assert results[0]["is_enriched"] is True
        mock_search.assert_called_once_with("Goku", limit=5)


# ---------------------------------------------------------------------------
# 4. evaluate_powerscaling_matchup Tests
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_evaluate_powerscaling_matchup():
    """Delegates to MatchupEvaluator.evaluate_matchup_by_slug."""
    mock_evaluator = MagicMock()
    fake_matchup_result = MatchupResult(
        attacker_slug="goku-ssj",
        defender_slug="superman-post-crisis",
        victor_slug="superman-post-crisis",
        difficulty=DifficultyRating.HIGH_DIFF,
        deciding_factors=["Superior physical lifting and durability."],
        objective_summary="Superman out-scales in physical durability and stamina.",
        category_breakdown=[
            CategoryVerdict(
                category="Strength",
                winner_slug="superman-post-crisis",
                reasoning="Greater lifting and joule metric output.",
                key_receipt="Bench pressed the earth for 5 days.",
            )
        ],
        fight_script="T|1|1|2|50|100|100|80|80|Punch lands.\nR|Superman wins.",
    )
    mock_evaluator.evaluate_matchup_by_slug = AsyncMock(return_value=fake_matchup_result)

    result = await evaluate_powerscaling_matchup(
        "goku-ssj", "superman-post-crisis", evaluator=mock_evaluator
    )

    assert result == fake_matchup_result
    mock_evaluator.evaluate_matchup_by_slug.assert_called_once_with(
        "goku-ssj", "superman-post-crisis"
    )


# ---------------------------------------------------------------------------
# 5. get_character_feats Tests
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_get_character_feats():
    """Retrieves verified feats filtered by category from DB."""
    vid = uuid4()
    char_record = {"id": vid, "slug": "flash-barry-allen"}
    raw_feats = [
        {
            "id": uuid4(),
            "version_id": vid,
            "category": "Speed",
            "title": "Attosecond perception",
            "raw_proof": "Perceived event in an attosecond.",
            "min_speed_ms": 299792458.0,
        }
    ]

    with patch("src.backend.service.get_version_by_slug", new_callable=AsyncMock) as mock_get_slug, \
         patch("src.backend.service.get_feats_for_version", new_callable=AsyncMock) as mock_get_feats:

        mock_get_slug.return_value = char_record
        mock_get_feats.return_value = raw_feats

        # Test with FeatCategoryEnum
        feats = await get_character_feats("flash-barry-allen", category=FeatCategoryEnum.Speed)
        assert feats == raw_feats
        mock_get_feats.assert_called_once_with(vid, category="Speed")

        # Test non-existent slug returns empty list
        mock_get_slug.return_value = None
        empty_feats = await get_character_feats("unknown-slug")
        assert empty_feats == []


# ---------------------------------------------------------------------------
# 6. Synchronous Wrappers & Frontend Bridge Parity Tests
# ---------------------------------------------------------------------------

def test_sync_wrappers_execution():
    """Verify synchronous wrappers execute without async event loop conflict."""
    with patch("src.backend.service.get_version_by_slug", new_callable=AsyncMock) as mock_get_slug:
        mock_get_slug.return_value = {
            "slug": "batman-hellbat",
            "aggregated_stats": {"stat_matrix_10": {"tier": "5-A"}},
            "tier": "Tier 5-A",
        }
        res = get_or_process_character_sync("batman-hellbat")
        assert res is not None
        assert res["slug"] == "batman-hellbat"

    with patch("src.backend.service.search_characters_fuzzy", new_callable=AsyncMock) as mock_search:
        mock_search.return_value = [{"version_slug": "batman-hellbat"}]
        search_res = search_characters_sync("Batman")
        assert len(search_res) == 1
        assert search_res[0]["slug"] == "batman-hellbat"

    with patch("src.backend.service.get_version_by_slug", new_callable=AsyncMock) as mock_get_slug, \
         patch("src.backend.service.get_feats_for_version", new_callable=AsyncMock) as mock_get_feats:
        mock_get_slug.return_value = {"id": uuid4(), "slug": "batman-hellbat"}
        mock_get_feats.return_value = [{"title": "Punched Darkseid"}]
        feats_res = get_character_feats_sync("batman-hellbat")
        assert len(feats_res) == 1
        assert feats_res[0]["title"] == "Punched Darkseid"


def test_frontend_service_bridge_parity():
    """Verify frontend backend_service adapter functions delegate properly."""
    with patch("src.backend.service.search_characters_sync") as mock_search, \
         patch("src.backend.service.get_or_process_character_sync") as mock_get, \
         patch("src.backend.service.evaluate_powerscaling_matchup_sync") as mock_eval, \
         patch("src.backend.service.get_character_feats_sync") as mock_feats:

        mock_search.return_value = [{"slug": "char-1"}]
        mock_get.return_value = {"slug": "char-1"}
        mock_eval.return_value = MagicMock()
        mock_feats.return_value = [{"title": "feat-1"}]

        assert frontend_service.search_characters_sync("query", limit=5) == [{"slug": "char-1"}]
        mock_search.assert_called_once_with("query", limit=5)

        assert frontend_service.get_or_process_character_sync("char-1") == {"slug": "char-1"}
        mock_get.assert_called_once_with("char-1", force_recompute=False)

        assert frontend_service.evaluate_powerscaling_matchup_sync("c1", "c2") is not None
        mock_eval.assert_called_once_with("c1", "c2")

        assert frontend_service.get_character_feats_sync("char-1") == [{"title": "feat-1"}]
        mock_feats.assert_called_once_with("char-1", category=None)
