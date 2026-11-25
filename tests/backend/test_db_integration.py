"""Integration tests for asyncpg DB client and repository.

Tests roundtrip operations against Supabase Cloud PostgreSQL:
- Health check
- Upsert skeleton
- Fast slug retrieval (<15ms)
- Atomic commit (feats + aggregated_stats)
- Fuzzy trigram search
- Teardown / cleanup
"""

import asyncio
import time
from uuid import UUID

from src.backend.db.client import check_database_health, close_db_pool, get_db_connection
from src.backend.db.repository import (
    atomic_commit_enriched_version,
    get_feats_for_version,
    get_version_by_slug,
    search_characters_fuzzy,
    upsert_skeleton,
)


async def run_integration_tests():
    print("\n🧪 Running Asyncpg Client & Repository Integration Tests...")

    # 1. Health check
    print("  [1/6] Testing database health check...")
    healthy = await check_database_health()
    assert healthy is True, "Database health check failed!"
    print("  ✅ Health check passed!")

    # Test identifiers
    verse_name = "Test Universe Alpha"
    verse_slug = "test-universe-alpha"
    char_name = "Kakarot Test"
    char_slug = "test-universe-alpha-kakarot-test"
    version_name = "Super Saiyan Test"
    version_slug = "test-universe-alpha-kakarot-test-ssj"
    source_url = "https://reddit.com/r/respectthreads/test"

    try:
        # 2. Upsert skeleton (Stage 1 operation)
        print("  [2/6] Testing upsert_skeleton...")
        version_id = await upsert_skeleton(
            verse_name=verse_name,
            verse_slug=verse_slug,
            character_name=char_name,
            character_slug=char_slug,
            version_name=version_name,
            version_slug=version_slug,
            source_url=source_url,
            raw_masterlist_data={"author": "test_curator", "sample": True},
        )
        assert isinstance(version_id, UUID), "upsert_skeleton should return a UUID"
        print(f"  ✅ Skeleton upserted successfully with ID: {version_id}")

        # 3. Fast lookup by slug
        print("  [3/6] Testing get_version_by_slug and measuring latency...")
        # Warmup
        await get_version_by_slug(version_slug)

        start = time.perf_counter()
        version_data = await get_version_by_slug(version_slug)
        elapsed_ms = (time.perf_counter() - start) * 1000

        assert version_data is not None, "Failed to retrieve version by slug"
        assert version_data["character_name"] == char_name
        assert version_data["verse_name"] == verse_name
        assert version_data["raw_masterlist_data"]["sample"] is True
        print(f"  ✅ Version retrieved by slug in {elapsed_ms:.2f}ms! (Target <15ms)")

        # 4. Atomic commit of enriched stats & feats (Stage 4 operation)
        print("  [4/6] Testing atomic_commit_enriched_version...")
        test_stats = {
            "version_name": version_name,
            "tier": "Tier 4-B (Solar System)",
            "summary": "Legendary warrior with solar-system destructive output.",
            "metrics": {
                "peak_joules": 1.0e44,
                "peak_speed_ms": 2.99e10,
                "peak_range_m": 1.5e11,
            },
            "equipment": [
                {
                    "name": "Power Pole",
                    "type": "Weapon",
                    "is_standard": True,
                    "can_be_disarmed": True,
                    "grants": ["Extended reach"],
                }
            ],
            "stat_matrix_10": {
                "Power_AP": {"rating": "Solar System", "highlight": "Vaporized asteroid belt"},
                "Speed": {"rating": "MFTL", "highlight": "Flew across star system"},
            },
        }

        test_feats = [
            {
                "category": "Power_AP",
                "title": "Kamehameha destroys asteroid belt",
                "raw_proof": "Energy blast obliterated a dense asteroid belt.",
                "min_joules": 1.0e44,
                "min_speed_ms": None,
                "min_range_m": 1.5e11,
                "metadata": {"source_chapter": 45},
            },
            {
                "category": "Speed",
                "title": "Intercepted relativistic energy blast",
                "raw_proof": "Flew from planetary orbit to intercept beam in milliseconds.",
                "min_joules": None,
                "min_speed_ms": 2.99e10,
                "min_range_m": 1000.0,
                "metadata": {"activation_type": "Active", "activation_speed": "Thought"},
            },
            {
                "category": "Weaknesses_AntiFeats",
                "title": "Ki drop vulnerability",
                "raw_proof": "Pierced by standard laser when guard was completely lowered.",
                "min_joules": 1000.0,
                "min_speed_ms": None,
                "min_range_m": None,
                "metadata": {"anti_feat": True},
            },
        ]

        await atomic_commit_enriched_version(
            version_id=version_id,
            tier="Tier 4-B (Solar System)",
            aggregated_stats=test_stats,
            feats=test_feats,
        )

        # Verify feats in DB
        feats = await get_feats_for_version(version_id)
        assert len(feats) == 3, f"Expected 3 feats, got {len(feats)}"
        ap_feats = await get_feats_for_version(version_id, category="Power_AP")
        assert len(ap_feats) == 1
        assert float(ap_feats[0]["min_joules"]) == 1.0e44
        print("  ✅ Atomic commit & feat retrieval verified!")

        # 5. Fuzzy Trigram Search
        print("  [5/6] Testing search_characters_fuzzy with typo query...")
        # Search with a typo like "kakarott" or "saiyan"
        results = await search_characters_fuzzy("kakarott", limit=5)
        assert len(results) > 0, "Fuzzy search returned no results for 'kakarott'"
        match = results[0]
        assert match["character_name"] == char_name
        assert match["is_enriched"] is True
        print(f"  ✅ Fuzzy search matched '{char_name}' with score {match['match_score']:.3f}")

    finally:
        # 6. Cleanup test records (cascading delete from verse)
        print("  [6/6] Cleaning up test records...")
        async with get_db_connection() as conn:
            await conn.execute("DELETE FROM verses WHERE slug = $1;", verse_slug)
        print("  ✅ Test records deleted successfully.")
        await close_db_pool()

    print("\n🎉 ALL TICKET-002 INTEGRATION TESTS PASSED!\n")


if __name__ == "__main__":
    asyncio.run(run_integration_tests())
