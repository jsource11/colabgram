"""The generate loop (S6): ask the model, validate its YAML, send the exact error back.

Only a script that passes ``normalize_script`` (what ``colabgram check`` runs) is
returned; nothing is saved here.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

from ..audio import PRESETS
from ..primitives import ScriptError
from ..script import FORMATS, TOP_LEVEL_KEYS, dump_script, normalize_script
from ..themes import UnknownThemeError, get_theme
from ..voice import ENGINES
from . import providers
from .catalog import build_system_prompt
from .providers import GenerateError

FENCE = re.compile(r"```[A-Za-z]*[ \t]*\n(.*?)```", re.S)
FIRST_KEY = re.compile(rf"^(?:{'|'.join(TOP_LEVEL_KEYS)})[ \t]*:", re.M)
MODEL_FILE_SUFFIXES = (".onnx", ".pt")


def extract_yaml(answer: str) -> str:
    """The YAML inside a model answer: the first fenced block, else from the first top-level key."""
    fenced = FENCE.search(answer)
    if fenced:
        return fenced.group(1)
    first = FIRST_KEY.search(answer)
    return answer[first.start():] if first else answer


def check_safety(data: Any) -> None:
    """Generated scripts may use music presets and voice engines/names only, never files."""
    if not isinstance(data, dict):
        return
    music = data.get("music")
    source = music.get("source") if isinstance(music, dict) else music
    if isinstance(source, str) and source not in PRESETS and Path(source).suffix:
        raise ScriptError(
            f"'music' must be a preset ({', '.join(sorted(PRESETS))}) or absent; "
            "a generated script cannot use audio files"
        )
    voice = data.get("voice")
    name = voice.get("voice") if isinstance(voice, dict) else voice
    if isinstance(name, str) and (
        name.lower().endswith(MODEL_FILE_SUFFIXES) or "/" in name or "\\" in name
    ):
        raise ScriptError(
            f"'voice' must be an engine ({', '.join(ENGINES)}) or a named voice like "
            "'es-MX-DaliaNeural'; a generated script cannot use voice model files"
        )


def _user_message(prompt: str, theme: str | None, fmt: str | None) -> str:
    asks = [f"Use theme {theme}." if theme else "", f"Use format {fmt}." if fmt else ""]
    extra = " ".join(a for a in asks if a)
    return f"{prompt}\n\n{extra}" if extra else prompt


def generate(
    prompt: str,
    provider: str,
    model: str | None = None,
    theme: str | None = None,
    fmt: str | None = None,
    attempts: int = 3,
    base_dir: str | Path | None = None,
) -> tuple[str, dict[str, Any], int]:
    """Return ``(yaml_text, script, calls)``: the validated YAML, its normalized script and
    the number of model calls it took. Raises GenerateError."""
    if provider not in providers.PROVIDERS:
        raise GenerateError(
            f"unknown provider {provider!r}; valid: {', '.join(providers.PROVIDERS)}"
        )
    if theme is not None:  # an override the model cannot fix: check it before any call
        try:
            get_theme(theme)
        except UnknownThemeError as exc:
            raise GenerateError(str(exc)) from None
    if fmt is not None and fmt not in FORMATS:
        raise GenerateError(f"unknown format '{fmt}'; valid: {', '.join(FORMATS)}")
    system = build_system_prompt(prompt)
    messages = [{"role": "user", "content": _user_message(prompt, theme, fmt)}]
    error = ""
    for attempt in range(1, attempts + 1):
        answer = providers.complete(provider, model, system, messages)
        try:
            try:
                data = yaml.safe_load(extract_yaml(answer))
            except yaml.YAMLError as exc:
                raise ScriptError(f"invalid YAML: {exc}") from None
            if isinstance(data, dict) and theme is not None:
                data = {**data, "theme": theme}
            if isinstance(data, dict) and fmt is not None:
                data = {**data, "format": fmt}
            check_safety(data)
            script = normalize_script(data, base_dir=base_dir)
        except ScriptError as exc:
            error = str(exc)
            messages += [
                {"role": "assistant", "content": answer},
                {"role": "user", "content": f"The script is invalid: {error}. "
                                            "Answer with the corrected full YAML only."},
            ]
            continue
        return dump_script(script), script, attempt
    raise GenerateError(f"no valid script after {attempts} attempts; last error: {error}")
