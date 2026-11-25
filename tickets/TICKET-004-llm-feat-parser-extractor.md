# TICKET-004: LLM Feat Parser & 10-Category Structured Extractor (Stage 2)

- **Status:** Completed
- **Priority:** P0 (Core Pipeline)
- **Component:** LLM Processing / Parser (Stage 2)
- **Spec Section:** [AntiAgenda Architecture Specification V3 - Section 2 & Section 3 (Stage 2)](../docs/AntiAgenda%20Architecture%20Specification%20V3.md#3-end-to-end-ingestion--processing-pipeline)
- **Dependencies:** [TICKET-002](file:///mnt/data/Workspaces/Projects/AntiAgenda/tickets/TICKET-002-asyncpg-db-client-and-connection-pool.md)
- **Assignee:** Backend Developer

---

## 1. Objective
Build the Stage 2 On-Demand LLM Parser that takes `raw_masterlist_data` (and thread content) for a character version upon initial request, passes it to the LLM with strict structured output constraints (Pydantic / JSON schema), and extracts normalized feats mapped directly to the 10 unified powerscaling feat categories with qualitative descriptions and quantitative raw numbers.

---

## 2. Technical Requirements

### 2.1 10 Unified Feat Categories
The parser must categorize all extracted feats into exactly one of the 10 enum values:
1. `Strength`: Physical lifting, crushing, pushing, pulling capacity.
2. `Speed`: Combat speed, reaction speed, travel speed, combat acceleration.
3. `Durability`: Kinetic, thermal, energy, blunt-force resistance.
4. `Power_AP`: Attack Potency, destructive capacity, energy projection.
5. `Hax_Abilities`: Reality warping, conceptual manipulation, space-time manipulation, mind control, regeneration, immortality, hax negation.
6. `Combat_I2Q`: Battle intelligence, tactics, martial proficiency, tactical deduction.
7. `Endurance_Stamina`: Prolonged fighting capability, pain tolerance, continuous exertion.
8. `Range`: Melee reach, projectile range, planetary/intergalactic reach.
9. `Agility_Mobility`: Flight, acrobatics, teleportation, evasion.
10. `Weaknesses_AntiFeats`: Exploitable vulnerabilities, anti-feats, stamina drains, kryptonite factors.

### 2.2 Pydantic Extraction Models (`src/backend/models/feat.py`)
```python
from enum import Enum
from typing import List, Optional, Dict, Any, Literal
from pydantic import BaseModel, Field

class FeatCategoryEnum(str, Enum):
    Strength = "Strength"
    Speed = "Speed"
    Durability = "Durability"
    Power_AP = "Power_AP"
    Hax_Abilities = "Hax_Abilities"
    Combat_I2Q = "Combat_I2Q"
    Endurance_Stamina = "Endurance_Stamina"
    Range = "Range"
    Agility_Mobility = "Agility_Mobility"
    Weaknesses_AntiFeats = "Weaknesses_AntiFeats"

class EquipmentItem(BaseModel):
    name: str = Field(description="Name of the weapon, armor, artifact, or gear")
    type: str = Field(description="E.g. 'Weapon', 'Armor', 'Divine Artifact', 'Accessory'")
    is_standard: bool = Field(True, description="Whether this item is part of the character's standard combat loadout")
    can_be_disarmed: bool = Field(True, description="Whether the item can be separated, broken, or dropped in combat")
    description: str = Field(description="Summary of the gear and what capabilities it provides")
    grants: List[str] = Field(default_factory=list, description="Abilities or stat boosts granted by this equipment")

class ExtractedFeat(BaseModel):
    category: FeatCategoryEnum
    title: str = Field(description="Concise description of the feat")
    raw_proof: str = Field(description="Direct narrative or quote/receipt from source text")
    raw_energy_statement: Optional[str] = Field(None, description="E.g. 'destroyed a mountain', '50 megatons'")
    raw_speed_statement: Optional[str] = Field(None, description="E.g. 'dodged lightning', 'Mach 5', 'faster than light'")
    raw_range_statement: Optional[str] = Field(None, description="E.g. 'planetary reach', '10 meters'")
    
    # Hax, Speedblitz, and Categorical Metadata
    activation_type: Optional[Literal["Active", "Passive", "Triggered"]] = Field(
        None,
        description="Active (requires conscious action/gesture/chant), Passive (always-on, automatic), or Triggered (activates upon condition like death)"
    )
    activation_speed: Optional[str] = Field(
        None,
        description="Timeframe or speed required to trigger: 'Instant / Speed of thought', 'Human neural reaction (~100ms)', 'Requires 3-second chant', 'Passive / Constant'"
    )
    durability_bypass: Optional[bool] = Field(
        None,
        description="Whether this hax or ability ignores conventional physical durability (e.g. matter decay, soul damage)"
    )
    is_equipment: bool = Field(
        False, 
        description="True if this feat is executed using a weapon, suit, or external gear"
    )
    equipment_name: Optional[str] = Field(
        None, 
        description="Name of the associated equipment if is_equipment is True"
    )
    metadata: Dict[str, Any] = Field(default_factory=dict)

class CharacterFeatExtractionResult(BaseModel):
    version_name: str
    equipment: List[EquipmentItem] = Field(
        default_factory=list, 
        description="List of weapons and equipment associated with this version"
    )
    feats: List[ExtractedFeat]
    narrative_summary: str
```

### 2.3 LLM Client & Structured Prompt
- File: `src/backend/parser/llm_parser.py`
- Connects to LLM (Google Gemini / OpenAI compatible) using structured JSON output mode (`response_schema`).
- Temperature: 0.0 for strict determinism.
- Prompt instructs the LLM to filter hyperbole, isolate objective feats, and populate the 10 categories.
- Fallback/Chunking: If Reddit thread text is large (>30k tokens), split into logical sections (e.g. by markdown headers) and parse in chunks or summarize.

---

## 3. Scope of Work & Deliverables
1. `src/backend/models/feat.py`: Pydantic data schemas.
2. `src/backend/parser/thread_fetcher.py`: Service to resolve `source_url` and retrieve raw Reddit post content if needed.
3. `src/backend/parser/llm_parser.py`: Core extraction service taking thread markdown/text and returning `CharacterFeatExtractionResult`.
4. Unit tests mocking LLM response to verify parsing and categorization.

---

## 4. Acceptance Criteria
- [x] Output feats strictly adhere to the 10 enum values without throwing validation errors.
- [x] Anti-feats and weaknesses are explicitly captured under `Weaknesses_AntiFeats`.
- [x] Equipment and weapons are extracted into the `equipment` array with `type`, `is_standard`, and `can_be_disarmed` attributes.
- [x] Hax abilities extract `activation_type` (`Active`/`Passive`), `activation_speed`, and `durability_bypass` flags.
- [x] Numerical statements (e.g. "shattered an island", "3x speed of sound") are extracted in raw fields for Stage 3 physics engine processing.
- [x] Handles malformed or empty thread data gracefully without crashing.
- [x] Token usage is optimized using targeted prompt instructions.
