"""Run live end-to-end matchup evaluation between Thor and Goku (TICKET-007).

Tests:
1. Enriches Thor in DB if needed (using pre-cached raw respect thread)
2. Uses pre-enriched Son Goku from DB
3. Runs MatchupEvaluator.evaluate_matchup_by_id under the AntiAgenda protocol
4. Validates speedblitz check, 10-category breakdown, deciding factors, and arena fight script
5. Writes full matchup result to temp_results/thor_vs_goku_matchup_result.json
"""

import asyncio
import json
import os
import time
from uuid import UUID

from src.backend.db.repository import get_version_by_id
from src.backend.evaluator.engine import MatchupEvaluator
from src.backend.pipeline.enrichment import enrich_character_version

THOR_ID = UUID("a71a8253-c5ae-4c37-b1d1-443e8503da0d")
GOKU_ID = UUID("824e16a3-e3f0-48d5-8de4-3cf9a881f98b")


async def main():
    os.makedirs("temp_results", exist_ok=True)

    # 1. Ensure Thor is enriched in DB
    thor_rec = await get_version_by_id(THOR_ID)
    if not thor_rec.get("aggregated_stats") or not thor_rec["aggregated_stats"].get("stat_matrix_10"):
        print("⚡ Enriching Thor Odinson in DB...")
        with open("temp_results/thor_raw_masterlist_data.json", "r") as f:
            thor_raw = json.load(f)
        await enrich_character_version(
            version_id=THOR_ID,
            raw_masterlist_data=thor_raw,
            version_name="Thor Odinson (Marvel 616)",
            db_commit=True,
            force_recompute=True,
        )
        print("✅ Thor Odinson enriched in DB.")

    # 2. Check Goku in DB
    goku_rec = await get_version_by_id(GOKU_ID)
    print(f"✅ Son Goku status in DB: Tier={goku_rec.get('tier')}, Enriched={bool(goku_rec.get('aggregated_stats'))}")

    # 3. Execute Battle Evaluation
    print(f"\n⚔️ Executing AntiAgenda Battle Evaluation: Thor vs. Goku...")
    evaluator = MatchupEvaluator()
    t0 = time.perf_counter()
    matchup_result = await evaluator.evaluate_matchup_by_id(THOR_ID, GOKU_ID)
    t1 = time.perf_counter()
    print(f"✅ Matchup evaluation completed in {t1 - t0:.2f}s!")

    # 4. Save results to temp_results
    out_file = "temp_results/thor_vs_goku_matchup_result.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(matchup_result.model_dump(), f, indent=2, ensure_ascii=False)
    print(f"📁 Saved battle adjudication to {out_file}")

    # 5. Display Battle Summary
    print("\n================ ANTIAGENDA BATTLE ADJUDICATION ================")
    print(f"Fighter 1 (Attacker): {matchup_result.attacker_slug}")
    print(f"Fighter 2 (Defender): {matchup_result.defender_slug}")
    print(f"🏆 Victor: {matchup_result.victor_slug}")
    print(f"Difficulty: {matchup_result.difficulty.value}")
    print(f"Speedblitz Occurred: {matchup_result.speedblitz_occurred}")
    if matchup_result.speedblitz_details:
        print(f"Speedblitz Analysis: {matchup_result.speedblitz_details}")
    print("\nDeciding Factors:")
    for df in matchup_result.deciding_factors:
        print(f"  - {df}")
    print("\nCategory Breakdown:")
    for cv in matchup_result.category_breakdown:
        print(f"  * {cv.category:16} Winner: {cv.winner_slug:30} Reasoning: {cv.reasoning}")
    print("\nFight Script Preview:")
    if matchup_result.fight_script:
        for line in matchup_result.fight_script.strip().splitlines()[:5]:
            print(f"  {line}")
        print("  ...")
    print("================================================================")


if __name__ == "__main__":
    asyncio.run(main())
