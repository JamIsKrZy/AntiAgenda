-- =============================================================================
-- Migration 001: Initial Powerscaling Engine Relational Schema
-- Architecture Specification V3 - Production ANSI/PostgreSQL DDL
-- =============================================================================

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "pg_trgm";
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Schema migration history tracking table
CREATE TABLE IF NOT EXISTS schema_migrations (
    id SERIAL PRIMARY KEY,
    migration_name VARCHAR(255) NOT NULL UNIQUE,
    applied_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Enum type for 10 unified powerscaling feat categories
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'feat_category') THEN
        CREATE TYPE feat_category AS ENUM (
            'Strength',
            'Speed',
            'Durability',
            'Power_AP',
            'Hax_Abilities',
            'Combat_I2Q',
            'Endurance_Stamina',
            'Range',
            'Agility_Mobility',
            'Weaknesses_AntiFeats'
        );
    END IF;
END$$;

-- 1. Verses / Universes
CREATE TABLE IF NOT EXISTS verses (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL UNIQUE,
    slug VARCHAR(255) NOT NULL UNIQUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 2. Base Characters
CREATE TABLE IF NOT EXISTS characters (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    verse_id UUID NOT NULL REFERENCES verses(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    slug VARCHAR(255) NOT NULL UNIQUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 3. Character Versions / Forms with Raw Master List Lineage (Skeletons populated monthly)
CREATE TABLE IF NOT EXISTS character_versions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    character_id UUID NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
    version_name VARCHAR(255) NOT NULL,
    slug VARCHAR(255) NOT NULL UNIQUE,
    source_url TEXT NOT NULL,
    raw_masterlist_data JSONB DEFAULT '{}'::jsonb,
    tier VARCHAR(50),
    aggregated_stats JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 4. Unified 10-Category Feats Table (Populated on-demand when requested by user)
CREATE TABLE IF NOT EXISTS feats (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    version_id UUID NOT NULL REFERENCES character_versions(id) ON DELETE CASCADE,
    category feat_category NOT NULL,
    title VARCHAR(255) NOT NULL,
    raw_proof TEXT NOT NULL,
    min_joules NUMERIC,
    min_speed_ms NUMERIC,
    min_range_m NUMERIC,
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Trigram index for ultra-fast fuzzy character & version search
CREATE INDEX IF NOT EXISTS idx_characters_slug_trgm ON characters USING gin (slug gin_trgm_ops);
CREATE INDEX IF NOT EXISTS idx_character_versions_slug_trgm ON character_versions USING gin (slug gin_trgm_ops);

-- Relational foreign key and lookup indexes for sub-15ms relational reads
CREATE INDEX IF NOT EXISTS idx_characters_verse_id ON characters(verse_id);
CREATE INDEX IF NOT EXISTS idx_character_versions_character_id ON character_versions(character_id);
CREATE INDEX IF NOT EXISTS idx_feats_version_id ON feats(version_id);
CREATE INDEX IF NOT EXISTS idx_feats_category ON feats(category);
CREATE INDEX IF NOT EXISTS idx_feats_min_joules ON feats(version_id, min_joules DESC NULLS LAST);
CREATE INDEX IF NOT EXISTS idx_feats_min_speed_ms ON feats(version_id, min_speed_ms DESC NULLS LAST);
