-- =============================================================================
-- Migration 001 Teardown / Rollback
-- Drops all tables, indexes, and types created in 001_initial_schema.sql
-- =============================================================================

DROP INDEX IF EXISTS idx_feats_min_speed_ms;
DROP INDEX IF EXISTS idx_feats_min_joules;
DROP INDEX IF EXISTS idx_feats_category;
DROP INDEX IF EXISTS idx_feats_version_id;
DROP INDEX IF EXISTS idx_character_versions_character_id;
DROP INDEX IF EXISTS idx_characters_verse_id;
DROP INDEX IF EXISTS idx_character_versions_slug_trgm;
DROP INDEX IF EXISTS idx_characters_slug_trgm;

DROP TABLE IF EXISTS feats CASCADE;
DROP TABLE IF EXISTS character_versions CASCADE;
DROP TABLE IF EXISTS characters CASCADE;
DROP TABLE IF EXISTS verses CASCADE;

DROP TYPE IF EXISTS feat_category CASCADE;

DELETE FROM schema_migrations WHERE migration_name = '001_initial_schema.sql';
