"""Primitive specs of the grid engine (manim-free).

Countable things laid out on a grid: equal groups of dots, unit squares filled cell by cell
(area, perimeter, percentages), place-value blocks and ratio bars. Every parameter the
built-in kinds cannot express uses a ``check`` hook that returns the normalized value or
raises ``ValueError`` (reported as ``scene N (<type>): parameter '<name>' <message>``).
"""

from __future__ import annotations

from typing import Any, Callable

from ..primitives import Param, Primitive

MAX_GROUPS = 10
MAX_GROUP_SIZE = 12
MAX_ROWS = 12
MAX_COLS = 16
MAX_NUMBER = 999
MAX_BARS = 4
MAX_PARTS = 12
MAX_SCALES = 3
MAX_FACTOR = 4


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def int_between(lo: int, hi: int) -> Callable[[Any], int]:
    def check(value: Any) -> int:
        if not _is_int(value) or not lo <= value <= hi:
            raise ValueError(f"must be an integer between {lo} and {hi}")
        return value

    return check


def int_list(lo_len: int, hi_len: int, lo: int, hi: int) -> Callable[[Any], list[int]]:
    def check(value: Any) -> list[int]:
        if (
            not isinstance(value, (list, tuple))
            or not lo_len <= len(value) <= hi_len
            or not all(_is_int(v) and lo <= v <= hi for v in value)
        ):
            raise ValueError(
                f"must be a list of {lo_len} to {hi_len} integers, each between {lo} and {hi}"
            )
        return list(value)

    return check


def _fill_fits(params: dict[str, Any]) -> None:
    cells = params["rows"] * params["cols"]
    if params["fill"] is not None and params["fill"] > cells:
        raise ValueError(f"'fill' is {params['fill']} but the grid has only {cells} cells")


def _labels_are_three(params: dict[str, Any]) -> None:
    if params["labels"] and len(params["labels"]) != 3:
        raise ValueError(
            f"'labels' needs 3 names (hundreds, tens, ones), got {len(params['labels'])}"
        )


def _names_match_parts(params: dict[str, Any]) -> None:
    names, parts = params["names"], params["parts"]
    if names and len(names) != len(parts):
        raise ValueError(f"'names' has {len(names)} names but 'parts' has {len(parts)} bars")


_LABEL = Param("label", "str", doc="Math label shown at the end, e.g. '3 \\times 4 = 12'.")
_CAPTION = Param("caption", "str", doc="Short line under the figure.")

PRIMITIVES: list[Primitive] = [
    Primitive(
        "grid_groups",
        None,
        (
            Param("groups", "custom", required=True, check=int_between(1, MAX_GROUPS),
                  doc=f"How many equal groups (1-{MAX_GROUPS})."),
            Param("size", "custom", required=True, check=int_between(1, MAX_GROUP_SIZE),
                  doc=f"Dots per group (1-{MAX_GROUP_SIZE})."),
            Param("arrange", "bool", default=True,
                  doc="Rearrange the groups into a neat rows x columns array."),
            _LABEL,
            _CAPTION,
        ),
        "Equal groups of colored dots appear one at a time, then rearrange into an array.",
    ),
    Primitive(
        "grid_fill",
        None,
        (
            Param("rows", "custom", required=True, check=int_between(1, MAX_ROWS),
                  doc=f"Grid rows (1-{MAX_ROWS})."),
            Param("cols", "custom", required=True, check=int_between(1, MAX_COLS),
                  doc=f"Grid columns (1-{MAX_COLS})."),
            Param("fill", "custom", check=int_between(0, MAX_ROWS * MAX_COLS),
                  doc="Cells to shade (default: all; 0 = outline only)."),
            Param("by", "choice", default="cell", choices=("cell", "row", "column"),
                  doc="Shade one cell, one row or one column at a time."),
            Param("count", "choice", default="cells", choices=("cells", "percent", "none"),
                  doc="Running counter of the shaded cells, as a count or a percentage."),
            Param("walk", "bool", default=False,
                  doc="First a dot walks the perimeter while a counter adds the sides."),
            Param("sides", "bool", default=False, doc="Label the side lengths."),
            _LABEL,
            _CAPTION,
        ),
        "A grid of unit squares: optional perimeter walk, then cells shade one by one.",
        check=_fill_fits,
    ),
    Primitive(
        "grid_blocks",
        "number",
        (
            Param("number", "custom", required=True, check=int_between(1, MAX_NUMBER),
                  doc=f"Number to build (1-{MAX_NUMBER})."),
            Param("labels", "str_list", default=[],
                  doc="Optional names of the hundreds, tens and ones columns."),
            _CAPTION,
        ),
        "Place-value blocks (unit squares, tens rods, hundreds squares) build a number.",
        check=_labels_are_three,
    ),
    Primitive(
        "grid_bars",
        "parts",
        (
            Param("parts", "custom", required=True,
                  check=int_list(2, MAX_BARS, 1, MAX_PARTS),
                  doc=f"Units per bar, e.g. [3, 2] (2-{MAX_BARS} bars, 1-{MAX_PARTS} each)."),
            Param("names", "str_list", default=[], doc="Optional name of each bar."),
            Param("scale", "custom", default=[], check=int_list(0, MAX_SCALES, 2, MAX_FACTOR),
                  doc=f"Factors the bars grow by, in order, e.g. [2, 3] (2-{MAX_FACTOR})."),
            _CAPTION,
        ),
        "Ratio bars of unit cells; scaling copies every bar so the ratio stays the same.",
        check=_names_match_parts,
    ),
]
