"""Primitive specs of the v0.6.0 `motionfx` effects (must not import manim).

``waveform`` (row of rounded glowing bars with animated amplitudes, catalog E7) and ``orbit``
(glowing gradient ellipse around a central card with icon nodes and a cycling pill, E15).
The progress bar (E1) is the script option ``progress`` (colabgram.script).
"""

from __future__ import annotations

from typing import Any, Callable

from ..fx.spec import integer_between, number_between
from ..primitives import COLOR_ROLES, Param, Primitive

MAX_NODES = 6


def one_line(limit: int) -> Callable[[Any], str]:
    def check(value: Any) -> str:
        if not isinstance(value, str) or not value.strip() or len(value) > limit or "\n" in value:
            raise ValueError(f"must be a non-empty string of at most {limit} characters on one line")
        return value

    return check


def _nodes(value: Any) -> list[str]:
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, (list, tuple)) or not 1 <= len(value) <= MAX_NODES or not all(
        isinstance(v, str) for v in value
    ):
        raise ValueError(f"must be a list of 1 to {MAX_NODES} icon names")
    # The icon set lives with its drawing code (colabgram.icons imports manim): import it only
    # when an orbit scene is validated, so importing this spec stays manim-free.
    from ..icons import ICONS

    for name in value:
        if name not in ICONS:
            raise ValueError(f"has unknown icon '{name}'; valid: {', '.join(ICONS)}")
    return list(value)


_seconds = number_between(1, 20)

PRIMITIVES: tuple[Primitive, ...] = (
    Primitive(
        "waveform",
        "bars",
        (
            Param("bars", "custom", default=24, check=integer_between(8, 64),
                  doc="Number of bars, 8-64."),
            Param("seconds", "custom", default=3.0, check=_seconds,
                  doc="How long the amplitudes move, 1-20."),
            Param("color", "choice", default="accent", choices=COLOR_ROLES),
            Param("label", "str", doc="Caption under the bars."),
        ),
        "A row of rounded glowing bars whose amplitudes move like a voice.",
    ),
    Primitive(
        "orbit",
        "text",
        (
            Param("text", "custom", required=True, check=one_line(24),
                  doc="Central card text, at most 24 characters."),
            Param("nodes", "custom", default=["sun", "moon"], check=_nodes,
                  doc="1-6 icon names riding the orbit."),
            Param("pill", "custom", check=one_line(12),
                  doc="Pill under the orbit with circular arrows, at most 12 characters."),
            Param("seconds", "custom", default=4.0, check=_seconds,
                  doc="One full turn of the nodes, 1-20."),
        ),
        "A glowing gradient orbit around a card; icon nodes ride it, arrows cycle a pill.",
    ),
)
