# TICKET-002: Asyncpg Database Client & Relational Repository

- **Status:** Completed
- **Priority:** P0 (Blocker)
- **Component:** Database / Data Access Layer
- **Spec Section:** [AntiAgenda Architecture Specification V3 - Section 5 (Streamlit-Native Application & Data Layer)](../docs/AntiAgenda%20Architecture%20Specification%20V3.md#5-streamlit-native-application--data-layer)
- **Dependencies:** [TICKET-001](file:///mnt/data/Workspaces/Projects/AntiAgenda/tickets/TICKET-001-supabase-schema-migrations.md)
- **Assignee:** Backend Developer

---

## 1. Objective
Build a robust, production-grade `asyncpg` connection pool manager and relational repository layer in `src/backend/db/`. The repository will execute typed, parameterized queries for character retrieval, fuzzy slug lookup, feat batch insertion, and atomic stat updates, optimized for Streamlit's execution model and sub-15ms response times.

---

## 2. Technical Requirements

### 2.1 Connection Pool Manager (`src/backend/db/client.py`)
- Maintain a singleton `asyncpg.Pool` initialized from `SUPABASE_DB_URL` environment variable.
- Configure pool settings:
  - `min_size`: 2
  - `max_size`: 10 (or configurable via `DB_POOL_MAX_SIZE`)
  - `timeout`: 10.0s
  - `command_timeout`: 5.0s
- Provide asynchronous context manager or accessor:
  - `async def get_db_pool() -> asyncpg.Pool`
  - `async def close_db_pool() -> None`
  - Support clean acquisition and release of connections.

### 2.2 Relational Repository Layer (`src/backend/db/repository.py`)
Implement the following methods using parameterized queries:
1. `get_version_by_slug(slug: str) -> Optional[dict]`:
   - Queries `character_versions` joined with `characters` and `verses` to return the version record including `raw_masterlist_data`, `tier`, `aggregated_stats`, `character_name`, and `verse_name`.
2. `get_feats_for_version(version_id: UUID) -> List[dict]`:
   - Retrieves all rows from `feats` for a given `version_id` ordered by category and min_joules descending.
3. `update_version_stats(version_id: UUID, tier: str, aggregated_stats: dict) -> None`:
   - Updates `tier` and `aggregated_stats` JSONB on `character_versions`.
4. `insert_feats_batch(version_id: UUID, feats: List[dict]) -> None`:
   - Executes batch insert into `feats` using `conn.copy_records_to_table` or `executemany` within a transaction.
5. `search_characters_fuzzy(query: str, limit: int = 10) -> List[dict]`:
   - Uses trigram similarity (`similarity(slug, $1)` or `%` operator) across `characters.slug` and `character_versions.slug` with `LIMIT $2`.
6. `upsert_skeleton(verse_name: str, character_name: str, version_name: str, source_url: str, raw_masterlist_data: dict) -> UUID`:
   - Atomically upserts `verses`, `characters`, and `character_versions` skeletons during Stage 1 sync.

---

## 3. Scope of Work & Deliverables
1. `src/backend/db/client.py`: Pool creation, health check (`SELECT 1`), and graceful shutdown.
2. `src/backend/db/repository.py`: CRUD and search methods using raw asyncpg with strong typing and dictionary/record mapping.
3. Handle async loop compatibility when invoked from synchronous Streamlit runners (e.g. `asyncio.run()` vs running event loops).

---

## 4. Acceptance Criteria
- [x] Pool initializes properly and handles connection timeouts gracefully.
- [x] All database queries use parameterized SQL ($1, $2) to completely prevent SQL injection.
- [x] `get_version_by_slug` returns empty/None when record does not exist.
- [x] `insert_feats_batch` rolls back completely if any single feat insertion fails.
- [x] Trigram fuzzy search returns relevant character matches for typo queries (e.g. "gokku" -> "goku").
- [x] Unit/Integration tests verify roundtrip insert, retrieval, and updates.
