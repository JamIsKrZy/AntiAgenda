#!/usr/bin/env python3
"""Stage 1: r/respectthreads Master List Crawler & Skeleton Ingestion Task

Local background task to crawl r/respectthreads master lists (wiki/anime, wiki/comics, etc.)
and ingest canonical character versions, full thread markdown content, and citation links
into Supabase PostgreSQL.

Usage:
    # Dry run preview of Jujutsu Kaisen characters with full content fetched:
    uv run python -m src.backend.tasks.sync_skeletons --verse "Jujutsu Kaisen" --limit 5 --dry-run

    # Sync Jujutsu Kaisen characters to Supabase:
    uv run python -m src.backend.tasks.sync_skeletons --verse "Jujutsu Kaisen" --limit 10

    # Sync from offline seed dump:
    uv run python -m src.backend.tasks.sync_skeletons --file data/seed_respectthreads_masterlist.json
"""

import argparse
import asyncio
import json
import signal
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from src.backend.crawler.masterlist_parser import (
    SkeletonRecord,
    create_skeleton_record,
    parse_thread_batch,
    parse_wiki_html,
)
from src.backend.crawler.reddit_client import RedditClient
from src.backend.db.client import close_db_pool
from src.backend.db.repository import upsert_skeleton, upsert_skeletons_batch

ROOT_DIR = Path(__file__).resolve().parents[3]
DEFAULT_SEED_FILE = ROOT_DIR / "data" / "seed_respectthreads_masterlist.json"

_shutdown_requested = False


def _signal_handler(signum, frame):
    global _shutdown_requested
    print("\n🛑 Shutdown requested. Completing current item and exiting safely...")
    _shutdown_requested = True


signal.signal(signal.SIGINT, _signal_handler)
signal.signal(signal.SIGTERM, _signal_handler)


ALL_WIKI_CATEGORIES = [
    "comics",
    "anime",
    "literature",
    "animated_media",
    "video_games",
    "miscellaneous",
]


async def crawl_masterlist_live(
    client: RedditClient,
    wiki_category: str = "anime",
    verse_filter: Optional[str] = None,
    limit: Optional[int] = None,
    fetch_content: bool = True,
) -> List[SkeletonRecord]:
    """Crawl live Reddit respectthreads wiki categories and optionally fetch full thread contents."""
    await client.login_if_configured()

    # Resolve categories: single, comma-separated, or "all"
    if wiki_category.lower().strip() == "all":
        categories = ALL_WIKI_CATEGORIES
    elif "," in wiki_category:
        categories = [c.strip() for c in wiki_category.split(",") if c.strip()]
    else:
        categories = [wiki_category.strip()]

    all_entries = []
    seen_urls = set()

    for cat in categories:
        if _shutdown_requested:
            break
        html = await client.fetch_wiki_html(category=cat)
        if not html:
            print(f"⚠️ Failed to retrieve masterlist wiki HTML for category: '{cat}'.")
            continue

        entries = parse_wiki_html(html)
        print(f"📋 Parsed {len(entries)} character entries from wiki/{cat}")
        for e in entries:
            if e["url"] not in seen_urls:
                seen_urls.add(e["url"])
                all_entries.append(e)

    entries = all_entries
    print(f"🌐 Total unique characters extracted across categories: {len(entries)}")

    # Apply verse filter if specified
    if verse_filter:
        vf = verse_filter.lower().strip()
        entries = [e for e in entries if vf in e["verse_name"].lower()]
        print(f"🔍 Filtered down to {len(entries)} entries matching verse: '{verse_filter}'")

    if limit and len(entries) > limit:
        entries = entries[:limit]
        print(f"⏱️ Applying limit: processing first {limit} entries.")


    skeletons: List[SkeletonRecord] = []
    for idx, item in enumerate(entries, 1):
        if _shutdown_requested:
            break

        verse_name = item["verse_name"]
        char_name = item["raw_character_name"]
        url = item["url"]

        content_data = None
        if fetch_content:
            print(f"[{idx}/{len(entries)}] Fetching full thread for: [{verse_name}] {char_name} ({url})...")
            content_data = await client.fetch_thread_content(url)
            # Brief delay between page requests to be respectful
            await asyncio.sleep(1.0)
        else:
            print(f"[{idx}/{len(entries)}] Queued skeleton: [{verse_name}] {char_name}")

        skeleton = create_skeleton_record(
            verse_name=verse_name,
            raw_character_name=char_name,
            url=url,
            content_data=content_data,
        )
        skeletons.append(skeleton)

    return skeletons


