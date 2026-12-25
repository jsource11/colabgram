"""Script documents: the dict/YAML form of a whole video."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import math
import re
import reprlib

import yaml

from .primitives import ScriptError, normalize_scene, serialize_scene
from .themes import (
    BACKGROUNDS,
    DEFAULT_BACKGROUND,
    DEFAULT_THEME,
    PALETTE_ROLES,
    UnknownThemeError,
    get_theme,
    theme_background,
)

TOP_LEVEL_KEYS = (
    "theme", "pace", "palette", "font", "background", "music", "voice", "subtitles", "format",
    "export", "transition", "brand", "progress", "shorts", "scenes",
)
SUBTITLE_MODES = ("srt", "burn")  # srt: sidecar file only; burn: also drawn into the video
FORMATS = ("landscape", "vertical", "square")  # 16:9, 9:16, 1:1
EXPORTS = ("gif", "thumbnail")  # extra files written next to the mp4
TRANSITIONS = ("sweep", "dissolve", "fade", "particles", "dissolve_particles")  # how a scene's content leaves
DEFAULT_TRANSITION = "dissolve"
KEEP_TYPES = ("equation", "shape", "plot", "text")  # primitives a kept stage carries between
EDGE_VOICE = re.compile(r"[a-z]{2,3}-[A-Za-z]{2,4}(-[A-Za-z]+)?-\w+Neural")
PIPER_VOICE = re.compile(r"[a-z]{2,3}_[A-Z]{2}-\w+-(x_low|low|medium|high)")
HEX_COLOR = re.compile(r"#(?:[0-9a-f]{3}|[0-9a-f]{6})")
MUSIC_KEYS = ("source", "volume", "fade", "seed")
MUSIC_DEFAULTS = {"volume": 0.35, "fade": 2.0}
_SHORT_REPR = reprlib.Repr(maxlevel=2, maxlist=4, maxtuple=4, maxdict=4, maxset=4, maxother=60)


def _shown(value: Any) -> str:
    """``value`` quoted for an error message; non-text values are cut, never expanded in full.

    A YAML answer can nest aliases so a small text expands to millions of items when printed.
    """
    return f"'{value}'" if isinstance(value, str) else f"'{_SHORT_REPR.repr(value)}'"
BRAND_POSITIONS = ("top_left", "top_right", "bottom_left", "bottom_right")
BRAND_SIZES = ("compact", "normal")
BRAND_KEYS = (*BRAND_POSITIONS, "size", "line_color", "line_opacity")
BRAND_DEFAULTS = {"size": "compact", "line_color": "#3f5f5a", "line_opacity": 0.3}
PROGRESS_KEYS = ("color_from", "color_to")  # unset: the theme's secondary -> primary


def _number(value: Any) -> bool:
    return not isinstance(value, bool) and isinstance(value, (int, float))


def normalize_music(raw: Any, base_dir: str | Path | None = None) -> dict[str, Any] | None:
    """Validate the ``music`` key.

    Returns ``None`` (silence) or ``{"source", "volume", "fade", "seed", "path"}`` where
    ``path`` is the resolved audio file (``None`` for a synthesized preset) and ``seed`` is
    ``None`` for files. Relative file paths resolve against ``base_dir`` (the script's
    folder for YAML) or the current directory.
    """
    from .audio import PRESETS
    from .audio.mix import AUDIO_EXTENSIONS

    if raw is None:
        return None
    if isinstance(raw, str) and raw:
        raw = {"source": raw}
    if not isinstance(raw, dict):
        raise ScriptError(
            "'music' must be a preset name, an audio file path or a mapping with 'source'"
        )
    unknown = [k for k in raw if k not in MUSIC_KEYS]
    if unknown:
        raise ScriptError(
            f"'music' has unknown key '{unknown[0]}'; valid: {', '.join(MUSIC_KEYS)}"
        )
    if "source" not in raw:
        raise ScriptError("'music' mapping needs 'source' (a preset name or an audio file path)")
    source = raw["source"]
    if not isinstance(source, str) or not source.strip():
        raise ScriptError("'music.source' must be a preset name or an audio file path")
    volume = raw.get("volume", MUSIC_DEFAULTS["volume"])
    if not _number(volume) or not 0 <= volume <= 1:
        raise ScriptError("'music.volume' must be a number between 0 and 1")
    fade = raw.get("fade", MUSIC_DEFAULTS["fade"])
    if not _number(fade) or not 0 <= fade < float("inf"):
        raise ScriptError("'music.fade' must be a number of seconds >= 0")
    seed = raw.get("seed")
    if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int) or seed < 0):
        raise ScriptError("'music.seed' must be an integer >= 0")
    music = {"source": source, "volume": float(volume), "fade": float(fade)}
    if source in PRESETS:
        return {**music, "seed": seed or 0, "path": None}
    suffix = Path(source).suffix.lower()
    if not suffix:
        raise ScriptError(
            f"'music' unknown preset '{source}'; valid presets: {', '.join(sorted(PRESETS))} "
            "(or give an audio file path)"
        )
    if suffix not in AUDIO_EXTENSIONS:
        raise ScriptError(
            f"'music' file '{source}' is not a supported audio format; "
            f"use one of: {', '.join(AUDIO_EXTENSIONS)}"
        )
    path = Path(source).expanduser()
    if not path.is_absolute():
        path = Path(base_dir or Path.cwd()) / path
    path = path.resolve()
    if not path.is_file():
        raise ScriptError(f"'music' file not found: '{path}'")
    if seed is not None:
        raise ScriptError("'music.seed' only applies to preset music")
    return {**music, "seed": None, "path": str(path)}


def normalize_palette(raw: Any) -> dict[str, str] | None:
    """Validate the ``palette`` key: color role -> hex color, overriding the theme."""
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ScriptError(
            "'palette' must be a mapping of color roles to hex colors, e.g. {primary: '#ff2e93'}"
        )
    palette: dict[str, str] = {}
    for role, value in raw.items():
        if role not in PALETTE_ROLES:
            raise ScriptError(
                f"'palette' has unknown color role '{role}'; valid: {', '.join(PALETTE_ROLES)}"
            )
        palette[role] = _hex_color(f"palette.{role}", value)
    return palette or None


def _hex_color(where: str, value: Any) -> str:
    """``value`` as a lowercase hex color, or the error naming the key ``where``."""
    color = value.lower() if isinstance(value, str) else None
    if color is None or not HEX_COLOR.fullmatch(color):
        shown = f"'{value}'" if isinstance(value, str) else _SHORT_REPR.repr(value)
        raise ScriptError(f"'{where}' must be a hex color like '#ff2e93', got {shown}")
    return color


def normalize_brand(raw: Any) -> dict[str, Any] | None:
    """Validate the ``brand`` key: a text (top_left) or a mapping of BRAND_KEYS.

    Returns ``None`` (no brand frame) or a dict with every key of BRAND_KEYS, in that order
    (positions ``None`` when unset; at least one is set).
    """
    if raw is None:
        return None
    if isinstance(raw, str):
        raw = {"top_left": raw}
    if not isinstance(raw, dict):
        raise ScriptError(f"'brand' must be a text or a mapping with: {', '.join(BRAND_KEYS)}")
    unknown = [k for k in raw if k not in BRAND_KEYS]
    if unknown:
        raise ScriptError(f"'brand' has unknown key '{unknown[0]}'; valid: {', '.join(BRAND_KEYS)}")
    brand: dict[str, Any] = {}
    for key in BRAND_POSITIONS:
        value = raw.get(key)
        if value is not None and (not isinstance(value, str) or not value.strip()):
            raise ScriptError(f"'brand.{key}' must be a non-empty string")
        brand[key] = value
    if all(brand[key] is None for key in BRAND_POSITIONS):
        raise ScriptError(f"'brand' needs at least one of: {', '.join(BRAND_POSITIONS)}")
    size = raw.get("size", BRAND_DEFAULTS["size"])
    if not isinstance(size, str) or size not in BRAND_SIZES:
        raise ScriptError(f"unknown brand size '{size}'; valid: {', '.join(BRAND_SIZES)}")
    brand["size"] = size
    color = raw.get("line_color", BRAND_DEFAULTS["line_color"])
    brand["line_color"] = _hex_color("brand.line_color", color)
    opacity = raw.get("line_opacity", BRAND_DEFAULTS["line_opacity"])
    if not _number(opacity) or not 0 <= opacity <= 1:
        raise ScriptError("'brand.line_opacity' must be a number between 0 and 1")
    brand["line_opacity"] = float(opacity)
    return brand


def serialize_brand(brand: dict[str, Any]) -> Any:
    """Inverse of normalize_brand: the top_left text alone when nothing else is set."""
    out = {k: v for k, v in brand.items() if v is not None and BRAND_DEFAULTS.get(k) != v}
    return out["top_left"] if list(out) == ["top_left"] else out


def normalize_progress(raw: Any) -> dict[str, Any] | None:
    """Validate the ``progress`` key: ``true`` or a mapping of PROGRESS_KEYS (hex colors).

    Returns ``None`` (absent or ``false``: no bar) or a dict with both keys (``None`` = the
    theme's color).
    """
    if raw is None or raw is False:
        return None
    if raw is True:
        raw = {}
    if not isinstance(raw, dict):
        raise ScriptError(f"'progress' must be true or a mapping with: {', '.join(PROGRESS_KEYS)}")
    unknown = [k for k in raw if k not in PROGRESS_KEYS]
    if unknown:
        raise ScriptError(
            f"'progress' has unknown key '{unknown[0]}'; valid: {', '.join(PROGRESS_KEYS)}"
        )
    return {
        key: None if raw.get(key) is None else _hex_color(f"progress.{key}", raw[key])
        for key in PROGRESS_KEYS
    }


def serialize_progress(progress: dict[str, Any]) -> Any:
    """Inverse of normalize_progress: ``true`` when both colors are the theme's."""
    out = {k: v for k, v in progress.items() if v is not None}
    return out or True


def normalize_font(raw: Any) -> str | None:
    """Validate the ``font`` key: one of the bundled fonts (overrides the theme font)."""
    from .fonts import FONTS

    if raw is None:
        return None
    if not isinstance(raw, str):
        raise ScriptError(f"'font' must be one of the bundled fonts: {', '.join(FONTS)}")
    if raw not in FONTS:
        raise ScriptError(f"unknown font '{raw}'; valid fonts: {', '.join(FONTS)}")
    return raw


def normalize_background(raw: Any, default: dict[str, Any] | None = None) -> dict[str, Any]:
    """Validate the ``background`` key: a style name or {style, grain, vignette}.

    ``default`` (the theme's background, see ``theme_background``) fills what is missing.
    """
    default = default or DEFAULT_BACKGROUND
    keys = tuple(DEFAULT_BACKGROUND)
    if raw is None:
        return dict(default)
    if isinstance(raw, str):
        raw = {"style": raw}
    if not isinstance(raw, dict):
        raise ScriptError(
            f"'background' must be a style name or a mapping with: {', '.join(keys)}"
        )
    unknown = [k for k in raw if k not in keys]
    if unknown:
        raise ScriptError(f"'background' has unknown key '{unknown[0]}'; valid: {', '.join(keys)}")
    background = {**default, **raw}
    if not isinstance(background["style"], str) or background["style"] not in BACKGROUNDS:
        raise ScriptError(
            f"unknown background style {_shown(background['style'])}; "
            f"valid: {', '.join(BACKGROUNDS)}"
        )
    for key in ("grain", "vignette"):
        value = background[key]
        if not _number(value) or not 0 <= value <= 1:
            raise ScriptError(f"'background.{key}' must be a number between 0 and 1")
        background[key] = float(value)
    return background


def serialize_background(background: dict[str, Any]) -> Any:
    """Inverse of normalize_background: style shorthand when grain/vignette are off."""
    if background["grain"] == 0 and background["vignette"] == 0:
        return background["style"]
    return dict(background)


def serialize_music(music: dict[str, Any] | None) -> Any:
    """Inverse of normalize_music: preset shorthand when everything is default."""
    if music is None:
        return None
    out: dict[str, Any] = {"source": music["source"]}
    for key, default in MUSIC_DEFAULTS.items():
        if music[key] != default:
            out[key] = music[key]
    if music["seed"]:
        out["seed"] = music["seed"]
    return out["source"] if len(out) == 1 else out


def normalize_voice(raw: Any, base_dir: str | Path | None = None) -> dict[str, Any] | None:
    """Validate the ``voice`` key: ``None`` or ``{"engine", "voice"}`` plus ``speed`` and
    ``pause_ms`` (omnivoice only) when not default.

    A piper voice is a downloadable name or a ``.onnx`` model path, an omnivoice voice is the
    bundled ``colabgram`` or a ``.pt`` file; paths resolve against ``base_dir`` (the script's
    folder for YAML) and must exist.
    """
    from .voice import (
        DEFAULT_PAUSE_MS,
        DEFAULT_SPEEDS,
        DEFAULT_VOICES,
        ENGINES,
        PAUSE_RANGE,
        SPEED_RANGE,
        VOICE_KEYS,
    )

    if raw is None:
        return None
    if isinstance(raw, str):
        raw = {"engine": raw}
    if not isinstance(raw, dict):
        raise ScriptError(
            f"'voice' must be an engine name ({', '.join(ENGINES)}) "
            f"or a mapping with: {', '.join(VOICE_KEYS)}"
        )
    unknown = [k for k in raw if k not in VOICE_KEYS]
    if unknown:
        raise ScriptError(f"'voice' has unknown key '{unknown[0]}'; valid: {', '.join(VOICE_KEYS)}")
    if "engine" not in raw:
        raise ScriptError(f"'voice' needs an 'engine': {', '.join(ENGINES)}")
    engine = raw["engine"]
    if engine not in ENGINES:
        raise ScriptError(f"unknown voice engine '{engine}'; valid: {', '.join(ENGINES)}")
    name = raw.get("voice") or DEFAULT_VOICES[engine]
    if not isinstance(name, str):
        raise ScriptError(f"'voice.voice' must be a text, got {_SHORT_REPR.repr(name)}")
    if engine == "edge" and not EDGE_VOICE.fullmatch(name):
        raise ScriptError(f"edge voice '{name}' must look like 'es-MX-DaliaNeural'")
    if engine == "piper" and name.lower().endswith(".onnx"):
        model = Path(name).expanduser()
        if not model.is_absolute():
            model = Path(base_dir or Path.cwd()) / model
        if not model.is_file():
            raise ScriptError(f"piper model not found: '{name}'")
        if not Path(f"{model}.json").is_file():
            raise ScriptError(
                f"piper model config not found: '{model}.json' "
                "(download it next to the .onnx model)"
            )
        name = str(model.resolve())
    elif engine == "piper" and not PIPER_VOICE.fullmatch(name):
        raise ScriptError(
            f"piper voice '{name}' must be a name like 'es_MX-ald-medium' "
            "or a path to a .onnx model"
        )
    if engine == "omnivoice" and name.lower().endswith(".pt"):
        prompt = Path(name).expanduser()
        if not prompt.is_absolute():
            prompt = Path(base_dir or Path.cwd()) / prompt
        if not prompt.is_file():
            raise ScriptError(f"omnivoice voice file not found: '{name}'")
        name = str(prompt.resolve())
    elif engine == "omnivoice" and name != DEFAULT_VOICES["omnivoice"]:
        raise ScriptError(
            f"omnivoice voice '{name}' must be 'colabgram' (the bundled voice) "
            "or a path to a .pt voice file"
        )
    out: dict[str, Any] = {"engine": engine, "voice": name}
    speed = raw.get("speed", DEFAULT_SPEEDS[engine])
    low, high = SPEED_RANGE
    if isinstance(speed, bool) or not isinstance(speed, (int, float)) or not low <= speed <= high:
        raise ScriptError(f"'voice.speed' must be a number from {low:g} to {high:g}, got {speed!r}")
    if speed != DEFAULT_SPEEDS[engine]:
        out["speed"] = speed
    if "pause_ms" in raw:
        if engine != "omnivoice":
            raise ScriptError("'voice.pause_ms' only applies to engine omnivoice")
        pause = raw["pause_ms"]
        low, high = PAUSE_RANGE
        if isinstance(pause, bool) or not isinstance(pause, int) or not low <= pause <= high:
            raise ScriptError(
                f"'voice.pause_ms' must be an integer from {low} to {high}, got {pause!r}"
            )
        if pause != DEFAULT_PAUSE_MS:
            out["pause_ms"] = pause
    return out


def serialize_voice(voice: dict[str, Any]) -> Any:
    from .voice import DEFAULT_VOICES

    if voice == {"engine": voice["engine"], "voice": DEFAULT_VOICES[voice["engine"]]}:
        return voice["engine"]
    return dict(voice)


def normalize_export(raw: Any) -> list[str]:
    """Validate the ``export`` key: a list of extra outputs, returned in canonical order."""
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ScriptError(f"'export' must be a list of: {', '.join(EXPORTS)}")
    for item in raw:
        if not isinstance(item, str) or item not in EXPORTS:
            raise ScriptError(f"unknown export '{item}'; valid: {', '.join(EXPORTS)}")
    return [name for name in EXPORTS if name in raw]


def normalize_script(data: Any, base_dir: str | Path | None = None) -> dict[str, Any]:
    """Validate a whole script and return ``{"theme", "pace", "music", "scenes"}``.

    ``music`` is ``None`` when the script has no background music.
    """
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
    if isinstance(pace, bool) or not isinstance(pace, (int, float)) or not 0 < pace < math.inf:
        raise ScriptError("'pace' must be a number > 0 (2 = twice as slow)")
    palette = normalize_palette(data.get("palette"))
    font = normalize_font(data.get("font"))
    background = normalize_background(data.get("background"), theme_background(theme))
    music = normalize_music(data.get("music"), base_dir)
    voice = normalize_voice(data.get("voice"), base_dir)
    subtitles = data.get("subtitles", "srt")
    if subtitles not in SUBTITLE_MODES:
        raise ScriptError(
            f"unknown subtitles mode {_shown(subtitles)}; valid: {', '.join(SUBTITLE_MODES)}"
        )
    fmt = data.get("format", "landscape")
    if not isinstance(fmt, str) or fmt not in FORMATS:
        raise ScriptError(f"unknown format '{fmt}'; valid: {', '.join(FORMATS)}")
    export = normalize_export(data.get("export"))
    transition = data.get("transition", DEFAULT_TRANSITION)
    if not isinstance(transition, str) or transition not in TRANSITIONS:
        raise ScriptError(f"unknown transition '{transition}'; valid: {', '.join(TRANSITIONS)}")
    brand = normalize_brand(data.get("brand"))
    progress = normalize_progress(data.get("progress"))
    shorts = data.get("shorts")
    if shorts is None:  # like the other optional keys: null is absent
        shorts = False
    if not isinstance(shorts, bool):
        raise ScriptError("'shorts' must be true or false")
    if shorts and fmt != "vertical":
        raise ScriptError("'shorts' needs format: vertical")
    scenes = data.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        raise ScriptError("'scenes' must be a non-empty list")
    script = {
        "theme": theme,
        "pace": float(pace),
        "palette": palette,
        "font": font,
        "background": background,
        "music": music,
        "voice": voice,
        "subtitles": subtitles,
        "format": fmt,
        "export": export,
        "transition": transition,
        "scenes": [normalize_scene(i, raw) for i, raw in enumerate(scenes)],
    }
    if brand is not None:  # absent: the script is exactly as before the brand frame existed
        script["brand"] = brand
    if progress is not None:  # absent: no bar, the script is exactly as before
        script["progress"] = progress
    if shorts:  # absent or false: the script is exactly as before
        script["shorts"] = True
    return script


def serialize_script(script: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {"theme": script["theme"]}
    if script["pace"] != 1.0:
        out["pace"] = script["pace"]
    if script.get("palette"):
        out["palette"] = dict(script["palette"])
    if script.get("font"):
        out["font"] = script["font"]
    default = theme_background(script["theme"])
    background = script.get("background") or default
    if background != default:
        out["background"] = serialize_background(background)
    if script.get("music") is not None:
        out["music"] = serialize_music(script["music"])
    if script.get("voice") is not None:
        out["voice"] = serialize_voice(script["voice"])
    if script.get("subtitles", "srt") != "srt":
        out["subtitles"] = script["subtitles"]
    if script.get("format", "landscape") != "landscape":
        out["format"] = script["format"]
    if script.get("export"):
        out["export"] = list(script["export"])
    if script.get("transition", DEFAULT_TRANSITION) != DEFAULT_TRANSITION:
        out["transition"] = script["transition"]
    if script.get("brand") is not None:
        out["brand"] = serialize_brand(script["brand"])
    if script.get("progress") is not None:
        out["progress"] = serialize_progress(script["progress"])
    if script.get("shorts"):
        out["shorts"] = True
    out["scenes"] = [serialize_scene(s) for s in script["scenes"]]
    return out


def keep_carries(scenes: list[dict[str, Any]], index: int) -> bool:
    """Whether scene ``index`` hands its stage to the next scene (``keep`` on a safe pair)."""
    return (
        bool(scenes[index].get("keep"))
        and index + 1 < len(scenes)
        and scenes[index]["type"] in KEEP_TYPES
        and scenes[index + 1]["type"] in KEEP_TYPES
    )


def keep_warnings(script: dict[str, Any]) -> list[str]:
    """One message per ``keep`` that cannot carry over: those scenes use the transition."""
    scenes = script["scenes"]
    out = []
    for index, scene in enumerate(scenes):
        if not scene.get("keep") or keep_carries(scenes, index):
            continue
        where = f"scene {index + 1} ({scene['type']})"
        if index + 1 == len(scenes):
            out.append(f"{where}: 'keep' has no next scene")
        else:
            types = ", ".join(KEEP_TYPES[:-1]) + f" and {KEEP_TYPES[-1]}"
            out.append(
                f"{where}: 'keep' carries only {types} into the next one; "
                f"scene {index + 2} ({scenes[index + 1]['type']}) starts fresh"
            )
    return out


def read_script_data(path: str | Path) -> Any:
    """Read and parse a YAML script without validating it."""
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ScriptError(f"cannot read script '{path}': {exc.strerror}") from None
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ScriptError(f"invalid YAML in '{path}': {exc}") from None
    return data


def load_script(path: str | Path) -> dict[str, Any]:
    """Read and validate a YAML script; music files resolve relative to its folder."""
    path = Path(path)
    return normalize_script(read_script_data(path), base_dir=path.parent.resolve())


def dump_script(script: dict[str, Any]) -> str:
    return yaml.safe_dump(serialize_script(script), sort_keys=False, allow_unicode=True)
