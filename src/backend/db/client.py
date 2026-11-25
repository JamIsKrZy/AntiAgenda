"""AntiAgenda Database Connection Client & Pool Manager

Maintains a singleton asyncpg connection pool connected to Supabase Cloud PostgreSQL.
Provides safe connection lifecycle management for both asynchronous pipelines
and Streamlit worker threads.
"""

import asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator, Optional

import asyncpg
from dotenv import load_dotenv

# Load .env file from repository root
ROOT_DIR = Path(__file__).resolve().parents[3]
load_dotenv(dotenv_path=ROOT_DIR / ".env")

# Global singleton connection pool
_pool: Optional[asyncpg.Pool] = None
_pool_lock = asyncio.Lock()


def get_database_url() -> str:
    """Retrieve Supabase connection string from environment variables."""
    url = os.getenv("SUPABASE_DB_URL") or os.getenv("DATABASE_URL")
    if not url:
        raise ValueError(
            "Database connection URL not found. Please set SUPABASE_DB_URL in your .env file."
        )
    return url


async def get_db_pool() -> asyncpg.Pool:
    """Acquire or initialize the global asyncpg connection pool.

    Pool configuration is tuned for low-latency relational lookup (<15ms)
    and robust concurrency.
    """
    global _pool
    if _pool is not None and not _pool._closed:
        return _pool

    async with _pool_lock:
        if _pool is not None and not _pool._closed:
            return _pool

        database_url = get_database_url()
        min_size = int(os.getenv("DB_POOL_MIN_SIZE", "2"))
        max_size = int(os.getenv("DB_POOL_MAX_SIZE", "10"))
        timeout = float(os.getenv("DB_POOL_TIMEOUT", "10.0"))
        command_timeout = float(os.getenv("DB_COMMAND_TIMEOUT", "5.0"))

        _pool = await asyncpg.create_pool(
            dsn=database_url,
            min_size=min_size,
            max_size=max_size,
            timeout=timeout,
            command_timeout=command_timeout,
        )
        return _pool


async def close_db_pool() -> None:
    """Gracefully terminate all connections in the pool."""
    global _pool
    async with _pool_lock:
        if _pool is not None and not _pool._closed:
            await _pool.close()
            _pool = None


@asynccontextmanager
async def get_db_connection() -> AsyncIterator[asyncpg.Connection]:
    """Context manager to acquire and automatically return a connection from the pool.

    Usage:
        async with get_db_connection() as conn:
            row = await conn.fetchrow("SELECT 1;")
    """
    pool = await get_db_pool()
    async with pool.acquire() as connection:
        yield connection


async def check_database_health() -> bool:
    """Verify database connectivity with a ping query."""
    try:
        async with get_db_connection() as conn:
            result = await conn.fetchval("SELECT 1;")
            return result == 1
    except Exception:
        return False
