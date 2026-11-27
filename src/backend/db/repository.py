"""AntiAgenda Relational Database Repository

Provides parameterized, high-performance data access methods for verses,
characters, character_versions, and feats in Supabase PostgreSQL.
All queries use native parameterization to eliminate SQL injection and are
indexed for sub-15ms relational lookups.
"""

import json
from typing import Any, Dict, List, Optional, Union
from uuid import UUID

import asyncpg

from src.backend.db.client import get_db_connection


def _normalize_uuid(val: Union[UUID, str]) -> UUID:
    """Ensure UUID string or object is typed as a UUID."""
    if isinstance(val, UUID):
        return val
    return UUID(str(val))


def _to_json_str(data: Any) -> str:
    """Serialize Python dictionary or list to JSON string for asyncpg JSONB columns."""
    if isinstance(data, (dict, list)):
        return json.dumps(data)
    if isinstance(data, str):
        return data
    return "{}"


async def get_version_by_slug(slug: str) -> Optional[Dict[str, Any]]:
    """Retrieve a character version by its unique URL-friendly slug.

    Joins with characters and verses to return full relational context.
    Target latency: <15ms on warmed pool.
    """
    query = """
        SELECT 
            cv.id,
            cv.character_id,
            cv.version_name,
            cv.slug,
            cv.source_url,
            cv.image_url,
            cv.image_source_url,
            cv.raw_masterlist_data,
            cv.tier,
            cv.aggregated_stats,
            cv.created_at,
            c.name AS character_name,
            c.slug AS character_slug,
            v.name AS verse_name,
            v.slug AS verse_slug
        FROM character_versions cv
        JOIN characters c ON cv.character_id = c.id
        JOIN verses v ON c.verse_id = v.id
        WHERE cv.slug = $1;
    """
    async with get_db_connection() as conn:
        row = await conn.fetchrow(query, slug)
        if not row:
            return None

        record = dict(row)
        # Parse JSONB fields if asyncpg returned them as strings
        if isinstance(record.get("raw_masterlist_data"), str):
            record["raw_masterlist_data"] = json.loads(record["raw_masterlist_data"])
        if isinstance(record.get("aggregated_stats"), str):
            record["aggregated_stats"] = json.loads(record["aggregated_stats"])
        return record


async def get_version_by_id(version_id: Union[UUID, str]) -> Optional[Dict[str, Any]]:
    """Retrieve a character version by primary key UUID."""
    vid = _normalize_uuid(version_id)
    query = """
        SELECT 
            cv.id,
            cv.character_id,
            cv.version_name,
            cv.slug,
            cv.source_url,
            cv.image_url,
            cv.image_source_url,
            cv.raw_masterlist_data,
            cv.tier,
            cv.aggregated_stats,
            cv.created_at,
            c.name AS character_name,
            c.slug AS character_slug,
            v.name AS verse_name,
            v.slug AS verse_slug
        FROM character_versions cv
        JOIN characters c ON cv.character_id = c.id
        JOIN verses v ON c.verse_id = v.id
        WHERE cv.id = $1;
    """
    async with get_db_connection() as conn:
        row = await conn.fetchrow(query, vid)
        if not row:
            return None
        record = dict(row)
        if isinstance(record.get("raw_masterlist_data"), str):
            record["raw_masterlist_data"] = json.loads(record["raw_masterlist_data"])
        if isinstance(record.get("aggregated_stats"), str):
            record["aggregated_stats"] = json.loads(record["aggregated_stats"])
        return record


async def get_feats_for_version(
    version_id: Union[UUID, str],
    category: Optional[str] = None
) -> List[Dict[str, Any]]:
    """Retrieve all feats for a character version, optionally filtered by category.

    Results are ordered by category and min_joules descending.
    """
    vid = _normalize_uuid(version_id)
    if category:
        query = """
            SELECT 
                id,
                version_id,
                category,
                title,
                raw_proof,
                min_joules,
                min_speed_ms,
                min_range_m,
                metadata,
                created_at
            FROM feats
            WHERE version_id = $1 AND category = $2::feat_category
            ORDER BY min_joules DESC NULLS LAST, created_at ASC;
        """
        params = (vid, category)
    else:
        query = """
            SELECT 
                id,
                version_id,
                category,
                title,
                raw_proof,
                min_joules,
                min_speed_ms,
                min_range_m,
                metadata,
                created_at
            FROM feats
            WHERE version_id = $1
            ORDER BY category ASC, min_joules DESC NULLS LAST, created_at ASC;
        """
        params = (vid,)

    async with get_db_connection() as conn:
        rows = await conn.fetch(query, *params)
        results = []
        for r in rows:
            feat = dict(r)
            if isinstance(feat.get("metadata"), str):
                feat["metadata"] = json.loads(feat["metadata"])
            results.append(feat)
        return results


async def update_version_image(version_id: Union[UUID, str], image: Dict[str, str]) -> None:
    """Persist a discovered portrait without rerunning feat enrichment."""
    vid = _normalize_uuid(version_id)
    async with get_db_connection() as conn:
        await conn.execute(
            """
            UPDATE character_versions
            SET image_url = COALESCE($1, image_url),
                image_source_url = COALESCE($2, image_source_url)
            WHERE id = $3;
            """,
            image.get("image_url"),
            image.get("image_source_url"),
            vid,
        )


