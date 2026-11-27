"""AntiAgenda On-Demand Enrichment Orchestrator (Stage 4).

Coordinates Stages 2 -> 3 -> 4:
1. Thread retrieval via ThreadFetcher
2. Structured feat extraction via LLMFeatParser (Stage 2)
3. Deterministic physics & tier derivation via classify_character_tier (Stage 3)
4. JSONB compilation via compile_aggregated_stats (Stage 4)
5. Atomic commit to Supabase Cloud PostgreSQL with race-condition prevention
"""

import asyncio
import logging
from typing import Any, Dict, List, Optional, Union
from uuid import UUID

from src.backend.db.repository import (
    _normalize_uuid,
    atomic_commit_enriched_version,
    get_version_by_id,
    update_version_image,
)
from src.backend.models.feat import CharacterFeatExtractionResult
from src.backend.parser.llm_parser import LLMFeatParser
from src.backend.parser.image_fetcher import (
    fetch_character_image,
    is_verified_character_image,
)
from src.backend.parser.thread_fetcher import ThreadFetcher
from src.backend.physics.tiers import CharacterTierResult, classify_character_tier
from src.backend.pipeline.aggregator import compile_aggregated_stats

logger = logging.getLogger("antiagenda.pipeline.enrichment")

# Concurrency locks to serialize simultaneous enrichment requests for the same version
_VERSION_LOCKS: Dict[UUID, asyncio.Lock] = {}
_LOCKS_MUTEX = asyncio.Lock()


async def _get_version_lock(version_id: UUID) -> asyncio.Lock:
    """Retrieve or create an asyncio.Lock for a specific version UUID."""
    async with _LOCKS_MUTEX:
        if version_id not in _VERSION_LOCKS:
            _VERSION_LOCKS[version_id] = asyncio.Lock()
        return _VERSION_LOCKS[version_id]


