# TICKET-006: JSONB Aggregator & Atomic Commit Pipeline (Stage 4)

- **Status:** Completed
- **Priority:** P0 (Core Pipeline)
- **Component:** Pipeline / Aggregator (Stage 4)
- **Spec Section:** [AntiAgenda Architecture Specification V3 - Section 3 (Stage 4) & Section 4](../docs/AntiAgenda%20Architecture%20Specification%20V3.md#3-end-to-end-ingestion--processing-pipeline)
- **Dependencies:** [TICKET-002](file:///mnt/data/Workspaces/Projects/AntiAgenda/tickets/TICKET-002-asyncpg-db-client-and-connection-pool.md), [TICKET-004](file:///mnt/data/Workspaces/Projects/AntiAgenda/tickets/TICKET-004-llm-feat-parser-extractor.md), [TICKET-005](file:///mnt/data/Workspaces/Projects/AntiAgenda/tickets/TICKET-005-deterministic-physics-engine-and-tiers.md)
- **Assignee:** Backend Developer

---

## 1. Objective
Orchestrate the end-to-end on-demand enrichment pipeline (Stages 2 -> 3 -> 4). When an un-enriched character version is requested, this service extracts feats via LLM, applies the physics engine to calculate metrics and tier, formats the 10-point stat matrix into `aggregated_stats` JSONB, and atomically commits the feats and stats to Supabase Cloud PostgreSQL.

---

## 2. Technical Requirements

### 2.1 Aggregated Stats JSONB Schema
The `aggregated_stats` column in `character_versions` must store a compact, queryable JSON structure containing both the high-level summary and the peak "best feats" receipts:
```json
{
  "version_name": "Thor (Post-Crisis / Classic)",
  "tier": "Tier 4-B (Solar System)",
  "summary": "Asgardian God of Thunder wielding the enchanted hammer Mjolnir. Possesses godly physical endurance, solar-system level attack potency via divine lightning, and MFTL flight, but relies heavily on Mjolnir for multidimensional travel and long-range propulsion.",
  "metrics": {
    "peak_joules": 1.0e44,
    "peak_joules_descriptor": "Solar System Level",
    "peak_reaction_speed_ms": 299792458.0,
    "peak_reaction_speed_descriptor": "Speed of Light (1.0 c)",
    "peak_travel_speed_ms": 2.99e10,
    "peak_travel_speed_descriptor": "100x FTL (MFTL)",
    "peak_speed_ms": 2.99e10,
    "peak_speed_descriptor": "100x FTL (MFTL)",
    "peak_range_m": 1.5e11,
    "peak_range_descriptor": "Interplanetary"
  },
  "best_feats_summary": [
    {
      "category": "Power_AP",
      "title": "Godblast against Exitar the Executioner",
      "metric": "1.0e44 Joules (Solar System Level)",
      "receipt": "Godblast channeled through Mjolnir cracked the armor of a 20,000-foot Celestial and shattered surrounding cosmic debris."
    },
    {
      "category": "Speed",
      "title": "Interstellar Flight with Mjolnir",
      "metric": "2.99e10 m/s (100x FTL)",
      "receipt": "Flew from the core of the Sun back to Earth in seconds while tracking hyperspace signatures."
    },
    {
      "category": "Durability",
      "title": "Survived the Heart of the Sun",
      "metric": "1.5e38 Joules",
      "receipt": "Wrestled inside the thermonuclear gravitational core of a star without incinerating."
    },
    {
      "category": "Hax_Abilities",
      "title": "Dimensional Vortex and Energy Absorption",
      "metric": "Passive Godly Physiology & Active Mjolnir Redirection",
      "receipt": "Spun Mjolnir to absorb and redirect the energy of a null-bomb back into subspace."
    },
    {
      "category": "Weaknesses_AntiFeats",
      "title": "Mjolnir Separation Vulnerability",
      "metric": "Vulnerability",
      "receipt": "When separated from Mjolnir, flight speed reverts to standard Asgardian leap and reaction speed drops by several orders of magnitude."
    }
  ],
  "equipment": [
    {
      "name": "Mjolnir",
      "type": "Weapon / Divine Artifact",
      "is_standard": true,
      "can_be_disarmed": true,
      "description": "Enchanted Uru hammer granting energy manipulation, weather control, and flight",
      "grants": ["Lightning projection", "FTL flight", "Dimensional portal generation"]
    }
  ],
  "stat_matrix_10": {
    "Strength": { "rating": "Multi-Planet", "highlight": "Shifted the Midgard Serpent", "verified_feat_count": 5 },
    "Speed": { "rating": "MFTL", "highlight": "Flew across solar systems with Mjolnir", "verified_feat_count": 6 },
    "Durability": { "rating": "Star Level", "highlight": "Tanked the gravitational and thermal core of the Sun", "verified_feat_count": 4 },
    "Power_AP": { "rating": "Solar System", "highlight": "Godblast shattered planetary bodies", "verified_feat_count": 8 },
    "Hax_Abilities": {
      "abilities": [
        {
          "name": "Godblast",
          "activation_type": "Active",
          "activation_speed": "Requires channeling time & Mjolnir focus (~1.5 seconds)",
          "durability_bypass": false,
          "range_limit": "Interplanetary",
          "is_equipment_dependent": true
        },
        {
          "name": "Godly Physiology",
          "activation_type": "Passive",
          "activation_speed": "Passive / Instantaneous",
          "durability_bypass": false,
          "range_limit": "Self",
          "is_equipment_dependent": false,
          "resistances": ["Disease immunity", "Vacuum survival", "Radiation resistance"]
        }
      ],
      "hax_tier": "Medium"
    },
    "Combat_I2Q": { "rating": "Master", "highlight": "Thousands of years of Asgardian warfare", "verified_feat_count": 3 },
    "Endurance_Stamina": { "rating": "Godly", "highlight": "Fought Frost Giant armies for continuous months without rest", "verified_feat_count": 3 },
    "Range": { "rating": "Interplanetary", "highlight": "Lightning and thrown hammer traverse star systems", "verified_feat_count": 2 },
    "Agility_Mobility": { "rating": "High", "highlight": "Hammer-propelled spatial flight and vortex dodging", "verified_feat_count": 3 },
    "Weaknesses_AntiFeats": {
      "vulnerabilities": [
        "Loses FTL flight and dimensional portal generation if disarmed of Mjolnir",
        "Combat reaction speed without hammer propulsion is significantly lower than travel speed"
      ],
      "count": 2
    }
  },
  "metadata": {
    "feat_count": 34,
    "enriched_at": "2026-11-18T23:10:00Z",
    "engine_version": "v3"
  }
}
```

### 2.2 Concurrency & Atomic Transaction
- Race condition prevention: When multiple users request the same version slug concurrently:
  - Use `SELECT ... FOR UPDATE` or Postgres advisory locks (`pg_try_advisory_xact_lock`) on the `version_id`.
  - Double-check if `aggregated_stats` was populated while acquiring the lock; if so, skip re-computation and return immediately.
- Atomic commit:
  - Within a single transaction:
    1. Insert rows into `feats` (`version_id`, `category`, `title`, `raw_proof`, `min_joules`, `min_speed_ms`, `min_range_m`, `metadata`).
       - `metadata` JSONB stores feat metadata along with standardized scale fields: `{"energy_scale": ..., "speed_scale": ..., "range_scale": ..., "raw_energy_statement": ..., "raw_speed_statement": ..., "raw_range_statement": ..., "activation_type": ..., "activation_speed": ..., "durability_bypass": ..., "is_equipment": ...}`.
    2. Update `character_versions` setting `tier = $1` and `aggregated_stats = $2`.
    3. Commit transaction.
  - If any failure occurs, rollback cleanly without leaving orphaned feats.

---

## 3. Scope of Work & Deliverables
1. `src/backend/pipeline/aggregator.py`: Compiles extracted feats and physics outputs into the `aggregated_stats` JSON structure.
2. `src/backend/pipeline/enrichment.py`: Orchestrator function:
   ```python
   async def enrich_character_version(version_id: UUID, raw_masterlist_data: dict, source_url: str) -> dict: ...
   ```
3. Transaction handling with rollback and retry logic in `src/backend/db/repository.py`.

---

## 4. Acceptance Criteria
- [x] Successfully processes a sample raw skeleton into full feats and `aggregated_stats`.
- [x] `aggregated_stats` correctly embeds the `equipment` inventory and detailed `Hax_Abilities` entries with `activation_type` and `activation_speed`.
- [x] Database commit is strictly atomic; partial failures never leave orphaned feats.
- [x] Concurrent requests for the same unparsed character version do not trigger duplicate LLM runs or duplicate feat inserts.
- [x] Once committed, subsequent reads take <15ms directly from `character_versions`.
