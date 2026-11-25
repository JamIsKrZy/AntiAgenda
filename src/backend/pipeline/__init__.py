"""AntiAgenda Ingestion and Enrichment Pipeline.

Contains aggregator and end-to-end enrichment orchestrator (Stages 2 -> 3 -> 4).
"""

from src.backend.pipeline.aggregator import compile_aggregated_stats
from src.backend.pipeline.enrichment import enrich_character_version

__all__ = ["compile_aggregated_stats", "enrich_character_version"]
