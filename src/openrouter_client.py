import time
from dataclasses import dataclass
from typing import Any

import requests


@dataclass
class ChatCompletionResult:
    success: bool
    content: str
    raw_response: dict[str, Any]
    error: str | None
    latency_seconds: float


def call_chat_completion(
    *,
    endpoint: str,
    api_key: str,
    model: str,
    messages: list[dict[str, str]],
    temperature: float,
    max_tokens: int,
    timeout_seconds: int,
) -> ChatCompletionResult:
    started = time.perf_counter()

    if not endpoint.strip():
        return _error("endpoint is empty", started)
    if not api_key.strip():
        return _error("API key is empty", started)
    if not model.strip():
        return _error("model is empty", started)

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "http://localhost:8501",
        "X-Title": "Script Quality MVP",
    }
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }

    try:
        response = requests.post(
            endpoint,
            headers=headers,
            json=payload,
            timeout=timeout_seconds,
        )
    except requests.Timeout:
        return _error("timeout", started)
    except requests.RequestException as exc:
        return _error(f"request error: {exc}", started)

    latency = time.perf_counter() - started
    response_text = response.text

    try:
        raw_response = response.json()
    except ValueError as exc:
        raw_response = {"raw_text": response_text}
        return ChatCompletionResult(
            False,
            "",
            raw_response,
            f"JSON parse error from API response: HTTP {response.status_code}; body={response_text}; error={exc}",
            latency,
        )

    if response.status_code >= 400:
        return ChatCompletionResult(
            False,
            "",
            raw_response,
            _format_http_error(response.status_code, response_text),
            latency,
        )

    try:
        content = raw_response["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        return ChatCompletionResult(
            False,
            "",
            raw_response,
            f"unexpected API response shape: {exc}; body={response_text}",
            latency,
        )

    return ChatCompletionResult(True, content or "", raw_response, None, latency)


def _error(message: str, started: float) -> ChatCompletionResult:
    return ChatCompletionResult(False, "", {}, message, time.perf_counter() - started)


def _format_http_error(status_code: int, response_text: str) -> str:
    known = {
        401: "401 Unauthorized",
        402: "402 Insufficient credits",
        404: "404 Model not found",
        429: "429 Rate limited",
    }
    label = known.get(status_code, f"HTTP {status_code}")
    return f"{label}; body={response_text}"
