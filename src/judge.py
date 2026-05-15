import random
from collections import defaultdict
from typing import Any

from src.openrouter_client import call_chat_completion
from src.prompts import build_judge_messages, get_effective_prompt
from src.utils_json import parse_json_with_fallback

SCORE_KEYS = [
    "selling_point_coverage",
    "relevance",
    "logic",
    "accuracy",
    "creativity",
    "production_feasibility",
    "rhythm",
    "brand_safety",
]


def build_anonymous_candidates(team_result: dict[str, Any] | None, baselines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    candidates = []
    team_final = ((team_result or {}).get("steps") or {}).get("final")
    if team_final and (team_final.get("parsed") or team_final.get("content")):
        candidates.append(
            {
                "source": "Team AI",
                "script": team_final.get("parsed") or team_final.get("content"),
            }
        )

    for index, baseline in enumerate(baselines, start=1):
        if baseline.get("parsed") or baseline.get("content"):
            candidates.append(
                {
                    "source": f"Baseline {index}",
                    "script": baseline.get("parsed") or baseline.get("content"),
                }
            )

    random.shuffle(candidates)
    for index, candidate in enumerate(candidates):
        candidate["candidate_id"] = chr(ord("A") + index)
    return candidates


def run_judges(
    *,
    user_input: dict[str, Any],
    candidates: list[dict[str, Any]],
    judge_models: list[str],
    endpoint: str,
    api_key: str,
    generation: dict[str, Any],
    prompts: dict[str, str] | None = None,
    progress=None,
) -> dict[str, Any]:
    individual_results = []
    prompt_config = prompts or {}
    for judge_index, model in enumerate([m for m in judge_models if m.strip()], start=1):
        for candidate in candidates:
            if progress:
                progress(f"正在运行 judge_{judge_index}: {model} -> Candidate {candidate['candidate_id']}")
            api_result = call_chat_completion(
                endpoint=endpoint,
                api_key=api_key,
                model=model,
                messages=build_judge_messages(
                    user_input,
                    candidate["candidate_id"],
                    candidate["script"],
                    get_effective_prompt("judge", prompt_config.get("judge")),
                ),
                temperature=0,
                max_tokens=int(generation.get("max_tokens", 4000)),
                timeout_seconds=int(generation.get("timeout_seconds", 120)),
            )
            parsed = parse_json_with_fallback(api_result.content) if api_result.success else None
            individual_results.append(
                {
                    "judge_model": model,
                    "candidate_id": candidate["candidate_id"],
                    "source": candidate["source"],
                    "api_success": api_result.success,
                    "json_success": bool(parsed and parsed.success),
                    "parsed": parsed.data if parsed and parsed.success else None,
                    "content": api_result.content,
                    "error": api_result.error or (parsed.error if parsed and not parsed.success else None),
                    "latency_seconds": round(api_result.latency_seconds, 3),
                }
            )

    return {
        "candidates": candidates,
        "individual_results": individual_results,
        "summary": summarize_judge_results(individual_results),
    }


def summarize_judge_results(individual_results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    source_by_candidate = {}
    for item in individual_results:
        if item.get("parsed"):
            grouped[item["candidate_id"]].append(item["parsed"])
            source_by_candidate[item["candidate_id"]] = item.get("source", "")

    summary = []
    for candidate_id, scores in grouped.items():
        dimension_totals = {key: 0.0 for key in SCORE_KEYS}
        total_score = 0.0
        hard_fail = False
        strengths: list[str] = []
        weaknesses: list[str] = []

        for score in scores:
            total_score += float(score.get("total_score") or 0)
            hard_fail = hard_fail or bool(score.get("hard_fail"))
            strengths.extend(score.get("strengths") or [])
            weaknesses.extend(score.get("weaknesses") or [])
            dimensions = score.get("scores") or {}
            for key in SCORE_KEYS:
                dimension_totals[key] += float(dimensions.get(key) or 0)

        count = max(len(scores), 1)
        row = {
            "候选": candidate_id,
            "来源": source_by_candidate.get(candidate_id, ""),
            "平均分": round(total_score / count, 2),
            "hard_fail": hard_fail,
            "主要优点": "；".join(strengths[:3]),
            "主要问题": "；".join(weaknesses[:3]),
        }
        for key in SCORE_KEYS:
            row[key] = round(dimension_totals[key] / count, 2)
        summary.append(row)

    return sorted(summary, key=lambda row: row["平均分"], reverse=True)
