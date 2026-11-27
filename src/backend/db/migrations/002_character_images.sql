ALTER TABLE character_versions
    ADD COLUMN IF NOT EXISTS image_url TEXT,
    ADD COLUMN IF NOT EXISTS image_source_url TEXT;
