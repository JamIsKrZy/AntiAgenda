"""Backfill verified portraits for already-enriched character versions.

Run from the project root:
    uv run python -m scripts.refresh_character_images
    uv run python -m scripts.refresh_character_images --limit 50 --dry-run
"""

import argparse
import asyncio
import logging
import os

from src.backend.db.client import close_db_pool
from src.backend.db.repository import (
    get_enriched_characters_needing_images,
    update_version_image,
)
from src.backend.parser.image_fetcher import fetch_character_image


async def migrate_images(limit: int, dry_run: bool) -> tuple[int, int]:
    if not (os.getenv("SERPAPI_API_KEY") or os.getenv("SERP_API_KEY")):
        raise RuntimeError("SERPAPI_API_KEY (or SERP_API_KEY) is missing from the environment/project .env file.")
    if not os.getenv("GEMINI_API_KEY"):
        raise RuntimeError("GEMINI_API_KEY is missing. Image query generation and verification use Gemini.")

    records = await get_enriched_characters_needing_images(limit=limit)
    print(f"Found {len(records)} enriched character version(s) needing a verified portrait.")
    if dry_run:
        for record in records:
            print(f"Would process: {record['character_name']} ({record['version_name']})")
        return 0, 0

    updated = 0
    no_match = 0
    for index, record in enumerate(records, start=1):
        character_name = record["character_name"]
        version_name = record["version_name"]
        print(f"[{index}/{len(records)}] {character_name} ({version_name})", flush=True)
        image = await fetch_character_image(
            character_name=character_name,
            version_name=version_name,
            verse_name=record["verse_name"],
        )
        if image:
            await update_version_image(record["version_id"], image)
            updated += 1
            print(f"  Saved verified portrait from {image['image_source_url']}", flush=True)
        else:
            no_match += 1
            print("  No candidate passed verification; existing stats and feats were left as-is.", flush=True)
    return updated, no_match


async def main() -> None:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    logging.getLogger("antiagenda.parser.image_fetcher").setLevel(logging.INFO)
    parser = argparse.ArgumentParser(description="Backfill verified portraits without recomputing character stats.")
    parser.add_argument(
        "--limit",
        type=int,
        default=200,
        help="Maximum characters to process this run (default: 200; leaves headroom under SerpApi's free quota).",
    )
    parser.add_argument("--dry-run", action="store_true", help="List eligible characters without calling APIs.")
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("--limit must be at least 1")

    try:
        updated, no_match = await migrate_images(args.limit, args.dry_run)
        if not args.dry_run:
            print(f"\nPortrait migration complete: {updated} saved, {no_match} left without a verified match.")
    finally:
        await close_db_pool()


if __name__ == "__main__":
    asyncio.run(main())