async def search_characters_fuzzy(query_str: str, limit: int = 10) -> List[Dict[str, Any]]:
    """Execute fast trigram fuzzy matching across character names and version slugs.

    Uses PostgreSQL pg_trgm extension for typo tolerance.
    """
    query = """
        SELECT 
            cv.id AS version_id,
            cv.version_name,
            cv.slug AS version_slug,
            c.name AS character_name,
            c.slug AS character_slug,
            v.name AS verse_name,
            cv.source_url,
            cv.image_url,
            cv.image_source_url,
            cv.tier,
            COALESCE(cv.aggregated_stats->'stat_matrix_10', '{}'::jsonb) != '{}'::jsonb AS is_enriched,
            GREATEST(similarity(cv.slug, $1), similarity(c.name, $1), similarity(c.slug, $1)) AS match_score
        FROM character_versions cv
        JOIN characters c ON cv.character_id = c.id
        JOIN verses v ON c.verse_id = v.id
        WHERE cv.slug % $1 OR c.name % $1 OR c.slug % $1
        ORDER BY match_score DESC
        LIMIT $2;
    """
    async with get_db_connection() as conn:
        rows = await conn.fetch(query, query_str.strip().lower(), limit)
        return [dict(r) for r in rows]


async def get_enriched_characters(limit: int = 500) -> List[Dict[str, Any]]:
    """Return database character versions that already have computed profiles."""
    query = """
        SELECT
            cv.id AS version_id,
            cv.version_name,
            cv.slug AS version_slug,
            cv.source_url,
            cv.image_url,
            cv.image_source_url,
            cv.tier,
            cv.aggregated_stats,
            c.name AS character_name,
            c.slug AS character_slug,
            v.name AS verse_name
        FROM character_versions cv
        JOIN characters c ON cv.character_id = c.id
        JOIN verses v ON c.verse_id = v.id
        WHERE COALESCE(cv.aggregated_stats->'stat_matrix_10', '{}'::jsonb) != '{}'::jsonb
        ORDER BY c.name, cv.version_name
        LIMIT $1;
    """
    async with get_db_connection() as conn:
        rows = await conn.fetch(query, limit)
        results = []
        for row in rows:
            record = dict(row)
            if isinstance(record.get("aggregated_stats"), str):
                record["aggregated_stats"] = json.loads(record["aggregated_stats"])
            results.append(record)
        return results


async def get_enriched_characters_needing_images(limit: int = 200) -> List[Dict[str, Any]]:
    """Find enriched versions that do not yet have a verified image-search thumbnail."""
    query = """
        SELECT
            cv.id AS version_id,
            cv.version_name,
            cv.slug AS version_slug,
            cv.image_url,
            cv.image_source_url,
            c.name AS character_name,
            v.name AS verse_name
        FROM character_versions cv
        JOIN characters c ON cv.character_id = c.id
        JOIN verses v ON c.verse_id = v.id
        WHERE COALESCE(cv.aggregated_stats->'stat_matrix_10', '{}'::jsonb) != '{}'::jsonb
          AND (cv.image_url IS NULL OR cv.image_url NOT LIKE 'https://serpapi.com/searches/%')
        ORDER BY c.name, cv.version_name
        LIMIT $1;
    """
    async with get_db_connection() as conn:
        rows = await conn.fetch(query, limit)
        return [dict(row) for row in rows]


async def upsert_skeletons_batch(
    skeletons: List[Any],
    batch_size: int = 1000,
) -> int:
    """Batch upsert thousands of verse, character, and version records efficiently.

    Groups verses and characters to minimize roundtrips, completing 15,000+
    skeletons in seconds instead of minutes.
    """
    if not skeletons:
        return 0

    async with get_db_connection() as conn:
        async with conn.transaction():
            # 1. Deduplicate and batch upsert verses
            verses_map = {s.verse_slug: s.verse_name for s in skeletons}
            verse_data = [(name, slug) for slug, name in verses_map.items()]
            await conn.executemany(
                """
                INSERT INTO verses (name, slug)
                VALUES ($1, $2)
                ON CONFLICT (slug) DO UPDATE SET name = EXCLUDED.name;
                """,
                verse_data,
            )

            # Query verse IDs
            verse_rows = await conn.fetch("SELECT slug, id FROM verses;")
            v_id_map = {r["slug"]: r["id"] for r in verse_rows}

            # 2. Deduplicate and batch upsert characters
            chars_map = {}
            for s in skeletons:
                vid = v_id_map.get(s.verse_slug)
                if vid and s.character_slug not in chars_map:
                    chars_map[s.character_slug] = (vid, s.character_name, s.character_slug)

            await conn.executemany(
                """
                INSERT INTO characters (verse_id, name, slug)
                VALUES ($1, $2, $3)
                ON CONFLICT (slug) DO UPDATE SET name = EXCLUDED.name, verse_id = EXCLUDED.verse_id;
                """,
                list(chars_map.values()),
            )

            # Query character IDs
            char_rows = await conn.fetch("SELECT slug, id FROM characters;")
            c_id_map = {r["slug"]: r["id"] for r in char_rows}

            # 3. Batch upsert character versions in chunks
            version_records = []
            seen_ver_slugs = set()
            for s in skeletons:
                if s.version_slug in seen_ver_slugs:
                    continue
                seen_ver_slugs.add(s.version_slug)

                cid = c_id_map.get(s.character_slug)
                if not cid:
                    continue
                raw_json = _to_json_str(s.raw_masterlist_data)
                version_records.append((
                    cid,
                    s.version_name,
                    s.version_slug,
                    s.source_url,
                    raw_json,
                ))

            for i in range(0, len(version_records), batch_size):
                chunk = version_records[i : i + batch_size]
                await conn.executemany(
                    """
                    INSERT INTO character_versions (
                        character_id, version_name, slug, source_url, raw_masterlist_data
                    )
                    VALUES ($1, $2, $3, $4, $5::jsonb)
                    ON CONFLICT (slug) DO UPDATE SET
                        source_url = EXCLUDED.source_url,
                        raw_masterlist_data = EXCLUDED.raw_masterlist_data;
                    """,
                    chunk,
                )

            return len(version_records)


