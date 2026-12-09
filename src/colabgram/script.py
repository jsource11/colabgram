"""Script documents: the dict/YAML form of a whole video."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from .primitives import ScriptError, normalize_scene, serialize_scene
from .themes import DEFAULT_THEME, UnknownThemeError, get_theme

TOP_LEVEL_KEYS = ("theme", "pace", "scenes")


def normalize_script(data: Any) -> dict[str, Any]:
    """Validate a whole script and return ``{"theme", "pace", "scenes": [normalized]}``."""
    if not isinstance(data, dict):
        raise ScriptError("script must be a mapping with a 'scenes' list")
    unknown = sorted(set(data) - set(TOP_LEVEL_KEYS))
    if unknown:
        raise ScriptError(
            f"unknown top-level key '{unknown[0]}'; valid: {', '.join(TOP_LEVEL_KEYS)}"
        )
    theme = data.get("theme", DEFAULT_THEME)
    try:
        get_theme(theme)
    except UnknownThemeError as exc:
        raise ScriptError(str(exc)) from None
    pace = data.get("pace", 1.0)
    if isinstance(pace, bool) or not isinstance(pace, (int, float)) or pace <= 0:
        raise ScriptError("'pace' must be a number > 0 (2 = twice as slow)")
    scenes = data.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        raise ScriptError("'scenes' must be a non-empty list")
    return {
        "theme": theme,
        "pace": float(pace),
        "scenes": [normalize_scene(i, raw) for i, raw in enumerate(scenes)],
    }


def serialize_script(script: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {"theme": script["theme"]}
    if script["pace"] != 1.0:
        out["pace"] = script["pace"]
    out["scenes"] = [serialize_scene(s) for s in script["scenes"]]
    return out


def load_script(path: str | Path) -> dict[str, Any]:
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ScriptError(f"cannot read script '{path}': {exc.strerror}") from None
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ScriptError(f"invalid YAML in '{path}': {exc}") from None
    return normalize_script(data)


def dump_script(script: dict[str, Any]) -> str:
    return yaml.safe_dump(serialize_script(script), sort_keys=False, allow_unicode=True)
