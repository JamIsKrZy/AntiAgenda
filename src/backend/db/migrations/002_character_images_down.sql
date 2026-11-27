ALTER TABLE character_versions
    DROP COLUMN IF EXISTS image_source_url,
    DROP COLUMN IF EXISTS image_url;

DELETE FROM schema_migrations WHERE migration_name = '002_character_images.sql';
