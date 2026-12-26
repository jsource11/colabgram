"""v0.8.2 3D vectors primitives: handlers (see ``three_d.handlers`` for the shared helpers).

Arrows are light: a thin ``Line3D`` shaft and a low-resolution ``Cone`` tip (``Arrow3D`` is a
24-sided cylinder and cone, too heavy for a 125-arrow field under Cairo).
"""

from __future__ import annotations

from typing import Any

import numpy as np
from manim import OUT, RIGHT, Cone, Create, FadeIn, GrowFromPoint, Line3D, ThreeDAxes, VGroup

from ..director import _nice_step
from ..handlers import handler
from ..mathtext import build_equation
from ..primitives import ScriptError
from ..safe_math import ExpressionError
from .handlers import AXES_TIER, fit_to_room, hud_layout, scale_color
from .vectors_spec import field_samples

FIELD_SHARE = 0.8  # the longest field arrow, as a share of the grid spacing
THICKNESS = 0.012  # shaft radius, as a share of the longest side of the content's box
TIP = 0.08  # tip height, as a share of that side (at most TIP_SHARE of the arrow)
TIP_SHARE = 0.35
TIP_WIDTH = 0.35  # tip radius / tip height
VECTOR_SIDES, FIELD_SIDES = 8, 6  # faces around a shaft and a tip
TIP_LABEL_SCALE = 0.6  # a vector's tip label, smaller than the HUD formula
LABEL_GAP = 0.12  # share of the box side between a tip and its label
LABEL_SIDE = 0.1  # share of the box side between an arrow's middle and a label moved there
LABEL_CLEAR = 0.5  # scene units: a label anchor nearer an earlier one moves to its arrow's middle
GROW_TIME = 0.7


class LightArrow(VGroup):
    """A 3D arrow from ``start`` to ``end``: ``shaft`` (Line3D) and ``tip`` (Cone)."""

    def __init__(self, start: np.ndarray, end: np.ndarray, color: Any, side: float,
                 sides: int) -> None:
        start, end = np.asarray(start, float), np.asarray(end, float)
        length = float(np.linalg.norm(end - start))
        direction = (end - start) / length
        height = min(TIP * side, TIP_SHARE * length)
        self.shaft = Line3D(start, end - direction * height, thickness=THICKNESS * side,
                            resolution=(1, sides), show_ends=False)  # caps: unseen
        self.tip = Cone(base_radius=TIP_WIDTH * height, height=height, direction=direction,
                        resolution=(1, sides)).shift(end)
        super().__init__(self.shaft, self.tip)
        self.set_fill(color, opacity=1).set_stroke(width=0)


def _axes(lo: np.ndarray, hi: np.ndarray, theme: Any) -> ThreeDAxes:
    """Axes over [lo, hi] (origin included) with one unit = one scene unit, origin at ORIGIN."""
    lo, hi = np.minimum(lo, 0.0), np.maximum(hi, 0.0)
    flat = hi - lo < 1e-9
    lo, hi = np.where(flat, -1.0, lo), np.where(flat, 1.0, hi)
    axes = ThreeDAxes(
        *([float(a), float(b), _nice_step(float(b - a))] for a, b in zip(lo, hi)),
        x_length=float(hi[0] - lo[0]), y_length=float(hi[1] - lo[1]),
        z_length=float(hi[2] - lo[2]), tips=False,
        axis_config={"color": theme.text, "stroke_width": 2, "include_ticks": True},
    )
    axes.shift(-axes.c2p(0, 0, 0))
    return axes.set_stroke(opacity=0.45).set_z_index(AXES_TIER)


