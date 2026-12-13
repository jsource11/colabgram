"""Render handlers of the field engine (see colabgram.handlers).

Same conventions as the other engines: clear the stage, build the whole picture in design
units (the field box, its lines, the charges or bars), fit it with its caption kept at full
size into the stage band and unfold the glass card before anything materializes. Field
lines are drawn by the light pen in the field's direction, then an arrowhead pops in at the
middle of each. Charges, bars, the test charge and its force sit above the lines
(``z_index`` 1), so a line that starts under a bar never shows on it. Magnets that move are
fitted at both positions up front; the old lines and pushes evaporate while the bars glide,
then the new lines are traced, so a replaced line never stays drawn. Every color comes from
the theme: lines in ``primary``, + and N in ``accent``, − and S in ``secondary``.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from manim import (
    DOWN,
    Arrow,
    Circle,
    GrowArrow,
    Line,
    Mobject,
    Polygon,
    Rectangle,
    Restore,
    RoundedRectangle,
    VGroup,
    VMobject,
)

from .. import style
from ..director import CARD_MARGIN, reading_time
from ..handlers import handler
from ..mathtext import build_equation
from .spec import (
    BAR,
    charge_radius,
    field_box,
    field_lines,
    force_direction,
    line_through,
    magnet_box,
    magnet_force,
    magnet_lines,
    magnets,
)

LABEL_SIZE = 32  # N, S
CAPTION_SIZE = 28
CAP_GAP = 0.45
LINE_WIDTH = 2.5
HEAD = 0.13  # half length of a field line's arrowhead
THIN = 3  # every THIN-th traced point shapes the drawn curve
FORCE = 1.2  # length of the force arrow on the test charge
TEST_R = 0.17


def _point(x: float, y: float) -> np.ndarray:
    return np.array([float(x), float(y), 0.0])


# -- shared pieces ------------------------------------------------------------------------
def _caption(d: Any, caption: str | None) -> Mobject | None:
    return d.text(caption, CAPTION_SIZE, d.theme.muted if d.theme.glow else d.theme.text,
                  width=44) if caption else None


def _aspect(d: Any, cap: Mobject | None) -> float:
    """Width/height of the room the field gets on the card (under its caption)."""
    room_w = d.max_w - 2 * CARD_MARGIN
    room_h = d.max_h - 2 * CARD_MARGIN - (cap.height + CAP_GAP if cap else 0.0)
    return room_w / max(room_h, 0.5)


def _frame(box: tuple) -> Rectangle:
    """The field box itself (invisible): it, not the lines' extent, sets the layout."""
    x0, x1, y0, y1 = box
    frame = Rectangle(width=x1 - x0, height=y1 - y0).move_to(_point((x0 + x1) / 2, (y0 + y1) / 2))
    return frame.set_stroke(opacity=0).set_fill(opacity=0)


def _place(d: Any, diagram: Mobject, cap: Mobject | None) -> VGroup:
    """Fit ``diagram`` and its full-size caption into the band, unfold the glass card."""
    room_w = d.max_w - 2 * CARD_MARGIN
    room_h = d.max_h - 2 * CARD_MARGIN - (cap.height + CAP_GAP if cap else 0.0)
    if cap is not None and cap.width > room_w:
        cap.scale_to_fit_width(room_w)
    diagram.scale(min(1.0, room_w / diagram.width, max(room_h, 0.1) / diagram.height))
    layout = VGroup(diagram, cap).arrange(DOWN, buff=CAP_GAP) if cap else VGroup(diagram)
    d.fit(layout, card=True, margin=CARD_MARGIN)
    card = style.glass_card(layout, d.theme, buff=CARD_MARGIN)
    opening = style.unfold(card)
    d.scene.add(card)
    d.play(opening, run_time=0.6)
    return card


def _show(d: Any, mob: Mobject, run_time: float = 0.8, seed: int = 7) -> None:
    entrance = style.materialize(mob, run_time=d.t(run_time), seed=seed)
    d.scene.add(mob)
    d.play(entrance)


def _path(points: list, color: str, width: float = LINE_WIDTH, opacity: float = 0.85) -> VMobject:
    """A traced field line as a smooth curve, in the field's direction."""
    kept = points[::THIN]
    if kept[-1] != points[-1]:
        kept.append(points[-1])
    path = VMobject()
    if len(kept) > 2:
        path.set_points_smoothly([_point(*p) for p in kept])
    else:
        path.set_points_as_corners([_point(*points[0]), _point(*points[-1])])
    path.set_stroke(color, width=width, opacity=opacity).set_fill(opacity=0)
    path.field_role = "line"
    return path


