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
    preflight(music)
    ffmpeg, _ = _tools()
    duration = media_duration(video)
    fade = min(float(music["fade"]), duration / 2)
    output = Path(output)
    with tempfile.TemporaryDirectory(prefix="colabgram-music-") as work:
        if music.get("path") is None:
            source = Path(work) / "music.wav"
            write_wav(source, synthesize(music["source"], duration, music["seed"] or 0, fade))
            fades = ""  # the synthesizer already shaped its own fades
        else:
            source = Path(music["path"])
            fades = (
                f",afade=t=in:st=0:d={fade:.3f},afade=t=out:st={duration - fade:.3f}:d={fade:.3f}"
                if fade > 0
                else ""
            )
        chain = (
            f"[1:a]aformat=sample_rates={SAMPLE_RATE}:channel_layouts=stereo,apad,"
            f"atrim=end={duration:.3f},asetpts=PTS-STARTPTS,volume={music['volume']:.4f}"
            f"{fades}[a]"
        )
        partial = Path(work) / "muxed.mp4"
        proc = subprocess.run(
            [
                ffmpeg, "-y", "-v", "error", "-nostdin",
                "-i", str(video),
                "-stream_loop", "-1", "-i", str(source),
                "-filter_complex", chain,
                "-map", "0:v:0", "-map", "[a]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                "-t", f"{duration:.3f}", "-movflags", "+faststart",
                str(partial),
            ],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0 or not partial.exists():
            raise ScriptError(f"could not add music: ffmpeg failed: {_last_line(proc.stderr)}")
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(partial), output)
    return output
