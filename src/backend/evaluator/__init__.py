"""AntiAgenda Evaluation Module.

Provides prompt assembly, matchup evaluation engine, and structured adjudication schemas.
"""

from src.backend.evaluator.engine import MatchupEvaluator
from src.backend.evaluator.prompts import (
    ANTIAGENDA_SYSTEM_PROMPT,
    build_matchup_evaluation_prompt,
)
from src.backend.models.matchup import (
    CategoryVerdict,
    DifficultyRating,
    FightTurnEvent,
    MatchupResult,
)

__all__ = [
    "MatchupEvaluator",
    "ANTIAGENDA_SYSTEM_PROMPT",
    "build_matchup_evaluation_prompt",
    "CategoryVerdict",
    "DifficultyRating",
    "FightTurnEvent",
    "MatchupResult",
]
