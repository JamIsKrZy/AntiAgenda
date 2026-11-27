import inspect
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class CharacterFeat:
    name: str = ""
    description: str = ""
    power_level: int = 0
    # Add any new fields here with defaults—no need to touch to_dict() or from_dict()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CharacterFeat":
        valid_keys = inspect.signature(cls).parameters
        d = dict(data)
        if "name" not in d and "title" in d:
            d["name"] = d["title"]
        if "description" not in d:
            if "raw_proof" in d:
                d["description"] = d["raw_proof"]
            elif "receipt" in d:
                d["description"] = d["receipt"]
        filtered = {k: v for k, v in d.items() if k in valid_keys}
        return cls(**filtered)


@dataclass
class Character:
    name: str
    origin: str
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    image: str = ""
    power_ups: list[str] = field(default_factory=list)
    feats: list[CharacterFeat] = field(default_factory=list)

    # NEW POWERSCALING BACKEND FIELDS (from aggregated_stats)
    tier: str = ""                                  # e.g. "Tier 5-C (Moon) [Durability-Bypass Hax]"
    summary: str = ""                               # Narrative powerscaling profile summary
    metrics: dict[str, Any] = field(default_factory=dict)
    # metrics contains:
    #   - peak_joules: float | None
    #   - peak_joules_descriptor: str               (e.g. "Moon Level (1.00e+29 Joules)")
    #   - peak_reaction_speed_ms: float | None      (e.g. 299792458.0)
    #   - peak_reaction_speed_descriptor: str       (e.g. "Speed of Light (1.0 c)")
    #   - peak_travel_speed_ms: float | None        (e.g. 2.99e10)
    #   - peak_travel_speed_descriptor: str         (e.g. "Massively FTL (100.0x c)")
    #   - peak_speed_ms: float | None
    #   - peak_speed_descriptor: str
    #   - peak_range_m: float | None
    #   - peak_range_descriptor: str
    stat_matrix_10: dict[str, Any] = field(default_factory=dict)
    # stat_matrix_10 contains keys:
    #   Strength, Speed, Durability, Power_AP, Hax_Abilities,
    #   Combat_I2Q, Endurance_Stamina, Range, Agility_Mobility, Weaknesses_AntiFeats
    equipment: list[dict[str, Any]] = field(default_factory=list)
    best_feats_summary: list[dict[str, Any]] = field(default_factory=list)
    slug: str = ""
    source_url: str = ""

    @property
    def has_aggregated_stats(self) -> bool:
        return bool(self.tier or self.stat_matrix_10 or self.metrics)

    def new_id(self) -> str:
        self.id = str(uuid.uuid4())
        return self.id

    def add_power_up(self, power_up: str) -> None:
        self.power_ups.append(power_up)

    def add_feat(self, feat: CharacterFeat) -> None:
        self.feats.append(feat)

    def to_dict(self) -> dict[str, Any]:
        # Automatically converts self AND all nested CharacterFeat objects to dicts
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Character":
        # Support both flat character dict and records containing nested aggregated_stats
        merged = dict(data)
        if "id" not in merged and merged.get("version_id"):
            merged["id"] = str(merged["version_id"])
        agg = merged.get("aggregated_stats")
        if isinstance(agg, dict):
            for key in (
                "tier",
                "summary",
                "metrics",
                "stat_matrix_10",
                "equipment",
                "best_feats_summary",
            ):
                if not merged.get(key) and key in agg:
                    merged[key] = agg[key]

        # Safe name / origin mappings for backend records
        if "name" not in merged:
            if merged.get("character_name") and merged.get("version_name"):
                character_name = merged["character_name"]
                version_name = merged["version_name"]
                merged["name"] = (
                    f"{character_name} ({version_name})"
                    if character_name != version_name
                    else character_name
                )
            elif "version_name" in merged:
                merged["name"] = merged["version_name"]
            elif "character_name" in merged:
                merged["name"] = merged["character_name"]
            else:
                merged["name"] = "Unknown"
        if "origin" not in merged:
            if "verse_name" in merged:
                merged["origin"] = merged["verse_name"]
            elif "verse" in merged:
                merged["origin"] = merged["verse"]
            else:
                merged["origin"] = "Unknown"
        if "slug" not in merged:
            merged["slug"] = merged.get("version_slug", "")
        if not merged.get("image"):
            merged["image"] = merged.get("image_url", "")
        if merged.get("id") is not None:
            merged["id"] = str(merged["id"])

        # Only pass keys that exist on Character (prevents crashes if schema changes)
        valid_keys = inspect.signature(cls).parameters
        filtered = {k: v for k, v in merged.items() if k in valid_keys}

        # Rehydrate nested CharacterFeat objects
        if "feats" in filtered and filtered["feats"]:
            filtered["feats"] = [
                f if isinstance(f, CharacterFeat) else CharacterFeat.from_dict(f)
                for f in filtered["feats"]
            ]

        return cls(**filtered)