def load_skeletons_from_file(file_path: Path) -> List[SkeletonRecord]:
    """Load respect thread metadata from local masterlist JSON dump."""
    if not file_path.exists():
        print(f"❌ File not found: {file_path}")
        return []
    print(f"📂 Loading masterlist dump from: {file_path}")
    raw_data = json.loads(file_path.read_text(encoding="utf-8"))
    if not isinstance(raw_data, list):
        print("❌ Invalid file format: expected a JSON array of thread objects.")
        return []
    return parse_thread_batch(raw_data)


async def sync_skeletons(
    limit: Optional[int] = None,
    dry_run: bool = False,
    file_path: Optional[str] = None,
    wiki_category: str = "anime",
    verse_filter: Optional[str] = None,
    no_content: bool = False,
    output_json: Optional[str] = None,
) -> int:
    """Synchronize skeleton records and full thread content into Supabase PostgreSQL."""
    global _shutdown_requested
    client = RedditClient()
    skeletons: List[SkeletonRecord] = []

    try:
        if file_path:
            skeletons = load_skeletons_from_file(Path(file_path))
            if verse_filter:
                vf = verse_filter.lower()
                skeletons = [s for s in skeletons if vf in s.verse_name.lower() or vf in s.verse_slug]
            if limit and len(skeletons) > limit:
                skeletons = skeletons[:limit]
        else:
            skeletons = await crawl_masterlist_live(
                client=client,
                wiki_category=wiki_category,
                verse_filter=verse_filter,
                limit=limit,
                fetch_content=not no_content,
            )

            if not skeletons and DEFAULT_SEED_FILE.exists():
                print("🔄 Live crawl returned no records. Falling back to local seed catalog...")
                skeletons = load_skeletons_from_file(DEFAULT_SEED_FILE)
                if verse_filter:
                    vf = verse_filter.lower()
                    skeletons = [s for s in skeletons if vf in s.verse_name.lower()]
                if limit and len(skeletons) > limit:
                    skeletons = skeletons[:limit]

        if not skeletons:
            print("⚠️ No skeleton records available to process.")
            return 0

        print(f"\n📋 Total skeletons ready for sync: {len(skeletons)}")

        # Save to JSON if requested
        if output_json:
            out_path = Path(output_json)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            export_data = [s.model_dump() for s in skeletons]
            out_path.write_text(json.dumps(export_data, indent=2), encoding="utf-8")
            print(f"💾 Saved {len(skeletons)} skeleton result(s) to JSON: {out_path.resolve()}")

        if dry_run:
            print("\n[Dry Run Mode] The following skeletons would be upserted to Supabase:")
            for idx, s in enumerate(skeletons, 1):
                raw = s.raw_masterlist_data
                content_len = len(raw.get("raw_content", ""))
                feat_links_count = len(raw.get("feat_links", []))
                print(
                    f"  {idx}. [{s.verse_name}] {s.character_name} ({s.version_name})\n"
                    f"      Slug: {s.version_slug}\n"
                    f"      Source: {s.source_url}\n"
                    f"      Content Length: {content_len:,} chars | Feat Links: {feat_links_count}"
                )
            print("\n✨ Dry run complete. No records were written to the database.\n")
            return len(skeletons)

        # Database Commit
        print(f"⚡ Committing {len(skeletons)} skeleton records to Supabase in batches...")
        synced_count = await upsert_skeletons_batch(skeletons, batch_size=1000)

        print(
            f"\n🎉 Stage 1 Sync Complete: {synced_count} skeleton(s) synced to Supabase "
            f"at {datetime.now(timezone.utc).isoformat()}!\n"
        )
        return synced_count

    finally:
        await client.close()
        await close_db_pool()


def main():
    parser = argparse.ArgumentParser(description="r/respectthreads Stage 1 Skeleton & Content Sync")
    parser.add_argument("--limit", type=int, default=None, help="Max records to sync")
    parser.add_argument("--dry-run", action="store_true", help="Preview records without database writes")
    parser.add_argument("--file", type=str, default=None, help="Custom local JSON dump path")
    parser.add_argument(
        "--wiki",
        type=str,
        default="anime",
        help="Wiki category: 'all', 'anime', 'comics', 'literature', 'animated_media', 'video_games', 'miscellaneous', or comma-separated",
    )
    parser.add_argument("--verse", type=str, default=None, help="Filter by verse name/slug (e.g. 'Jujutsu Kaisen')")
    parser.add_argument("--no-content", action="store_true", help="Skip fetching full thread markdown content")
    parser.add_argument("--output-json", type=str, default=None, help="Save resulting skeleton records into a JSON file")

    args = parser.parse_args()

    asyncio.run(
        sync_skeletons(
            limit=args.limit,
            dry_run=args.dry_run,
            file_path=args.file,
            wiki_category=args.wiki,
            verse_filter=args.verse,
            no_content=args.no_content,
            output_json=args.output_json,
        )
    )


if __name__ == "__main__":
    main()

