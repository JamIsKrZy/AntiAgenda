"""LLM Feat Parser & 10-Category Structured Extractor (Stage 2)

Extracts normalized combat feats, raw physical values, equipment profiles, and hax attributes
from Respect Thread text into strict Pydantic schemas using Google Gemini with structured outputs.
"""

import json
import logging
import os
import re
from typing import Any, Dict, List, Optional
from dotenv import load_dotenv

from google import genai
from google.genai import types
from google.genai.errors import APIError

from src.backend.models.feat import (
    CharacterFeatExtractionResult,
    EquipmentItem,
    ExtractedFeat,
    FeatCategoryEnum,
)

load_dotenv()
logger = logging.getLogger("antiagenda.parser.llm")

STAGE_2_EXTRACTION_SYSTEM_PROMPT = """You are AntiAgenda's Tier-1 Powerscaling & Feat Extraction Engine.
Your task is to analyze raw character documentation / respect thread text and extract rigorous, objective, un-hyped combat feats.

You must categorize every extracted feat into EXACTLY one of these 10 unified categories:
1. "Strength" - Physical lifting, crushing, pushing, throwing, pulling capacity.
2. "Speed" - Combat speed, reaction speed, travel speed, combat acceleration.
3. "Durability" - Kinetic, thermal, energy, blunt-force, and elemental resistance.
4. "Power_AP" - Attack Potency, destructive capacity, energy projection, environmental destruction.
5. "Hax_Abilities" - Reality warping, space-time manipulation, mind control, soul attacks, regeneration, immortality, hax negation, existence erasure.
6. "Combat_I2Q" - Battle intelligence, tactics, martial proficiency, tactical deduction, skill mastery.
7. "Endurance_Stamina" - Prolonged combat exertion, pain tolerance, fighting through fatal injuries.
8. "Range" - Melee reach, projectile range, planetary/cosmic reach.
9. "Agility_Mobility" - Flight, acrobatics, teleportation, evasion, phasing.
10. "Weaknesses_AntiFeats" - Exploitable vulnerabilities, anti-feats, stamina drains, limits, kryptonite factors.

CRITICAL INSTRUCTIONS:
- Objective Feats Only: Filter out poetic metaphor and hyperbole (e.g. "strikes with the rage of a thousand suns" is NOT 1000 suns unless literally demonstrated).
- Raw Quantitative Metrics: Whenever a feat specifies an energy or destructive statement (e.g. "destroyed a mountain", "100 megatons"), speed statement (e.g. "Mach 5", "dodged lightning", "3x speed of light"), or range statement (e.g. "10 km", "planetary"), populate `raw_energy_statement`, `raw_speed_statement`, and `raw_range_statement` verbatim so the downstream physics engine can compute metric units.
- Hax Attributes: For abilities under `Hax_Abilities`, specify `activation_type` ("Active", "Passive", or "Triggered"), `activation_speed` (e.g. "Instant / Speed of thought", "Passive / Constant"), and set `durability_bypass=True` if it bypasses conventional physical defense.
- Equipment: Identify weapons, armor, artifacts, or gear into the `equipment` list with `type`, `is_standard`, `can_be_disarmed`, and set `is_equipment=True` + `equipment_name` on feats performed using that gear.
- Anti-Feats & Weaknesses: Always actively look for limitations, time limits, conditions, and vulnerabilities. Never leave `Weaknesses_AntiFeats` empty if any restriction exists in the text.
"""


