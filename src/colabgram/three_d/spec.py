"""Primitive specs of the 3D engine (manim-free).

A script takes the 3D render path only when one of its scenes is of the 3D ``FAMILY``;
every other script renders through the 2D scene exactly as before. Also hosts the
``camera`` scene key: its validation and the view it resolves to (angles in degrees).
"""

from __future__ import annotations

import math
from typing import Any

from ..primitives import COLOR_ROLES, Param, Primitive
from ..safe_math import ExpressionError, sample_grid

GRID = 25  # samples per side of a surface: 24 x 24 faces, each shaded and sorted per frame


def _expression(value: Any) -> str:
    """``fn`` alone: a non-empty string (it is parsed with its ranges, in ``_surface``)."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("must be a non-empty string")
    return value


def _surface(params: dict[str, Any]) -> None:
    """``fn`` must be defined and finite on the whole grid the handler draws."""
    try:
        sample_grid(params["fn"], params["x_range"], params["y_range"], GRID)
    except ExpressionError as exc:
        raise ValueError(f"parameter 'fn' {exc}") from None


PRIMITIVES: list = [  # descent, solid, curve3d and vectors3d arrive in later tasks
    Primitive(
        "surface",
        "fn",
        (
            Param("fn", "expression", required=True, check=_expression,
                  doc="Expression in x and y, e.g. 'x**2 + y**2'."),
            Param("x_range", "range", default=[-2.0, 2.0], doc="[x_min, x_max]."),
            Param("y_range", "range", default=[-2.0, 2.0], doc="[y_min, y_max]."),
            Param("style", "choice", default="solid", choices=("solid", "wireframe"),
                  doc="solid: translucent fill colored by height; wireframe: mesh lines only."),
            Param("contours", "bool", default=True, doc="Level curves drawn on the surface."),
            Param("label", "str", doc="LaTeX formula fixed at the top of the frame."),
            Param("caption", "str", doc="Short text fixed at the bottom of the frame."),
            Param("color", "choice", default="primary", choices=COLOR_ROLES,
                  doc="Color role of the mesh lines."),
        ),
        "Surface z = f(x, y) on 3D axes while the camera turns; formula and caption stay still.",
        check=_surface,
    ),
]

# Scene types drawn by the 3D scene class; ``camera`` is accepted only on them.
FAMILY = ("surface", "descent", "solid", "curve3d", "vectors3d")

CAMERA_KEYS = ("view", "phi", "theta", "orbit", "zoom")
# view -> (phi, theta) in degrees; phi is the angle off the z axis, theta turns around it.
VIEWS = {"iso": (65.0, -45.0), "top": (0.0, -90.0), "side": (90.0, 0.0), "front": (90.0, -90.0)}
DEFAULT_VIEW = "iso"
FLAT = (0.0, -90.0)  # (phi, theta) of a 2D scene: the camera looks straight down at the plane


def is_3d(kind: str) -> bool:
    return kind in FAMILY


def uses_3d(scenes: list[dict[str, Any]]) -> bool:
    """Whether a normalized script needs the 3D scene class."""
    return any(is_3d(scene["type"]) for scene in scenes)


def not_3d_message(kind: str) -> str:
    return (
        f"'camera' only applies to 3D scenes ({', '.join(FAMILY)}); "
        f"scene type '{kind}' is 2D"
    )


def _degrees(value: Any) -> bool:
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value))


def check_camera(value: Any) -> dict[str, Any] | None:
    """The normalized ``camera`` (only the keys that differ from the default), or None.

    Raises ValueError("'camera' ...") on a bad value; null entries mean "not set".
    """
    if not isinstance(value, dict):
        raise ValueError(f"'camera' must be a mapping with {', '.join(CAMERA_KEYS)}")
    unknown = sorted(set(value) - set(CAMERA_KEYS))
    if unknown:
        raise ValueError(f"'camera' has unknown key '{unknown[0]}'; valid: {', '.join(CAMERA_KEYS)}")
    out: dict[str, Any] = {}
    view = value.get("view")
    if view is not None:
        if view not in VIEWS:
            raise ValueError(f"'camera' view must be one of: {', '.join(VIEWS)}")
        if view != DEFAULT_VIEW:
            out["view"] = view
    for key in ("phi", "theta"):
        if value.get(key) is not None:
            if not _degrees(value[key]):
                raise ValueError(f"'camera' {key} must be a number of degrees")
            out[key] = float(value[key])
    orbit = value.get("orbit")
    if orbit is not None:
        if not isinstance(orbit, bool):
            raise ValueError("'camera' orbit must be true or false")
        if not orbit:
            out["orbit"] = False
    zoom = value.get("zoom")
    if zoom is not None:
        if not _degrees(zoom) or zoom <= 0:
            raise ValueError("'camera' zoom must be a number > 0")
        if zoom != 1:
            out["zoom"] = float(zoom)
    return out or None


def camera_view(camera: dict[str, Any] | None) -> tuple[float, float, float, bool]:
    """(phi, theta, zoom, orbit) of a normalized ``camera``; phi and theta in degrees."""
    camera = camera or {}
    phi, theta = VIEWS[camera.get("view", DEFAULT_VIEW)]
    return (
        camera.get("phi", phi),
        camera.get("theta", theta),
        camera.get("zoom", 1.0),
        camera.get("orbit", True),
    )