def _head(points: list, color: str) -> Polygon:
    """Arrowhead halfway along a field line, pointing the field's way."""
    steps = [math.dist(a, b) for a, b in zip(points, points[1:])]
    half, run = sum(steps) / 2, 0.0
    i = 0
    while i < len(steps) - 1 and run + steps[i] < half:
        run += steps[i]
        i += 1
    (ax, ay), (bx, by) = points[i], points[i + 1]
    length = max(steps[i], 1e-9)
    ux, uy = (bx - ax) / length, (by - ay) / length
    t = (half - run) / length
    mid = _point(ax + t * (bx - ax), ay + t * (by - ay))
    u, n = _point(ux, uy), _point(-uy, ux)
    head = Polygon(mid + u * HEAD, mid - u * HEAD + n * HEAD * 0.8, mid - u * HEAD - n * HEAD * 0.8)
    head.set_stroke(color, width=1).set_fill(color, opacity=1)
    head.field_role = "head"
    return head


def _draw(d: Any, lines: list[VMobject], heads: list[Polygon], color: str, run_time: float = 1.4) -> None:
    """The light pen draws the lines (each in its field's direction), then the heads pop in."""
    d.play(*[style.light_trace(line, d.theme, color, run_time=d.t(run_time)) for line in lines])
    pops = []
    for head in heads:
        head.save_state()
        head.scale(1.8).set_opacity(0)
        pops.append(Restore(head, rate_func=style.snap))
    d.scene.add(*heads)
    d.play(*pops, run_time=0.3)


def _finish(d: Any, shown: list[Mobject], caption: str | None, base: float = 0.8) -> None:
    d.stage = VGroup(*shown)
    d.scene.wait(d.t(base + (reading_time(caption) if caption else 0.0)))


def _sign(center: np.ndarray, size: float, plus: bool, color: str, width: float) -> list[Line]:
    """A + or − drawn with strokes (no font)."""
    marks = [Line(center - _point(size, 0), center + _point(size, 0))]
    if plus:
        marks.append(Line(center - _point(0, size), center + _point(0, size)))
    for mark in marks:
        mark.set_stroke(color, width=width, opacity=1)
    return marks


# -- field_charges ------------------------------------------------------------------------
def _charge(d: Any, x: float, y: float, q: int) -> VGroup:
    theme = d.theme
    r, color = charge_radius(q), theme.accent if q > 0 else theme.secondary
    center = _point(x, y)
    disc = Circle(radius=r).move_to(center).set_fill(color, opacity=0.95).set_stroke(color, width=2, opacity=1)
    group = VGroup(disc, *_sign(center, r * 0.5, q > 0, theme.background, 5))
    if theme.glow:
        group.add_to_back(Circle(radius=r * 1.55, stroke_width=0).move_to(center).set_fill(color, opacity=0.2))
    group.field_role = "charge"
    return group.set_z_index(1)


def _test_charge(d: Any, charges: list, test: list[float]) -> tuple[VGroup, Arrow, VGroup]:
    """The test charge, the force on it (along the field) and the force's label."""
    theme = d.theme
    center = _point(*test)
    dot = Circle(radius=TEST_R).move_to(center).set_fill(theme.text, opacity=1).set_stroke(theme.text, width=2)
    body = VGroup(dot, *_sign(center, TEST_R * 0.5, True, theme.background, 3))
    body.field_role = "test"
    ux, uy = force_direction(charges, test)
    u = _point(ux, uy)
    start = center + u * TEST_R
    force = Arrow(start, start + u * FORCE, buff=0, stroke_width=6, max_tip_length_to_length_ratio=0.3)
    force.set_color(theme.accent)
    force.field_role = "force"
    eq, _ = build_equation("\\vec{F}", theme.accent, [], theme.accent, scale=0.62)
    eq.move_to(start + u * (FORCE + 0.2 + max(eq.width, eq.height) / 2))
    back = RoundedRectangle(corner_radius=0.1, width=eq.width + 0.24, height=eq.height + 0.2, stroke_width=0)
    back.set_fill(theme.card, opacity=0.85).move_to(eq)
    return body.set_z_index(1), force.set_z_index(1), VGroup(back, eq).set_z_index(1)


