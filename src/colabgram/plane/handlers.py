"""Render handlers of the plane engine (see colabgram.handlers).

Everything is laid out in *math units*: each handler says which half-extents must be
visible, ``_layout`` picks the unit so the plane (plus an optional side card and caption)
fills the stage in any format, and the background grid grows to fill the rest. No user
coordinate is ever in screen units.

Motion: the grid materializes, the axes are drawn by the light pen, arrows grow with a
glowing pen tip, side cards unfold as glass, and the stage leaves through the light sweep.
"""

from __future__ import annotations

import cmath
import math
from typing import Any, Callable

import numpy as np
from manim import (
    DOWN,
    LEFT,
    RIGHT,
    UP,
    Animation,
    Arrow,
    Circle,
    DashedLine,
    Dot,
    Line,
    Rectangle,
    Restore,
    UpdateFromAlphaFunc,
    VGroup,
    VMobject,
    config,
    rate_functions,
)

from .. import style
from ..handlers import handler
from ..mathtext import build_equation
from .spec import complex_steps, eigen_pairs

SIDE_GAP = 0.7  # between the plane and the side card (the card's glass reaches 0.3 into it)
CAPTION_GAP = 0.3
LABEL_SCALE = 0.55
SIDE_SCALE = 0.62
ARROW_WIDTH = 6
TIP_CLEARANCE = 0.1  # a tip label pushed back into the stage band keeps this off its arrow


# -- formatting ------------------------------------------------------------------------------
def _num(x: float) -> str:
    x = round(x, 3) + 0.0
    return f"{x:g}"


def _paren(x: float) -> str:
    s = _num(x)
    return f"({s})" if s.startswith("-") else s


def _pair(v: Any) -> str:
    return f"({_num(v[0])},\\ {_num(v[1])})"


def _complex(z: complex) -> str:
    re, im = round(z.real, 3) + 0.0, round(z.imag, 3) + 0.0
    if im == 0:
        return _num(re)
    mag = "" if abs(im) == 1 else _num(abs(im))
    if re == 0:
        return f"{'-' if im < 0 else ''}{mag}i"
    return f"{_num(re)} {'-' if im < 0 else '+'} {mag}i"


def _scaled(k: float, label: str) -> str:
    if k == 1:
        return label
    if k == -1:
        return f"-{label}"
    return f"{_num(k)}{label}"


# -- shared pieces ---------------------------------------------------------------------------
def _math(tex: str, color: str, scale: float = LABEL_SCALE) -> VGroup:
    eq, _ = build_equation(tex, color, [], color, scale=scale)
    return eq


def _arrow(start: np.ndarray, end: np.ndarray, color: str) -> VMobject:
    length = float(np.linalg.norm(end - start))
    if length < 1e-3:  # a vector collapsed to zero (λ = 0, singular matrix)
        return Dot(start, radius=0.06, color=color)
    arrow = Arrow(start, end, buff=0, stroke_width=ARROW_WIDTH,
                  max_tip_length_to_length_ratio=0.35, max_stroke_width_to_length_ratio=12)
    return arrow.set_color(color)


class _Arrows(Animation):
    """Arrows follow ``path(alpha) -> [(start, end), ...]``; a glowing pen tip rides each end."""

    def __init__(self, arrows: VGroup, colors: list[str], path: Callable[[float], list],
                 pen: bool = True, **kwargs: Any) -> None:
        self.colors, self.path = colors, path
        self.tips = VGroup(*[style.glow_dot(c) for c in colors]) if pen else VGroup()
        super().__init__(VGroup(arrows, self.tips), **kwargs)

    def interpolate_mobject(self, alpha: float) -> None:
        arrows = self.mobject[0]
        for i, (start, end) in enumerate(self.path(alpha)):
            arrows[i].become(_arrow(start, end, self.colors[i]))
            if len(self.tips):
                self.tips[i].move_to(end)
                self.tips[i].set_opacity(1 - max(0.0, alpha - 0.85) / 0.15)

    def clean_up_from_scene(self, scene: Any) -> None:
        super().clean_up_from_scene(scene)
        scene.remove(*self.tips.get_family())


