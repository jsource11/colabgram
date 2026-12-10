"""Render progress on stderr: a dot riding a ∿ wave, a bar, the current stage and the time.

The percentage is finished stages over planned stages, so it only moves when work is done.
Off a terminal (CI, pipes) each finished stage is one plain line instead of a live display.
"""

from __future__ import annotations

import threading
import time
from types import TracebackType

from rich.console import Console, Group, RenderableType
from rich.live import Live
from rich.progress_bar import ProgressBar
from rich.table import Table
from rich.text import Text

VIOLET = "#c08cf0"  # the brand violet of "Gram" (scripts/brand_banner.py, README badges)
GREEN = "#63d6a8"  # the banner's tangent green, for finished stages
WAVE = 5  # wave glyphs the dot rides across


def _clock(seconds: float) -> str:
    whole = int(seconds)
    return f"{whole // 60:02d}:{whole % 60:02d}"


def _duration(seconds: float) -> str:
    return f"{seconds:.1f}s" if seconds < 60 else _clock(seconds)


def _wave(tick: int) -> Text:
    span = 2 * (WAVE - 1)
    spot = tick % span
    spot = spot if spot < WAVE else span - spot  # back and forth
    text = Text()
    for i in range(WAVE):
        text.append("●" if i == spot else "∿", style=VIOLET if i == spot else f"dim {VIOLET}")
    return text


class RenderProgress:
    """Context manager over ``total`` stages; :meth:`start` begins one and finishes the previous.

    A running label like ``escena 3/5 · morph`` is listed as ``✓ escena 3/5 morph`` when done.
    Leaving the block finishes the last stage, or marks it ``✗`` on error, and stops the display.
    """

    def __init__(self, total: int, console: Console | None = None) -> None:
        self.total = max(total, 1)
        self.done = 0
        self.console = console or Console(stderr=True)
        if console is None and self.console.is_terminal:
            # exact brand colors: without COLORTERM rich would round the violet to a harsher 256-color one
            self.console = Console(stderr=True, color_system="truecolor")
        self._lock = threading.Lock()
        self._finished: list[tuple[bool, str, float]] = []  # (ok, label, seconds)
        self._current: tuple[str, float] | None = None
        self._began = time.monotonic()
        self._live: Live | None = None

    @property
    def percent(self) -> int:
        return self.done * 100 // self.total

    def __enter__(self) -> "RenderProgress":
        self._began = time.monotonic()
        if self.console.is_terminal:
            self._live = Live(self, console=self.console, refresh_per_second=12)
            self._live.start()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        try:
            if self._current is not None:
                self._close(ok=exc_type is None)
        finally:
            if self._live is not None:
                self._live.stop()
                self._live = None

    def start(self, label: str) -> None:
        self.finish()
        with self._lock:
            self._current = (label, time.monotonic())

    def finish(self) -> None:
        if self._current is not None:
            self._close(ok=True)

    def _close(self, ok: bool) -> None:
        label, began = self._current  # type: ignore[misc]
        seconds = time.monotonic() - began
        label = label.replace(" · ", " ")
        with self._lock:
            self._current = None
            if ok:
                self.done = min(self.done + 1, self.total)
            self._finished.append((ok, label, seconds))
        if self._live is None:
            share = f"  {self.percent}%" if ok else ""
            self.console.file.write(f"{'✓' if ok else '✗'} {label}  {_duration(seconds)}{share}\n")
            self.console.file.flush()

    def __rich__(self) -> RenderableType:
        with self._lock:
            finished = list(self._finished)
            current = self._current
            percent = self.percent
        now = time.monotonic()
        head = Table.grid(padding=(0, 2))
        head.add_row(
            _wave(int((now - self._began) * 8) if current else 0),
            Text(current[0] if current else "", style="bold"),
            ProgressBar(total=100, completed=percent, width=14, complete_style=VIOLET,
                        finished_style=VIOLET),
            Text(f"{percent:3d}%"),
            Text(_clock(now - self._began), style="dim"),
        )
        rows: list[RenderableType] = [head]
        line: Text | None = None
        kind = None
        for ok, label, seconds in finished:  # consecutive stages of one kind share a line
            if line is None or label.split()[0] != kind:
                line, kind = Text("  "), label.split()[0]
                rows.append(line)
            else:
                line.append("  ")
            line.append("✓ " if ok else "✗ ", style=GREEN if ok else "bold red")
            line.append(f"{label} ")
            line.append(_duration(seconds), style="dim")
        return Group(*rows)
