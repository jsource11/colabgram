"""Speak per-scene `say` text with edge-tts or Piper; every failure is a ScriptError before render."""

from __future__ import annotations

import os
import wave
from pathlib import Path
from typing import Any

from ..primitives import ScriptError

PACKAGES = {"edge": ("edge_tts", "edge-tts"), "piper": ("piper_tts", "piper-tts")}


def cache_dir() -> Path:
    base = os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    return Path(base) / "colabgram"


def _engine_module(engine: str) -> Any:
    module, package = PACKAGES[engine]
    try:
        return __import__(module)
    except ImportError:
        raise ScriptError(
            f"voice engine '{engine}' needs the '{package}' package: pip install 'colabgram[voice]'"
        ) from None


def _download_piper_voice(name: str, directory: Path) -> str:
    from piper_tts.download_voices import download_voice

    return download_voice(name, directory)


def preflight(voice: dict[str, str]) -> Path | None:
    """Check the engine is importable and, for piper, return its local model (downloading once)."""
    _engine_module(voice["engine"])
    if voice["engine"] != "piper":
        return None
    if voice["voice"].lower().endswith(".onnx"):
        return Path(voice["voice"])
    folder = cache_dir() / "piper"
    model = folder / f"{voice['voice']}.onnx"
    if model.is_file() and Path(f"{model}.json").is_file():
        return model
    folder.mkdir(parents=True, exist_ok=True)
    try:
        name = _download_piper_voice(voice["voice"], folder)
    except Exception as exc:  # noqa: BLE001 - network/HTTP/name errors all mean "no model"
        raise ScriptError(
            f"could not download piper voice '{voice['voice']}' to '{folder}': {exc}; "
            "connect to the internet once or set voice to a .onnx model path"
        ) from None
    return folder / f"{name}.onnx"


def _edge_save(text: str, voice: str, path: Path, rate: str) -> None:
    import edge_tts

    edge_tts.Communicate(text, voice, rate=rate).save_sync(str(path))


def synthesize_all(texts: list[str | None], voice: dict[str, str], workdir: str | Path) -> list[Path | None]:
    """Write one audio clip per non-empty text (scene order); ``None`` where a scene is silent."""
    workdir = Path(workdir)
    from . import DEFAULT_SPEEDS

    model = preflight(voice)
    speed = voice.get("speed", DEFAULT_SPEEDS[voice["engine"]])
    piper_voice = None
    piper_config = None
    clips: list[Path | None] = []
    for index, text in enumerate(texts):
        if not text:
            clips.append(None)
            continue
        if voice["engine"] == "edge":
            path = workdir / f"say-{index}.mp3"
            try:
                _edge_save(text, voice["voice"], path, f"{round((speed - 1) * 100):+d}%")
            except Exception as exc:  # noqa: BLE001 - aiohttp/edge errors vary by version
                raise ScriptError(
                    f"edge-tts could not speak scene {index + 1}: {exc}; "
                    "check your internet connection or use voice: piper (offline)"
                ) from None
        else:
            path = workdir / f"say-{index}.wav"
            try:
                if piper_voice is None:
                    from piper_tts import PiperVoice

                    piper_voice = PiperVoice.load(model)
                    if speed != 1:  # longer phonemes = slower speech, relative to the model's own pace
                        from piper_tts import SynthesisConfig

                        piper_config = SynthesisConfig(length_scale=piper_voice.config.length_scale / speed)
                with wave.open(str(path), "wb") as wav_file:
                    piper_voice.synthesize_wav(text, wav_file, syn_config=piper_config)
            except Exception as exc:  # noqa: BLE001 - onnxruntime/config errors vary
                raise ScriptError(
                    f"piper could not use model '{model}': {exc!r}; "
                    "use a voice name like 'es_MX-ald-medium' or a valid model"
                ) from None
        clips.append(path)
    return clips
