"""Run live end-to-end enrichment on Son Goku (Base - Dragon Ball Manga).

Tests:
1. Fetching raw respect thread
2. LLM feat extraction with Gemini (Stage 2)
3. Deterministic physics calculation & tier classification (Stage 3)
4. JSONB aggregation into 10-point stat matrix (Stage 4)
5. Atomic transaction commit to Supabase Cloud PostgreSQL
6. Caching verification (<15ms second read)
7. Writing full results to temp_results/goku_enrichment_results.json
"""

import asyncio
import json
import os
import time
from uuid import UUID

from src.backend.crawler.reddit_client import RedditClient
from src.backend.db.client import get_db_pool
from src.backend.db.repository import get_version_by_id, get_feats_for_version
from src.backend.pipeline.enrichment import enrich_character_version

GOKU_VERSION_ID = UUID("824e16a3-e3f0-48d5-8de4-3cf9a881f98b")
GOKU_URL = "https://redd.it/b279wi"
GOKU_VERSION_NAME = "Son Goku (Base - Dragon Ball Manga)"


async def main():
    os.makedirs("temp_results", exist_ok=True)
    print("🚀 Step 1: Retrieving raw respect thread for Son Goku...")
    client = RedditClient()
    try:
        thread_data = await client.fetch_thread_content(GOKU_URL)
    finally:
        await client.close()

    if not thread_data or not thread_data.get("raw_content"):
        raise RuntimeError("Failed to fetch respect thread content for Son Goku.")

    raw_content = thread_data["raw_content"]
    print(f"✅ Fetched {len(raw_content)} characters of respect thread text.")

    # Save raw thread data to temp_results
    with open("temp_results/goku_raw_masterlist_data.json", "w", encoding="utf-8") as f:
        json.dump(thread_data, f, indent=2, ensure_ascii=False)
    print("📁 Saved temp_results/goku_raw_masterlist_data.json")

    # Step 2: Run enrichment pipeline with DB commit
    print(f"\n⚡ Step 2: Executing enrich_character_version for version {GOKU_VERSION_ID}...")
    t0 = time.perf_counter()
    enriched_stats = await enrich_character_version(
        version_id=GOKU_VERSION_ID,
        raw_masterlist_data={"raw_content": raw_content},
        source_url=GOKU_URL,
        version_name=GOKU_VERSION_NAME,
        db_commit=True,
        force_recompute=True,
    )
    t1 = time.perf_counter()
    print(f"✅ Enrichment pipeline completed in {t1 - t0:.2f}s!")

    # Step 3: Save results to temp_results
    output_path = "temp_results/goku_enrichment_results.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(enriched_stats, f, indent=2, ensure_ascii=False)
    print(f"📁 Saved enrichment results to {output_path}")

    # Step 4: Verify database records
    print("\n🔍 Step 4: Verifying Supabase database records...")
    db_rec = await get_version_by_id(GOKU_VERSION_ID)
    print(f"   Database Tier: {db_rec.get('tier')}")
    print(f"   Aggregated Stats Populated: {bool(db_rec.get('aggregated_stats'))}")

    feats = await get_feats_for_version(GOKU_VERSION_ID)
    print(f"   Total Feats Stored in DB: {len(feats)}")

    # Category breakdown
    cat_counts = {}
    for ft in feats:
        c = ft["category"]
        cat_counts[c] = cat_counts.get(c, 0) + 1
    print(f"   Feats by Category: {cat_counts}")

    # Step 5: Test sub-15ms cached read
    print("\n⚡ Step 5: Testing subsequent cached read latency...")
    t_cache_0 = time.perf_counter()
    cached_stats = await enrich_character_version(
        version_id=GOKU_VERSION_ID,
        db_commit=True,
        force_recompute=False,
    )
    t_cache_1 = time.perf_counter()
    latency_ms = (t_cache_1 - t_cache_0) * 1000.0
    print(f"   Cached retrieval latency: {latency_ms:.2f} ms (Target: <15ms)")
    assert cached_stats.get("tier") == enriched_stats.get("tier")

    print("\n================ ENRICHMENT PROFILE HIGHLIGHTS ================")
    print(f"Character: {enriched_stats.get('version_name')}")
    print(f"Assigned Tier: {enriched_stats.get('tier')}")
    m = enriched_stats.get("metrics", {})
    print(f"Peak Energy: {m.get('peak_joules')} J ({m.get('peak_joules_descriptor')})")
    print(f"Peak Reaction Speed: {m.get('peak_reaction_speed_ms')} m/s ({m.get('peak_reaction_speed_descriptor')})")
    print(f"Peak Travel Speed:   {m.get('peak_travel_speed_ms')} m/s ({m.get('peak_travel_speed_descriptor')})")
    print(f"Peak Overall Speed:  {m.get('peak_speed_ms')} m/s ({m.get('peak_speed_descriptor')})")
    print(f"Peak Range: {m.get('peak_range_m')} m ({m.get('peak_range_descriptor')})")
    print(f"Best Feats Count: {len(enriched_stats.get('best_feats_summary', []))}")
    print(f"Equipment Count: {len(enriched_stats.get('equipment', []))}")
    print(f"Hax Tier: {enriched_stats.get('stat_matrix_10', {}).get('Hax_Abilities', {}).get('hax_tier')}")
    print("================================================================")


if __name__ == "__main__":
    asyncio.run(main())
