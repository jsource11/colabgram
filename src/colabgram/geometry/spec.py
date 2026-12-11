"""Primitive specs of the geometry engine (manim-free).

Also hosts the deterministic numbers the renderer draws (clock hand angles, partial sums,
symmetry axes), so they can be tested without rendering.
"""

from __future__ import annotations

import math
import re
from typing import Any

from ..fx.spec import integer_between, number_between
from ..primitives import COLOR_ROLES, Param, Primitive

# Shapes of the ``geometry`` primitive and how many mirror lines each one has
# (a circle has infinitely many; at most 8 are drawn).
SYMMETRY_LINES = {
    "circle": 8,
    "triangle": 3,
    "square": 4,
    "rectangle": 2,
    "pentagon": 5,
    "hexagon": 6,
    "octagon": 8,
}
SHAPES = tuple(SYMMETRY_LINES)
SLICEABLE = ("circle", "square", "rectangle")
PROOFS = ("triangle", "parallelogram", "circle")
MAX_TIMES = 6
_TIME = re.compile(r"^(1[0-2]|[1-9]):([0-5][0-9])$")


def _times(value: Any) -> list[str]:
    if isinstance(value, str):
        value = [value]
    if (
        not isinstance(value, (list, tuple))
        or not 1 <= len(value) <= MAX_TIMES
        or not all(isinstance(v, str) and _TIME.match(v) for v in value)
    ):
        raise ValueError(
            f"must be a list of 1 to {MAX_TIMES} quoted times like '3:00' "
            "(hours 1-12, minutes 00-59)"
        )
    return list(value)


def _legs(value: Any) -> list[int]:
    if (
        not isinstance(value, (list, tuple))
        or len(value) != 2
        or not all(isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= 12 for v in value)
    ):
        raise ValueError("must be a list of 2 integers between 1 and 12")
    return list(value)


def _even_pieces(value: Any) -> int:
    if (
        not isinstance(value, int)
        or isinstance(value, bool)
        or not 4 <= value <= 48
        or value % 2
    ):
        raise ValueError("must be an even integer between 4 and 48")
    return value


def _check_geometry(params: dict[str, Any]) -> None:
    shape, slices, shade = params["shape"], params["slices"], params["shade"]
    most = SYMMETRY_LINES[shape]
    if params["reflect"] > most:
        raise ValueError(f"'reflect' must be at most {most} for a {shape}")
    if slices is not None and shape not in SLICEABLE:
        raise ValueError("'slices' works only on a circle, square or rectangle")
    if shade is not None and slices is None:
        raise ValueError("'shade' needs 'slices'")
    if shade is not None and shade > slices:
        raise ValueError(f"'shade' must be at most 'slices' ({slices})")


