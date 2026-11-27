"""AntiAgenda Matchup Evaluation Engine.

Executes objective powerscaling battles between character versions
using pre-computed aggregated_stats, the strict 4-rule Anti-Agenda protocol,
and structured Pydantic adjudication via Gemini.
"""

import asyncio
import logging
import os
from typing import Any, Dict, List, Optional, Union
from uuid import UUID

from google import genai
from google.genai import types
from google.genai.errors import APIError

from src.backend.db.repository import _normalize_uuid, get_version_by_id, get_version_by_slug
from src.backend.models.matchup import CategoryVerdict, DifficultyRating, MatchupResult
from src.backend.pipeline.enrichment import enrich_character_version
from src.backend.evaluator.prompts import (
    build_antiagenda_system_prompt,
    build_matchup_evaluation_prompt,
)

logger = logging.getLogger("antiagenda.evaluator.engine")


class MatchupEvaluator:
    """AntiAgenda Battle Evaluation Service."""

    DEFAULT_MODELS = [
        "gemini-3.1-flash-lite",
        "gemini-3.5-flash",
        "gemini-3.8-flash",
    ]

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: Optional[str] = None,
        client: Optional[genai.Client] = None,
    ):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.model_name = model_name
        self._custom_client = client
        self._client: Optional[genai.Client] = client

    @property
    def client(self) -> genai.Client:
        """Lazily initialize Google GenAI SDK client."""
        if self._client is None:
            if not self.api_key:
                raise ValueError(
                    "GEMINI_API_KEY environment variable is required for MatchupEvaluator."
                )
            self._client = genai.Client(api_key=self.api_key)
        return self._client

    async def evaluate_matchup_by_stats(
        self,
        f1_slug: str,
        f1_stats: Dict[str, Any],
        f2_slug: str,
        f2_stats: Dict[str, Any],
    ) -> MatchupResult:
        """Evaluate a battle directly from two pre-computed aggregated_stats payloads.

        Zero-join execution: does not query the database or the feats table.
        Runs in ~2-4s via Gemini Flash.
        """
        user_prompt = build_matchup_evaluation_prompt(
            fighter_1_slug=f1_slug,
            fighter_1_stats=f1_stats,
            fighter_2_slug=f2_slug,
            fighter_2_stats=f2_stats,
        )
        system_prompt = build_antiagenda_system_prompt(user_prompt)

        candidate_models = [self.model_name] if self.model_name else self.DEFAULT_MODELS
        thinking_cfg = types.ThinkingConfig(thinking_budget=0)
        last_error = None

        for model in candidate_models:
            for attempt in range(3):
                try:
                    logger.info(
                        f"Invoking AntiAgenda evaluator on model '{model}' (attempt {attempt + 1}) for '{f1_slug}' vs '{f2_slug}'..."
                    )
                    gen_config = types.GenerateContentConfig(
                        system_instruction=system_prompt,
                        response_mime_type="application/json",
                        response_schema=MatchupResult,
                        temperature=0.0,
                        thinking_config=thinking_cfg,
                    )

                    if hasattr(self.client, "aio") and hasattr(self.client.aio, "models"):
                        try:
                            response = await self.client.aio.models.generate_content(
                                model=model,
                                contents=user_prompt,
                                config=gen_config,
                            )
                        except (TypeError, AttributeError):
                            response = self.client.models.generate_content(
                                model=model,
                                contents=user_prompt,
                                config=gen_config,
                            )
                    else:
                        response = self.client.models.generate_content(
                            model=model,
                            contents=user_prompt,
                            config=gen_config,
                        )

                    if response.text:
                        parsed = MatchupResult.model_validate_json(response.text)
                        # Ensure fighter slugs are preserved
                        if not parsed.attacker_slug:
                            parsed.attacker_slug = f1_slug
                        if not parsed.defender_slug:
                            parsed.defender_slug = f2_slug
                        logger.info(
                            f"Successfully evaluated matchup '{f1_slug}' vs '{f2_slug}': Victor is '{parsed.victor_slug}' ({parsed.difficulty.value})."
                        )
                        return parsed
                except APIError as api_err:
                    logger.warning(
                        f"Gemini API error on model {model} (attempt {attempt + 1}): {api_err}"
                    )
                    last_error = api_err
                    if api_err.code in (503, 429) and attempt < 2:
                        await asyncio.sleep(2.0)
                        continue
                    break
                except Exception as exc:
                    logger.error(f"Unexpected error during matchup evaluation with model {model}: {exc}")
                    last_error = exc
                    break

        raise RuntimeError(
            f"All candidate Gemini models failed to evaluate matchup '{f1_slug}' vs '{f2_slug}'. Last error: {last_error}"
        )

    async def evaluate_matchup_by_id(
        self,
        fighter_1_id: Union[UUID, str],
        fighter_2_id: Union[UUID, str],
    ) -> MatchupResult:
        """Evaluate a matchup by character version UUIDs.

        Fetches records from PostgreSQL, triggers on-demand enrichment if un-enriched,
        and executes the AntiAgenda battle evaluation.
        """
        vid1 = _normalize_uuid(fighter_1_id)
        vid2 = _normalize_uuid(fighter_2_id)

        rec1 = await get_version_by_id(vid1)
        if not rec1:
            raise KeyError(f"Character version {vid1} not found in database.")

        rec2 = await get_version_by_id(vid2)
        if not rec2:
            raise KeyError(f"Character version {vid2} not found in database.")

        stats1 = rec1.get("aggregated_stats")
        if not stats1 or not stats1.get("stat_matrix_10"):
            logger.info(f"Version {vid1} ({rec1.get('version_name')}) is not enriched. Triggering on-demand pipeline...")
            stats1 = await enrich_character_version(vid1)

        stats2 = rec2.get("aggregated_stats")
        if not stats2 or not stats2.get("stat_matrix_10"):
            logger.info(f"Version {vid2} ({rec2.get('version_name')}) is not enriched. Triggering on-demand pipeline...")
            stats2 = await enrich_character_version(vid2)

        return await self.evaluate_matchup_by_stats(
            f1_slug=rec1["slug"],
            f1_stats=stats1,
            f2_slug=rec2["slug"],
            f2_stats=stats2,
        )

    async def evaluate_matchup_by_slug(
        self,
        fighter_1_slug: str,
        fighter_2_slug: str,
    ) -> MatchupResult:
        """Evaluate a matchup by character version URL slugs."""
        rec1 = await get_version_by_slug(fighter_1_slug)
        if not rec1:
            raise KeyError(f"Character version slug '{fighter_1_slug}' not found in database.")

        rec2 = await get_version_by_slug(fighter_2_slug)
        if not rec2:
            raise KeyError(f"Character version slug '{fighter_2_slug}' not found in database.")

        stats1 = rec1.get("aggregated_stats")
        if not stats1 or not stats1.get("stat_matrix_10"):
            logger.info(f"Version '{fighter_1_slug}' is not enriched. Triggering on-demand pipeline...")
            stats1 = await enrich_character_version(rec1["id"])

        stats2 = rec2.get("aggregated_stats")
        if not stats2 or not stats2.get("stat_matrix_10"):
            logger.info(f"Version '{fighter_2_slug}' is not enriched. Triggering on-demand pipeline...")
            stats2 = await enrich_character_version(rec2["id"])

        return await self.evaluate_matchup_by_stats(
            f1_slug=rec1["slug"],
            f1_stats=stats1,
            f2_slug=rec2["slug"],
            f2_stats=stats2,
        )
