import json
from datetime import datetime
from pathlib import Path
from typing import Any

from src.judge import SCORE_KEYS


def create_run_dir(output_dir: str) -> Path:
    base_dir = Path(output_dir)
    base_dir.mkdir(parents=True, exist_ok=True)
    run_dir = base_dir / datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    run_dir.mkdir(parents=True, exist_ok=True)
    return run_dir


def save_json(path: Path, data: Any) -> None:
    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


def save_text(path: Path, content: str) -> None:
    with open(path, "w", encoding="utf-8") as file:
        file.write(content)


def save_run_artifacts(
    *,
    run_dir: Path,
    user_input: dict[str, Any],
    team_result: dict[str, Any] | None = None,
    baselines: list[dict[str, Any]] | None = None,
    judge_result: dict[str, Any] | None = None,
) -> str:
    save_json(run_dir / "input.json", user_input)

    steps = (team_result or {}).get("steps") or {}
    if "draft" in steps:
        save_json(run_dir / "team_draft.json", steps["draft"])
    if "review" in steps:
        save_json(run_dir / "team_review.json", steps["review"])
    if "final" in steps:
        save_json(run_dir / "team_final.json", steps["final"])

    for index, baseline in enumerate(baselines or [], start=1):
        save_json(run_dir / f"baseline_{index}.json", baseline)

    if judge_result:
        save_json(run_dir / "judge_results.json", judge_result)

    report = build_markdown_report(user_input, team_result, baselines or [], judge_result)
    save_text(run_dir / "report.md", report)
    return report


def build_markdown_report(
    user_input: dict[str, Any],
    team_result: dict[str, Any] | None,
    baselines: list[dict[str, Any]],
    judge_result: dict[str, Any] | None,
) -> str:
    lines = [
        "# 脚本质量对比报告",
        "",
        "## 1. 原始需求摘要",
        "",
        f"- 产品名称：{user_input.get('product_name', '')}",
        f"- 发布平台：{user_input.get('platform', '')}",
        f"- 视频时长：{user_input.get('video_duration', '')}",
        f"- 风格方向：{user_input.get('style', '')}",
        f"- 分镜数量：{user_input.get('shot_count', '')}",
        f"- 核心卖点：{'；'.join(user_input.get('selling_points') or [])}",
        "",
        "## 2. Team AI 流程摘要",
        "",
        "### 2.1 初稿",
        "",
        _json_block(_step_payload(team_result, "draft")),
        "",
        "### 2.2 审核意见",
        "",
        _json_block(_step_payload(team_result, "review")),
        "",
        "### 2.3 修正版",
        "",
        _json_block(_step_payload(team_result, "final")),
        "",
        "## 3. Baseline 输出",
        "",
    ]

    for index, baseline in enumerate(baselines, start=1):
        lines.extend([f"### Baseline {index}", "", _json_block(baseline.get("parsed") or baseline), ""])

    summary = (judge_result or {}).get("summary") or []
    lines.extend(
        [
            "## 4. Judge 匿名评分结果",
            "",
            "| 候选 | 来源 | 平均分 | hard_fail | 主要优点 | 主要问题 |",
            "|---|---|---|---|---|---|",
        ]
    )
    for row in summary:
        lines.append(
            f"| {row.get('候选', '')} | {row.get('来源', '')} | {row.get('平均分', '')} | "
            f"{row.get('hard_fail', '')} | {row.get('主要优点', '')} | {row.get('主要问题', '')} |"
        )

    lines.extend(
        [
            "",
            "## 5. 维度评分",
            "",
            "| 来源 | 卖点覆盖 | 相关性 | 逻辑 | 准确性 | 创意 | 可行性 | 节奏 | 品牌安全 | 总分 |",
            "|---|---|---|---|---|---|---|---|---|---|",
        ]
    )
    labels = {
        "selling_point_coverage": "卖点覆盖",
        "relevance": "相关性",
        "logic": "逻辑",
        "accuracy": "准确性",
        "creativity": "创意",
        "production_feasibility": "可行性",
        "rhythm": "节奏",
        "brand_safety": "品牌安全",
    }
    for row in summary:
        values = [str(row.get(key, "")) for key in SCORE_KEYS]
        lines.append(f"| {row.get('来源', '')} | {' | '.join(values)} | {row.get('平均分', '')} |")

    lines.extend(["", "## 6. 结论", ""])
    if summary:
        best = summary[0]
        team = next((row for row in summary if row.get("来源") == "Team AI"), None)
        best_baseline = next((row for row in summary if str(row.get("来源", "")).startswith("Baseline")), None)
        lines.append(f"- 最高分方案：{best.get('来源')}（{best.get('平均分')}）")
        if team and best_baseline:
            verdict = "是" if team.get("平均分", 0) > best_baseline.get("平均分", 0) else "否"
            lines.append(f"- Team AI 是否优于最高 Baseline：{verdict}")
        lines.append(f"- 主要提升点：{best.get('主要优点', '')}")
        lines.append(f"- 仍然存在的问题：{best.get('主要问题', '')}")
    else:
        lines.append("- 暂无 Judge 评分结果。")

    return "\n".join(lines)


def _step_payload(team_result: dict[str, Any] | None, step: str) -> Any:
    data = ((team_result or {}).get("steps") or {}).get(step)
    if not data:
        return {}
    return data.get("parsed") or data


def _json_block(data: Any) -> str:
    return "```json\n" + json.dumps(data, ensure_ascii=False, indent=2) + "\n```"
