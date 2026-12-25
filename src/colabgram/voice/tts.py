"""Speak per-scene `say` text with edge-tts, Piper or OmniVoice; every failure is a ScriptError before render."""

from __future__ import annotations

import os
import re
import wave
from pathlib import Path
from typing import Any

from ..primitives import ScriptError

# engine -> (module, pip package, colabgram extra that installs it)
PACKAGES = {
    "edge": ("edge_tts", "edge-tts", "voice"),
    "piper": ("piper_tts", "piper-tts", "voice"),
    "omnivoice": ("omnivoice", "omnivoice", "omnivoice"),
}
BUNDLED_OMNIVOICE = Path(__file__).with_name("colabgram.pt")


def cache_dir() -> Path:
    base = os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    return Path(base) / "colabgram"


def _engine_module(engine: str) -> Any:
    module, package, extra = PACKAGES[engine]
    try:
        return __import__(module)
    except ImportError:
        raise ScriptError(
            f"voice engine '{engine}' needs the '{package}' package: pip install 'colabgram[{extra}]'"
        ) from None


def _download_piper_voice(name: str, directory: Path) -> str:
    from piper_tts.download_voices import download_voice

    return download_voice(name, directory)


def preflight(voice: dict[str, str]) -> Path | None:
    """Check the engine is importable; return piper's local model (downloading once) or omnivoice's prompt."""
    _engine_module(voice["engine"])
    if voice["engine"] == "omnivoice":
        return BUNDLED_OMNIVOICE if voice["voice"] == "colabgram" else Path(voice["voice"])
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


def _spoken(texts: list[Any]) -> list[tuple[int, str, str]]:
    """(scene index, file stem, text) to speak, in order; a list of phrases gives one per phrase."""
    out = []
    for index, text in enumerate(texts):
        if isinstance(text, list):
            out += [(index, f"say-{index}-{j}", phrase) for j, phrase in enumerate(text)]
        elif text:
            out.append((index, f"say-{index}", text))
    return out


def _grouped(texts: list[Any], clips: list[Path]) -> list[Any]:
    """The clips of ``_spoken(texts)`` back per scene: a list of phrases gets a list of clips."""
    made = iter(clips)
    return [[next(made) for _ in text] if isinstance(text, list) else next(made) if text else None
            for text in texts]


def _edge_save(text: str, voice: str, path: Path, rate: str) -> None:
    import edge_tts

    edge_tts.Communicate(text, voice, rate=rate).save_sync(str(path))


def _synth_edge(texts: list[Any], voice: dict[str, Any], model: Path | None, speed: float, workdir: Path) -> list[Any]:
    clips: list[Path] = []
    for index, stem, text in _spoken(texts):
        path = workdir / f"{stem}.mp3"
        try:
            _edge_save(text, voice["voice"], path, f"{round((speed - 1) * 100):+d}%")
        except Exception as exc:  # noqa: BLE001 - aiohttp/edge errors vary by version
            raise ScriptError(
                f"edge-tts could not speak scene {index + 1}: {exc}; "
                "check your internet connection or use voice: piper (offline)"
            ) from None
        clips.append(path)
    return _grouped(texts, clips)


def _synth_piper(texts: list[Any], voice: dict[str, Any], model: Path | None, speed: float, workdir: Path) -> list[Any]:
    piper_voice = None
    piper_config = None
    clips: list[Path] = []
    for _index, stem, text in _spoken(texts):
        path = workdir / f"{stem}.wav"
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
    return _grouped(texts, clips)


def omnivoice_device() -> str:
    """The device omnivoice will use, decided without loading the model (``cpu`` without torch)."""
    try:
        import torch
    except ImportError:  # the label is shown before preflight reports the missing package
        return "cpu"
    return "cuda:0" if torch.cuda.is_available() else "cpu"


def _omnivoice_load() -> tuple[Any, str]:
    import torch
    from omnivoice import OmniVoice

    device = omnivoice_device()
    dtype = torch.float32 if device == "cpu" else torch.float16
    return OmniVoice.from_pretrained("k2-fsa/OmniVoice", device_map=device, dtype=dtype), device


