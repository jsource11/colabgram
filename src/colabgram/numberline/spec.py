"""Primitive specs of the numberline engine (manim-free).

Also hosts the deterministic, manim-free values the renderer draws (live equations,
chain values), so they can be tested without rendering.
"""

from __future__ import annotations

import math
from typing import Any

from ..primitives import Param, Primitive
from ..safe_math import ExpressionError, compile_expression

LIMIT = 1000  # |value| of any number on a line
MAX_SPAN = 40  # integers across one line
MAX_HOPS = 12
MAX_MARKS = 12
MAX_MIRROR = 6
MAX_GROUPS = 6
MAX_GROUP = 10
MAX_DOTS = 20
MAX_FUNCTIONS = 3
VALUE_LIMIT = 1e6  # chain values beyond this cannot be labelled on a line
DX_RANGE = (0.001, 1.0)


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value == value


def _int_list(value: Any, most: int, lo: int, hi: int, nonzero: bool = False) -> bool:
    return (
        isinstance(value, (list, tuple))
        and len(value) <= most
        and all(_is_int(v) and lo <= v <= hi and (v != 0 or not nonzero) for v in value)
    )


def _range(value: Any) -> list[int]:
    if (
        not isinstance(value, (list, tuple))
        or len(value) != 2
        or not all(_is_int(v) for v in value)
        or not value[0] < value[1]
        or value[1] - value[0] > MAX_SPAN
        or max(abs(value[0]), abs(value[1])) > LIMIT
    ):
        raise ValueError(
            f"must be [min, max] integers with min < max, at most {MAX_SPAN} apart, within ±{LIMIT}"
        )
    return [value[0], value[1]]


def _integer(value: Any) -> int:
    if not _is_int(value) or abs(value) > LIMIT:
        raise ValueError(f"must be an integer between -{LIMIT} and {LIMIT}")
    return value


def _hops(value: Any) -> list[int]:
    if not _int_list(value, MAX_HOPS, -MAX_SPAN, MAX_SPAN, nonzero=True):
        raise ValueError(
            f"must be a list of at most {MAX_HOPS} non-zero integers between -{MAX_SPAN} and {MAX_SPAN}"
        )
    return list(value)


def _marks(value: Any) -> list[int]:
    if not _int_list(value, MAX_MARKS, -LIMIT, LIMIT):
        raise ValueError(f"must be a list of at most {MAX_MARKS} integers between -{LIMIT} and {LIMIT}")
    return list(value)


def _mirror(value: Any) -> list[int]:
    if not _int_list(value, MAX_MIRROR, 1, LIMIT):
        raise ValueError(f"must be a list of at most {MAX_MIRROR} integers between 1 and {LIMIT}")
    return list(value)


def _groups(value: Any) -> list[int]:
    if (
        not isinstance(value, (list, tuple))
        or not 1 <= len(value) <= MAX_GROUPS
        or not _int_list(value, MAX_GROUPS, 1, MAX_GROUP)
    ):
        raise ValueError(
            f"must be a list of 1 to {MAX_GROUPS} integers, each between 1 and {MAX_GROUP}"
        )
    return list(value)


def _functions(value: Any) -> list[str]:
    if (
        not isinstance(value, (list, tuple))
        or not 1 <= len(value) <= MAX_FUNCTIONS
        or not all(isinstance(v, str) and v.strip() for v in value)
    ):
        raise ValueError(f"must be a list of 1 to {MAX_FUNCTIONS} expressions in x")
    for i, source in enumerate(value, start=1):
        try:
            compile_expression(source)
        except ExpressionError as exc:
            raise ValueError(f"item {i}: {exc}") from None
    return list(value)


def _x(value: Any) -> float:
    if not _is_number(value) or abs(value) > LIMIT:
        raise ValueError(f"must be a number between -{LIMIT} and {LIMIT}")
    return float(value)


def _dx(value: Any) -> float:
    lo, hi = DX_RANGE
    if not _is_number(value) or not lo <= value <= hi:
        raise ValueError(f"must be a number between {lo:g} and {hi:g}")
    return float(value)


# -- cross-parameter checks -------------------------------------------------------------
def _numberline_fits(params: dict[str, Any]) -> None:
    lo, hi = params["range"]
    span = f"'range' [{lo}, {hi}]"
    start, hops = params["start"], params["hops"]
    if hops and start is None:
        raise ValueError("'hops' needs a 'start'")
    if start is not None and not lo <= start <= hi:
        raise ValueError(f"'start' {start} is outside {span}")
    position = start
    for i, hop in enumerate(hops, start=1):
        position += hop
        if not lo <= position <= hi:
            raise ValueError(f"hop {i} lands on {position}, outside {span}")
    for mark in params["marks"]:
        if not lo <= mark <= hi:
            raise ValueError(f"mark {mark} is outside {span}")
    for n in params["mirror"]:
        if not (lo <= -n and n <= hi):
            raise ValueError(f"mirror {n} needs -{n} and {n} inside {span}")


