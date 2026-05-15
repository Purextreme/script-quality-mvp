import json
import re
from dataclasses import dataclass
from typing import Any


@dataclass
class JsonParseResult:
    success: bool
    data: Any | None
    error: str | None
    raw_text: str


def parse_json_with_fallback(raw_text: str) -> JsonParseResult:
    text = (raw_text or "").strip()
    if not text:
        return JsonParseResult(False, None, "empty response", raw_text)

    try:
        return JsonParseResult(True, json.loads(text), None, raw_text)
    except json.JSONDecodeError as exc:
        direct_error = str(exc)

    for block in _extract_markdown_code_blocks(text):
        try:
            return JsonParseResult(True, json.loads(block.strip()), None, raw_text)
        except json.JSONDecodeError:
            continue

    block = _extract_first_balanced_json_object(text)
    if block:
        try:
            return JsonParseResult(True, json.loads(block), None, raw_text)
        except json.JSONDecodeError as exc:
            return JsonParseResult(False, None, f"JSON parse error after extraction: {exc}", raw_text)

    return JsonParseResult(False, None, f"JSON parse error: {direct_error}", raw_text)


def _extract_markdown_code_blocks(text: str) -> list[str]:
    pattern = re.compile(r"```(?:json|JSON)?\s*(.*?)```", re.DOTALL)
    return [match.group(1) for match in pattern.finditer(text)]


def _extract_first_balanced_json_object(text: str) -> str | None:
    start = text.find("{")
    if start == -1:
        return None

    depth = 0
    in_string = False
    escape = False

    for index in range(start, len(text)):
        char = text[index]
        if in_string:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == '"':
                in_string = False
            continue

        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start : index + 1]

    return None