def _grow(d: Any, pairs: list[tuple[np.ndarray, np.ndarray]], colors: list[str],
          run_time: float = 1.2) -> VGroup:
    """Arrows grow out of their tails with the light pen; returns them (on stage)."""
    arrows = VGroup(*[_arrow(s, s, c) for (s, _), c in zip(pairs, colors)])
    d.scene.add(arrows)

    def path(alpha: float) -> list:
        e = max(style.glide(alpha), 1e-3)
        return [(s, s + (t - s) * e) for s, t in pairs]

    d.play(_Arrows(arrows, colors, path, rate_func=rate_functions.linear), run_time=run_time)
    return arrows


def _glow(d: Any, mobs: VMobject, color: str) -> VGroup:
    if not d.theme.glow:
        return VGroup()
    glow = style.halo(mobs, color, layers=3, width=2.0)
    glow.save_state()
    glow.set_opacity(0)
    d.scene.add(glow)
    d.scene.bring_to_front(mobs)
    d.play(Restore(glow), run_time=0.4)
    return glow


def _materialize(d: Any, mob: VMobject, run_time: float = 0.7, seed: int = 7) -> None:
    entrance = style.materialize(mob, run_time=d.t(run_time), seed=seed)
    d.scene.add(mob)
    d.play(entrance)


def _dashed(d: Any, segments: list[tuple], run_time: float = 0.8) -> VGroup:
    """Light pen draws each (start, end, color, width, opacity) segment; it settles dashed."""
    solid = [Line(s, e).set_stroke(c, width=w, opacity=op) for s, e, c, w, op in segments]
    d.play(*[style.light_trace(line, d.theme, seg[2], run_time=d.t(run_time))
             for line, seg in zip(solid, segments)])
    for line in solid:
        d.scene.remove(*line.get_family())
    dashed = VGroup(*[DashedLine(s, e, dash_length=0.14).set_stroke(c, width=w, opacity=op)
                      for s, e, c, w, op in segments])
    d.scene.add(dashed)
    return dashed


def _on_segment(label: VMobject, start: np.ndarray, end: np.ndarray, margin: float) -> bool:
    """Whether the segment start -> end enters the label's box grown by ``margin``."""
    low = label.get_corner(DOWN + LEFT)[:2] - margin
    high = label.get_corner(UP + RIGHT)[:2] + margin
    a, step = start[:2], (end - start)[:2]
    t0, t1 = 0.0, 1.0
    for k in range(2):  # Liang-Barsky clip against each axis slab
        if abs(step[k]) < 1e-12:
            if not low[k] <= a[k] <= high[k]:
                return False
            continue
        ta, tb = sorted(((low[k] - a[k]) / step[k], (high[k] - a[k]) / step[k]))
        t0, t1 = max(t0, ta), min(t1, tb)
        if t0 > t1:
            return False
    return True


def _tip_label(d: Any, tex: str, end: np.ndarray, start: np.ndarray, color: str) -> VGroup:
    """Math label just past the tip, nudged sideways so it never sits on the arrow. When the
    tip sits near the stage band's edge the label is pushed back inside; if that puts it on
    its own arrow it goes beside the arrow instead, on the first side (sliding back from the
    tip) that fits in the band; it shrinks only when no place fits."""
    label = _math(tex, color)
    direction = end - start
    n = np.linalg.norm(direction)
    unit = direction / n if n > 1e-6 else UP
    side = np.array([-unit[1], unit[0], 0.0])
    half = np.array([d.max_w / 2, d.max_h / 2, 0.0])
    low, high = d.stage_center - half, d.stage_center + half

    def clamp() -> None:
        label.shift(np.maximum(low - label.get_corner(DOWN + LEFT), 0)
                    - np.maximum(label.get_corner(UP + RIGHT) - high, 0))

    offset = 0.22 + max(label.width, label.height) / 2
    label.move_to(end + unit * offset * 0.8 + side * 0.2)
    placed = label.get_center()
    clamp()
    if np.allclose(label.get_center(), placed) or not _on_segment(label, start, end, TIP_CLEARANCE):
        return label
    for shrink in (1.0, 0.85, 0.85):  # full size, then 85% and 72%
        label.scale(shrink)
        reach = abs(side[0]) * label.width / 2 + abs(side[1]) * label.height / 2 + 0.2
        for back in np.linspace(0.0, 0.6 * n, 4):
            for sign in (1, -1):
                label.move_to(end - unit * back + side * sign * reach)
                clamp()
                if not _on_segment(label, start, end, TIP_CLEARANCE):
                    return label
        label.move_to(end + unit * offset * 0.8 + side * 0.2)
        clamp()
    return label


