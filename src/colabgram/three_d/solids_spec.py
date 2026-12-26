"""v0.8.2 3D solids primitives: specs (manim-free).

``solid``: a basic solid (sphere, cube, cone, cylinder, torus); ``curve3d``: the parametric
curve (x(t), y(t), z(t)), validated on the very samples its handler draws.
"""

from __future__ import annotations

import math
from typing import Any

from ..primitives import COLOR_ROLES, Param, Primitive
from ..safe_math import ExpressionError, sample_curve

SOLID_KINDS = ("sphere", "cube", "cone", "cylinder", "torus")
CURVE_SAMPLES = 201  # samples of a curve3d: the check validates them, the handler draws them


def _expression(value: Any) -> str:
    """A non-empty string (it is parsed with ``t_range``, in ``_curve``)."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("must be a non-empty string")
    return value


def _curve(params: dict[str, Any]) -> None:
    """x(t), y(t) and z(t) must be defined and finite on every drawn sample; the message
    names the component (``y(t): ...``)."""
    try:
        sample_curve((params["x"], params["y"], params["z"]), params["t_range"], CURVE_SAMPLES)
    except ExpressionError as exc:
        raise ValueError(str(exc)) from None


PRIMITIVES: list = [
    Primitive(
        "solid",
        "kind",
        (
            Param("kind", "choice", required=True, choices=SOLID_KINDS, doc="The solid."),
            Param("label", "str", doc="LaTeX formula fixed at the top of the frame."),
            Param("caption", "str", doc="Short text fixed at the bottom of the frame."),
            Param("color", "choice", default="primary", choices=COLOR_ROLES,
                  doc="Color role of the solid."),
            Param("style", "choice", default="solid", choices=("solid", "wireframe"),
                  doc="solid: translucent fill with a light mesh; wireframe: mesh lines only."),
        ),
        "A basic 3D solid (sphere, cube, cone, cylinder, torus) while the camera turns; "
        "formula and caption stay still.",
    ),
    Primitive(
        "curve3d",
        None,
        (
            Param("x", "expression", required=True, check=_expression,
                  doc="x(t), an expression in t, e.g. 'cos(3*t)'."),
            Param("y", "expression", required=True, check=_expression, doc="y(t)."),
            Param("z", "expression", required=True, check=_expression, doc="z(t)."),
            Param("t_range", "range", default=[0.0, 2 * math.pi], doc="[t_min, t_max]."),
            Param("label", "str", doc="LaTeX formula fixed at the top of the frame."),
            Param("caption", "str", doc="Short text fixed at the bottom of the frame."),
            Param("color", "choice", default="accent", choices=COLOR_ROLES,
                  doc="Color role of the curve."),
            Param("axes", "bool", default=True, doc="3D axes around the curve."),
        ),
        "Parametric 3D curve (x(t), y(t), z(t)) traced by a light pen with a glowing head "
        "while the camera turns.",
        check=_curve,
    ),
]