async def enrich_character_version(
    version_id: Union[UUID, str],
    raw_masterlist_data: Optional[Dict[str, Any]] = None,
    source_url: Optional[str] = None,
    version_name: Optional[str] = None,
    llm_parser: Optional[LLMFeatParser] = None,
    thread_fetcher: Optional[ThreadFetcher] = None,
    db_commit: bool = True,
    force_recompute: bool = False,
) -> Dict[str, Any]:
    """Execute the end-to-end on-demand enrichment pipeline for a character version.

    Args:
        version_id: Primary key UUID of the character_version.
        raw_masterlist_data: Optional pre-loaded master list dictionary (e.g. with raw_content).
        source_url: Canonical respect thread link (if overriding DB value).
        version_name: Display version name (if overriding DB value).
        llm_parser: Injected LLM parser instance (useful for mocking/testing).
        thread_fetcher: Injected ThreadFetcher instance.
        db_commit: Whether to atomically commit the enriched stats and feats to Supabase DB.
        force_recompute: If True, bypasses cached aggregated_stats and re-enriches.

    Returns:
        Structured aggregated_stats dictionary matching Section 2.1 of TICKET-006.
    """
    vid = _normalize_uuid(version_id)
    lock = await _get_version_lock(vid)

    async with lock:
        # 1. Fast read from DB: Return immediately (<15ms) if already enriched
        db_record: Optional[Dict[str, Any]] = None
        if db_commit:
            db_record = await get_version_by_id(vid)
            if db_record is None:
                raise KeyError(f"Character version with id '{vid}' not found in database.")

            existing_stats = db_record.get("aggregated_stats")
            if (
                not force_recompute
                and existing_stats
                and isinstance(existing_stats, dict)
                and existing_stats.get("stat_matrix_10")
            ):
                if not is_verified_character_image(db_record.get("image_url")):
                    image = await fetch_character_image(
                        db_record.get("character_name") or db_record.get("version_name", ""),
                        db_record.get("verse_name", ""),
                        db_record.get("version_name", ""),
                    )
                    if image:
                        await update_version_image(vid, image)
                        db_record.update(image)
                logger.info(
                    f"Character version '{db_record.get('version_name')}' ({vid}) already enriched. "
                    f"Returning cached aggregated_stats ({existing_stats.get('tier')})."
                )
                return existing_stats

        # Resolve metadata
        resolved_version_name = (
            version_name
            or (db_record.get("version_name") if db_record else None)
            or "Unknown Character Version"
        )
        resolved_source_url = (
            source_url
            or (db_record.get("source_url") if db_record else None)
            or ""
        )
        merged_masterlist_data = dict(raw_masterlist_data or {})
        if db_record and db_record.get("raw_masterlist_data"):
            # Merge with DB masterlist data (passed raw_masterlist_data takes priority)
            for k, v in db_record["raw_masterlist_data"].items():
                merged_masterlist_data.setdefault(k, v)

        image = None
        if not is_verified_character_image((db_record or {}).get("image_url")):
            image = await fetch_character_image(
                (db_record or {}).get("character_name") or resolved_version_name,
                (db_record or {}).get("verse_name", ""),
                resolved_version_name,
            )

        # 2. Retrieve thread content
        thread_text = merged_masterlist_data.get("raw_content") or ""
        if not thread_text and resolved_source_url:
            logger.info(f"Fetching thread text for '{resolved_version_name}' from: {resolved_source_url}")
            fetcher = thread_fetcher or ThreadFetcher()
            fetched = await fetcher.fetch(resolved_source_url)
            if fetched and fetched.get("raw_content"):
                thread_text = fetched["raw_content"]
                merged_masterlist_data["raw_content"] = thread_text

        if not thread_text or not thread_text.strip():
            raise ValueError(
                f"No respect thread content available for version '{resolved_version_name}' "
                f"(id: {vid}, url: '{resolved_source_url}'). Cannot enrich."
            )

        # 3. Stage 2: On-Demand LLM Feat Parsing
        logger.info(f"Initiating Stage 2 LLM Feat Parsing for '{resolved_version_name}'...")
        parser = llm_parser or LLMFeatParser()
        extraction_result: CharacterFeatExtractionResult = await parser.parse_character_thread(
            version_name=resolved_version_name,
            thread_text=thread_text,
            source_url=resolved_source_url,
        )

        # 4. Stage 3: Deterministic Physics Tier Derivation
        logger.info(
            f"Initiating Stage 3 Deterministic Physics Engine on {len(extraction_result.feats)} extracted feats..."
        )
        tier_result: CharacterTierResult = classify_character_tier(extraction_result.feats)

        # 5. Stage 4: JSONB Aggregation
        logger.info(
            f"Compiling Stage 4 aggregated_stats JSONB for '{resolved_version_name}' "
            f"(Derived Tier: {tier_result.tier})..."
        )
        compiled_stats = compile_aggregated_stats(
            version_name=resolved_version_name,
            extraction_result=extraction_result,
            tier_result=tier_result,
        )

        # 6. Atomic Database Commit (if enabled)
        if db_commit:
            feats_to_insert = [
                {
                    "category": ef.feat.category.value,
                    "title": ef.feat.title[:255],
                    "raw_proof": ef.feat.raw_proof,
                    "min_joules": ef.min_joules,
                    "min_speed_ms": ef.min_speed_ms,
                    "min_range_m": ef.min_range_m,
                    "metadata": {
                        "energy_scale": (
                            ef.feat.energy_scale.value if ef.feat.energy_scale else None
                        ),
                        "speed_scale": (
                            ef.feat.speed_scale.value if ef.feat.speed_scale else None
                        ),
                        "speed_type": ef.feat.speed_type,
                        "range_scale": (
                            ef.feat.range_scale.value if ef.feat.range_scale else None
                        ),
                        "raw_energy_statement": ef.feat.raw_energy_statement,
                        "raw_speed_statement": ef.feat.raw_speed_statement,
                        "raw_range_statement": ef.feat.raw_range_statement,
                        "activation_type": ef.feat.activation_type,
                        "activation_speed": ef.feat.activation_speed,
                        "durability_bypass": ef.feat.durability_bypass,
                        "is_equipment": ef.feat.is_equipment,
                        "equipment_name": ef.feat.equipment_name,
                        "source_metadata": ef.feat.metadata.model_dump(),
                    },
                }
                for ef in tier_result.evaluated_feats
            ]

            logger.info(
                f"Committing atomic enrichment transaction for '{resolved_version_name}' "
                f"({len(feats_to_insert)} feats, Tier: {tier_result.tier})..."
            )
            await atomic_commit_enriched_version(
                version_id=vid,
                tier=tier_result.tier,
                aggregated_stats=compiled_stats,
                feats=feats_to_insert,
                image=image,
            )
            logger.info(f"Successfully committed enrichment for '{resolved_version_name}' ({vid}).")

        return compiled_stats