class _Plane:
    """Auto-laid-out plane: ``c2p`` maps math units to scene points."""

    def __init__(self, d: Any, need_x: float, need_y: float, side: VMobject | None,
                 caption: str | None) -> None:
        theme = d.theme
        self.cap = d.text(caption, 24, theme.muted, width=60) if caption else None
        if self.cap is not None and self.cap.width > d.max_w:
            self.cap.scale_to_fit_width(d.max_w)
        w = d.max_w
        h = d.max_h - (self.cap.height + CAPTION_GAP if self.cap is not None else 0.0)
        wide = config.frame_width > config.frame_height + 1e-6
        pw, ph = w, h
        if side is not None:
            if wide:
                side.scale(min(1.0, 0.36 * w / side.width, (h - 0.6) / side.height))
                pw = w - side.width - SIDE_GAP
            else:
                side.scale(min(1.0, (w - 0.6) / side.width, 0.3 * h / side.height))
                ph = h - side.height - SIDE_GAP
        self.u = u = min(pw / (2 * need_x), ph / (2 * need_y))
        self.ex = max(int(math.ceil(need_x)), int(pw / (2 * u) + 1e-9))
        self.ey = max(int(math.ceil(need_y)), int(ph / (2 * u) + 1e-9))
        box = Rectangle(width=2 * self.ex * u, height=2 * self.ey * u)
        row = VGroup(box)
        if side is not None:
            row.add(side)
            row.arrange(RIGHT if wide else DOWN, buff=SIDE_GAP)
        whole = VGroup(row)
        if self.cap is not None:
            whole.add(self.cap)
            whole.arrange(DOWN, buff=CAPTION_GAP)
        whole.move_to(d.stage_center)
        self.origin = box.get_center()
        self.side = side

        self.grid = self.lines(self.ex, self.ey).set_stroke(theme.primary, width=1.2, opacity=0.28)
        self.axes = VGroup(
            Line(self.c2p(-self.ex, 0), self.c2p(self.ex, 0)),
            Line(self.c2p(0, -self.ey), self.c2p(0, self.ey)),
        ).set_stroke(theme.text, width=2.2, opacity=0.75)

    def c2p(self, x: float, y: float) -> np.ndarray:
        return self.origin + np.array([x * self.u, y * self.u, 0.0])

    def lines(self, ex: int, ey: int) -> VGroup:
        return VGroup(
            *[Line(self.c2p(x, -ey), self.c2p(x, ey)) for x in range(-ex, ex + 1) if x],
            *[Line(self.c2p(-ex, y), self.c2p(ex, y)) for y in range(-ey, ey + 1) if y],
        )

    def enter(self, d: Any) -> None:
        _materialize(d, self.grid, run_time=0.9)
        d.play(*[style.light_trace(axis, d.theme, d.theme.text, run_time=d.t(0.8))
                 for axis in self.axes])
        d.scene.add(self.axes)

    def show_side(self, d: Any) -> VGroup:
        """Unfold a glass card behind the side panel (its parts are materialized later)."""
        card = style.glass_card(self.side, d.theme, buff=0.3)
        opening = style.unfold(card)
        d.scene.add(card)
        d.play(opening, run_time=0.5)
        return card

    def show_caption(self, d: Any) -> None:
        if self.cap is not None:
            _materialize(d, self.cap, run_time=0.7, seed=3)


