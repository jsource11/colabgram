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
PATH_GRID = 60  # samples per side a descent path is computed on (finer than the drawing)
MAX_STEPS = 60
GROWTH_LIMIT = 3  # the loss growing this many steps in a row marks a run as diverged
START_SHARE = 0.8  # default start: the (x_max, y_max) corner, at this share from the center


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


def _start(value: Any) -> list[float]:
    if (not isinstance(value, (list, tuple)) or len(value) != 2
            or not all(_degrees(v) for v in value)):
        raise ValueError("must be [x, y], two numbers")
    return [float(value[0]), float(value[1])]


def _lr(value: Any) -> float:
    if not _degrees(value) or value <= 0:
        raise ValueError("must be a number > 0")
    return float(value)


def _steps(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= MAX_STEPS:
        raise ValueError(f"must be a whole number from 1 to {MAX_STEPS}")
    return value


def _descent(params: dict[str, Any]) -> None:
    """``start`` inside the ranges; ``fn`` finite on the drawn grid and on the path grid."""
    (x0, x1), (y0, y1) = params["x_range"], params["y_range"]
    if params["start"] is not None:
        sx, sy = params["start"]
        if not (x0 <= sx <= x1 and y0 <= sy <= y1):
            raise ValueError(f"parameter 'start' [{sx:g}, {sy:g}] must be inside "
                             f"x_range [{x0:g}, {x1:g}] and y_range [{y0:g}, {y1:g}]")
    _surface(params)
    try:
        sample_grid(params["fn"], params["x_range"], params["y_range"], PATH_GRID)
    except ExpressionError as exc:
        raise ValueError(f"parameter 'fn' {exc}") from None


PRIMITIVES: list = [  # solid, curve3d and vectors3d arrive in later tasks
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
    Primitive(
        "descent",
        "fn",
        (
            Param("fn", "expression", required=True, check=_expression,
                  doc="Loss z = f(x, y), e.g. 'x**2 + 2*y**2'."),
            Param("start", "custom", check=_start,
                  doc="[x, y] inside the ranges; default the (x_max, y_max) corner at 80%."),
            Param("lr", "custom", default=0.1, check=_lr, doc="Learning rate η > 0."),
            Param("steps", "custom", default=20, check=_steps, doc="Steps, 1 to 60."),
            Param("x_range", "range", default=[-2.0, 2.0], doc="[x_min, x_max]."),
            Param("y_range", "range", default=[-2.0, 2.0], doc="[y_min, y_max]."),
            Param("style", "choice", default="wireframe", choices=("solid", "wireframe"),
                  doc="The surface: wireframe mesh, or solid translucent fill with contours."),
            Param("label", "str", doc="LaTeX formula fixed at the top of the frame."),
            Param("caption", "str", doc="Short text fixed at the bottom of the frame."),
        ),
        "Gradient descent on z = f(x, y): a glowing ball steps down the surface with live "
        "step / loss / η chips; they turn red when the run diverges.",
        check=_descent,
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


# -- the descent path (pure: from the validated samples, no evaluation) ---------------------
def default_start(x_range: list[float], y_range: list[float]) -> list[float]:
    """The (x_max, y_max) corner, ``START_SHARE`` of the way from the center."""
    return [(lo + hi) / 2 + START_SHARE * (hi - lo) / 2 for lo, hi in (x_range, y_range)]


def _cell(values: list[float], v: float) -> tuple[int, float]:
    """(index, fraction) of ``v`` on the evenly spaced ``values``, clamped to them."""
    last = len(values) - 1
    t = min(max((v - values[0]) / (values[-1] - values[0]) * last, 0.0), last)
    i = min(int(t), last - 1)
    return i, t - i


def bilinear(xs: list[float], ys: list[float], zs: Any, x: float, y: float) -> float:
    """``zs[i][j]`` (at ``xs[i]``, ``ys[j]``) interpolated at (x, y)."""
    (i, fu), (j, fv) = _cell(xs, x), _cell(ys, y)
    return float((1 - fu) * (1 - fv) * zs[i][j] + fu * (1 - fv) * zs[i + 1][j]
                 + (1 - fu) * fv * zs[i][j + 1] + fu * fv * zs[i + 1][j + 1])


def _derivative(f: list[float], h: float) -> list[float]:
    """Central differences; second-order one-sided ones at both ends (exact on quadratics)."""
    n = len(f)
    out = [(f[k + 1] - f[k - 1]) / (2 * h) for k in range(1, n - 1)]
    first = (-3 * f[0] + 4 * f[1] - f[2]) / (2 * h)
    last = (3 * f[-1] - 4 * f[-2] + f[-3]) / (2 * h)
    return [first, *out, last]


def node_gradients(xs: list[float], ys: list[float],
                   zs: Any) -> tuple[list[list[float]], list[list[float]]]:
    """(dz/dx, dz/dy) at every sample, laid out like ``zs``."""
    n, m = len(xs), len(ys)
    hx, hy = (xs[-1] - xs[0]) / (n - 1), (ys[-1] - ys[0]) / (m - 1)
    gy = [_derivative([zs[i][j] for j in range(m)], hy) for i in range(n)]
    columns = [_derivative([zs[i][j] for i in range(n)], hx) for j in range(m)]
    gx = [[columns[j][i] for j in range(m)] for i in range(n)]
    return gx, gy


def descent_path(xs: list[float], ys: list[float], zs: Any, start: list[float], lr: float,
                 steps: int) -> dict[str, Any]:
    """Gradient descent x <- x - lr * grad on the samples: ``points`` (x, y), their
    ``losses`` and ``diverged``. A step that leaves the ranges ends the run there (not
    taken); the loss growing ``GROWTH_LIMIT`` steps in a row ends it too. Both diverge."""
    gx, gy = node_gradients(xs, ys, zs)
    x, y = start
    points, losses = [(x, y)], [bilinear(xs, ys, zs, x, y)]
    growth, diverged = 0, False
    for _ in range(steps):
        x, y = x - lr * bilinear(xs, ys, gx, x, y), y - lr * bilinear(xs, ys, gy, x, y)
        if not (xs[0] <= x <= xs[-1] and ys[0] <= y <= ys[-1]):
            diverged = True
            break
        points.append((x, y))
        losses.append(bilinear(xs, ys, zs, x, y))
        growth = growth + 1 if losses[-1] > losses[-2] else 0
        if growth >= GROWTH_LIMIT:
            diverged = True
            break
    return {"points": points, "losses": losses, "diverged": diverged}


def descent_run(fn: str, x_range: list[float], y_range: list[float], start: list[float] | None,
                lr: float, steps: int) -> dict[str, Any]:
    """The path of a ``descent`` scene, on the ``PATH_GRID`` samples its check validated."""
    xs, ys, zs = sample_grid(fn, x_range, y_range, PATH_GRID)
    return descent_path(xs, ys, zs, start or default_start(x_range, y_range), lr, steps)


# T6/T7 families live in their own modules so they can grow independently.
from .solids_spec import PRIMITIVES as _SOLIDS  # noqa: E402
from .vectors_spec import PRIMITIVES as _VECTORS  # noqa: E402

PRIMITIVES += _SOLIDS + _VECTORS
