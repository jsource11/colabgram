"""Mux background music into a rendered mp4 with ffmpeg (manim-free)."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from ..primitives import ScriptError
from .synth import SAMPLE_RATE, synthesize, write_wav

AUDIO_EXTENSIONS = (".aac", ".flac", ".m4a", ".mp3", ".ogg", ".opus", ".wav")


def _tools() -> tuple[str, str]:
    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise ScriptError(
            "ffmpeg (with ffprobe) is required to add music but was not found on PATH; "
            "install ffmpeg or render without music"
        )
    return ffmpeg, ffprobe


def preflight(music: dict[str, Any]) -> None:
    """Fail before rendering if the music cannot be mixed."""
    _tools()
    path = music.get("path")
    if path is not None and not Path(path).is_file():
        raise ScriptError(f"'music' file not found: '{path}'")


def _last_line(stderr: str) -> str:
    lines = [line.strip() for line in stderr.strip().splitlines() if line.strip()]
    return lines[-1] if lines else "unknown error"


def media_duration(path: str | Path) -> float:
    _, ffprobe = _tools()
    proc = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True,
        text=True,
    )
    try:
        if proc.returncode != 0:
            raise ValueError
        return float(proc.stdout.strip())
    except ValueError:
        raise ScriptError(
            f"could not add music: ffprobe failed on '{path}': {_last_line(proc.stderr)}"
        ) from None


def add_music(video: str | Path, music: dict[str, Any], output: str | Path) -> Path:
    """Write ``output``: ``video`` with the music trimmed/looped to its length, faded, mixed."""
    return mix_audio(video, music, [], output)


def mix_audio(
    video: str | Path,
    music: dict[str, Any] | None,
    narration: list[tuple[Path, float]],
    output: str | Path,
) -> Path:
    """Write ``output``: ``video`` with optional music and voice clips placed at their start
    seconds; the music is ducked (sidechain compressed) while a voice speaks."""
    if music is not None:
        preflight(music)
    ffmpeg, _ = _tools()
    duration = media_duration(video)
    output = Path(output)
    fmt = f"aformat=sample_rates={SAMPLE_RATE}:channel_layouts=stereo"
    inputs: list[str] = ["-i", str(video)]
    chains: list[str] = []
    with tempfile.TemporaryDirectory(prefix="colabgram-music-") as work:
        if music is not None:
            inputs += ["-stream_loop", "-1", "-i", str(_music_source(music, duration, work))]
            chains.append(_music_chain(music, duration, fmt))
        if narration:
            first = inputs.count("-i")  # index of the first voice clip input
            labels = []
            for offset, (clip, start) in enumerate(narration):
                inputs += ["-i", str(clip)]
                ms = max(0, round(start * 1000))
                chains.append(f"[{first + offset}:a]{fmt},adelay={ms}|{ms}[v{offset}]")
                labels.append(f"[v{offset}]")
            chains.append(
                f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0,apad,"
                f"atrim=end={duration:.3f}[voice]"
            )
            if music is not None:
                chains.append("[voice]asplit=2[key][spoken]")
                chains.append(
                    "[m][key]sidechaincompress=threshold=0.02:ratio=10:attack=30:release=500[ducked]"
                )
                chains.append("[ducked][spoken]amix=inputs=2:normalize=0[a]")
            else:
                chains[-1] = chains[-1].replace("[voice]", "[a]")
        else:
            chains[-1] = chains[-1].replace("[m]", "[a]")
        partial = Path(work) / "muxed.mp4"
        proc = subprocess.run(
            [
                ffmpeg, "-y", "-v", "error", "-nostdin", *inputs,
                "-filter_complex", ";".join(chains),
                "-map", "0:v:0", "-map", "[a]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                "-t", f"{duration:.3f}", "-movflags", "+faststart",
                str(partial),
            ],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0 or not partial.exists():
            what = "music" if music is not None else "the voice-over"
            raise ScriptError(f"could not add {what}: ffmpeg failed: {_last_line(proc.stderr)}")
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(partial), output)
    return output


def _music_source(music: dict[str, Any], duration: float, work: str) -> Path:
    if music.get("path") is not None:
        return Path(music["path"])
    fade = min(float(music["fade"]), duration / 2)
    source = Path(work) / "music.wav"
    write_wav(source, synthesize(music["source"], duration, music["seed"] or 0, fade))
    return source


def _music_chain(music: dict[str, Any], duration: float, fmt: str) -> str:
    fade = min(float(music["fade"]), duration / 2)
    fades = ""  # the synthesizer already shaped its own fades
    if music.get("path") is not None and fade > 0:
        fades = f",afade=t=in:st=0:d={fade:.3f},afade=t=out:st={duration - fade:.3f}:d={fade:.3f}"
    return (
        f"[1:a]{fmt},apad,atrim=end={duration:.3f},asetpts=PTS-STARTPTS,"
        f"volume={music['volume']:.4f}{fades}[m]"
    )

