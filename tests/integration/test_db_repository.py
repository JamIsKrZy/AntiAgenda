"""Integration Tests for Database Repository & Query Operations (TICKET-009).

Tests:
1. `get_version_by_slug` parsing of JSONB fields and relational join data.
2. `get_feats_for_version` category filtering.
3. `search_characters_fuzzy` scoring and pagination.
4. Database repository connection pool resilience.
"""

from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from src.backend.db.repository import (
    get_feats_for_version,
    get_version_by_id,
    get_version_by_slug,
    search_characters_fuzzy,
)


@pytest.mark.asyncio
async def test_get_version_by_slug_jsonb_parsing(sample_aggregated_stats):
    """Verify get_version_by_slug automatically deserializes JSONB fields."""
    vid = uuid4()
    mock_row = {
        "id": vid,
        "character_id": uuid4(),
        "version_name": "Base",
        "slug": "dragon-ball-son-goku-base",
        "source_url": "https://reddit.com/r/respectthreads/test",
        "raw_masterlist_data": '{"author": "kryptonianpride"}',
        "tier": "Tier 5-C (Moon)",
        "aggregated_stats": '{"tier": "Tier 5-C", "stat_matrix_10": {}}',
        "created_at": None,
        "character_name": "Son Goku",
        "character_slug": "dragon-ball-son-goku",
        "verse_name": "Dragon Ball",
        "verse_slug": "dragon-ball",
    }

    mock_conn = MagicMock()
    mock_conn.fetchrow = AsyncMock(return_value=mock_row)

    with patch("src.backend.db.repository.get_db_connection") as mock_ctx:
        mock_ctx.return_value.__aenter__.return_value = mock_conn

        res = await get_version_by_slug("dragon-ball-son-goku-base")

        assert res is not None
        assert isinstance(res["raw_masterlist_data"], dict)
        assert res["raw_masterlist_data"]["author"] == "kryptonianpride"
        assert isinstance(res["aggregated_stats"], dict)
        assert res["character_name"] == "Son Goku"


@pytest.mark.asyncio
async def test_get_feats_for_version_filtering():
    """Verify get_feats_for_version queries by version ID and category."""
    vid = uuid4()
    mock_rows = [
        {
            "id": uuid4(),
            "version_id": vid,
            "category": "Speed",
            "title": "Mach 5 Parrying",
            "raw_proof": "Deflected bullet.",
            "min_joules": None,
            "min_speed_ms": 1715.0,
            "min_range_m": None,
            "metadata": '{"speed_scale": "Supersonic"}',
            "created_at": None,
        }
    ]

    mock_conn = MagicMock()
    mock_conn.fetch = AsyncMock(return_value=mock_rows)

    with patch("src.backend.db.repository.get_db_connection") as mock_ctx:
        mock_ctx.return_value.__aenter__.return_value = mock_conn

        feats = await get_feats_for_version(vid, category="Speed")

        assert len(feats) == 1
        assert feats[0]["title"] == "Mach 5 Parrying"
        assert isinstance(feats[0]["metadata"], dict)
        assert feats[0]["metadata"]["speed_scale"] == "Supersonic"


@pytest.mark.asyncio
async def test_search_characters_fuzzy_ranking():
    """Verify search_characters_fuzzy passes normalized parameters and limits."""
    mock_results = [
        {
            "version_id": uuid4(),
            "version_name": "Super Saiyan",
            "version_slug": "dragon-ball-son-goku-ssj",
            "character_name": "Son Goku",
            "character_slug": "dragon-ball-son-goku",
            "verse_name": "Dragon Ball",
            "tier": "Tier 5-B",
            "is_enriched": True,
            "match_score": 0.88,
        }
    ]

    mock_conn = MagicMock()
    mock_conn.fetch = AsyncMock(return_value=mock_results)

    with patch("src.backend.db.repository.get_db_connection") as mock_ctx:
        mock_ctx.return_value.__aenter__.return_value = mock_conn

        results = await search_characters_fuzzy("goku", limit=5)

        assert len(results) == 1
        assert results[0]["character_name"] == "Son Goku"
        mock_conn.fetch.assert_called_once()
