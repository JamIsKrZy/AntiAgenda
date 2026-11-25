"""AntiAgenda JSONB Aggregator (Stage 4).

Compiles parsed feats and deterministic physics evaluation into the
standardized 10-point aggregated_stats JSONB matrix for Supabase PostgreSQL.
"""

from datetime import datetime, timezone
import logging
from typing import Any, Dict, List, Optional

from src.backend.models.feat import (
    CharacterFeatExtractionResult,
    EquipmentItem,
    ExtractedFeat,
    FeatCategoryEnum,
)
from src.backend.physics.tiers import (
    CharacterTierResult,
    EvaluatedFeat,
    format_energy_descriptor,
    format_range_descriptor,
    format_speed_descriptor,
)

logger = logging.getLogger("antiagenda.pipeline.aggregator")


def _format_metric_receipt(ef: EvaluatedFeat) -> str:
    """Format a human-readable metric string for best feats summary."""
    feat = ef.feat
    if ef.min_joules is not None:
        desc = format_energy_descriptor(ef.min_joules)
        return f"{ef.min_joules:.2e} Joules ({desc})"
    if feat.raw_energy_statement:
        return feat.raw_energy_statement
    if feat.energy_scale:
        return feat.energy_scale.value

    if ef.min_speed_ms is not None:
        desc = format_speed_descriptor(ef.min_speed_ms)
        speed_type_tag = f" [{feat.speed_type}]" if feat.speed_type else ""
        return f"{ef.min_speed_ms:.2e} m/s ({desc}){speed_type_tag}"
    if feat.raw_speed_statement:
        return feat.raw_speed_statement
    if feat.speed_scale:
        return feat.speed_scale.value

    if ef.min_range_m is not None:
        desc = format_range_descriptor(ef.min_range_m)
        return f"{ef.min_range_m:,.0f} m ({desc})"
    if feat.raw_range_statement:
        return feat.raw_range_statement
    if feat.range_scale:
        return feat.range_scale.value

    if feat.category == FeatCategoryEnum.Hax_Abilities:
        parts = []
        if feat.activation_type:
            parts.append(feat.activation_type)
        if feat.activation_speed:
            parts.append(feat.activation_speed)
        if feat.durability_bypass:
            parts.append("Durability Bypass")
        return " - ".join(parts) if parts else "Special Ability / Hax"

    if feat.category == FeatCategoryEnum.Weaknesses_AntiFeats:
        return "Vulnerability / Limitation"

    return feat.title


def _derive_hax_tier(hax_feats: List[EvaluatedFeat]) -> str:
    """Derive aggregate hax tier rating based on abilities in Hax_Abilities."""
    if not hax_feats:
        return "None"

    all_text = " ".join((f.feat.title + " " + f.feat.raw_proof).lower() for f in hax_feats)

    # Cosmic / Outerversal hax
    if any(
        kw in all_text
        for kw in [
            "concept",
            "reality warp",
            "erasure",
            "acausal",
            "higher dimension",
            "omnipresen",
            "fate",
            "plot manipulation",
        ]
    ):
        return "Cosmic"

    # High tier hax (durability bypass, soul/matter decay, death manipulation)
    has_bypass = any(f.feat.durability_bypass for f in hax_feats)
    if has_bypass or any(
        kw in all_text
        for kw in [
            "soul",
            "matter manipulation",
            "disintegration",
            "transmutation",
            "mind control",
            "spatial distortion",
            "time stop",
            "time travel",
            "bypasses durability",
            "bypassing durability",
        ]
    ):
        return "High"

    # Medium tier hax (elemental control, force fields, telekinesis, regeneration)
    if any(
        kw in all_text
        for kw in [
            "telekinesis",
            "teleport",
            "portal",
            "regeneration",
            "intangib",
            "invisib",
            "power absorption",
            "forcefield",
            "force field",
            "illusion",
        ]
    ):
        return "Medium"

    return "Low"