def _dots_fit(params: dict[str, Any]) -> None:
    total = sum(params["groups"])
    if total > MAX_DOTS:
        raise ValueError(f"the groups add up to {total}; at most {MAX_DOTS} dots fit on the line")


def _chain_fits(params: dict[str, Any]) -> None:
    lines = len(params["functions"]) + 1
    if params["labels"] and len(params["labels"]) != lines:
        raise ValueError(f"'labels' has {len(params['labels'])} names but the chain has {lines} lines")
    chain_values(params["functions"], params["x"], params["dx"])


# -- values the renderer draws ------------------------------------------------------------
def hop_equation(start: int, moved: int) -> str:
    """Live equation after hopping ``moved`` units from ``start``: '8 - 3 = 5'."""
    sign = "+" if moved >= 0 else "-"
    return f"{start} {sign} {abs(moved)} = {start + moved}"


def sum_equation(groups: list[int]) -> str:
    """Running total of dot groups: '3', '3 + 2 = 5', ..."""
    if len(groups) == 1:
        return str(groups[0])
    return " + ".join(str(g) for g in groups) + f" = {sum(groups)}"


def chain_values(functions: list[str], x: float, dx: float) -> list[tuple[float, float]]:
    """(value, value after the change) on each stacked line: x, then each function applied.

    Raises ValueError naming the expression and line where the chain is undefined.
    """
    pair = (x, x + dx)
    values = [pair]
    for line, source in enumerate(functions, start=2):
        f = compile_expression(source)
        out = []
        for v in pair:
            try:
                y = f(v)
            except (ValueError, ZeroDivisionError, OverflowError, TypeError):
                y = math.nan
            if not math.isfinite(y):
                raise ValueError(f"'{source}' is undefined at {v:g} (line {line})")
            if abs(y) > VALUE_LIMIT:
                raise ValueError(f"'{source}' gives a value beyond ±{VALUE_LIMIT:g} at {v:g} (line {line})")
            out.append(y)
        pair = (out[0], out[1])
        values.append(pair)
    return values


def chain_labels(count: int) -> list[str]:
    """Default line names for ``count`` functions: x, g(x), f(g(x))."""
    letters = "fgh"[:count][::-1]  # innermost first
    labels, inner = ["x"], "x"
    for letter in letters:
        inner = f"{letter}({inner})"
        labels.append(inner)
    return labels


_CAPTION = Param("caption", "str", doc="Short line under the number line.")

PRIMITIVES: list[Primitive] = [
    Primitive(
        "numberline",
        "range",
        (
            Param("range", "custom", required=True, check=_range,
                  doc=f"[min, max] integers, at most {MAX_SPAN} apart, e.g. [0, 20]."),
            Param("start", "custom", check=_integer, doc="Where the hopping marker starts."),
            Param("hops", "custom", default=[], check=_hops,
                  doc="Signed jumps, one arc each: +right (add), -left (subtract)."),
            Param("marks", "custom", default=[], check=_marks, doc="Numbers to spotlight."),
            Param("mirror", "custom", default=[], check=_mirror,
                  doc="Positive numbers reflected through zero onto their negatives."),
            Param("equation", "bool", default=True, doc="Live equation updating with each hop."),
            _CAPTION,
        ),
        "Number line traced by the light pen: hops with a live equation, marks, mirrored values.",
        check=_numberline_fits,
    ),
    Primitive(
        "numberline_dots",
        "groups",
        (
            Param("groups", "custom", required=True, check=_groups,
                  doc=f"Dots per group, e.g. [3, 2] (1-{MAX_GROUPS} groups of 1-{MAX_GROUP}, "
                      f"at most {MAX_DOTS} dots)."),
            _CAPTION,
        ),
        "Groups of dots land one per number on a line; the numerals light up and add up.",
        check=_dots_fit,
    ),
    Primitive(
        "numberline_chain",
        "functions",
        (
            Param("functions", "custom", required=True, check=_functions,
                  doc="1-3 expressions in x applied in order, e.g. ['x**2', 'sin(x)']."),
            Param("x", "custom", default=1.0, check=_x, doc="Input value."),
            Param("dx", "custom", default=0.1, check=_dx, doc="The small change of the input."),
            Param("labels", "str_list", default=[], doc="Line names (default x, g(x), f(g(x)))."),
            _CAPTION,
        ),
        "Stacked number lines: a small change Δx propagates through a composition (chain rule).",
        check=_chain_fits,
    ),
]
