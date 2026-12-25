"""Subtitles (v0.4): cues from the per-scene `say` timings, a .srt sidecar, burn-in (manim-free).

Each spoken scene becomes one or more cues inside its voice window. Long text is split into
chunks of at most two lines of 42 characters (sentence, then comma, then word boundaries; a
word is never cut) and each chunk is shown for a share of the voice proportional to its length.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import textwrap
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..audio.mix import _last_line, _tools
from ..fonts import HERE as FONTS_DIR
from ..primitives import ScriptError
from ..themes import Theme

LINE = 42
CHUNK = 2 * LINE
# ffmpeg's SRT -> ASS header: PlayResX/Y 384x288, Fontsize 16, margins 10 (libass scales to height)
ASS_PLAY_RES_X, ASS_PLAY_RES_Y = 384, 288
ASS_FONT_SIZE, ASS_MARGIN = 16, 10
BAND_LINES, BAND_LINE_HEIGHT = 2, 1.25  # a cue has at most two lines; libass line height ≈ 1.25 font
# Where a long text may break, most preferred first: after a sentence, after a comma, any space.
BREAKS = (r"(?<=[.!?…])\s+", r"(?<=[,;:])\s+", r"\s+")


@dataclass(frozen=True)
class Cue:
    start: float
    end: float
    text: str  # lines separated by "\n"


def _lines(text: str) -> list[str]:
    return textwrap.wrap(text, LINE, break_long_words=False, break_on_hyphens=False)


def _fits(text: str) -> bool:
    return len(text) <= CHUNK and len(_lines(text)) <= 2


def _split(text: str, level: int) -> list[str]:
    if _fits(text) or level == len(BREAKS):
        return [text]  # a single word longer than a chunk stays whole
    chunks: list[str] = []
    for piece in re.split(BREAKS[level], text):
        for part in _split(piece, level + 1):
            if chunks and _fits(f"{chunks[-1]} {part}"):
                chunks[-1] = f"{chunks[-1]} {part}"
            else:
                chunks.append(part)
    return chunks


def split_text(text: str) -> list[str]:
    """Split spoken text into subtitle chunks of at most 84 characters (two lines)."""
    return _split(" ".join(text.split()), 0)


def build_cues(texts: list[Any], starts: list[Any], seconds: list[Any]) -> list[Cue]:
    """Cues for every spoken scene: its ``say`` text over ``[start, start + seconds]``.

    A ``say`` list carries lists of starts and seconds: each phrase gets its own cues.
    """
    cues: list[Cue] = []
    for text, start, duration in zip(texts, starts, seconds):
        if isinstance(text, list):
            cues += build_cues(text, start, duration)
            continue
        if not text or start is None or not duration:
            continue
        chunks = split_text(text)
        total = sum(len(c) for c in chunks)
        done = 0
        for chunk in chunks:
            begin = start + duration * done / total
            done += len(chunk)
            cues.append(Cue(begin, start + duration * done / total, "\n".join(_lines(chunk))))
    return cues


def _timestamp(seconds: float) -> str:
    ms = max(0, round(seconds * 1000))
    hours, ms = divmod(ms, 3_600_000)
    minutes, ms = divmod(ms, 60_000)
    secs, ms = divmod(ms, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def write_srt(cues: list[Cue], path: str | Path) -> Path:
    path = Path(path)
    blocks = [
        f"{i}\n{_timestamp(cue.start)} --> {_timestamp(cue.end)}\n{cue.text}"
        for i, cue in enumerate(cues, start=1)
    ]
    path.write_text("\n\n".join(blocks) + "\n", encoding="utf-8")
    return path


def _ass_color(hex_color: str) -> str:
    """'#rrggbb' or '#rgb' -> ASS '&HAABBGGRR' (opaque)."""
    value = hex_color.lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    r, g, b = value[0:2], value[2:4], value[4:6]
    return f"&H00{b}{g}{r}".upper()


def _filter_value(value: str) -> str:
    """Escape an option value for an ffmpeg filtergraph (option level, then graph level)."""
    for ch in "\\':":
        value = value.replace(ch, "\\" + ch)
    for ch in "\\'[],;":
        value = value.replace(ch, "\\" + ch)
    return value


def burn_band(width: float, height: float) -> float:
    """Height, from the bottom edge, of two burned lines plus their margin (same units as given).

    Same sizing as :func:`burn`: the font follows the short side and the margin the height.
    """
    font = min(width, height) * ASS_FONT_SIZE / ASS_PLAY_RES_Y
    return height * ASS_MARGIN / ASS_PLAY_RES_Y + BAND_LINES * BAND_LINE_HEIGHT * font


def burn(
    video: str | Path,
    srt: str | Path,
    theme: Theme,
    output: str | Path,
    size: tuple[int, int] | None = None,
    lift: float = 0.0,
) -> Path:
    """Write ``output``: ``video`` re-encoded with the ``srt`` cues drawn in the theme style.

    ``size`` (pixel width, height) of a vertical or square video lays the text out in pixels:
    the font is sized to the short side (as landscape sizes it to its height) and the margins
    follow the frame, so subtitles stay readable and inside narrow frames. ``None`` keeps the
    libass defaults (font and margins relative to the height), used for landscape.
    ``lift`` (a fraction of the frame height, the brand footer) raises the lines by that much.
    """
    ffmpeg, _ = _tools()
    outline = 2.0
    layout: list[str] = []
    if size is not None:
        width, height = size
        scale = min(width, height) / ASS_PLAY_RES_Y
        outline = 2.0 * scale
        layout = [
            f"PlayResX={width}",
            f"PlayResY={height}",
            f"FontSize={ASS_FONT_SIZE * scale:.2f}",
            f"MarginV={ASS_MARGIN * height / ASS_PLAY_RES_Y + lift * height:.0f}",
            f"MarginL={ASS_MARGIN * width / ASS_PLAY_RES_X:.0f}",
            f"MarginR={ASS_MARGIN * width / ASS_PLAY_RES_X:.0f}",
        ]
    elif lift:
        layout = [f"MarginV={ASS_MARGIN + lift * ASS_PLAY_RES_Y:.0f}"]
    style = [
        *layout,
        f"PrimaryColour={_ass_color(theme.text)}",
        "OutlineColour=&H00000000",
        "BorderStyle=1",
        f"Outline={outline:g}",
        "Shadow=0",
    ]
    if theme.font:
        style.insert(0, f"FontName={theme.font}")
    vf = (
        f"subtitles=filename={_filter_value(str(srt))}"
        f":fontsdir={_filter_value(str(FONTS_DIR))}"
        f":force_style={_filter_value(','.join(style))}"
    )
    output = Path(output)
    with tempfile.TemporaryDirectory(prefix="colabgram-subs-") as work:
        partial = Path(work) / "burned.mp4"
        proc = subprocess.run(
            [
                ffmpeg, "-y", "-v", "error", "-nostdin", "-i", str(video), "-vf", vf,
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "copy",
                "-movflags", "+faststart", str(partial),
            ],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0 or not partial.exists():
            raise ScriptError(f"could not burn subtitles: ffmpeg failed: {_last_line(proc.stderr)}")
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(partial), output)
    return output