PRIMITIVES: tuple[Primitive, ...] = (
    Primitive(
        "geometry",
        "shape",
        (
            Param("shape", "choice", required=True, choices=SHAPES),
            Param("reflect", "custom", default=0, check=integer_between(0, 8),
                  doc="Mirror lines to draw; the shape flips across the first one."),
            Param("rotate", "bool", default=False,
                  doc="Spin by the rotational-symmetry angle (360°/sides)."),
            Param("slices", "custom", check=integer_between(2, 12),
                  doc="Cut a circle, square or rectangle into equal parts (2-12)."),
            Param("shade", "custom", check=integer_between(1, 12),
                  doc="Slices to highlight (default 1 when 'slices' is set)."),
            Param("label", "str", doc="Caption under the shape."),
            Param("color", "choice", default="primary", choices=COLOR_ROLES),
        ),
        "A shape drawn by the light pen; mirror lines flip it, it spins, it slices into fractions.",
        check=_check_geometry,
    ),
    Primitive(
        "geometry_clock",
        "times",
        (
            Param("times", "custom", required=True, check=_times,
                  doc="Quoted times like ['3:00', '6:30']; the hands rotate to each one."),
        ),
        "Analog clock whose hands sweep to each time while a digital label shows it.",
    ),
    Primitive(
        "geometry_pythagoras",
        "legs",
        (
            Param("legs", "custom", default=[3, 4], check=_legs,
                  doc="Legs [a, b] of the right triangle (integers 1-12)."),
            Param("grid", "bool", default=True, doc="Unit squares inside the squares."),
        ),
        "Squares grow on the sides of a right triangle: a² + b² = c².",
    ),
    Primitive(
        "geometry_rearrange",
        "proof",
        (
            Param("proof", "choice", required=True, choices=PROOFS),
            Param("pieces", "custom", default=16, check=_even_pieces,
                  doc="Circle proof only: sectors (even, 4-48)."),
        ),
        "Visual area proof by moving pieces: triangle = half rectangle, "
        "parallelogram = rectangle, circle sectors = near-rectangle.",
    ),
    Primitive(
        "geometry_halving",
        "terms",
        (
            Param("terms", "custom", default=6, check=integer_between(2, 10),
                  doc="Terms of the series to draw (2-10)."),
            Param("whole", "bool", default=True,
                  doc="Start with a whole square (1 + 1/2 + ... = 2); false: 1/2 + 1/4 + ... = 1."),
        ),
        "A unit square halved again and again; the partial sums converge.",
    ),
    Primitive(
        "geometry_unit_circle",
        "turns",
        (
            Param("turns", "custom", default=1.0, check=number_between(0.25, 3),
                  doc="Turns of the point around the circle (0.25-3)."),
            Param("waves", "bool", default=True,
                  doc="Trace the sin and cos waves on a panel beside the circle."),
        ),
        "A point runs the unit circle; its cos and sin projections (and waves) follow live.",
    ),
)


# -- deterministic values drawn by the renderer ------------------------------------------
def symmetry_axes(shape: str, count: int) -> list[float]:
    """Angles (radians) of the first ``count`` mirror lines, the vertical one first."""
    n = count if shape == "circle" else SYMMETRY_LINES[shape]
    return [math.pi / 2 + k * math.pi / n for k in range(count)]


def rotation_angle(shape: str) -> float:
    """Smallest rotation (radians) that maps the shape onto itself (a circle shows 90°)."""
    n = 4 if shape == "circle" else SYMMETRY_LINES[shape]
    return 2 * math.pi / n


def hand_angles(time: str) -> tuple[float, float]:
    """(hour, minute) hand angles in degrees, clockwise from 12."""
    hours, minutes = (int(p) for p in time.split(":"))
    return (hours % 12) * 30 + minutes * 0.5, minutes * 6.0


def minutes_between(start: str, end: str) -> int:
    """Minutes the hands run forward from ``start`` to ``end`` (0 when equal)."""

    def total(time: str) -> int:
        hours, minutes = (int(p) for p in time.split(":"))
        return (hours % 12) * 60 + minutes

    return (total(end) - total(start)) % 720


def hypotenuse_tex(a: int, b: int) -> str:
    """The hypotenuse as mathtext: an integer when exact, else a square root."""
    square = a * a + b * b
    root = math.isqrt(square)
    return str(root) if root * root == square else rf"\sqrt{{{square}}}"


def halving_sums(terms: int, whole: bool) -> list[tuple[int, int]]:
    """Partial sums as (numerator, denominator) fractions, one per drawn term."""
    if whole:
        return [(2 ** (k + 1) - 1, 2**k) for k in range(terms)]
    return [(2**k - 1, 2**k) for k in range(1, terms + 1)]


def sum_tex(numerator: int, denominator: int) -> str:
    """``S = 7/4 = 1.75`` (or ``≈`` when the decimal is rounded to 3 places)."""
    value = numerator / denominator
    if denominator == 1:
        return f"S = {numerator}"
    shown = f"{value:.3f}".rstrip("0").rstrip(".")
    sign = "=" if float(shown) == value else r"\approx"
    return rf"S = \frac{{{numerator}}}{{{denominator}}} {sign} {shown}"
