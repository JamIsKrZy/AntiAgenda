"""Integration Tests for Relational Lookup Latency Benchmarking (TICKET-009).

Acceptance Criterion 4:
"Latency benchmark verifies sub-15ms relational reads on warmed asyncpg pool."
"""

import pytest

from tests.benchmarks.benchmark_latency import benchmark_precomputed_lookup


@pytest.mark.asyncio
async def test_relational_lookup_latency_sub_15ms():
    """Verify 95th percentile latency of get_or_process_character on pre-computed profile is < 15ms."""
    stats = await benchmark_precomputed_lookup(
        slug="dragon-ball-son-goku-base",
        iterations=100,
        warmup_count=5,
        live_db=False,
    )

    assert stats["count"] == 100
    assert stats["p95_ms"] < 15.0, f"P95 latency ({stats['p95_ms']:.3f}ms) exceeded 15.0ms threshold!"
    assert stats["p50_ms"] < 15.0
