"""PostgreSQL helpers (asyncpg).

Mirrors golang-commons/database: DSN building, pool creation, health check.
"""

import asyncpg


def build_dsn(host: str, port: int, user: str, password: str, name: str, sslmode: str = "disable") -> str:
    """Build a PostgreSQL DSN (asyncpg accepts sslmode in the query string)."""
    return f"postgresql://{user}:{password}@{host}:{port}/{name}?sslmode={sslmode}"


async def create_pool(dsn: str, min_size: int = 1, max_size: int = 10) -> asyncpg.Pool:
    """Create a connection pool and verify connectivity."""
    pool = await asyncpg.create_pool(dsn=dsn, min_size=min_size, max_size=max_size)
    async with pool.acquire() as conn:
        await conn.fetchval("SELECT 1")
    return pool


async def health_check(pool: asyncpg.Pool) -> None:
    """Raise if the database is not reachable (readiness probe)."""
    async with pool.acquire() as conn:
        await conn.fetchval("SELECT 1")