class LLMFeatParser:
    """Stage 2 On-Demand LLM Parser using Gemini with strict Pydantic schemas."""

    DEFAULT_MODELS = [
        "gemini-3.5-flash",
        "gemini-3.8-flash",
        "gemini-2.5-flash-lite",
    ]

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: Optional[str] = None,
        client: Optional[genai.Client] = None,
    ):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.configured_model = model_name or os.getenv("GEMINI_MODEL")
        self._client = client

    @property
    def client(self) -> genai.Client:
        if self._client is None:
            if not self.api_key:
                raise ValueError(
                    "GEMINI_API_KEY not found in environment or constructor."
                )
            self._client = genai.Client(api_key=self.api_key)
        return self._client

    async def parse_character_thread(
        self,
        version_name: str,
        thread_text: str,
        source_url: str = "",
        extra_metadata: Optional[Dict[str, Any]] = None,
    ) -> CharacterFeatExtractionResult:
        """Parse raw respect thread text for a character version into structured feats.

        Args:
            version_name: Name of the character version/form (e.g. "Satoru Gojo (Jujutsu Kaisen)").
            thread_text: Raw markdown or text extracted from the respect thread.
            source_url: Canonical respect thread link.
            extra_metadata: Any additional context from raw_masterlist_data.

        Returns:
            CharacterFeatExtractionResult containing equipment, 10-category feats, and summary.
        """
        # Guard against empty / minimal content
        clean_text = (thread_text or "").strip()
        if len(clean_text) < 20:
            logger.warning(
                f"Thread text for '{version_name}' is too brief ({len(clean_text)} chars). Returning empty result."
            )
            return CharacterFeatExtractionResult(
                version_name=version_name,
                equipment=[],
                feats=[],
                narrative_summary=f"No substantive respect thread data available for {version_name}.",
            )

        # Check if text needs chunking (e.g., > 120,000 characters)
        if len(clean_text) > 120000:
            return await self._parse_chunked(version_name, clean_text, source_url)

        return await self._invoke_llm_single(version_name, clean_text, source_url)

    async def _invoke_llm_single(
        self,
        version_name: str,
        content: str,
        source_url: str = "",
    ) -> CharacterFeatExtractionResult:
        """Call Gemini model with structured output schema and temperature=0.0."""
        user_prompt = (
            f"Analyze the following Respect Thread for character version '{version_name}'.\n"
            f"Source URL: {source_url}\n\n"
            f"--- RESPECT THREAD CONTENT ---\n"
            f"{content}\n"
            f"--- END RESPECT THREAD CONTENT ---\n\n"
            f"Extract all equipment, combat feats into the 10 unified categories, and provide a concise combat summary."
        )

        candidate_models = []
        if self.configured_model:
            candidate_models.append(self.configured_model)
        for m in self.DEFAULT_MODELS:
            if m not in candidate_models:
                candidate_models.append(m)

        last_error = None
        thinking_cfg = (
            types.ThinkingConfig(thinking_budget=0)
            if hasattr(types, "ThinkingConfig")
            else None
        )

        for model in candidate_models:
            try:
                logger.info(f"Invoking Gemini model '{model}' for character '{version_name}'...")
                gen_config = types.GenerateContentConfig(
                    system_instruction=STAGE_2_EXTRACTION_SYSTEM_PROMPT,
                    response_mime_type="application/json",
                    response_schema=CharacterFeatExtractionResult,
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
                    parsed = CharacterFeatExtractionResult.model_validate_json(response.text)
                    # Enforce version_name if missing or generic
                    if not parsed.version_name or parsed.version_name == "string":
                        parsed.version_name = version_name
                    logger.info(
                        f"Successfully parsed {len(parsed.feats)} feats and {len(parsed.equipment)} equipment items for '{version_name}'."
                    )
                    return parsed
            except APIError as api_err:
                logger.warning(f"Gemini API error on model {model}: {api_err}")
                last_error = api_err
                # Try next candidate model if 503 / 429
                continue
            except Exception as exc:
                logger.error(f"Unexpected error parsing with model {model}: {exc}")
                last_error = exc
                continue

        raise RuntimeError(
            f"All candidate Gemini models failed to parse '{version_name}'. Last error: {last_error}"
        )

    async def _parse_chunked(
        self,
        version_name: str,
        full_text: str,
        source_url: str,
    ) -> CharacterFeatExtractionResult:
        """Split oversized thread text by headers, parse chunks, and merge results."""
        logger.info(f"Oversized thread text ({len(full_text)} chars) for '{version_name}'. Chunking by headers...")
        
        # Split on markdown headers (#, ##, ###) or double newlines if no headers
        chunks = re.split(r"\n(?=#{1,3}\s)", full_text)
        merged_chunks = []
        current = ""
        
        for part in chunks:
            if len(current) + len(part) < 60000:
                current += "\n" + part
            else:
                if current.strip():
                    merged_chunks.append(current.strip())
                current = part
        if current.strip():
            merged_chunks.append(current.strip())

        logger.info(f"Split into {len(merged_chunks)} logical chunks for '{version_name}'.")

        all_equipment: List[EquipmentItem] = []
        all_feats: List[ExtractedFeat] = []
        summaries: List[str] = []
        seen_equipment_names = set()

        for idx, chunk in enumerate(merged_chunks):
            sub_version_title = f"{version_name} (Section {idx + 1}/{len(merged_chunks)})"
            try:
                res = await self._invoke_llm_single(sub_version_title, chunk, source_url)
                for eq in res.equipment:
                    eq_key = eq.name.strip().lower()
                    if eq_key not in seen_equipment_names:
                        seen_equipment_names.add(eq_key)
                        all_equipment.append(eq)
                all_feats.extend(res.feats)
                if res.narrative_summary:
                    summaries.append(res.narrative_summary)
            except Exception as e:
                logger.warning(f"Error parsing chunk {idx + 1} for '{version_name}': {e}")

        combined_summary = " ".join(summaries[:3]) if summaries else f"Combat profile for {version_name}."

        return CharacterFeatExtractionResult(
            version_name=version_name,
            equipment=all_equipment,
            feats=all_feats,
            narrative_summary=combined_summary,
        )