def _derive_category_rating(
    category: FeatCategoryEnum,
    feats: List[EvaluatedFeat],
    tier_result: CharacterTierResult,
) -> str:
    """Derive standard rating string for a stat matrix category."""
    if not feats:
        return "Unverified"

    if category == FeatCategoryEnum.Strength:
        peak_j = max((ef.min_joules for ef in feats if ef.min_joules is not None), default=None)
        if peak_j is not None:
            return format_energy_descriptor(peak_j)
        for ef in feats:
            if ef.feat.energy_scale:
                return ef.feat.energy_scale.value.replace("_", " ")
        return "Superhuman"

    if category == FeatCategoryEnum.Speed:
        return tier_result.peak_speed_descriptor

    if category == FeatCategoryEnum.Durability:
        peak_j = max((ef.min_joules for ef in feats if ef.min_joules is not None), default=None)
        if peak_j is not None:
            return format_energy_descriptor(peak_j)
        for ef in feats:
            if ef.feat.energy_scale:
                return ef.feat.energy_scale.value.replace("_", " ")
        return "Superhuman"

    if category == FeatCategoryEnum.Power_AP:
        return tier_result.peak_joules_descriptor

    if category == FeatCategoryEnum.Range:
        return tier_result.peak_range_descriptor

    # Semantic keyword scans for qualitative categories
    all_text = " ".join((f.feat.title + " " + f.feat.raw_proof).lower() for f in feats)

    if category == FeatCategoryEnum.Combat_I2Q:
        if any(kw in all_text for kw in ["grandmaster", "millennia", "centuries of war", "tactical genius", "cosmic awareness"]):
            return "Grandmaster"
        if any(kw in all_text for kw in ["master", "expert", "prodigy", "martial arts", "veteran", "genius"]):
            return "Master"
        if any(kw in all_text for kw in ["skilled", "trained", "combatant", "soldier"]):
            return "Skilled"
        return "Experienced"

    if category == FeatCategoryEnum.Endurance_Stamina:
        if any(kw in all_text for kw in ["infinite", "limitless", "inexhaustible", "never tires", "godly"]):
            return "Godly / Limitless"
        if any(kw in all_text for kw in ["days", "weeks", "months", "tireless", "superhuman stamina"]):
            return "Superhuman"
        return "Peak Human"

    if category == FeatCategoryEnum.Agility_Mobility:
        if any(kw in all_text for kw in ["interstellar", "teleport", "hyperspace", "light-speed flight"]):
            return "Cosmic / Spatial Flight"
        if any(kw in all_text for kw in ["flight", "flew", "fly", "levitation"]):
            return "Flight"
        if any(kw in all_text for kw in ["acrobatic", "wall-crawling", "dodging", "reflex"]):
            return "High Acrobatic"
        return "Superhuman"

    return "Standard"


def _build_best_feats_summary(
    evaluated_feats: List[EvaluatedFeat],
    tier_result: CharacterTierResult,
) -> List[Dict[str, Any]]:
    """Select 5-7 peak feats across categories representing the character's core power receipts."""
    # Group feats by category
    by_cat: Dict[FeatCategoryEnum, List[EvaluatedFeat]] = {}
    for ef in evaluated_feats:
        by_cat.setdefault(ef.feat.category, []).append(ef)

    selected: List[EvaluatedFeat] = []

    # 1. Top Power_AP feat (highest Joules)
    if FeatCategoryEnum.Power_AP in by_cat:
        top_ap = max(by_cat[FeatCategoryEnum.Power_AP], key=lambda ef: ef.min_joules or 0.0)
        selected.append(top_ap)

    # 2. Top Speed feat (highest speed_ms)
    if FeatCategoryEnum.Speed in by_cat:
        top_speed = max(by_cat[FeatCategoryEnum.Speed], key=lambda ef: ef.min_speed_ms or 0.0)
        if top_speed not in selected:
            selected.append(top_speed)

    # 3. Top Durability feat
    if FeatCategoryEnum.Durability in by_cat:
        top_dur = max(by_cat[FeatCategoryEnum.Durability], key=lambda ef: ef.min_joules or 0.0)
        if top_dur not in selected:
            selected.append(top_dur)

    # 4. Top Strength feat
    if FeatCategoryEnum.Strength in by_cat:
        top_str = max(by_cat[FeatCategoryEnum.Strength], key=lambda ef: ef.min_joules or 0.0)
        if top_str not in selected:
            selected.append(top_str)

    # 5. Notable Hax feat (prioritize durability bypass)
    if FeatCategoryEnum.Hax_Abilities in by_cat:
        top_hax = next(
            (ef for ef in by_cat[FeatCategoryEnum.Hax_Abilities] if ef.feat.durability_bypass),
            by_cat[FeatCategoryEnum.Hax_Abilities][0],
        )
        if top_hax not in selected:
            selected.append(top_hax)

    # 6. Notable Weakness/Anti-feat
    if FeatCategoryEnum.Weaknesses_AntiFeats in by_cat:
        selected.append(by_cat[FeatCategoryEnum.Weaknesses_AntiFeats][0])

    # 7. Range or Combat_I2Q if space remains
    if len(selected) < 7 and FeatCategoryEnum.Range in by_cat:
        top_rng = max(by_cat[FeatCategoryEnum.Range], key=lambda ef: ef.min_range_m or 0.0)
        if top_rng not in selected:
            selected.append(top_rng)

    return [
        {
            "category": ef.feat.category.value,
            "title": ef.feat.title,
            "metric": _format_metric_receipt(ef),
            "receipt": ef.feat.raw_proof,
        }
        for ef in selected
    ]


