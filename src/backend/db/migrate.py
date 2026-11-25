#!/usr/bin/env python3
"""AntiAgenda Database Migration Runner

Applies SQL migrations sequentially from src/backend/db/migrations/
against Supabase Cloud PostgreSQL using asyncpg.

Usage:
    uv run python -m src.backend.db.migrate           # Apply all pending migrations
    uv run python -m src.backend.db.migrate --status  # View applied / pending status
    uv run python -m src.backend.db.migrate --rollback# Roll back latest migration
"""

import argparse
import asyncio
import os
import sys
from pathlib import Path
from typing import List, Tuple

import asyncpg
from dotenv import load_dotenv

# Load .env file from project root
ROOT_DIR = Path(__file__).resolve().parents[3]
ENV_FILE = ROOT_DIR / ".env"
load_dotenv(dotenv_path=ENV_FILE)

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"


def get_database_url() -> str:
    url = os.getenv("SUPABASE_DB_URL")
    if not url or "your-project-ref" in url or "your_password" in url:
        print("\n❌ Error: SUPABASE_DB_URL is not configured or contains placeholder values.")
        print(f"👉 Please create or edit '{ENV_FILE}' with your actual Supabase database connection string.")
        print("   Reference: .env.example\n")
        sys.exit(1)
    return url


async def get_connection() -> asyncpg.Connection:
    db_url = get_database_url()
    try:
        return await asyncpg.connect(db_url, timeout=10)
    except Exception as exc:
        print(f"\n❌ Failed to connect to database at {db_url.split('@')[-1] if '@' in db_url else 'specified URL'}")
        print(f"   Reason: {exc}\n")
        sys.exit(1)


async def ensure_migrations_table(conn: asyncpg.Connection) -> None:
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS schema_migrations (
            id SERIAL PRIMARY KEY,
            migration_name VARCHAR(255) NOT NULL UNIQUE,
            applied_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
        );
    """)


async def get_applied_migrations(conn: asyncpg.Connection) -> List[str]:
    await ensure_migrations_table(conn)
    rows = await conn.fetch("SELECT migration_name FROM schema_migrations ORDER BY id ASC;")
    return [row["migration_name"] for row in rows]


def get_available_migrations() -> List[Path]:
    if not MIGRATIONS_DIR.exists():
        return []
    # Only pick .sql files that do NOT end in _down.sql
    files = [
        f for f in sorted(MIGRATIONS_DIR.glob("*.sql"))
        if not f.name.endswith("_down.sql")
    ]
    return files


async def show_status() -> None:
    conn = await get_connection()
    try:
        applied = set(await get_applied_migrations(conn))
        available = get_available_migrations()

        print("\n=== AntiAgenda Database Migration Status ===")
        print(f"Migrations Directory: {MIGRATIONS_DIR}\n")

        if not available:
            print("No migration files found.")
            return

        for migration_file in available:
            status = "✅ Applied" if migration_file.name in applied else "⏳ Pending"
            print(f"  [{status}] {migration_file.name}")
        print()
    finally:
        await conn.close()


async def apply_migrations(dry_run: bool = False) -> None:
    conn = await get_connection()
    try:
        applied = set(await get_applied_migrations(conn))
        available = get_available_migrations()
        pending = [f for f in available if f.name not in applied]

        if not pending:
            print("\n✨ Database is up to date. No pending migrations.\n")
            return

        print(f"\nFound {len(pending)} pending migration(s):")
        for f in pending:
            print(f"  • {f.name}")

        if dry_run:
            print("\n[Dry Run] No changes were committed.\n")
            return

        for migration_file in pending:
            sql_content = migration_file.read_text(encoding="utf-8")
            print(f"\n🚀 Applying {migration_file.name}...")

            async with conn.transaction():
                await conn.execute(sql_content)
                await conn.execute(
                    "INSERT INTO schema_migrations (migration_name) VALUES ($1);",
                    migration_file.name
                )
            print(f"✅ Successfully applied {migration_file.name}")

        print("\n🎉 All pending migrations applied successfully!\n")
    finally:
        await conn.close()


async def rollback_latest(dry_run: bool = False) -> None:
    conn = await get_connection()
    try:
        applied = await get_applied_migrations(conn)
        if not applied:
            print("\n⚠️ No migrations have been applied to roll back.\n")
            return

        latest_name = applied[-1]
        down_name = latest_name.replace(".sql", "_down.sql")
        down_file = MIGRATIONS_DIR / down_name

        if not down_file.exists():
            print(f"\n❌ Rollback file '{down_name}' does not exist in {MIGRATIONS_DIR}.\n")
            sys.exit(1)

        print(f"\n⏪ Rolling back migration: {latest_name} using {down_name}...")

        if dry_run:
            print("\n[Dry Run] No changes were committed.\n")
            return

        sql_content = down_file.read_text(encoding="utf-8")
        async with conn.transaction():
            await conn.execute(sql_content)
            await conn.execute(
                "DELETE FROM schema_migrations WHERE migration_name = $1;",
                latest_name
            )
        print(f"✅ Successfully rolled back {latest_name}\n")
    finally:
        await conn.close()


def main():
    parser = argparse.ArgumentParser(description="AntiAgenda Database Migration Runner")
    parser.add_argument("--status", action="store_true", help="Show migration status")
    parser.add_argument("--rollback", action="store_true", help="Roll back the latest applied migration")
    parser.add_argument("--dry-run", action="store_true", help="Preview migrations without applying them")

    args = parser.parse_args()

    if args.status:
        asyncio.run(show_status())
    elif args.rollback:
        asyncio.run(rollback_latest(dry_run=args.dry_run))
    else:
        asyncio.run(apply_migrations(dry_run=args.dry_run))


if __name__ == "__main__":
    main()
