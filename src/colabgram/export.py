"""Extra outputs (v0.4): a GIF of the whole video and a PNG thumbnail (manim-free).

Both are taken from the final mp4, so music, burned subtitles and the format are already in.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from .audio.mix import _last_line, _tools
from .primitives import ScriptError


def _run(what: str, args: list[str], output: str | Path) -> Path:
    ffmpeg, _ = _tools()
    output = Path(output)
    with tempfile.TemporaryDirectory(prefix="colabgram-export-") as work:
        partial = Path(work) / f"partial{output.suffix}"
        proc = subprocess.run(
            [ffmpeg, "-y", "-v", "error", "-nostdin", *args, str(partial)],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0 or not partial.exists():
            raise ScriptError(f"could not export {what}: ffmpeg failed: {_last_line(proc.stderr)}")
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(partial), output)
    return output


def write_gif(video: str | Path, output: str | Path) -> Path:
    """Write ``output``: the whole ``video`` as a looping GIF at its own resolution and fps."""
    graph = "[0:v]split[a][b];[a]palettegen[p];[b][p]paletteuse"
    return _run("gif", ["-i", str(video), "-filter_complex", graph, "-loop", "0"], output)


def write_thumbnail(video: str | Path, at: float, output: str | Path) -> Path:
    """Write ``output``: the first PNG frame of ``video`` at or after ``at`` seconds."""
    return _run(
        "thumbnail", ["-i", str(video), "-ss", f"{max(0.0, at):.3f}", "-frames:v", "1"], output
    )