async def upsert_skeleton(
    verse_name: str,
    verse_slug: str,
    character_name: str,
    character_slug: str,
    version_name: str,
    version_slug: str,
    source_url: str,
    raw_masterlist_data: Optional[Dict[str, Any]] = None,
) -> UUID:
    """Upsert verse, character, and version skeleton records in a single transaction.

    Used by the Stage 1 crawler. If the version already exists, preserves
    existing tier and aggregated_stats while updating raw_masterlist_data and source_url.
    """
    raw_data_json = _to_json_str(raw_masterlist_data or {})

    async with get_db_connection() as conn:
        async with conn.transaction():
            # 1. Upsert Verse
            verse_id = await conn.fetchval(
                """
                INSERT INTO verses (name, slug)
                VALUES ($1, $2)
                ON CONFLICT (slug) DO UPDATE SET name = EXCLUDED.name
                RETURNING id;
                """,
                verse_name,
                verse_slug,
            )

            # 2. Upsert Character
            character_id = await conn.fetchval(
                """
                INSERT INTO characters (verse_id, name, slug)
                VALUES ($1, $2, $3)
                ON CONFLICT (slug) DO UPDATE SET name = EXCLUDED.name, verse_id = EXCLUDED.verse_id
                RETURNING id;
                """,
                verse_id,
                character_name,
                character_slug,
            )

            # 3. Upsert Character Version Skeleton
            version_id = await conn.fetchval(
                """
                INSERT INTO character_versions (
                    character_id, version_name, slug, source_url, raw_masterlist_data
                )
                VALUES ($1, $2, $3, $4, $5::jsonb)
                ON CONFLICT (slug) DO UPDATE SET
                    source_url = EXCLUDED.source_url,
                    raw_masterlist_data = EXCLUDED.raw_masterlist_data
                RETURNING id;
                """,
                character_id,
                version_name,
                version_slug,
                source_url,
                raw_data_json,
            )
            return version_id


async def atomic_commit_enriched_version(
    version_id: Union[UUID, str],
    tier: str,
    aggregated_stats: Dict[str, Any],
    feats: List[Dict[str, Any]],
    image: Optional[Dict[str, str]] = None,
) -> None:
    """Atomically commit Stage 4 enrichment: insert feats and update version stats.

    Executed in a strict database transaction. If any feat fails validation,
    the entire transaction is rolled back with zero orphaned records.
    """
    vid = _normalize_uuid(version_id)
    stats_json = _to_json_str(aggregated_stats)

    async with get_db_connection() as conn:
        async with conn.transaction():
            # 1. Update character_versions with tier and aggregated_stats
            await conn.execute(
                """
                UPDATE character_versions
                SET tier = $1, aggregated_stats = $2::jsonb,
                    image_url = COALESCE($4, image_url),
                    image_source_url = COALESCE($5, image_source_url)
                WHERE id = $3;
                """,
                tier,
                stats_json,
                vid,
                (image or {}).get("image_url"),
                (image or {}).get("image_source_url"),
            )

            # 2. Delete any existing feats for this version to avoid duplicates on re-enrichment
            await conn.execute("DELETE FROM feats WHERE version_id = $1;", vid)

            # 3. Batch insert newly parsed and computed feats
            if feats:
                records = [
                    (
                        vid,
                        f["category"],
                        str(f["title"])[:255],
                        f["raw_proof"],
                        f.get("min_joules"),
                        f.get("min_speed_ms"),
                        f.get("min_range_m"),
                        _to_json_str(f.get("metadata", {})),
                    )
                    for f in feats
                ]
                await conn.executemany(
                    """
                    INSERT INTO feats (
                        version_id, category, title, raw_proof,
                        min_joules, min_speed_ms, min_range_m, metadata
                    )
                    VALUES ($1, $2::feat_category, $3, $4, $5, $6, $7, $8::jsonb);
                    """,
                    records,
                )
