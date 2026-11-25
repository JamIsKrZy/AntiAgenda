# TICKET-007: AntiAgenda Prompt Assembly & Battle Evaluation Engine

- **Status:** Completed
- **Priority:** P0 (Core Feature)
- **Component:** Prompt Assembly / Evaluation Engine
- **Spec Section:** [AntiAgenda Architecture Specification V3 - Section 6 (The AntiAgenda Prompt Assembly)](../docs/AntiAgenda%20Architecture%20Specification%20V3.md#6-the-antiagenda-prompt-assembly)
- **Dependencies:** [TICKET-006](file:///mnt/data/Workspaces/Projects/AntiAgenda/tickets/TICKET-006-jsonb-aggregator-and-commit-pipeline.md)
- **Assignee:** Backend Developer

---

## 1. Objective
Implement the AntiAgenda Prompt Assembly and matchup evaluation service. The engine constructs a strict, bias-neutralizing prompt embedding the pre-computed 10-point stat matrices and verified feat receipts from PostgreSQL for two competing characters, submits the prompt to the LLM, and parses a structured, objective battle adjudication.

---

## 2. Technical Requirements

### 2.1 The AntiAgenda Protocol Prompt (`src/backend/evaluator/prompts.py`)
The system prompt must enforce the 4 Anti-Agenda Protocol rules verbatim as specified in Architecture Spec Section 6, with explicit evaluation logic for speedblitzes, activation speed, and equipment:
1. **QUANTITATIVE OVERRIDE:** Physical metrics (`min_joules`, `min_speed_ms`, `min_range_m`) take strict precedence over narrative statements.
   - **1.1 Speedblitz & Activation Speed Protocol:** When Candidate A has a decisive combat speed advantage over Candidate B (e.g. $\ge 10\times$ `min_speed_ms` differential):
     - Check Candidate B's defenses for **`activation_type: "Passive"`** (always-on, automatic barriers, acausality, or unconditional intangibility).
     - If Candidate B lacks a relevant passive defense, Candidate B's **`Active`** abilities (which are constrained by `activation_speed` such as human neural delay ~100ms, gesture, or chant time) **CANNOT be activated** before Candidate A lands a lethal blow ($min\_joules >$ Candidate B's Durability).
     - Candidate B is adjudicated as **speedblitzed** before ability deployment.
   - **1.2 Equipment & Disarm Protocol:** If a candidate's primary offensive or defensive capability is tied to an item (`is_equipment == true` in `equipment` inventory):
     - The evaluator must evaluate whether the gear `can_be_disarmed` or broken.
     - A speedblitzing or high-reach opponent can disarm or destroy external gear before its `Active` abilities can trigger.
2. **HYPERBOLE STRIPPING:** Ignore unverified narrative claims unless supported by quantitative proof in the feat receipts.
3. **WEAKNESS & ANTI-FEAT INTEGRATION:** Anti-feats and explicit weaknesses from the stat matrix MUST be factored in (e.g., human-level kinetic durability when guard is down).
4. **10-CATEGORY MATRIX STRICTNESS:** Compare candidates strictly across Strength, Speed, Durability, AP, Hax, Combat IQ, Endurance, Range, Mobility, and Weaknesses.

### 2.2 Matchup Payload Assembly (Zero-Join, Pure JSONB)
To maintain the <15ms latency budget and maximize signal-to-noise:
- **Zero Runtime Joins to `feats`:** The evaluator **does NOT** query the `feats` table during battle execution.
- **Self-Contained `aggregated_stats` Payload:** Fetch only `character_versions.aggregated_stats` for Attacker and Defender.
  - `aggregated_stats` already encapsulates the character summary, tier, 10-point stat matrix, peak physical metrics, equipment inventory, and the pre-selected **"Best Feats / Decisive Receipts"** for each category compiled during Stage 4 ingestion.
- The assembled prompt directly injects `Attacker aggregated_stats` and `Defender aggregated_stats` JSON blocks into the system prompt, keeping token usage under ~1,000 tokens per battle and execution instantaneous.

### 2.3 Structured Matchup Output (`src/backend/models/matchup.py`)
```python
from enum import Enum
from typing import Dict, List, Optional
from pydantic import BaseModel, Field

class DifficultyRating(str, Enum):
    NEG_DIFF = "No Difficulty"
    LOW_DIFF = "Low Difficulty"
    MID_DIFF = "Mid Difficulty"
    HIGH_DIFF = "High Difficulty"
    EXTREME_DIFF = "Extreme Difficulty"

class CategoryVerdict(BaseModel):
    category: str
    winner_slug: str
    reasoning: str
    key_receipt: Optional[str]

class MatchupResult(BaseModel):
    attacker_slug: str
    defender_slug: str
    victor_slug: str  # or 'DRAW'
    difficulty: DifficultyRating
    category_breakdown: List[CategoryVerdict]
    deciding_factors: List[str]
    objective_summary: str
```

### 2.4 Evaluator Service (`src/backend/evaluator/engine.py`)
- `async def evaluate_matchup(attacker_version_id: UUID, defender_version_id: UUID) -> MatchupResult`
- Builds context from DB.
- Calls LLM with structured output schema.
- Validates that the victor is chosen logically based on quantitative precedence (e.g. speed blitz or AP gap) without agenda bias.

---

## 3. Scope of Work & Deliverables
1. `src/backend/evaluator/prompts.py`: Template engine assembling the system prompt and injected JSON matrices.
2. `src/backend/evaluator/engine.py`: Core evaluation runner.
3. `src/backend/models/matchup.py`: Pydantic response models.
4. Unit tests simulating character matchups with mock data.

---

## 4. Acceptance Criteria
- [x] Prompt accurately injects attacker and defender data without hallucinating stats.
- [x] Strictly follows the 4 Anti-Agenda rules in prompt execution.
- [x] Correctly flags speed blitzes when one candidate's `min_speed_ms` is orders of magnitude greater.
- [x] Speedblitz evaluation enforces `activation_type` and `activation_speed` (e.g. active hax with neural delay cannot trigger before an FTL physical attack).
- [x] Evaluates disarmable equipment dependencies when determining combat outcomes.
- [x] Explicitly incorporates anti-feats and weaknesses into the final verdict.
- [x] Returns validated Pydantic `MatchupResult` object.
