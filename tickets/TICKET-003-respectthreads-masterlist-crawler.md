# TICKET-003: r/respectthreads Master List Crawler & Skeleton Ingestion (Stage 1)

- **Status:** Completed
- **Priority:** P1
- **Component:** Crawler / Ingestion Pipeline (Stage 1)
- **Execution Target:** Local machine (Host Linux cron / local task runner)
- **Spec Section:** [AntiAgenda Architecture Specification V3 - Section 1 & Section 3 (Stage 1)](../docs/AntiAgenda%20Architecture%20Specification%20V3.md#3-end-to-end-ingestion--processing-pipeline)
- **Dependencies:** [TICKET-002](file:///mnt/data/Workspaces/Projects/AntiAgenda/tickets/TICKET-002-asyncpg-db-client-and-connection-pool.md)
- **Assignee:** Backend Developer

---

## 1. Objective
Implement the Stage 1 crawler and sync engine to scrape the Reddit `r/respectthreads` master list / wiki. The crawler extracts verses, characters, versions, and source URLs, storing lightweight skeleton records in `verses`, `characters`, and `character_versions` alongside `raw_masterlist_data` (JSONB) without running LLM parsing or physics computation.

> [!IMPORTANT]
> **Local Execution Scope:** This cron job runs **strictly locally on the developer's machine** (e.g. via local Linux `crontab`, local systemd timer, or a manual local shell script). It does **not** require any cloud infrastructure, Lambda, or remote serverless runners. The local script connects directly to the Supabase Cloud PostgreSQL database to push the skeleton records.

---

## 2. Technical Requirements

### 2.1 Master List Source
- Target: `r/respectthreads` Wiki index / master list (e.g. Reddit Wiki API or public JSON endpoints `https://www.reddit.com/r/respectthreads/wiki/index.json` or sub-wiki pages).
- Fallback/Direct Scraper: Support crawling HTML/Markdown wiki tables or parsing cached master list JSON/dumps.
- Rate Limiting: Comply with Reddit API limits (proper `User-Agent`, exponential backoff, max requests per minute).

### 2.2 Slug Generation & Deduplication
- Generate consistent, URL-safe slugs for verses, characters, and versions:
  - Example: `Dragon Ball` -> `verse_slug: dragon-ball`
  - Example: `Son Goku` -> `character_slug: dragon-ball-son-goku`
  - Example: `Super Saiyan 4 (GT)` -> `version_slug: dragon-ball-son-goku-ssj4-gt`
- Ensure idempotent upserts: if a skeleton already exists, update `source_url` and merge `raw_masterlist_data`, but DO NOT overwrite existing `aggregated_stats` or `tier` if already computed.

### 2.3 Data Structure for `raw_masterlist_data`
Store raw metadata extracted from the master list:
```json
{
  "scraped_at": "2026-11-18T22:00:00Z",
  "reddit_author": "respect_thread_creator",
  "reddit_thread_id": "t3_xxxxxx",
  "reddit_title": "Respect Goku (Dragon Ball)",
  "raw_categories": ["Strength", "Speed", "Durability"],
  "external_links": ["https://imgur.com/..."],
  "raw_text_snippet": "..."
}
```

### 2.4 Local Host & Cron Execution Environment
- **Runtime:** Executes locally via Python (`uv run python -m src.backend.tasks.sync_skeletons`).
- **Configuration:** Reads credentials (`SUPABASE_DB_URL`, optional Reddit `USER_AGENT`) from the local `.env` file on the developer's computer.
- **Local Crontab Setup:** Provide a sample local Linux cron entry (e.g., monthly execution at 03:00 on the 1st of every month):
  ```bash
  # Run on the 1st of every month at 03:00 AM locally
  0 3 1 * * cd /mnt/data/Workspaces/Projects/AntiAgenda && uv run python -m src.backend.tasks.sync_skeletons >> /mnt/data/Workspaces/Projects/AntiAgenda/logs/sync_cron.log 2>&1
  ```
- **Local Runner Script:** Provide `scripts/run_local_sync.sh` with automatic directory resolution, virtual environment activation, log rotation, and exit code trapping.
- **Signal Handling:** Handle `SIGINT` / `SIGTERM` gracefully so local manual termination (`Ctrl+C`) completes in-flight batch transactions before exiting.

---

## 3. Scope of Work & Deliverables

1. `src/backend/crawler/reddit_client.py`: Client for fetching `r/respectthreads` wiki/listings with retry logic and rate limiting.
2. `src/backend/crawler/masterlist_parser.py`: Parser converting Reddit wiki markup/JSON into structured verse/character/version skeleton dictionaries.
3. `src/backend/crawler/slugify.py`: Deterministic slug generation utility.
4. `src/backend/tasks/sync_skeletons.py`: Standalone CLI executable (e.g. `python -m src.backend.tasks.sync_skeletons --limit 100 --dry-run`).
5. `scripts/run_local_sync.sh`: Helper script for local machine execution and cron registration.
6. Local crontab setup documentation in the ticket.

---

## 4. Acceptance Criteria
- [x] Crawler can parse at least 50 sample characters from `r/respectthreads` wiki without crashing. (Verified with 3,903 characters parsed from wiki/anime).
- [x] Local execution works directly from the local developer workstation without relying on any external cloud worker.
- [x] Idempotency: Running sync twice does not duplicate records in `verses`, `characters`, or `character_versions`.
- [x] Existing `aggregated_stats` are preserved and never wiped by skeleton re-syncing.
- [x] Slugs are collision-free and URL-friendly.
- [x] CLI supports `--dry-run` flag to print detected skeletons without touching the database.
- [x] Local cron script logs output cleanly to a designated local log path.
- [x] Master list URLs properly resolve canonical shortlinks (e.g. Gojo -> `https://redd.it/16qr5qe`).
- [x] Full thread content (14,000+ chars) and feat citation links are captured and committed into `raw_masterlist_data`.
- [x] Test results exportable to JSON files (`--output-json`).

