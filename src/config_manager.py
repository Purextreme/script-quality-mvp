from pathlib import Path
from typing import Any

import yaml

CONFIG_PATH = Path("config.yaml")
PROMPT_ROLES = ["drafter", "reviewer", "refiner", "baseline", "judge"]

DEFAULT_CONFIG: dict[str, Any] = {
    "api": {"endpoint": "https://openrouter.ai/api/v1/chat/completions"},
    "models": {
        "team_ai": {"drafter": "", "reviewer": "", "refiner": ""},
        "baselines": ["", ""],
        "judges": ["", "", ""],
    },
    "generation": {
        "temperature": 0.7,
        "max_tokens": 4000,
        "timeout_seconds": 120,
        "max_revision_rounds": 1,
    },
    "app": {"save_runs": True, "output_dir": "runs"},
    "prompts": {role: "" for role in PROMPT_ROLES},
}


def load_config() -> dict[str, Any]:
    if CONFIG_PATH.exists():
        with open(CONFIG_PATH, "r", encoding="utf-8") as file:
            loaded = yaml.safe_load(file) or {}
    else:
        loaded = {}
    return ensure_config_shape(loaded)


def save_config(config: dict[str, Any]) -> None:
    shaped = ensure_config_shape(config)
    with open(CONFIG_PATH, "w", encoding="utf-8") as file:
        yaml.safe_dump(shaped, file, allow_unicode=True, sort_keys=False)


def get_prompt_config(config: dict[str, Any], role: str) -> str:
    return str(ensure_config_shape(config).get("prompts", {}).get(role, "") or "")


def set_prompt_config(config: dict[str, Any], role: str, prompt: str) -> dict[str, Any]:
    shaped = ensure_config_shape(config)
    shaped["prompts"][role] = prompt
    return shaped


def ensure_config_shape(config: dict[str, Any]) -> dict[str, Any]:
    shaped = _deep_merge(DEFAULT_CONFIG, config or {})
    shaped["prompts"] = shaped.get("prompts") or {}
    for role in PROMPT_ROLES:
        shaped["prompts"].setdefault(role, "")
    return shaped


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged: dict[str, Any] = {}
    for key, value in base.items():
        if isinstance(value, dict):
            merged[key] = _deep_merge(value, override.get(key, {}) if isinstance(override.get(key), dict) else {})
        else:
            merged[key] = override.get(key, value)
    for key, value in override.items():
        if key not in merged:
            merged[key] = value
    return merged