def compile_aggregated_stats(
    version_name: str,
    extraction_result: CharacterFeatExtractionResult,
    tier_result: CharacterTierResult,
) -> Dict[str, Any]:
    """Compile parsed feats and physics results into the production aggregated_stats JSONB structure.

    Args:
        version_name: The display name of the character version.
        extraction_result: The Pydantic output from Stage 2 LLM parsing.
        tier_result: The mathematical output from Stage 3 physics tier calculation.

    Returns:
        Structured dictionary matching Section 2.1 of TICKET-006.
    """
    evaluated_feats = tier_result.evaluated_feats

    # Group evaluated feats by category
    feats_by_cat: Dict[FeatCategoryEnum, List[EvaluatedFeat]] = {}
    for ef in evaluated_feats:
        feats_by_cat.setdefault(ef.feat.category, []).append(ef)

    # 1. Summary
    summary = extraction_result.narrative_summary
    if not summary or summary.strip() == "":
        summary = (
            f"{version_name} is classified at {tier_result.tier} with peak verified energy output of "
            f"{tier_result.peak_joules_descriptor} and peak speed rating of {tier_result.peak_speed_descriptor}."
        )

    # 2. Metrics (with reaction speed vs travel speed segregation)
    metrics = {
        "peak_joules": tier_result.peak_joules,
        "peak_joules_descriptor": tier_result.peak_joules_descriptor,
        "peak_reaction_speed_ms": tier_result.peak_reaction_speed_ms,
        "peak_reaction_speed_descriptor": tier_result.peak_reaction_speed_descriptor,
        "peak_travel_speed_ms": tier_result.peak_travel_speed_ms,
        "peak_travel_speed_descriptor": tier_result.peak_travel_speed_descriptor,
        "peak_speed_ms": tier_result.peak_speed_ms,
        "peak_speed_descriptor": tier_result.peak_speed_descriptor,
        "peak_range_m": tier_result.peak_range_m,
        "peak_range_descriptor": tier_result.peak_range_descriptor,
    }

    # 3. Best Feats Summary
    best_feats_summary = _build_best_feats_summary(evaluated_feats, tier_result)

    # 4. Equipment Inventory
    equipment_list = [
        {
            "name": eq.name,
            "type": eq.type,
            "is_standard": eq.is_standard,
            "can_be_disarmed": eq.can_be_disarmed,
            "description": eq.description,
            "grants": eq.grants,
        }
        for eq in extraction_result.equipment
    ]

    # 5. Stat Matrix 10
    stat_matrix_10: Dict[str, Any] = {}

    standard_cats = [
        FeatCategoryEnum.Strength,
        FeatCategoryEnum.Speed,
        FeatCategoryEnum.Durability,
        FeatCategoryEnum.Power_AP,
        FeatCategoryEnum.Combat_I2Q,
        FeatCategoryEnum.Endurance_Stamina,
        FeatCategoryEnum.Range,
        FeatCategoryEnum.Agility_Mobility,
    ]

    for cat in standard_cats:
        c_feats = feats_by_cat.get(cat, [])
        highlight = c_feats[0].feat.title if c_feats else "None verified"
        rating = _derive_category_rating(cat, c_feats, tier_result)
        stat_matrix_10[cat.value] = {
            "rating": rating,
            "highlight": highlight,
            "verified_feat_count": len(c_feats),
        }

    # Hax_Abilities breakdown
    hax_list = feats_by_cat.get(FeatCategoryEnum.Hax_Abilities, [])
    abilities = [
        {
            "name": ef.feat.title,
            "activation_type": ef.feat.activation_type or "Active",
            "activation_speed": ef.feat.activation_speed or "Instant / Speed of thought",
            "durability_bypass": bool(ef.feat.durability_bypass),
            "range_limit": ef.feat.raw_range_statement
            or (ef.feat.range_scale.value if ef.feat.range_scale else "Self"),
            "is_equipment_dependent": bool(ef.feat.is_equipment),
            "description": ef.feat.raw_proof,
        }
        for ef in hax_list
    ]
    stat_matrix_10[FeatCategoryEnum.Hax_Abilities.value] = {
        "abilities": abilities,
        "hax_tier": _derive_hax_tier(hax_list),
    }

    # Weaknesses & Anti-Feats breakdown
    weakness_list = feats_by_cat.get(FeatCategoryEnum.Weaknesses_AntiFeats, [])
    vulnerabilities = [
        f"{ef.feat.title}: {ef.feat.raw_proof}" if ef.feat.raw_proof else ef.feat.title
        for ef in weakness_list
    ]
    stat_matrix_10[FeatCategoryEnum.Weaknesses_AntiFeats.value] = {
        "vulnerabilities": vulnerabilities,
        "count": len(vulnerabilities),
    }

    # 6. Metadata
    metadata = {
        "feat_count": len(evaluated_feats),
        "enriched_at": datetime.now(timezone.utc).isoformat(),
        "engine_version": "v3",
    }

    return {
        "version_name": version_name,
        "tier": tier_result.tier,
        "summary": summary,
        "metrics": metrics,
        "best_feats_summary": best_feats_summary,
        "equipment": equipment_list,
        "stat_matrix_10": stat_matrix_10,
        "metadata": metadata,
    }
