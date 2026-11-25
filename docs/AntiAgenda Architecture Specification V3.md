# **AntiAgenda Architecture Specification V3**

This document provides the complete, production-grade architectural specification for the **AntiAgenda Powerscaling Engine**. The system is designed for high-throughput relational context lookup, structured JSONB aggregation, deterministic Python physics evaluation, and AntiAgenda context assembly aimed at neutralizing biased or circular reasoning.

---

# **1\. System Overview**

The AntiAgenda Powerscaling Engine operates zero vector databases and zero RAG pipelines. It is built as a **Streamlit-Native** single-process application connecting directly to a pre-populated relational Supabase Cloud PostgreSQL engine via `asyncpg`.

The pipeline uses a **hybrid on-demand enrichment model**:

* **Monthly Skeleton Sync (Cron):** A scheduled background job crawls the `r/respectthreads` master list to insert or update lightweight database skeletons (`verses`, `characters`, `character_versions`), populating `source_url` and `raw_masterlist_data` (JSONB) without running LLM parsing or heavy math.  
* **On-Demand User-Triggered Ingestion:** When a user inputs or requests a character version for the first time, the system fetches the stored `raw_masterlist_data`, sends it to the LLM to extract structured feats and stats, computes quantitative metrics, derives the tier, and saves the computed feats and `aggregated_stats` back to Supabase. Subsequent requests are instant relational reads.

---

# **2\. PostgreSQL Database Schema**

Below is the complete relational schema written in standard ANSI/PostgreSQL DDL, utilizing the `pg_trgm` extension for fuzzy text matching, quantitative physics columns, and qualitative JSONB metadata. Extensions are enabled via the Supabase Dashboard SQL Editor or Supabase migrations on Supabase Cloud PostgreSQL.

```sql
-- Enable trigram extension for fuzzy text search
CREATE EXTENSION IF NOT EXISTS "pg_trgm";
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Enum type for 10 unified powerscaling feat categories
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

-- Verses / Universes
CREATE TABLE verses (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL UNIQUE,
    slug VARCHAR(255) NOT NULL UNIQUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Base Characters
CREATE TABLE characters (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    verse_id UUID NOT NULL REFERENCES verses(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    slug VARCHAR(255) NOT NULL UNIQUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Character Versions / Forms with Raw Master List Lineage (Skeletons populated monthly)
CREATE TABLE character_versions (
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

-- Unified 10-Category Feats Table (Populated on-demand when requested by user)
CREATE TABLE feats (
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

-- Trigram index for ultra-fast fuzzy character & feat search
CREATE INDEX idx_characters_slug_trgm ON characters USING gin (slug gin_trgm_ops);
CREATE INDEX idx_character_versions_slug_trgm ON character_versions USING gin (slug gin_trgm_ops);
```

---

# **3\. End-to-End Ingestion & Processing Pipeline**

| Stage | Component | Execution Timing | Processing Strategy | Output Target |
| :---- | :---- | :---- | :---- | :---- |
| **Stage 1** | Master List Skeleton Sync | Monthly (Background Cron) | Crawls `r/respectthreads` master list and commits skeleton records with raw masterlist data. | `verses`, `characters`, `character_versions` (skeletons) |
| **Stage 2** | On-Demand LLM Parser | Runtime (First User Request) | Sends `raw_masterlist_data` to LLM to extract structured 10-category feats and quantitative/qualitative metadata. | Formatted Feats & Stats |
| **Stage 3** | Deterministic Physics Engine | Runtime (First User Request) | Computes numerical physics values (`min_joules`, `min_speed_ms`, `min_range_m`) and derives character tier. | Quantitative Metrics & Tier |
| **Stage 4** | JSONB Aggregator & Commit | Runtime (First User Request) | Compiles stats into `aggregated_stats` JSONB and commits feats to Supabase for instant future lookups. | Supabase Cloud PostgreSQL |

---

# **4\. Runtime Request Workflow**

```
[ User Inputs Character ] 
               │
               ▼
[ Check Postgres for Computed aggregated_stats ]
       ├── [ Found ] ──► [ Instant Relational Render (<15ms) ]
       └── [ Not Found ] ──► [ Pull raw_masterlist_data ──► LLM Feat Formatting ──► Compute Stats & Tier ──► Commit to DB ──► Render ]
```

---

# **5\. Streamlit-Native Application & Data Layer**

AntiAgenda utilizes a streamlined, single-process **Streamlit-Native** architecture. The Streamlit frontend connects directly to Supabase Cloud PostgreSQL via `asyncpg` to check for pre-computed stats or trigger on-demand LLM parsing upon initial character request.

```py
import streamlit as st
import asyncio
import asyncpg
import os

DATABASE_URL = os.getenv("SUPABASE_DB_URL")

async def get_or_process_character(slug: str):
    conn = await asyncpg.connect(DATABASE_URL)
    try:
        # Check if aggregated stats already exist
        query = "SELECT id, version_name, tier, aggregated_stats, raw_masterlist_data FROM character_versions WHERE slug = $1"
        row = await conn.fetchrow(query, slug)
        
        if not row:
            return None
            
        data = dict(row)
        # If stats are empty, trigger on-demand LLM parsing using raw_masterlist_data
        if not data.get("aggregated_stats"):
            # TODO: Invoke LLM parser and physics engine on raw_masterlist_data, 
            # update character_versions (tier, aggregated_stats), and insert into feats table.
            pass
            
        return data
    finally:
        await conn.close()

st.title("AntiAgenda Powerscaling Engine")
slug = st.text_input("Enter Character Version Slug:")

if slug:
    profile = asyncio.run(get_or_process_character(slug))
    if profile:
        st.subheader(f"{profile['version_name']} - Tier: {profile['tier']}")
        st.json(profile['aggregated_stats'])
    else:
        st.error("Character version skeleton not found in catalog.")
```

---

# **6\. The AntiAgenda Prompt Assembly**

To prevent biased or circular reasoning, the engine constructs a strict system context by directly injecting the pre-computed 10-point stat matrix and verified feat receipts from Supabase Cloud PostgreSQL.

```
SYSTEM INSTRUCTIONS: POWERSCALING EVALUATION ENGINE (ANTI-AGENDA PROTOCOL)

You are an objective, mathematical, and logic-bound Powerscaling Analyzer. Your task is to evaluate a matchup between two entity versions using ONLY the provided structured 10-point stat matrix and verified feat receipts.

CRITICAL RULES (ANTI-AGENDA PROTOCOL):
1. QUANTITATIVE OVERRIDE: Physical metrics (min_joules, min_speed_ms, min_range_m) take strict precedence over narrative statements.
2. HYPERBOLE STRIPPING: Ignore unverified narrative claims unless supported by quantitative proof in the feat receipts.
3. WEAKNESS & ANTI-FEAT INTEGRATION: Anti-feats and explicit weaknesses from the stat matrix MUST be factored in.
4. 10-CATEGORY MATRIX STRICTNESS: Compare candidates strictly across Strength, Speed, Durability, AP, Hax, Combat IQ, Endurance, Range, Mobility, and Weaknesses.

STRUCTURED STAT MATRIX & FEAT RECEIPTS:
Attacker Version Data:
[Injected Pre-Computed JSONB]

Defender Version Data:
[Injected Pre-Computed JSONB]

EVALUATION TASK:
Compare the two stat matrices point-by-point. Produce a structured result containing the victor, difficulty rating, and objective reasoning backed by the quantitative and qualitative receipts.
```

