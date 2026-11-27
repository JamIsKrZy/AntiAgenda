"""Frontend Backend Service Adapter.

Provides direct synchronous bridge methods for Streamlit widgets and pages,
connecting Streamlit to the AntiAgenda backend facade (src.backend.service).
"""

from typing import Any, Dict, List, Optional, Union

import src.backend.service as backend
from src.backend.models.feat import FeatCategoryEnum
from src.backend.models.matchup import MatchupResult


def run_async(coro):
    """Safely execute an async coroutine from synchronous execution contexts."""
    return backend.run_async(coro)


def search_characters_sync(query: str, limit: int = 10) -> List[Dict[str, Any]]:
    """Fuzzy trigram search querying Supabase characters and character_versions."""
    return backend.search_characters_sync(query, limit=limit)


def get_or_process_character_sync(
    slug: str, force_recompute: bool = False
) -> Optional[Dict[str, Any]]:
    """Retrieve enriched character profile (<15ms if cached, or runs on-demand pipeline)."""
    return backend.get_or_process_character_sync(slug, force_recompute=force_recompute)


def list_enriched_characters_sync(limit: int = 500) -> List[Dict[str, Any]]:
    """List already enriched character profiles from the database."""
    return backend.list_enriched_characters_sync(limit=limit)


def evaluate_powerscaling_matchup_sync(
    attacker_slug: str, defender_slug: str
) -> MatchupResult:
    """Execute AntiAgenda battle adjudication between two character versions."""
    return backend.evaluate_powerscaling_matchup_sync(attacker_slug, defender_slug)


def get_character_feats_sync(
    slug: str, category: Optional[Union[str, FeatCategoryEnum]] = None
) -> List[Dict[str, Any]]:
    """Query verified granular feat receipts for deep dive UI expanders."""
    return backend.get_character_feats_sync(slug, category=category)
