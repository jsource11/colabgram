"""v0.8.2 3D solids primitives: handlers (``solid``, ``curve3d``).

Same conventions as ``surface``: the HUD (label top, caption bottom) is fixed in frame, the
turning content is fitted for every angle of the orbit between them, axes sit on the middle
tier, no glow halo on the solids, and the stage leaves with ``scene.light_exit``'s fade.
"""

from __future__ import annotations

from itertools import product
from typing import Any

import numpy as np
from manim import (
    Cone, Create, Cube, Cylinder, FadeIn, Sphere, ThreeDAxes, Torus, UpdateFromFunc, VGroup,
    VMobject,
)

from ..director import _nice_step
from ..handlers import handler
from ..primitives import ScriptError
from ..safe_math import ExpressionError, sample_curve
from .handlers import (
    AXES_TIER, BOX, FILL_OPACITY, HALO, MIN_ASPECT, fit_to_room, glow_ball, hud_layout, z_bounds,
)
from .solids_spec import CURVE_SAMPLES

CURVE_TIME = 2.0  # seconds the light pen traces a curve (paced)


# -- solid --------------------------------------------------------------------------------
def _solid(kind: str) -> VMobject:
    """The manim solid, at a resolution the Cairo renderer turns comfortably."""
    if kind == "sphere":
        return Sphere(radius=1, resolution=(24, 12))
    if kind == "cube":
        return Cube(side_length=2)
    if kind == "cone":
        return Cone(base_radius=1, height=2, show_base=True, resolution=(8, 24))
    if kind == "cylinder":
        return Cylinder(radius=1, height=2, resolution=(8, 24))
    return Torus(major_radius=1.4, minor_radius=0.6, resolution=(24, 16))


@handler("solid")
def solid(director: Any, kind: str, label: str | None, caption: str | None, color: str,
          style: str) -> None:
    director.clear_stage()
    scene = director.scene
    role = director.role(color)
    mob = _solid(kind)
    if style == "wireframe":
        mob.set_fill(opacity=0).set_stroke(role, width=1.2, opacity=0.9)
    else:  # translucent role color with a light mesh, like a solid surface
        mob.set_fill(role, opacity=FILL_OPACITY).set_stroke(director.theme.text, width=0.6,
                                                            opacity=0.35)
    body = VGroup(mob)
    hud, top, bottom = hud_layout(director, label, caption)
    fit_to_room(director, body, top, bottom)
    if hud:
        scene.add_fixed_in_frame_mobjects(*hud)  # they do not turn with the camera
    entrance = Create(body) if style == "wireframe" else FadeIn(body)
    director.play(entrance, *(FadeIn(m) for m in hud), run_time=1.2)
    director.stage = VGroup(body, *hud)
    scene.wait(director.t(2.0))  # the orbit shows it from around


# -- curve3d ------------------------------------------------------------------------------
def _axes(director: Any, samples: np.ndarray) -> ThreeDAxes:
    """Axes on the samples' bounding box, drawn in a box like ``surface``'s: the real
    aspect, each side at least ``MIN_ASPECT`` of the longest (a flat component sits in the
    middle of a unit window)."""
    bounds = [z_bounds(samples[:, k]) for k in range(3)]
    spans = [hi - lo for lo, hi in bounds]
    sides = [float(np.ptp(samples[:, k])) for k in range(3)]
    long = max(sides) or 1.0
    lengths = [BOX * max(s / long, MIN_ASPECT) for s in sides]
    axes = ThreeDAxes(
        x_range=[*bounds[0], _nice_step(spans[0])],
        y_range=[*bounds[1], _nice_step(spans[1])],
        z_range=[*bounds[2], _nice_step(spans[2])],
        x_length=lengths[0], y_length=lengths[1], z_length=lengths[2], tips=False,
        axis_config={"color": director.theme.text, "stroke_width": 2, "include_ticks": True},
    )
    return axes.set_stroke(opacity=0.45).set_z_index(AXES_TIER)


@handler("curve3d")
def curve3d(director: Any, x: str, y: str, z: str, t_range: list[float], label: str | None,
            caption: str | None, color: str, axes: bool) -> None:
    director.clear_stage()
    scene = director.scene
    try:  # the samples the check validated: nothing is evaluated while rendering
        _, samples = sample_curve((x, y, z), t_range, CURVE_SAMPLES)
    except ExpressionError as exc:
        raise ScriptError(str(exc)) from None
    samples = np.array(samples, dtype=float)
    frame = _axes(director, samples)
    curve = VMobject().set_points_as_corners([frame.c2p(*p) for p in samples])
    curve.set_stroke(director.role(color), width=4)
    corners = np.array([frame.c2p(*c) for c in product(
        frame.x_range[:2], frame.y_range[:2], frame.z_range[:2])])
    body = VGroup(frame, curve) if axes else VGroup(curve)
    hud, top, bottom = hud_layout(director, label, caption)
    fit_to_room(director, body, top, bottom, margin=HALO, extra=None if axes else corners)
    head = glow_ball(director.role(color)).move_to(curve.get_start())
    if hud:
        scene.add_fixed_in_frame_mobjects(*hud)  # they do not turn with the camera
    if axes:
        director.play(Create(frame), *(FadeIn(m) for m in hud), run_time=0.9)
    elif hud:
        director.play(*(FadeIn(m) for m in hud), run_time=0.6)
    scene.add_fixed_orientation_mobjects(head)  # a flat glow that faces the camera
    director.play(FadeIn(head), run_time=0.3)
    director.play(Create(curve), UpdateFromFunc(head, lambda m: m.move_to(curve.get_end())),
                  run_time=CURVE_TIME)
    director.stage = VGroup(body, head, *hud)
    scene.wait(director.t(1.5))
