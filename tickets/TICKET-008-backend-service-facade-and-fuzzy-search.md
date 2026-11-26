# TICKET-008: Backend Service Facade & Fuzzy Trigram Search API

- **Status:** Completed
- **Priority:** P0 (Integration Layer)
- **Component:** Backend Service / Streamlit Interface
- **Spec Section:** [AntiAgenda Architecture Specification V3 - Section 4 & Section 5](../docs/AntiAgenda%20Architecture%20Specification%20V3.md#5-streamlit-native-application--data-layer)
- **Dependencies:** [TICKET-002](file:///mnt/data/Workspaces/Projects/AntiAgenda/tickets/TICKET-002-asyncpg-db-client-and-connection-pool.md), [TICKET-006](file:///mnt/data/Workspaces/Projects/AntiAgenda/tickets/TICKET-006-jsonb-aggregator-and-commit-pipeline.md), [TICKET-007](file:///mnt/data/Workspaces/Projects/AntiAgenda/tickets/TICKET-007-antiagenda-prompt-assembly-and-matchup-evaluator.md)
- **Assignee:** Backend Developer

---

## 1. Objective
Build the unified Python service facade in `src/backend/service.py` that connects the frontend (Streamlit) directly to the database, on-demand enrichment pipeline, fuzzy search, and battle evaluation engine. This delivers the runtime workflow specified in Architecture Spec Section 4 and provides synchronous/asynchronous utility functions for Streamlit.

---

## 2. Technical Requirements

### 2.1 Core API Functions (`src/backend/service.py`)

#### 1. `get_or_process_character(slug: str) -> Optional[dict]`
Implements Section 5 of the architecture specification:
```python
async def get_or_process_character(slug: str) -> Optional[dict]:
    """
    1. Query Supabase PostgreSQL for character_version record by slug.
    2. If not found: return None.
    3. If found and 'aggregated_stats' is present and not empty:
       -> Return profile immediately (target <15ms).
    4. If 'aggregated_stats' is empty:
       -> Trigger on-demand pipeline (LLM parser -> Physics engine -> Commit to DB).
       -> Return newly enriched profile.
    """
```

#### 2. `search_characters(query: str, limit: int = 10) -> List[dict]`
- Uses PostgreSQL trigram index (`pg_trgm`) on `slug` and `name` to find nearest matches for user input.
- Returns character version suggestions with `slug`, `version_name`, `character_name`, `verse_name`, and whether stats are already computed.

#### 3. `evaluate_powerscaling_matchup(attacker_slug: str, defender_slug: str) -> MatchupResult`
- Resolves both character versions (triggering on-demand enrichment if either is not yet computed).
- Invokes AntiAgenda battle evaluation engine using only `aggregated_stats`.
- Returns structured matchup adjudication.

#### 4. `get_character_feats(slug: str, category: Optional[str] = None) -> List[dict]`
- Queries the full archive of verified individual feats from the `feats` table for a character version, optionally filtered by category.
- Allows the Streamlit UI to offer an expandable deep-dive list (e.g. `st.expander("🔍 View All Verified Feat Receipts")`) on demand, keeping initial profile renders and matchups lightning-fast (<15ms).

### 2.2 Streamlit Concurrency & Asyncio Safety
- Streamlit reruns scripts in worker threads.
- Implement helper `run_async(coro)` to safely handle cases where an event loop is already running or needs to be obtained/created in the current thread.

---

## 3. Scope of Work & Deliverables
1. `src/backend/service.py`: High-level public facade.
2. Synchronous wrapper methods for Streamlit widgets (e.g. `get_or_process_character_sync(slug: str)`).
3. Integration with `src/final_proj_chatbot/service/` for smooth adoption by the frontend team.

---

## 4. Acceptance Criteria
- [x] Calling `get_or_process_character` on an already-enriched character returns in <15ms over direct connection.
- [x] Calling `get_or_process_character` on an un-enriched skeleton triggers on-demand enrichment and stores result in DB.
- [x] Fuzzy search handles typos and returns ranked suggestions using `pg_trgm`.
- [x] `get_character_feats` allows fetching granular individual feats on demand without impacting character summary latency.
- [x] Seamlessly callable from Streamlit without `RuntimeError: This event loop is already running` errors.
