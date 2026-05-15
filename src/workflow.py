from typing import Any, Callable

from src.openrouter_client import ChatCompletionResult, call_chat_completion
from src.prompts import (
    build_baseline_messages,
    build_drafter_messages,
    build_refiner_messages,
    build_reviewer_messages,
    get_effective_prompt,
)
from src.utils_json import parse_json_with_fallback

ProgressCallback = Callable[[str], None]


def run_team_ai(
    *,
    user_input: dict[str, Any],
    endpoint: str,
    api_key: str,
    models: dict[str, str],
    generation: dict[str, Any],
    prompts: dict[str, str] | None = None,
    progress: ProgressCallback | None = None,
) -> dict[str, Any]:
    result: dict[str, Any] = {"steps": {}, "errors": []}
    prompt_config = prompts or {}

    draft = _call_json_step(
        step_name="team_draft",
        endpoint=endpoint,
        api_key=api_key,
        model=models.get("drafter", ""),
        messages=build_drafter_messages(
            user_input,
            get_effective_prompt("drafter", prompt_config.get("drafter")),
        ),
        generation=generation,
        progress=progress,
    )
    result["steps"]["draft"] = draft
    if not draft["api_success"]:
        result["errors"].append(draft["error"])
        return result

    review_input = draft["parsed"] if draft["json_success"] else draft["content"]
    review = _call_json_step(
        step_name="team_review",
        endpoint=endpoint,
        api_key=api_key,
        model=models.get("reviewer", ""),
        messages=build_reviewer_messages(
            user_input,
            review_input,
            get_effective_prompt("reviewer", prompt_config.get("reviewer")),
        ),
        generation=generation,
        progress=progress,
    )
    result["steps"]["review"] = review
    if not review["api_success"]:
        result["errors"].append(review["error"])
        return result

    final = _call_json_step(
        step_name="team_final",
        endpoint=endpoint,
        api_key=api_key,
        model=models.get("refiner", ""),
        messages=build_refiner_messages(
            user_input,
            review_input,
            review["parsed"] if review["json_success"] else review["content"],
            get_effective_prompt("refiner", prompt_config.get("refiner")),
        ),
        generation=generation,
        progress=progress,
    )
    result["steps"]["final"] = final
    if not final["api_success"]:
        result["errors"].append(final["error"])

    return result


def run_baselines(
    *,
    user_input: dict[str, Any],
    endpoint: str,
    api_key: str,
    models: list[str],
    generation: dict[str, Any],
    prompts: dict[str, str] | None = None,
    progress: ProgressCallback | None = None,
) -> list[dict[str, Any]]:
    outputs = []
    prompt_config = prompts or {}
    for index, model in enumerate([m for m in models if m.strip()], start=1):
        outputs.append(
            _call_json_step(
                step_name=f"baseline_{index}",
                endpoint=endpoint,
                api_key=api_key,
                model=model,
                messages=build_baseline_messages(
                    user_input,
                    get_effective_prompt("baseline", prompt_config.get("baseline")),
                ),
                generation=generation,
                progress=progress,
            )
        )
    return outputs


def test_model(
    *,
    role: str,
    model: str,
    endpoint: str,
    api_key: str,
    generation: dict[str, Any],
) -> dict[str, Any]:
    base = call_chat_completion(
        endpoint=endpoint,
        api_key=api_key,
        model=model,
        messages=[{"role": "user", "content": "请只回复：OK"}],
        temperature=0,
        max_tokens=32,
        timeout_seconds=int(generation.get("timeout_seconds", 120)),
    )
    json_result = call_chat_completion(
        endpoint=endpoint,
        api_key=api_key,
        model=model,
        messages=[
            {
                "role": "user",
                "content": '请严格输出 JSON：\n{\n  "status": "ok",\n  "model_ready": true\n}\n不要输出任何额外解释。',
            }
        ],
        temperature=0,
        max_tokens=128,
        timeout_seconds=int(generation.get("timeout_seconds", 120)),
    )
    parsed = parse_json_with_fallback(json_result.content) if json_result.success else None
    errors = [item for item in [base.error, json_result.error, parsed.error if parsed else None] if item]
    return {
        "角色": role,
        "模型": model,
        "基础测试": "通过" if base.success and base.content.strip() else "失败",
        "JSON 测试": "通过" if json_result.success and parsed and parsed.success else "失败",
        "响应时间": round(base.latency_seconds + json_result.latency_seconds, 2),
        "错误信息": "\n".join(errors),
    }


def _call_json_step(
    *,
    step_name: str,
    endpoint: str,
    api_key: str,
    model: str,
    messages: list[dict[str, str]],
    generation: dict[str, Any],
    progress: ProgressCallback | None,
) -> dict[str, Any]:
    if progress:
        progress(f"正在运行 {step_name}: {model}")

    api_result = call_chat_completion(
        endpoint=endpoint,
        api_key=api_key,
        model=model,
        messages=messages,
        temperature=float(generation.get("temperature", 0.7)),
        max_tokens=int(generation.get("max_tokens", 4000)),
        timeout_seconds=int(generation.get("timeout_seconds", 120)),
    )
    return _normalize_step_result(model, api_result)


def _normalize_step_result(model: str, api_result: ChatCompletionResult) -> dict[str, Any]:
    parsed = parse_json_with_fallback(api_result.content) if api_result.success else None
    finish_reason = _get_finish_reason(api_result.raw_response)
    parse_error = parsed.error if parsed and not parsed.success else None
    error = api_result.error or parse_error
    if parse_error and finish_reason["finish_reason"] == "length":
        error = (
            "模型输出被 max_tokens 截断，导致 JSON 不完整。"
            f"finish_reason={finish_reason['finish_reason']}; "
            f"native_finish_reason={finish_reason['native_finish_reason']}; "
            f"原始解析错误：{parse_error}。"
            "建议提高 max_tokens、减少分镜数量，或让 Prompt 要求更短输出。"
        )
    return {
        "model": model,
        "api_success": api_result.success,
        "json_success": bool(parsed and parsed.success),
        "content": api_result.content,
        "parsed": parsed.data if parsed and parsed.success else None,
        "raw_response": api_result.raw_response,
        "error": error,
        "latency_seconds": round(api_result.latency_seconds, 3),
    }


def _get_finish_reason(raw_response: dict[str, Any]) -> dict[str, str | None]:
    try:
        choice = raw_response["choices"][0]
    except (KeyError, IndexError, TypeError):
        return {"finish_reason": None, "native_finish_reason": None}
    return {
        "finish_reason": choice.get("finish_reason"),
        "native_finish_reason": choice.get("native_finish_reason"),
    }