def _omnivoice_prompt(path: Path) -> Any:
    from omnivoice.models.omnivoice import VoiceClonePrompt

    return VoiceClonePrompt.load(path)


def _omnivoice_generate(model: Any, text: str, prompt: Any, speed: float) -> Any:
    # num_step 32 and no text normalization were validated by ear ("1.5" is misread otherwise)
    return model.generate(
        text=text, voice_clone_prompt=prompt, speed=speed, num_step=32, normalize_text=False
    )[0]


def _omnivoice_release(device: str) -> None:
    if device != "cpu":
        import torch

        torch.cuda.empty_cache()


def _write_wav(path: Path, samples: Any, rate: int) -> None:
    import numpy as np

    pcm = (np.clip(samples, -1.0, 1.0) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(rate)
        wav_file.writeframes(pcm.tobytes())


def _synth_omnivoice(texts: list[Any], voice: dict[str, Any], prompt_path: Path | None, speed: float, workdir: Path) -> list[Any]:
    """Speak each sentence of a scene separately and join them with ``pause_ms`` of silence."""
    import numpy as np

    from . import DEFAULT_PAUSE_MS
    from .subtitles import BREAKS

    if not any(texts):
        return [None] * len(texts)
    # Errors are raised after their ``except`` block: a ScriptError raised inside it would keep the
    # original exception as __context__, whose traceback holds the model (and its GPU memory).
    error = None
    try:
        model, device = _omnivoice_load()
    except Exception as exc:  # noqa: BLE001 - torch/Hugging Face errors vary
        error = (
            f"omnivoice could not load its model: {exc!r}; the first use downloads it (~3 GB) "
            "from Hugging Face, so connect to the internet once, and install a torch build that "
            "matches your NVIDIA driver (see docs/voice.md)"
        )
    if error:
        raise ScriptError(error)
    try:
        prompt = None
        try:
            prompt = _omnivoice_prompt(prompt_path)
        except Exception as exc:  # noqa: BLE001 - torch.load/format errors vary
            error = (
                f"omnivoice could not use voice '{prompt_path}': {exc!r}; "
                "use voice: colabgram or a .pt voice saved with VoiceClonePrompt.save"
            )
        if error:
            raise ScriptError(error)
        pause = np.zeros(model.sampling_rate * voice.get("pause_ms", DEFAULT_PAUSE_MS) // 1000, dtype=np.float32)
        clips: list[Path] = []
        for index, stem, text in _spoken(texts):
            parts: list[Any] = []
            for sentence in re.split(BREAKS[0], text.strip()):
                if parts:
                    parts.append(pause)
                try:
                    parts.append(_omnivoice_generate(model, sentence, prompt, speed))
                except Exception as exc:  # noqa: BLE001 - torch/CUDA errors vary
                    error = (
                        f"omnivoice could not speak scene {index + 1}: {exc!r}; "
                        "close other programs using the GPU or use voice: edge"
                    )
                if error:
                    raise ScriptError(error)
            path = workdir / f"{stem}.wav"
            _write_wav(path, np.concatenate(parts), model.sampling_rate)
            clips.append(path)
        return _grouped(texts, clips)
    finally:
        model = prompt = None  # drop the model and prompt tensors before emptying the GPU cache
        _omnivoice_release(device)


SYNTHS = {"edge": _synth_edge, "piper": _synth_piper, "omnivoice": _synth_omnivoice}


def synthesize_all(texts: list[Any], voice: dict[str, Any], workdir: str | Path) -> list[Any]:
    """Write one audio clip per non-empty text (scene order); ``None`` where a scene is silent.

    A scene whose text is a list of phrases gets a list with one clip per phrase.
    """
    from . import DEFAULT_SPEEDS

    model = preflight(voice)
    speed = voice.get("speed", DEFAULT_SPEEDS[voice["engine"]])
    return SYNTHS[voice["engine"]](texts, voice, model, speed, Path(workdir))