@handler("field_charges")
def field_charges(d: Any, charges: list, lines: int, test: list[float] | None, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    cap = _caption(d, caption)
    box = field_box(charges + ([test] if test else []), _aspect(d, cap))
    traced = field_lines(charges, lines, box)
    paths = [_path(points, theme.primary) for points in traced]
    heads = [_head(points, theme.primary) for points in traced]
    bodies = [_charge(d, x, y, q) for x, y, q in charges]
    extra: list[Mobject] = []
    if test:
        along = _path(line_through(charges, test, box), theme.accent, width=4.5, opacity=1.0)
        along.field_role = "path"
        probe, force, label = _test_charge(d, charges, test)
        extra = [along, probe, force, label]
    diagram = VGroup(_frame(box), *paths, *heads, *bodies, *extra)
    card = _place(d, diagram, cap)

    charges_shown = VGroup(*bodies)  # on stage as the group _show added
    _show(d, charges_shown, run_time=0.8)
    _draw(d, paths, heads, theme.primary)
    shown: list[Mobject] = [card, *paths, *heads, charges_shown]
    if test:
        d.play(style.light_trace(along, theme, theme.accent, run_time=d.t(1.0)))
        _show(d, probe, run_time=0.6, seed=3)
        d.scene.add(force)
        d.play(GrowArrow(force), run_time=0.6)
        _show(d, label, run_time=0.5, seed=5)
        shown += extra
    if cap:
        _show(d, cap, run_time=0.7, seed=3)
        shown.append(cap)
    _finish(d, shown, caption)


# -- field_magnets --------------------------------------------------------------------------
def _bar(d: Any, cx: float, cy: float, nx: float, ny: float) -> VGroup:
    """A bar magnet: N half (``accent``) toward (nx, ny), S half (``secondary``), lettered."""
    theme = d.theme
    length, thick = BAR
    w, h = (length / 2, thick) if nx else (thick, length / 2)
    center, n = _point(cx, cy), _point(nx, ny)
    halves = []
    for side, color, letter in ((1, theme.accent, "N"), (-1, theme.secondary, "S")):
        half = Rectangle(width=w, height=h).move_to(center + side * n * length / 4)
        half.set_fill(color, opacity=1).set_stroke(theme.text, width=2, opacity=0.9)
        halves.append((half, d.text(letter, LABEL_SIZE, theme.background, width=200).move_to(half)))
    group = VGroup(*(half for half, _ in halves), *(name for _, name in halves))
    group.field_role = "magnet"
    return group.set_z_index(1)


def _push(d: Any, bar: tuple, other: tuple, force: str, vertical: bool) -> Arrow:
    """The force on ``bar``: toward ``other`` (attract) or away from it (repel), beside the bar."""
    dx, dy = other[0] - bar[0], other[1] - bar[1]
    norm = math.hypot(dx, dy)
    u = _point(dx / norm, dy / norm) * (1 if force == "attract" else -1)
    side = _point(1, 0) if vertical else _point(0, 1)
    mid = _point(bar[0], bar[1]) + side * (BAR[1] / 2 + 0.45)
    arrow = Arrow(mid - u * 0.55, mid + u * 0.55, buff=0, stroke_width=6, max_tip_length_to_length_ratio=0.3)
    arrow.set_color(d.theme.accent)
    arrow.field_role = "push"
    return arrow.set_z_index(1)


@handler("field_magnets")
def field_magnets(d: Any, facing: str, lines: int, move: bool, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    cap = _caption(d, caption)
    vertical = d.max_h > 1.3 * d.max_w  # tall stage: stack the magnets
    force = magnet_force(facing)
    states = [magnets(facing, vertical=vertical)]
    if move and force:
        states.append(magnets(facing, moved=True, vertical=vertical))
    box = magnet_box(states, _aspect(d, cap))
    sets = []
    for bars in states:
        traced = magnet_lines(bars, lines, box)
        sets.append(([_path(p, theme.primary) for p in traced], [_head(p, theme.primary) for p in traced]))
    bodies = [_bar(d, *bar) for bar in states[0]]
    ends = [_bar(d, *bar) for bar in states[-1]] if len(states) > 1 else []  # layout only
    pushes = ([_push(d, bar, other, force, vertical) for bar, other in zip(states[0], states[0][::-1])]
              if force else [])
    diagram = VGroup(_frame(box), *(m for paths, heads in sets for m in (*paths, *heads)),
                     *bodies, *ends, *pushes)
    card = _place(d, diagram, cap)

    bars_shown = VGroup(*bodies)  # on stage as the group _show added
    _show(d, bars_shown, run_time=0.9)
    paths, heads = sets[0]
    _draw(d, paths, heads, theme.primary)
    shown: list[Mobject] = [card, bars_shown]
    if pushes:
        d.scene.add(*pushes)
        d.play(*[GrowArrow(p) for p in pushes], run_time=0.7)
        d.scene.wait(d.t(0.6))
    if len(states) > 1:
        old = VGroup(*paths, *heads, *pushes)
        glides = [bar.animate(rate_func=style.glide).move_to(end.get_center()) for bar, end in zip(bodies, ends)]
        d.play(style.dissolve(old, run_time=d.t(1.0)), *glides, run_time=1.0)
        d.scene.remove(*old.get_family())
        paths, heads = sets[1]
        _draw(d, paths, heads, theme.primary)
    else:
        shown += pushes
    shown += [*paths, *heads]
    if cap:
        _show(d, cap, run_time=0.7, seed=3)
        shown.append(cap)
    _finish(d, shown, caption)
