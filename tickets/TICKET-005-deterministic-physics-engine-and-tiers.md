# TICKET-005: Deterministic Physics Engine & Tier Derivation (Stage 3)

- **Status:** Completed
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
- Benchmark destruction threshold dictionary (`ENERGY_SCALE_THRESHOLDS`) mapping `EnergyScaleEnum` directly to baseline Joules:
  - `Wall`: $1.5 \times 10^4 \text{ J}$
  - `Small_Building`: $1.0 \times 10^7 \text{ J}$
  - `Building` / `Large_Building`: $1.0 \times 10^8 - 1.0 \times 10^9 \text{ J}$
  - `City_Block`: $1.0 \times 10^{11} \text{ J}$
  - `Multi_City_Block`: $1.0 \times 10^{13} \text{ J}$
  - `Town`: $1.0 \times 10^{15} \text{ J}$
  - `City`: $4.184 \times 10^{15} \text{ J}$ (1 Megaton TNT)
  - `Mountain`: $4.184 \times 10^{18} \text{ J}$ (1 Gigaton TNT)
  - `Island`: $1.0 \times 10^{20} \text{ J}$
  - `Country` / `Continent`: $10^{22} - 10^{26} \text{ J}$
  - `Moon`: $1.0 \times 10^{29} \text{ J}$
  - `Planet`: $2.24 \times 10^{32} \text{ J}$
  - `Star`: $1.0 \times 10^{41} \text{ J}$
  - `Solar_System`: $1.0 \times 10^{44} \text{ J}$
  - `Galaxy`: $1.0 \times 10^{59} \text{ J}$
  - `Universe`: $\ge 1.0 \times 10^{68} \text{ J}$
- Velocity baseline dictionary (`SPEED_SCALE_THRESHOLDS`) mapping `SpeedScaleEnum` directly to baseline m/s:
  - `Subsonic`: $34.3 \text{ m/s}$ (Mach 0.1)
  - `Transonic`: $272 \text{ m/s}$ (Mach 0.8)
  - `Supersonic`: $343 \text{ m/s}$ (Mach 1.0)
  - `Hypersonic`: $1,715 \text{ m/s}$ (Mach 5.0)
  - `High_Hypersonic`: $3,430 \text{ m/s}$ (Mach 10.0)
  - `Massively_Hypersonic`: $8,575 \text{ m/s}$ (Mach 25.0)
  - `Sub_Relativistic`: $3.0 \times 10^6 \text{ m/s}$ (1% c)
  - `Relativistic`: $1.5 \times 10^7 \text{ m/s}$ (5% c)
  - `Speed_of_Light`: $299,792,458 \text{ m/s}$ (1.0 c)
  - `FTL`: $2.9979 \times 10^8 \text{ m/s}$ (1.0 c+)
  - `Massively_FTL`: $2.9979 \times 10^9 \text{ m/s}$ (10.0 c+)
- Range baseline dictionary (`RANGE_SCALE_THRESHOLDS`) mapping `RangeScaleEnum` directly to baseline meters:
  - `Melee`: $1.5 \text{ m}$
  - `Extended_Melee`: $5.0 \text{ m}$
  - `Tens_of_Meters`: $25.0 \text{ m}$
  - `Hundreds_of_Meters`: $250.0 \text{ m}$
  - `Kilometers`: $2,500.0 \text{ m}$
  - `Tens_of_Kilometers`: $25,000.0 \text{ m}$
  - `Hundreds_of_Kilometers`: $250,000.0 \text{ m}$
  - `Planetary`: $1.2742 \times 10^7 \text{ m}$ (Earth diameter)
  - `Interplanetary`: $1.496 \times 10^{11} \text{ m}$ (1 AU)
  - `Interstellar`: $9.461 \times 10^{15} \text{ m}$ (1 light-year)

### 2.2 Dual Metric Calculators (`src/backend/physics/calculators.py`)
Each calculator receives an `ExtractedFeat` object from Stage 2:
1. **Energy Calculator (`compute_joules(feat: ExtractedFeat) -> Optional[float]`)**:
   - **Primary Extraction:** Uses regex to parse exact numerical values and units from canonical syntax `feat.raw_energy_statement` (e.g. `"<Value> <Unit> (<Context>)"`). Parses: Joules, Kilojoules, Megajoules, Gigajoules, Terajoules, Kilotons/Megatons/Gigatons of TNT.
   - **Deterministic Fallback:** If no explicit numeric unit is matched, maps directly from `feat.energy_scale` (an `EnergyScaleEnum`) via `ENERGY_SCALE_THRESHOLDS`.
   - **Physical Formulas:** Computes kinetic energy $E = \frac{1}{2}mv^2$ when mass and velocity are given, or fragmentation/vaporization energy per $cm^3$ for rock/steel benchmarks.
2. **Speed Calculator (`compute_speed_ms(feat: ExtractedFeat) -> Optional[float]`)**:
   - **Primary Extraction:** Regex parses `feat.raw_speed_statement` for exact values: m/s, km/h, mph, Mach ratings, percentage of $c$, and FTL multiples (e.g. "10x FTL").
   - **Deterministic Fallback:** Maps directly from `feat.speed_scale` (a `SpeedScaleEnum`) via `SPEED_SCALE_THRESHOLDS`.
3. **Range Calculator (`compute_range_meters(feat: ExtractedFeat) -> Optional[float]`)**:
   - **Primary Extraction:** Regex parses `feat.raw_range_statement` for exact values: meters, kilometers, miles, planetary diameters, Astronomical Units (AU), light-years.
   - **Deterministic Fallback:** Maps directly from `feat.range_scale` (a `RangeScaleEnum`) via `RANGE_SCALE_THRESHOLDS`.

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
  - Distinguishes and separates **Combat Reaction Speed** (`peak_reaction_speed_ms`, close-quarters dodging/reflexes) from **Travel/Flight Speed** (`peak_travel_speed_ms`, long-distance flight/propulsion), as well as overall peak velocity (`peak_speed_ms`).
  - Flags hax abilities (conceptual erasure, acausality, reality warping) to elevate or qualify tier.
  - Outputs standard tier string (e.g. `Tier 5-B (Planet)` or `Tier 7-A (Mountain)`).

---

## 3. Scope of Work & Deliverables
1. `src/backend/physics/constants.py`: Physics constants and threshold mappings for `EnergyScaleEnum`, `SpeedScaleEnum`, and `RangeScaleEnum`.
2. `src/backend/physics/calculators.py`: Dual regex and enum fallback parsers for energy, speed, and distance.
3. `src/backend/physics/tiers.py`: Mathematical tier classification algorithm.
4. Comprehensive unit tests in `tests/backend/test_physics.py` testing edge cases, standard test vectors, and enum fallbacks.

---

## 4. Acceptance Criteria
- [x] Calculations are 100% deterministic (same input produces identical numbers and tier every run).
- [x] Correctly parses canonical statement phrases (e.g. "10 megatons" -> $4.184 \times 10^{16} \text{ J}$, "Mach 20" -> $6,860 \text{ m/s}$).
- [x] Correctly falls back to `EnergyScaleEnum`, `SpeedScaleEnum`, and `RangeScaleEnum` when exact numerical quantities are omitted in the source narrative.
- [x] Tier classification properly categorizes characters based on quantitative stats and peak values.
- [x] No external API or LLM call is used in the physics engine.
- [x] Handles missing or `None` values gracefully without raising exceptions.
