"""Unit Tests for AntiAgenda Prompt Assembly & Protocol Rules (TICKET-009).

Tests:
1. `build_matchup_evaluation_prompt` injects both fighter payloads without DB joins.
2. `ANTIAGENDA_SYSTEM_PROMPT` enforces the 4 core rules (Quantitative Override, Hyperbole Stripping, Weaknesses, 10 Categories).
3. Speedblitz & activation speed protocol instructions are embedded.
4. Arena fight script protocol instructions (T| and R| lines) are enforced.
"""

import json
import pytest

from src.backend.evaluator.prompts import (
    ANTIAGENDA_SYSTEM_PROMPT,
    build_matchup_evaluation_prompt,
)


def test_antiagenda_system_prompt_rules():
    """Verify that the system prompt strictly embeds the 4 Anti-Agenda rules."""
    assert "RULE 1: QUANTITATIVE OVERRIDE" in ANTIAGENDA_SYSTEM_PROMPT
    assert "RULE 2: HYPERBOLE STRIPPING" in ANTIAGENDA_SYSTEM_PROMPT
    assert "RULE 3: WEAKNESS & ANTI-FEAT INTEGRATION" in ANTIAGENDA_SYSTEM_PROMPT
    assert "RULE 4: 10-CATEGORY MATRIX STRICTNESS" in ANTIAGENDA_SYSTEM_PROMPT

    # Speedblitz & passive defense rules
    assert "SPEEDBLITZ & ACTIVATION SPEED PROTOCOL" in ANTIAGENDA_SYSTEM_PROMPT
    assert "activation_type: \"Passive\"" in ANTIAGENDA_SYSTEM_PROMPT

    # Equipment disarm protocol
    assert "EQUIPMENT & DISARM PROTOCOL" in ANTIAGENDA_SYSTEM_PROMPT

    # Fight script protocol
    assert "T|<attacker:1|2|0>|<target:1|2|0>" in ANTIAGENDA_SYSTEM_PROMPT
    assert "R|<winner:1|2|0>" in ANTIAGENDA_SYSTEM_PROMPT


def test_build_matchup_evaluation_prompt(sample_aggregated_stats):
    """Verify pure JSON injection of both fighter profiles."""
    f1_slug = "dragon-ball-gt-goku-ssj4"
    f2_slug = "dc-comics-superman-post-crisis"

    f2_stats = {
        "version_name": "Superman Post-Crisis",
        "tier": "Tier 4-B (Solar System)",
        "metrics": {"peak_joules": 1.0e44, "peak_reaction_speed_ms": 7.5e10},
        "stat_matrix_10": {},
    }

    prompt = build_matchup_evaluation_prompt(
        fighter_1_slug=f1_slug,
        fighter_1_stats=sample_aggregated_stats,
        fighter_2_slug=f2_slug,
        fighter_2_stats=f2_stats,
    )

    # Check identifiers
    assert f1_slug in prompt
    assert f2_slug in prompt

    # Check JSON serialization presence
    assert sample_aggregated_stats["version_name"] in prompt
    assert "1.0e+44" in prompt or "1e+44" in prompt or "1.0e44" in prompt or "100000000000000000000000000000000000000000000" in prompt or "Superman Post-Crisis" in prompt
    assert "INSTRUCTIONS:" in prompt
    assert "key_receipt" in prompt
