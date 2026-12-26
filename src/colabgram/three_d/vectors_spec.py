"""v0.8.2 3D vectors primitives: specs (manim-free).

``vectors3d``: explicit 3D arrows and/or a vector field sampled on a small grid. safe_math has
no sampler in x, y and z, so a field's components are expressions in x and y only (the field
is the same on every z slice); each one is sampled with ``sample_grid``. The handler draws the
samples of ``field_samples``, the same function the check ran.
"""

from __future__ import annotations

import math
from typing import Any

from ..primitives import COLOR_ROLES, RANGE_LIMIT, Param, Primitive
from ..safe_math import ExpressionError, sample_grid

MAX_VECTORS = 8
DENSITY = (3, 5)  # field samples per axis
VECTOR_KEYS = ("from", "to", "label", "color")
ZERO = 1e-9  # a field vector this share of the largest one (or less) is skipped


def _point(value: Any) -> list[float] | None:
    """[x, y, z] as floats, or None when it is not three finite numbers within the limit."""
    if (not isinstance(value, (list, tuple)) or len(value) != 3
            or not all(isinstance(v, (int, float)) and not isinstance(v, bool)
                       and math.isfinite(v) and abs(v) <= RANGE_LIMIT for v in value)):
        return None
    return [float(v) for v in value]


def _vector(i: int, item: Any) -> Any:
    where = f"item {i}:"
    bad = f"must be [x, y, z], three numbers within ±{RANGE_LIMIT:g}"
    if isinstance(item, (list, tuple)):
        to = _point(item)
        if to is None:
            raise ValueError(f"{where} {bad}")
        if not any(to):
            raise ValueError(f"{where} has zero length")
        return to
    if not isinstance(item, dict):
        raise ValueError(f"{where} must be [x, y, z] or "
                         "{from: [x, y, z], to: [x, y, z], label, color}")
    unknown = sorted(set(item) - set(VECTOR_KEYS), key=str)
    if unknown:
        raise ValueError(f"{where} unknown key '{unknown[0]}'; valid: {', '.join(VECTOR_KEYS)}")
    if item.get("from") is None or item.get("to") is None:
        raise ValueError(f"{where} needs 'from' and 'to'")
    out: dict[str, Any] = {}
    for key in ("from", "to"):
        out[key] = _point(item[key])
        if out[key] is None:
            raise ValueError(f"{where} '{key}' {bad}")
    if out["from"] == out["to"]:
        raise ValueError(f"{where} has zero length")
    label, color = item.get("label"), item.get("color")
    if label is not None:
        if not isinstance(label, str) or not label.strip():
            raise ValueError(f"{where} 'label' must be a non-empty string")
        out["label"] = label
    if color is not None:
        if color not in COLOR_ROLES:
            raise ValueError(f"{where} 'color' must be one of: {', '.join(COLOR_ROLES)}")
        out["color"] = color
    return out


def _vectors(value: Any) -> list[Any]:
    if not isinstance(value, (list, tuple)) or not 1 <= len(value) <= MAX_VECTORS:
        raise ValueError(f"must be a list of 1 to {MAX_VECTORS} vectors, "
                         "each [x, y, z] or {from, to, label, color}")
    return [_vector(i, item) for i, item in enumerate(value, 1)]


def _field(value: Any) -> dict[str, str]:
    if (not isinstance(value, dict) or sorted(value, key=str) != ["x", "y", "z"]
            or not all(isinstance(v, str) and v.strip() for v in value.values())):
        raise ValueError("must be a mapping {x: expr, y: expr, z: expr} "
                         "of non-empty expressions in x and y")
    return {axis: value[axis] for axis in "xyz"}


def _density(value: Any) -> int:
    low, high = DENSITY
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ValueError(f"must be a whole number from {low} to {high}")
    return value


def field_samples(field: dict[str, str], value_range: list[float],
                  density: int) -> list[tuple[tuple[float, float, float], tuple[float, ...]]]:
    """``[((x, y, z), (u, v, w)), ...]`` on the density^3 grid over ``value_range`` on every
    axis (x, then y, then z), zero vectors left out. Raises ExpressionError prefixed with the
    component ("y: ...") where one is not defined."""
    columns = []
    for axis in "xyz":
        try:
            xs, ys, values = sample_grid(field[axis], value_range, value_range, density)
        except ExpressionError as exc:
            raise ExpressionError(f"{axis}: {exc}") from None
        columns.append(values)
    zs = xs  # the same range and density on the three axes
    largest = max(math.hypot(*(c[i][j] for c in columns))
                  for i in range(density) for j in range(density))
    out = []
    for i, x in enumerate(xs):
        for j, y in enumerate(ys):
            vector = tuple(c[i][j] for c in columns)
            if math.hypot(*vector) <= ZERO * largest:
                continue
            out.extend(((x, y, z), vector) for z in zs)
    return out


def _check(params: dict[str, Any]) -> None:
    if params["vectors"] is None and params["field"] is None:
        raise ValueError("needs 'vectors', 'field' or both")
    if params["field"] is not None:
        try:
            samples = field_samples(params["field"], params["range"], params["density"])
        except ExpressionError as exc:
            raise ValueError(f"parameter 'field' {exc}") from None
        if not samples:
            raise ValueError("parameter 'field' is zero at every grid point")


PRIMITIVES: list = [
    Primitive(
        "vectors3d",
        "vectors",
        (
            Param("vectors", "custom", check=_vectors,
                  doc="1 to 8 arrows: [x, y, z] from the origin, or {from, to, label, color}."),
            Param("field", "custom", check=_field,
                  doc="{x: expr, y: expr, z: expr} in x and y (the same on every z slice)."),
            Param("density", "custom", default=4, check=_density,
                  doc="Field samples per axis, 3 to 5."),
            Param("range", "range", default=[-2.0, 2.0],
                  doc="[min, max] of the field grid on each axis."),
            Param("label", "str", doc="LaTeX formula fixed at the top of the frame."),
            Param("caption", "str", doc="Short text fixed at the bottom of the frame."),
            Param("axes", "bool", default=True, doc="3D axes under the arrows."),
            Param("color", "choice", default="primary", choices=COLOR_ROLES,
                  doc="Color role of the arrows without their own color."),
        ),
        "3D arrows that grow one by one (labels at their tips) and/or a vector field on a "
        "small grid, colored by magnitude, while the camera turns.",
        check=_check,
    ),
]