@handler("vectors3d")
def vectors3d(director: Any, vectors: list | None, field: dict[str, str] | None, density: int,
              range: list[float], label: str | None, caption: str | None, axes: bool,
              color: str) -> None:
    director.clear_stage()
    theme, scene = director.theme, director.scene
    explicit = []  # (from, to, color role, label)
    for item in vectors or []:
        if isinstance(item, dict):
            explicit.append((item["from"], item["to"], item.get("color", color), item.get("label")))
        else:
            explicit.append(([0.0, 0.0, 0.0], item, color, None))
    samples = []
    if field is not None:
        try:
            samples = field_samples(field, range, density)  # the samples the check validated
        except ExpressionError as exc:
            raise ScriptError(str(exc)) from None
    largest = max((float(np.linalg.norm(v)) for _, v in samples), default=0.0)
    reach = FIELD_SHARE * (range[1] - range[0]) / (density - 1) / (largest or 1.0)
    field_ends = [(np.array(p), np.array(p) + reach * np.array(v)) for p, v in samples]
    ends = [(np.array(a), np.array(b)) for a, b, _, _ in explicit] + field_ends
    corners = np.array([p for pair in ends for p in pair])
    lo, hi = corners.min(axis=0), corners.max(axis=0)
    side = float(np.ptp(np.vstack([corners, np.zeros((1, 3))]) if axes else corners, axis=0).max())

    body = VGroup()
    if axes:
        body.add(_axes(lo, hi, theme))
    drawn = VGroup(*(LightArrow(a, b, director.role(role), side, VECTOR_SIDES)
                     for a, b, role, _ in explicit))
    # Colored by magnitude between the weakest and the strongest drawn vector.
    mags = [float(np.linalg.norm(v)) for _, v in samples]
    weak, span = min(mags, default=0.0), max(mags, default=0.0) - min(mags, default=0.0)
    flow = VGroup(*(LightArrow(a, b, scale_color([theme.primary, theme.accent],
                                                 (m - weak) / span if span > 1e-12 * largest else 1.0),
                               side, FIELD_SIDES)
                    for (a, b), m in zip(field_ends, mags)))
    body.add(drawn, flow)

    # Tip labels: small formulas just past each tip, or (when that spot is taken by an earlier
    # label) beside the arrow's middle; both 3D anchors are fitted with the body.
    tips, spots, tails = [], [], []
    for a, b, _, text in explicit:
        a, b = np.array(a), np.array(b)
        tails.append(a)
        if text:
            formula, _ = build_equation(text, theme.math, [], theme.math,
                                        scale=TIP_LABEL_SCALE * director.text_scale)
            tips.append(formula)
            spots.append(_label_spots(a, b, side))
    hud, top, bottom = hud_layout(director, label, caption)
    shift, scale, lift = fit_to_room(
        director, body, top, bottom,
        margin=max((t.height / 2 for t in tips), default=0.0),
        extra=np.array([p for pair in spots for p in pair]) if spots else None,
        side_margin=max((t.width / 2 for t in tips), default=0.0))

    def place(p: np.ndarray) -> np.ndarray:
        return scale * (p + shift) + lift * OUT

    placed: list[np.ndarray] = []
    for formula, (at_tip, beside) in zip(tips, spots):
        anchor = place(at_tip)
        if any(np.linalg.norm(anchor - other) < LABEL_CLEAR for other in placed):
            anchor = place(beside)
        placed.append(anchor)
        formula.move_to(anchor)

    if hud:
        scene.add_fixed_in_frame_mobjects(*hud)  # they do not turn with the camera
    intro = ([Create(body[0])] if axes else []) + [FadeIn(m) for m in hud]
    if intro:
        director.play(*intro, run_time=0.9)
    labels = iter(tips)
    for arrow, (_, _, _, text), tail in zip(drawn, explicit, tails):
        grow = [GrowFromPoint(arrow, place(tail))]
        if text:
            tip = next(labels)
            scene.add_fixed_orientation_mobjects(tip)  # keeps facing the camera
            grow.append(FadeIn(tip))
        director.play(*grow, run_time=GROW_TIME)
        director.step_pause(0.0)
    if len(flow):
        director.play(FadeIn(flow), run_time=1.0)
    director.stage = VGroup(body, *tips, *hud)
    scene.wait(director.t(2.0))  # the orbit shows them from around


def _label_spots(a: np.ndarray, b: np.ndarray, side: float) -> tuple[np.ndarray, np.ndarray]:
    """(just past the tip, beside the middle) of the arrow a -> b, before the fit."""
    direction = (b - a) / np.linalg.norm(b - a)
    across = np.cross(direction, OUT)
    if np.linalg.norm(across) < 1e-6:  # a vertical arrow
        across = np.cross(direction, RIGHT)
    across /= np.linalg.norm(across)
    return b + LABEL_GAP * side * direction, (a + b) / 2 + LABEL_SIDE * side * across
