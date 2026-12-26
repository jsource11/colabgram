"""Manim handlers of the 3D engine (see colabgram.handlers).

They run only on ``ColabgramScene3D`` (``render.scene_class`` picks it for these types): the
camera was already turned by its ``enter_scene`` hook, and its stage leaves with the light exit
of ``scene.light_exit``.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from manim import (
    ORIGIN, OUT, UP, Create, FadeIn, ManimColor, Surface, ThreeDAxes, VGroup, VMobject, interpolate_color,
)

from ..director import _nice_step
from ..handlers import handler
from ..mathtext import build_equation
from ..primitives import ScriptError
from ..safe_math import ExpressionError, sample_grid
from .spec import GRID

FOCAL = 20.0  # ThreeDCamera's focal distance: a point that comes nearer looks this much bigger
AXES_TIER = -50  # after the backdrop, before the 3D faces (see scene.draw_order)
HUD_GAP = 0.3  # between the HUD (formula, caption) and the turning content
LABEL_SCALE = 0.8  # the HUD formula, as big as a plot label
FILL_OPACITY = 0.55
CONTOUR_LEVELS = 5
BOX = 4.0  # the longer side of the base of the box a surface is drawn in (before the fit)
HEIGHT = 0.6  # box height / its longer side: every fn gets the same proportions
MIN_ASPECT = 0.25  # the shorter side of the base is at least this share of the longer one
LIFT_SIN = 0.5  # |sin(phi)| from which the content is lifted along z to center it in the room


def box_lengths(x_range: list[float], y_range: list[float]) -> tuple[float, float, float]:
    """(x_length, y_length, z_length): the base keeps the x:y aspect of the ranges (up to
    1:4), the height is a fixed share of the longer side, whatever the sampled heights."""
    sx, sy = x_range[1] - x_range[0], y_range[1] - y_range[0]
    long = max(sx, sy)
    return BOX * max(sx / long, MIN_ASPECT), BOX * max(sy / long, MIN_ASPECT), BOX * HEIGHT


def z_bounds(zs: np.ndarray) -> tuple[float, float]:
    """The z range of the axes: exactly the sampled one, so the surface fills the box height;
    a flat surface gets a unit window around its height (it sits in the middle)."""
    lo, hi = float(zs.min()), float(zs.max())
    if hi - lo < 1e-6 * max(abs(lo), abs(hi), 1.0):
        return (lo + hi) / 2 - 1.0, (lo + hi) / 2 + 1.0
    return lo, hi


def orbit_fit(points: np.ndarray, phi: float, top: float, bottom: float,
              half_width: float) -> tuple[float, float]:
    """(scale about the origin, then lift along z) that keeps ``points`` inside the room
    [bottom, top] x [-half_width, half_width] for every theta of the orbit at camera angle
    ``phi`` (radians); the room must contain the screen center.

    The orbit turns about the z axis, so a point at distance rho from it and height z shows
    at x within ±rho and y = z sin(phi) ± rho |cos(phi)|. A lift along z moves the picture
    up by lift sin(phi) at every theta, so the content is centered in the room when the
    camera is not near a top or bottom view. Perspective magnifies by up to
    FOCAL / (FOCAL - depth); the room is shrunk by that factor until it holds.
    """
    rho = np.hypot(points[:, 0], points[:, 1])
    z = points[:, 2]
    sin, cos = float(np.sin(phi)), float(np.cos(phi))
    hi = float((z * sin + rho * abs(cos)).max())
    lo = float((z * sin - rho * abs(cos)).min())
    wide = float(rho.max())
    magnify = 1.0
    for _ in range(50):
        room_top, room_bottom, room_w = top / magnify, bottom / magnify, half_width / magnify
        if abs(sin) >= LIFT_SIN:
            scale = min((room_top - room_bottom) / (hi - lo), room_w / wide)
            lift = ((room_top + room_bottom) / 2 - scale * (hi + lo) / 2) / sin
        else:
            scale, lift = min(room_top / hi, room_bottom / lo, room_w / wide), 0.0
        depth = float(((scale * z + lift) * cos + scale * rho * abs(sin)).max())
        needed = FOCAL / (FOCAL - depth)
        if needed <= magnify + 1e-9:
            break
        magnify = needed
    return scale, lift


def colorscale(theme: Any) -> list[str]:
    """Low -> high: the theme's primary, secondary and accent."""
    return [theme.primary, theme.secondary, theme.accent]


def _scale_color(colors: list[str], t: float) -> Any:
    t = min(max(t, 0.0), 1.0) * (len(colors) - 1)
    i = min(int(t), len(colors) - 2)
    return interpolate_color(ManimColor(colors[i]), ManimColor(colors[i + 1]), t - i)


def contour_segments(
    xs: list[float], ys: list[float], zs: list[list[float]], level: float
) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    """Marching squares on the samples: the (x, y) segments where z crosses ``level``."""
    segments = []
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            corners = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            cuts = []
            for (a, b), (c, d) in zip(corners, corners[1:] + corners[:1]):
                za, zc = zs[a][b], zs[c][d]
                if (za < level) != (zc < level):
                    t = (level - za) / (zc - za)
                    cuts.append((xs[a] + (xs[c] - xs[a]) * t, ys[b] + (ys[d] - ys[b]) * t))
            for k in range(0, len(cuts) - 1, 2):  # 2 cuts, or 4 at a saddle
                segments.append((cuts[k], cuts[k + 1]))
    return segments