def _need(*points: Any, least: float = 2.0) -> float:
    """Half-extent (whole units, with a margin for tips and labels) covering ``points``."""
    reach = max([abs(c) for p in points for c in (p[0], p[1])] + [least - 1.0])
    return float(math.ceil(reach + 0.6))


def _finish(d: Any, *mobs: Any) -> None:
    d.stage = VGroup(*[m for m in mobs if m is not None])
    d.scene.wait(d.t(1.0))


# -- plane_vectors -------------------------------------------------------------------------
@handler("plane_vectors")
def plane_vectors(d: Any, vectors: list[list[float]], labels: list[str], op: str,
                  factor: float, components: bool, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    names = labels or ["\\vec{v}", "\\vec{w}", "\\vec{u}", "\\vec{a}"][: len(vectors)]
    colors = [theme.primary, theme.secondary, theme.accent, theme.text][: len(vectors)]
    v = [np.array(p) for p in vectors]
    extra: list[np.ndarray] = []
    if op == "scale":
        extra = [v[0] * factor]
    elif op == "add":
        extra = [v[0] + v[1]]

    lines = [f"{n} = {_pair(p)}" for n, p in zip(names, vectors)]
    if op == "scale":
        lines.append(f"{_scaled(factor, names[0])} = {_pair(extra[0])}")
    elif op == "add":
        lines.append(f"{names[0]} + {names[1]} = {_pair(extra[0])}")
    if components:
        x, y = vectors[0]
        size = math.hypot(x, y)
        exact = abs(size - round(size, 3)) < 1e-9
        value = f"= {_num(size)}" if exact else f"\\approx {_num(size)}"
        lines.append(f"|{names[0]}| = \\sqrt{{{_paren(x)}^2 + {_paren(y)}^2}} {value}")
    side = VGroup(*[_math(line, theme.math, SIDE_SCALE) for line in lines])
    side.arrange(DOWN, buff=0.3, aligned_edge=LEFT)

    plane = _Plane(d, _need(*v, *extra), _need(*v, *extra), side, caption)
    plane.enter(d)
    card = plane.show_side(d)
    o = plane.origin
    tips = [plane.c2p(*p) for p in v]
    arrows = _grow(d, [(o, t) for t in tips], colors)
    marks = VGroup(*[_tip_label(d, n, t, o, c) for n, t, c in zip(names, tips, colors)])
    _materialize(d, marks, run_time=0.6)
    _materialize(d, VGroup(*side[: len(vectors)]), run_time=0.8, seed=5)
    stage = [plane.grid, plane.axes, card, arrows, marks, *side[: len(vectors)]]

    if components:
        x, y = vectors[0]
        legs = _dashed(d, [(o, plane.c2p(x, 0), theme.accent, 3, 1.0),
                           (plane.c2p(x, 0), tips[0], theme.accent, 3, 1.0)])
        nums = VGroup(
            _math(_num(x), theme.accent, 0.45).next_to(plane.c2p(x / 2, 0), DOWN if y >= 0 else UP, 0.12),
            _math(_num(y), theme.accent, 0.45).next_to(plane.c2p(x, y / 2), RIGHT if x >= 0 else LEFT, 0.12),
        )
        _materialize(d, nums, run_time=0.6, seed=9)
        stage += [legs, nums]

    if op == "scale":
        end = plane.c2p(*extra[0])
        ghost = arrows[0].copy().set_opacity(0.3)
        d.scene.add(ghost)
        d.scene.bring_to_front(arrows)
        d.play(_Arrows(arrows, colors, lambda a: [(o, tips[0] + (end - tips[0]) * style.snap(a))],
                       pen=False, rate_func=rate_functions.linear), run_time=1.3)
        new = _tip_label(d, _scaled(factor, names[0]), end, o, colors[0])
        d.play(style.dissolve(marks, run_time=0.5), run_time=0.5)
        d.scene.remove(*marks.get_family())
        _materialize(d, new, run_time=0.6)
        stage += [ghost, new]
        stage.remove(marks)
    elif op == "add":
        # w slides so its tail sits on v's tip, then the resultant is drawn by the light pen
        d.play(style.dissolve(marks[1], run_time=0.4), run_time=0.4)
        d.scene.remove(*marks[1].get_family())
        shift = tips[0] - o
        d.play(_Arrows(VGroup(arrows[1]), [colors[1]],
                       lambda a: [(o + shift * style.snap(a), tips[1] + shift * style.snap(a))],
                       pen=False, rate_func=rate_functions.linear), run_time=1.2)
        moved = _tip_label(d, names[1], tips[1] + shift, tips[0], colors[1])
        _materialize(d, moved, run_time=0.5)
        total = _grow(d, [(o, plane.c2p(*extra[0]))], [theme.accent], run_time=1.3)
        glow = _glow(d, total, theme.accent)
        result = _tip_label(d, f"{names[0]} + {names[1]}", plane.c2p(*extra[0]), o, theme.accent)
        _materialize(d, result, run_time=0.6)
        stage.remove(marks)  # the label of b left with the dissolve
        stage += [marks[0], moved, glow, total, result]
    if extra:
        _materialize(d, side[len(vectors)], run_time=0.7, seed=11)
    if components:
        _materialize(d, side[-1], run_time=0.8, seed=13)
    stage += list(side[len(vectors):])
    plane.show_caption(d)
    _finish(d, *stage, plane.cap)


# -- plane_matrix ----------------------------------------------------------------------------
def _matrix_card(matrix: list[list[float]], colors: tuple[str, str], text: str) -> VGroup:
    entries = [[_math(_num(matrix[r][c]), colors[c], SIDE_SCALE) for c in range(2)] for r in range(2)]
    cell_w = max(e.width for row in entries for e in row) + 0.35
    cell_h = max(e.height for row in entries for e in row) + 0.3
    body = VGroup()
    for r in range(2):
        for c in range(2):
            body.add(entries[r][c].move_to([(c - 0.5) * cell_w, (0.5 - r) * cell_h, 0]))
    h, w = 2 * cell_h, 2 * cell_w + 0.1
    brackets = VGroup()
    for sx in (-1, 1):
        x = sx * w / 2
        brackets.add(VMobject().set_points_as_corners([
            [x - sx * 0.12, h / 2, 0], [x, h / 2, 0], [x, -h / 2, 0], [x - sx * 0.12, -h / 2, 0]
        ]))
    brackets.set_stroke(text, width=3)
    name = _math("A =", text, SIDE_SCALE)
    return VGroup(name, VGroup(brackets, body)).arrange(RIGHT, buff=0.25)


@handler("plane_matrix")
def plane_matrix(d: Any, matrix: list[list[float]], vectors: list[list[float]], eigen: bool,
                 caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    a = np.array(matrix)
    i_color, j_color = theme.accent, theme.secondary
    pairs = eigen_pairs(matrix) if eigen else []

    # every arrow must fit before and after; the moving grid patch is then as big as fits
    eig_vecs = [np.array(vec) for _, vec in pairs]  # unit eigenvectors
    shown = [np.array(p) for p in vectors] + eig_vecs + [np.array((1, 0)), np.array((0, 1))]
    need = _need(*shown, *[a @ p for p in shown])

    side = VGroup(_matrix_card(matrix, (i_color, j_color), theme.math))  # the matrix is notation: math color
    eq_lines = [f"A\\hat{{\\imath}} = {_pair(a[:, 0])}", f"A\\hat{{\\jmath}} = {_pair(a[:, 1])}"]
    for lam, _ in pairs:
        eq_lines.append(f"\\lambda = {_num(lam)}")
    side.add(*[_math(line, theme.math, SIDE_SCALE * 0.85) for line in eq_lines])
    side.arrange(DOWN, buff=0.3)

    plane = _Plane(d, need, need, side, caption)
    o, u = plane.origin, plane.u
    corners = [a @ np.array(c) for c in ((1, 1), (1, -1), (-1, 1), (-1, -1))]
    sx = max(max(abs(c[0]) for c in corners), 1.0)
    sy = max(max(abs(c[1]) for c in corners), 1.0)
    g = max(1, int(min(plane.ex / sx, plane.ey / sy) + 1e-9))
    ghost = VGroup(plane.grid)  # the fixed reference grid stays faint behind
    patch = plane.lines(g, g).set_stroke(theme.primary, width=2.0, opacity=0.8)
    patch.add(Line(plane.c2p(-g, 0), plane.c2p(g, 0)), Line(plane.c2p(0, -g), plane.c2p(0, g)))
    patch[-2:].set_stroke(theme.text, width=2.4, opacity=0.9)
    plane.grid.set_stroke(opacity=0.14)
    plane.enter(d)
    _materialize(d, patch, run_time=0.8, seed=4)
    card = plane.show_side(d)
    _materialize(d, side[0], run_time=0.8, seed=5)

    vec_list = [np.array((1.0, 0.0)), np.array((0.0, 1.0)), *[np.array(p) for p in vectors],
                *eig_vecs]
    colors = [i_color, j_color, *[theme.primary] * len(vectors), *[theme.text] * len(eig_vecs)]
    names = ["\\hat{\\imath}", "\\hat{\\jmath}"]
    segments = []
    for k, p in enumerate(vec_list[2:]):
        reach = np.array([*(p / np.linalg.norm(p)), 0.0]) * min(plane.ex, plane.ey) * u
        is_eigen = k >= len(vectors)
        segments.append((o - reach, o + reach, theme.accent if is_eigen else theme.muted, 2,
                         0.9 if is_eigen else 0.6))
    spans = _dashed(d, segments) if segments else VGroup()
    arrows = _grow(d, [(o, plane.c2p(*p)) for p in vec_list], colors)
    marks = VGroup(*[_tip_label(d, n, plane.c2p(*p), o, c) for n, p, c in zip(names, vec_list, colors)])
    _materialize(d, marks, run_time=0.6)
    d.scene.wait(d.t(0.5))

    base = patch.copy()
    d.play(style.dissolve(marks, run_time=0.4), run_time=0.4)
    d.scene.remove(*marks.get_family())

    def m_at(alpha: float) -> np.ndarray:
        e = rate_functions.smooth(alpha)
        return np.identity(2) + (a - np.identity(2)) * e

    def transform(group: VGroup, alpha: float) -> None:
        m = m_at(alpha)
        group[0].become(base.copy().apply_matrix(m, about_point=o))
        for k, p in enumerate(vec_list):
            group[1][k].become(_arrow(o, plane.c2p(*(m @ p)), colors[k]))

    if not np.allclose(a, np.identity(2)):
        d.play(UpdateFromAlphaFunc(VGroup(patch, arrows), transform,
                                   rate_func=rate_functions.linear), run_time=2.2)
    else:  # identity: every arrow stays put; a pulse says "nothing moves"
        d.play(arrows.animate(rate_func=rate_functions.there_and_back).scale(1.12, about_point=o),
               run_time=0.8)
    ends = [plane.c2p(*(a @ p)) for p in vec_list]
    marks = VGroup(*[_tip_label(d, n, e, o, c) for n, e, c in zip(names, ends, colors)])
    _materialize(d, marks, run_time=0.6)
    _materialize(d, VGroup(*side[1:3]), run_time=0.8, seed=9)
    stage = [ghost, plane.axes, spans, patch, card, side[0], *side[1:3], arrows, marks]
    if pairs:
        values = VGroup(*side[3:])
        tags = VGroup(*[
            _tip_label(d, _scaled(lam, "\\vec{v}"), e, o, theme.accent)
            for (lam, _), e in zip(pairs, ends[2 + len(vectors):])
        ])
        _materialize(d, tags, run_time=0.6, seed=12)
        _materialize(d, values, run_time=0.8, seed=13)
        glow = _glow(d, VGroup(*arrows[2 + len(vectors):]), theme.accent)
        stage += [tags, values, glow]
    plane.show_caption(d)
    _finish(d, *stage, plane.cap)


# -- plane_complex ------------------------------------------------------------------------------
@handler("plane_complex")
def plane_complex(d: Any, z: list[float], by: list[float], times: int, circle: bool,
                  label: str | None, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    steps = complex_steps(z, by, times)
    factor = complex(*by)
    reach = max(max(abs(s) for s in steps), 1.0 if circle else 0.0)
    need = float(math.ceil(reach + 0.6))

    mult = _complex(factor)
    if " " in mult or mult.startswith("-"):  # 1 + i or -1 need parentheses after ×
        mult = f"({mult})"
    rows = [f"z = {_complex(steps[0])}", f"\\times\\ {mult}"]
    side = VGroup(*[_math(r, theme.math, SIDE_SCALE) for r in rows])
    if label:
        side.add(_math(label, theme.accent, SIDE_SCALE * 1.1))
    side.arrange(DOWN, buff=0.35)

    plane = _Plane(d, need, need, side, caption)
    o, u = plane.origin, plane.u
    names = VGroup(
        d.text("Re", 22, theme.muted).next_to(plane.c2p(plane.ex, 0), UP + LEFT, buff=0.1),
        d.text("Im", 22, theme.muted).next_to(plane.c2p(0, plane.ey), DOWN + RIGHT, buff=0.1),
    )
    plane.enter(d)
    _materialize(d, names, run_time=0.5, seed=2)
    stage = [plane.grid, plane.axes, names]
    if circle:
        ring = Circle(radius=u).move_to(o).set_stroke(theme.secondary, width=2.5, opacity=0.85)
        d.play(style.light_trace(ring, theme, theme.secondary, run_time=d.t(1.0)))
        d.scene.add(ring)
        stage.append(ring)
    card = plane.show_side(d)
    _materialize(d, side[0], run_time=0.7, seed=5)
    stage += [card, side[0]]

    def point(c: complex) -> np.ndarray:
        return plane.c2p(c.real, c.imag)

    arrow = _grow(d, [(o, point(steps[0]))], [theme.primary])
    tag = _tip_label(d, _complex(steps[0]), point(steps[0]), o, theme.primary)
    _materialize(d, tag, run_time=0.5)
    _materialize(d, side[1], run_time=0.6, seed=7)
    stage += [side[1]]

    turn, grow = cmath.phase(factor), abs(factor)
    if abs(turn - math.pi) < 1e-9:
        turn = math.pi  # -1 turns counter-clockwise, the e^{iπ} half turn
    trails = VGroup()
    for k, (start, end) in enumerate(zip(steps, steps[1:])):
        def along(t: float, start: complex = start) -> complex:
            return start * (grow**t) * cmath.exp(1j * turn * t)

        trail = VMobject().set_points_smoothly([point(along(t)) for t in np.linspace(0, 1, 40)])
        trail.set_stroke(theme.accent, width=3, opacity=0.9)
        trace = trail.copy()
        trace.pointwise_become_partial(trail, 0, 0)
        d.scene.add(trace)
        d.play(style.dissolve(tag, run_time=0.3), run_time=0.3)
        d.scene.remove(*tag.get_family())

        def follow(group: VGroup, alpha: float, along: Callable = along, trail: VMobject = trail) -> None:
            e = style.glide(alpha) if alpha < 1 else 1.0
            group[0].become(_arrow(o, point(along(e)), theme.primary))
            group[1].pointwise_become_partial(trail, 0, max(e, 1e-3))

        d.play(UpdateFromAlphaFunc(VGroup(arrow[0], trace), follow,
                                   rate_func=rate_functions.linear), run_time=1.6)
        trails.add(trace)
        tag = _tip_label(d, _complex(end), point(end), o, theme.primary)
        _materialize(d, tag, run_time=0.5, seed=k)
        d.scene.wait(d.t(0.4))
    stage += [trails, arrow, tag]
    if label:
        _materialize(d, side[2], run_time=0.9, seed=11)
        ring, breathe = style.spotlight(side[2], theme)
        d.scene.add(ring)
        d.play(breathe)
        stage += [side[2], ring]
    plane.show_caption(d)
    _finish(d, *stage, plane.cap)
