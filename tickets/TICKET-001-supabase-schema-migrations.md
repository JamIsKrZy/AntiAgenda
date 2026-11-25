# TICKET-001: Supabase PostgreSQL Schema, Extensions & Migration Scripts

- **Status:** Completed
- **Priority:** P0 (Blocker)
- **Component:** Database / Migrations
- **Spec Section:** [AntiAgenda Architecture Specification V3 - Section 2 (PostgreSQL Database Schema)](../docs/AntiAgenda%20Architecture%20Specification%20V3.md#2-postgresql-database-schema)
- **Assignee:** Backend Developer

---

## 1. Objective
Establish the relational database schema in Supabase PostgreSQL, enabling required extensions (`pg_trgm`, `uuid-ossp`), the unified 10-category enum `feat_category`, normalized tables (`verses`, `characters`, `character_versions`, `feats`), and GIN trigram indexes for high-speed fuzzy search. Provide migration scripts and automated setup tooling.

---

## 2. Technical Requirements

### 2.1 Schema Definition
1. **Extensions:**
   - `"pg_trgm"`: Enabled for fast trigram text matching.
   - `"uuid-ossp"`: Enabled for `uuid_generate_v4()` primary keys.
2. **Enum Type:**
   - `feat_category`:
     - `'Strength'`
     - `'Speed'`
     - `'Durability'`
     - `'Power_AP'`
     - `'Hax_Abilities'`
     - `'Combat_I2Q'`
     - `'Endurance_Stamina'`
     - `'Range'`
     - `'Agility_Mobility'`
     - `'Weaknesses_AntiFeats'`
3. **Tables:**
   - `verses`:
     - `id` (UUID PRIMARY KEY DEFAULT uuid_generate_v4())
     - `name` (VARCHAR(255) NOT NULL UNIQUE)
     - `slug` (VARCHAR(255) NOT NULL UNIQUE)
     - `created_at` (TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP)
   - `characters`:
     - `id` (UUID PRIMARY KEY DEFAULT uuid_generate_v4())
     - `verse_id` (UUID NOT NULL REFERENCES verses(id) ON DELETE CASCADE)
     - `name` (VARCHAR(255) NOT NULL)
     - `slug` (VARCHAR(255) NOT NULL UNIQUE)
     - `created_at` (TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP)
   - `character_versions`:
     - `id` (UUID PRIMARY KEY DEFAULT uuid_generate_v4())
     - `character_id` (UUID NOT NULL REFERENCES characters(id) ON DELETE CASCADE)
     - `version_name` (VARCHAR(255) NOT NULL)
     - `slug` (VARCHAR(255) NOT NULL UNIQUE)
     - `source_url` (TEXT NOT NULL)
     - `raw_masterlist_data` (JSONB DEFAULT '{}'::jsonb)
     - `tier` (VARCHAR(50))
     - `aggregated_stats` (JSONB DEFAULT '{}'::jsonb)
     - `created_at` (TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP)
   - `feats`:
     - `id` (UUID PRIMARY KEY DEFAULT uuid_generate_v4())
     - `version_id` (UUID NOT NULL REFERENCES character_versions(id) ON DELETE CASCADE)
     - `category` (feat_category NOT NULL)
     - `title` (VARCHAR(255) NOT NULL)
     - `raw_proof` (TEXT NOT NULL)
     - `min_joules` (NUMERIC)
     - `min_speed_ms` (NUMERIC)
     - `min_range_m` (NUMERIC)
     - `metadata` (JSONB DEFAULT '{}'::jsonb)
     - `created_at` (TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP)
4. **Indexes:**
   - GIN trigram index on `characters.slug`: `idx_characters_slug_trgm USING gin (slug gin_trgm_ops)`
   - GIN trigram index on `character_versions.slug`: `idx_character_versions_slug_trgm USING gin (slug gin_trgm_ops)`
   - Foreign key indexes on `characters.verse_id`, `character_versions.character_id`, and `feats.version_id`.

---

## 3. Scope of Work & Deliverables

1. Create SQL migration file: `src/backend/db/migrations/001_initial_schema.sql` containing idempotent DDL (`CREATE TABLE IF NOT EXISTS`, etc.).
2. Create SQL rollback/teardown file: `src/backend/db/migrations/001_initial_schema_down.sql`.
3. Create migration runner script: `src/backend/db/migrate.py` that can connect to `SUPABASE_DB_URL` and execute migration files in sequential order.
4. Add `.env.example` documenting `SUPABASE_DB_URL`.

---

## 4. Acceptance Criteria
- [x] Running `python -m src.backend.db.migrate` against a clean Postgres instance successfully executes without errors.
- [x] Executing migration multiple times is idempotent or tracks applied migrations in a `schema_migrations` table.
- [x] All 4 tables, the enum type, and the GIN indexes are created with correct constraints and defaults.
- [x] Cascading deletes are tested: deleting a verse deletes characters, versions, and feats.
- [x] Trigram search query `SELECT * FROM characters WHERE slug % 'goku'` works without syntax error.