def _grid_point(axes: ThreeDAxes, xs: list[float], ys: list[float], zs: np.ndarray) -> Any:
    """``f(u, v)`` over sample indices: bilinear between the validated samples, no evaluation."""
    last = len(xs) - 1

    def point(u: float, v: float) -> np.ndarray:
        u, v = min(max(u, 0.0), last), min(max(v, 0.0), last)
        i, j = min(int(u), last - 1), min(int(v), last - 1)
        fu, fv = u - i, v - j
        z = ((1 - fu) * (1 - fv) * zs[i, j] + fu * (1 - fv) * zs[i + 1, j]
             + (1 - fu) * fv * zs[i, j + 1] + fu * fv * zs[i + 1, j + 1])
        x = xs[0] + (xs[-1] - xs[0]) * u / last
        y = ys[0] + (ys[-1] - ys[0]) * v / last
        return axes.c2p(x, y, z)

    return point


def _points(mob: Any) -> np.ndarray:
    return np.vstack([m.points for m in mob.get_family() if m.has_points()])


@handler("surface")
def surface(director: Any, fn: str, x_range: list[float], y_range: list[float], style: str,
            contours: bool, label: str | None, caption: str | None, color: str) -> None:
    director.clear_stage()
    theme, scene = director.theme, director.scene
    try:
        xs, ys, grid = sample_grid(fn, x_range, y_range, GRID)  # the grid the check validated
    except ExpressionError as exc:
        raise ScriptError(str(exc)) from None
    zs = np.array(grid, dtype=float)
    z_lo, z_hi = z_bounds(zs)
    x_length, y_length, z_length = box_lengths(x_range, y_range)
    (x0, x1), (y0, y1) = x_range, y_range
    axes = ThreeDAxes(
        x_range=[x0, x1, _nice_step(x1 - x0)],
        y_range=[y0, y1, _nice_step(y1 - y0)],
        z_range=[z_lo, z_hi, _nice_step(z_hi - z_lo)],
        x_length=x_length, y_length=y_length, z_length=z_length, tips=False,
        axis_config={"color": theme.text, "stroke_width": 2, "include_ticks": True},
    )
    axes.set_stroke(opacity=0.45).set_z_index(AXES_TIER)
    stroke = director.role(color)
    last = GRID - 1
    mesh = Surface(_grid_point(axes, xs, ys, zs), u_range=[0, last], v_range=[0, last],
                   resolution=(last, last), checkerboard_colors=False)
    if style == "wireframe":
        mesh.set_fill(opacity=0).set_stroke(stroke, width=1.2, opacity=0.9)
    else:  # translucent, colored by the mean height of each face; a light stroke
        lo, span = float(zs.min()), float(np.ptp(zs)) or 1.0
        colors = colorscale(theme)
        for face in mesh.list_of_faces:
            i, j = face.u_index, face.v_index
            mean = (zs[i, j] + zs[i + 1, j] + zs[i, j + 1] + zs[i + 1, j + 1]) / 4
            face.set_fill(_scale_color(colors, (mean - lo) / span), opacity=FILL_OPACITY)
        mesh.set_stroke(stroke, width=0.6, opacity=0.6)
    body = VGroup(axes, mesh)
    if contours and np.ptp(zs) > 0:
        levels = VGroup()
        for k in range(1, CONTOUR_LEVELS + 1):
            level = float(zs.min() + np.ptp(zs) * k / (CONTOUR_LEVELS + 1))
            segments = contour_segments(xs, ys, grid, level)
            if segments:
                curve = VMobject()
                for (ax, ay), (bx, by) in segments:
                    curve.start_new_path(axes.c2p(ax, ay, level))
                    curve.add_line_to(axes.c2p(bx, by, level))
                levels.add(curve.set_stroke(theme.text, width=1.6, opacity=0.6))
        body.add(levels)

    # The HUD, fixed in frame at the edges of the stage area; the turning content between.
    top = director.stage_center[1] + director.max_h / 2
    bottom = director.stage_center[1] - director.max_h / 2
    hud = []
    if label:
        formula, _ = build_equation(label, theme.math, [], theme.math,
                                    scale=LABEL_SCALE * director.text_scale)
        if formula.width > director.max_w:
            formula.scale_to_fit_width(director.max_w)
        formula.move_to(UP * (top - formula.height / 2))
        top = formula.get_bottom()[1] - HUD_GAP
        hud.append(formula)
    if caption:
        note = director.text(caption, 26, theme.muted, width=56)
        if note.width > director.max_w:
            note.scale_to_fit_width(director.max_w)
        note.move_to(UP * (bottom + note.height / 2))
        bottom = note.get_top()[1] + HUD_GAP
        hud.append(note)
    # Rotation-proof fit for the angle enter_scene set: the orbit only turns theta.
    body.move_to(ORIGIN)
    scale, lift = orbit_fit(_points(body), scene.camera.get_phi(), top, bottom,
                            director.max_w / 2)
    body.scale(scale, about_point=ORIGIN).shift(OUT * lift)

    if hud:
        scene.add_fixed_in_frame_mobjects(*hud)  # they do not turn with the camera
    director.play(Create(axes), *(FadeIn(m) for m in hud), run_time=0.9)
    director.play(FadeIn(mesh), run_time=1.2)
    if len(body.submobjects) > 2:
        director.play(Create(body.submobjects[2]), run_time=0.8)
    director.stage = VGroup(body, *hud)
    scene.wait(director.t(2.0))  # the orbit shows it from around
