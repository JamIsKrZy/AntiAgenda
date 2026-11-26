# TICKET-009: Test Suite, Mock Fixtures & Performance Benchmark

- **Status:** Completed
- **Priority:** P1
- **Component:** Testing / Benchmarking / Quality Assurance
- **Spec Section:** [AntiAgenda Architecture Specification V3 - Section 4 (Runtime Request Workflow)](../docs/AntiAgenda%20Architecture%20Specification%20V3.md#4-runtime-request-workflow)
- **Dependencies:** [TICKET-001](file:///mnt/data/Workspaces/Projects/AntiAgenda/tickets/TICKET-001-supabase-schema-migrations.md) to [TICKET-008](file:///mnt/data/Workspaces/Projects/AntiAgenda/tickets/TICKET-008-backend-service-facade-and-fuzzy-search.md)
- **Assignee:** Backend Developer

---

## 1. Objective
Establish an automated test suite (`pytest` + `pytest-asyncio`), realistic mock fixtures representing sample respect threads, and a latency benchmarking script to ensure database queries and relational renders meet the <15ms requirement specified in Architecture Spec Section 4.

---

## 2. Technical Requirements

### 2.1 Test Suite Organization (`tests/`)
```
tests/
├── conftest.py                   # Pytest fixtures, mock DB pool, test env vars
├── fixtures/
│   ├── sample_masterlist.json   # Sample r/respectthreads scraped skeletons
│   ├── goku_ssj4_thread.md      # Sample markdown respect thread
│   └── superman_postcrisis.md   # Sample markdown respect thread
├── unit/
│   ├── test_slugify.py          # URL-safe slug generator tests
│   ├── test_physics.py          # Deterministic joules, speed, range tests
│   ├── test_tiers.py            # Tier classification tests
│   └── test_prompt_assembly.py  # AntiAgenda prompt builder tests
└── integration/
    ├── test_db_repository.py    # Asyncpg query & transaction tests
    ├── test_enrichment_flow.py  # Stage 2 -> 3 -> 4 pipeline test with mocked LLM
    └── test_latency_bench.py    # Latency benchmark for relational lookups
```

### 2.2 Performance Benchmark Criteria
- Relational lookup latency:
  - Benchmark `get_or_process_character` on pre-computed character versions.
  - Measure over 100 consecutive queries with connection pool warm.
  - Validate 95th percentile ($P_{95}$) is under 15ms.

### 2.3 Dependencies & Config
- Add development dependencies to `pyproject.toml`:
  - `pytest>=8.0.0`
  - `pytest-asyncio>=0.23.0`
  - `pytest-cov>=4.1.0`

---

## 3. Scope of Work & Deliverables
1. `tests/` directory with test cases covering unit logic, integration flows, and edge cases.
2. `tests/fixtures/`: Realistic test fixtures for testing without network/API costs.
3. `tests/benchmarks/benchmark_latency.py`: Script outputting p50, p95, p99 latency figures.

---

## 4. Acceptance Criteria
- [x] Running `pytest tests/unit` passes with 100% success.
- [x] Physics engine tests verify exact conversion constants for energy and velocity.
- [x] Mocked enrichment integration tests verify complete roundtrip without calling external paid APIs.
- [x] Latency benchmark verifies sub-15ms relational reads on warmed asyncpg pool.
