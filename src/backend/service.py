"""AntiAgenda Unified Backend Service Facade.

Connects the application layer (e.g. Streamlit frontend) directly to the
Supabase Cloud PostgreSQL database, on-demand enrichment pipeline,
PostgreSQL trigram fuzzy search, and the AntiAgenda battle evaluation engine.

Provides both asynchronous (`async def`) and thread-safe synchronous (`_sync`)
methods to seamlessly support Streamlit's execution model without event loop conflicts.
"""

import asyncio
import concurrent.futures
import logging
import os
from typing import Any, Coroutine, Dict, List, Optional, TypeVar, Union
from uuid import UUID

from src.backend.db.repository import (
    get_enriched_characters,
    get_feats_for_version,
    get_version_by_id,
    get_version_by_slug,
    search_characters_fuzzy,
)
from src.backend.evaluator.engine import MatchupEvaluator
from src.backend.models.feat import FeatCategoryEnum
from src.backend.models.matchup import MatchupResult
from src.backend.pipeline.enrichment import enrich_character_version
from src.backend.parser.image_fetcher import is_verified_character_image

logger = logging.getLogger("antiagenda.service")

T = TypeVar("T")


def run_async(coro: Coroutine[Any, Any, T]) -> T:
    """Safely execute an async coroutine from synchronous execution contexts.

    Streamlit scripts run inside worker threads where an event loop may or may
    not be running. If an event loop is already active in the current thread,
    delegates execution to a dedicated single-worker thread pool to avoid
    'RuntimeError: This event loop is already running' or deadlock.
    """
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    if loop and loop.is_running():
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
            return executor.submit(asyncio.run, coro).result()
    else:
        return asyncio.run(coro)


async def get_or_process_character(
    slug: str, force_recompute: bool = False
) -> Optional[Dict[str, Any]]:
    """Retrieve or on-demand enrich a character version profile by unique slug.

    Runtime Workflow (Architecture Spec §4 & §5):
    1. Query Supabase PostgreSQL for character_version record by slug (<15ms).
    2. If not found: return None.
    3. If found and 'aggregated_stats' is already computed (and not force_recompute):
       -> Return profile immediately (target <15ms).
    4. If 'aggregated_stats' is empty (skeleton record) or force_recompute:
       -> Trigger on-demand pipeline (LLM parser -> Physics engine -> Aggregator -> DB Commit).
       -> Return newly enriched profile.
    """
    record = await get_version_by_slug(slug)
    if not record:
        logger.warning(f"Character version with slug '{slug}' not found in database.")
        return None

    stats = record.get("aggregated_stats")
    is_enriched = bool(stats and isinstance(stats, dict) and stats.get("stat_matrix_10"))

    if is_enriched and not force_recompute:
        # Existing cached profiles can have an old Wikipedia image or no image.
        # Refresh only when both free-tier/provider credentials are configured;
        # once a verified SerpApi thumbnail is stored, later reads stay cached.
        if (
            not is_verified_character_image(record.get("image_url"))
            and (os.getenv("SERPAPI_API_KEY") or os.getenv("SERP_API_KEY"))
            and os.getenv("GEMINI_API_KEY")
        ):
            await enrich_character_version(version_id=record["id"])
            refreshed = await get_version_by_id(record["id"])
            if refreshed:
                return refreshed
        logger.debug(f"Cache hit for '{slug}': returning pre-computed aggregated_stats.")
        return record

    # Trigger on-demand enrichment pipeline
    logger.info(
        f"Triggering on-demand enrichment pipeline for '{slug}' (ID: {record['id']}, force={force_recompute})..."
    )
    new_stats = await enrich_character_version(
        version_id=record["id"],
        force_recompute=force_recompute,
    )

    # Fetch updated record with committed aggregated_stats and tier
    updated_record = await get_version_by_id(record["id"])
    if updated_record:
        return updated_record

    # Fallback to local mutation if re-fetch fails
    record["aggregated_stats"] = new_stats
    if isinstance(new_stats, dict) and "tier" in new_stats:
        record["tier"] = new_stats["tier"]
    return record


def get_or_process_character_sync(
    slug: str, force_recompute: bool = False
) -> Optional[Dict[str, Any]]:
    """Synchronous wrapper for get_or_process_character."""
    return run_async(get_or_process_character(slug, force_recompute=force_recompute))


async def list_enriched_characters(limit: int = 500) -> List[Dict[str, Any]]:
    """List character versions with completed aggregated profiles."""
    return await get_enriched_characters(limit=limit)


def list_enriched_characters_sync(limit: int = 500) -> List[Dict[str, Any]]:
    return run_async(list_enriched_characters(limit=limit))


async def search_characters(query: str, limit: int = 10) -> List[Dict[str, Any]]:
    """Execute fast trigram fuzzy matching across character names, slugs, and verses.

    Uses PostgreSQL pg_trgm extension for typo tolerance and relevance ranking.
    Returns suggestion dictionaries with 'slug', 'version_slug', 'version_name',
    'character_name', 'verse_name', 'tier', 'is_enriched', and 'match_score'.
    """
    if not query or not query.strip():
        return []

    results = await search_characters_fuzzy(query.strip(), limit=limit)
    for r in results:
        # Standardize slug access
        if "version_slug" in r and "slug" not in r:
            r["slug"] = r["version_slug"]
    return results


def search_characters_sync(query: str, limit: int = 10) -> List[Dict[str, Any]]:
    """Synchronous wrapper for search_characters."""
    return run_async(search_characters(query, limit=limit))


async def evaluate_powerscaling_matchup(
    attacker_slug: str,
    defender_slug: str,
    evaluator: Optional[MatchupEvaluator] = None,
) -> MatchupResult:
    """Evaluate an objective AntiAgenda powerscaling battle between two characters.

    Resolves both character versions (triggering on-demand enrichment if either
    is an un-enriched skeleton), executes the 4 AntiAgenda protocol rules, and
    returns structured MatchupResult adjudication.
    """
    ev = evaluator or MatchupEvaluator()
    return await ev.evaluate_matchup_by_slug(attacker_slug, defender_slug)


def evaluate_powerscaling_matchup_sync(
    attacker_slug: str,
    defender_slug: str,
    evaluator: Optional[MatchupEvaluator] = None,
) -> MatchupResult:
    """Synchronous wrapper for evaluate_powerscaling_matchup."""
    return run_async(evaluate_powerscaling_matchup(attacker_slug, defender_slug, evaluator=evaluator))


async def get_character_feats(
    slug: str, category: Optional[Union[str, FeatCategoryEnum]] = None
) -> List[Dict[str, Any]]:
    """Query verified granular feats from the feats table for a character version.

    Allows the frontend to render an on-demand expandable feat archive
    (e.g. st.expander('View All Verified Feat Receipts')) without degrading
    initial profile render latency (<15ms).
    """
    record = await get_version_by_slug(slug)
    if not record:
        return []

    cat_str = category.value if isinstance(category, FeatCategoryEnum) else category
    return await get_feats_for_version(record["id"], category=cat_str)


def get_character_feats_sync(
    slug: str, category: Optional[Union[str, FeatCategoryEnum]] = None
) -> List[Dict[str, Any]]:
    """Synchronous wrapper for get_character_feats."""
    return run_async(get_character_feats(slug, category=category))
