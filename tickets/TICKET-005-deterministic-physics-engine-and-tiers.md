# TICKET-005: Deterministic Physics Engine & Tier Derivation (Stage 3)

- **Status:** Open
- **Priority:** P0 (Core Pipeline)
- **Component:** Physics Engine / Math Core (Stage 3)
- **Spec Section:** [AntiAgenda Architecture Specification V3 - Section 3 (Stage 3) & Section 6](../docs/AntiAgenda%20Architecture%20Specification%20V3.md#3-end-to-end-ingestion--processing-pipeline)
- **Dependencies:** [TICKET-004](file:///mnt/data/Workspaces/Projects/AntiAgenda/tickets/TICKET-004-llm-feat-parser-extractor.md)
- **Assignee:** Backend Developer

---

## 1. Objective
Implement a 100% deterministic, Python-native physics calculation and tier derivation engine in `src/backend/physics/`. The engine processes raw feat descriptions and extracts quantitative values for energy (`min_joules`), velocity (`min_speed_ms`), and reach (`min_range_m`), calculating a final powerscaling Tier classification based on objective physical metrics.

---

## 2. Technical Requirements

### 2.1 Deterministic Constants & Conversion Tables (`src/backend/physics/constants.py`)
- Standard scientific constants:
  - TNT Equivalent: $1 \text{ ton of TNT} = 4.184 \times 10^9 \text{ Joules}$
  - Speed of Light: $c = 299,792,458 \text{ m/s}$
  - Speed of Sound: $Mach\ 1 = 343 \text{ m/s}$
  - Earth Gravitational Binding Energy: $2.24 \times 10^{32} \text{ Joules}$
- Benchmark destruction thresholds:
  - Wall: $1.5 \times 10^4 \text{ J}$
  - Small Building: $1.0 \times 10^7 \text{ J}$
  - Building / Large Building: $1.0 \times 10^8 - 1.0 \times 10^9 \text{ J}$
  - City Block: $1.0 \times 10^{11} \text{ J}$
  - City: $4.184 \times 10^{15} \text{ J}$ (1 Megaton TNT)
  - Mountain: $4.184 \times 10^{18} \text{ J}$ (1 Gigaton TNT)
  - Country / Continent: $10^{22} - 10^{26} \text{ J}$
  - Planet: $2.24 \times 10^{32} \text{ J}$
  - Star: $1.0 \times 10^{41} \text{ J}$
  - Solar System: $1.0 \times 10^{44} \text{ J}$
  - Galaxy: $1.0 \times 10^{59} \text{ J}$
  - Universe: $\ge 1.0 \times 10^{68} \text{ J}$

### 2.2 Metric Calculators (`src/backend/physics/calculators.py`)
1. **Energy Calculator (`compute_joules`)**:
   - Parses units: Joules, Kilojoules, Megajoules, Gigajoules, Terajoules, Kilotons/Megatons/Gigatons of TNT, and target destruction keywords (e.g., "vaporized a skyscraper", "shattered a moon").
   - Applies formula: $E = \frac{1}{2}mv^2$ if mass and velocity are given, or fragmentation/vaporization energy per $cm^3$ for rock/steel.
2. **Speed Calculator (`compute_speed_ms`)**:
   - Parses units: m/s, km/h, mph, Mach ratings, percentage of $c$, FTL multiples (e.g. "10x FTL").
3. **Range Calculator (`compute_range_meters`)**:
   - Parses units: meters, kilometers, miles, planetary diameters, Astronomical Units (AU), light-years.

### 2.3 Tier Classifier (`src/backend/physics/tiers.py`)
- Standard powerscaling tiers enum:
  - `Tier 10: Human / Street`
  - `Tier 9: Wall / Room`
  - `Tier 8: Building / Multi-City Block`
  - `Tier 7: Town / City / Mountain`
  - `Tier 6: Island / Country / Continent`
  - `Tier 5: Moon / Planet / Large Planet`
  - `Tier 4: Star / Solar System`
  - `Tier 3: Multi-Solar System / Galaxy`
  - `Tier 2: Universal / Multiversal`
  - `Tier 1: Complex Multiversal / Outerversal` (Hax-dominant)
- Deterministic logic:
  - Takes the maximum verified `min_joules` across Strength and Power_AP feats.
  - Takes peak `min_speed_ms`.
  - Flags hax abilities (conceptual erasure, acausality, reality warping) to elevate or qualify tier.
  - Outputs standard tier string (e.g. `Tier 5-B (Planet)` or `Tier 7-A (Mountain)`).

---

## 3. Scope of Work & Deliverables
1. `src/backend/physics/constants.py`: Physics constants and threshold mappings.
2. `src/backend/physics/calculators.py`: Regex and numerical parsers for energy, speed, and distance.
3. `src/backend/physics/tiers.py`: Mathematical tier classification algorithm.
4. Comprehensive unit tests in `tests/backend/test_physics.py` testing edge cases and standard test vectors.

---

## 4. Acceptance Criteria
- [ ] Calculations are 100% deterministic (same input produces identical numbers and tier every run).
- [ ] Correctly calculates common phrases (e.g. "10 megatons" -> $4.184 \times 10^{16} \text{ J}$, "Mach 20" -> $6,860 \text{ m/s}$).
- [ ] Tier classification properly categorizes characters based on quantitative stats.
- [ ] No external API or LLM call is used in the physics engine.
- [ ] Handles missing or `None` values gracefully without raising exceptions.
