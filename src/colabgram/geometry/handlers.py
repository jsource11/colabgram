"""Render handlers of the geometry engine (see colabgram.handlers).

Every figure is built in its own unit coordinates, then fitted to the stage in one step
(``_fit``), so it works in landscape, vertical and square frames; the motion language is
colabgram's: the light pen draws outlines, labels materialize, pieces snap into place.
"""

from __future__ import annotations

import math
from typing import Any, Callable

import numpy as np
from manim import (
    DOWN,
    LEFT,
    ORIGIN,
    RIGHT,
    UP,
    AnnularSector,
    Arc,
    Circle,
    DashedLine,
    GrowFromCenter,
    GrowFromPoint,
    LaggedStart,
    Line,
    ManimColor,
    Polygon,
    Rectangle,
    Restore,
    Rotate,
    UpdateFromAlphaFunc,
    VGroup,
    VMobject,
    rate_functions,
)

from .. import style
from ..handlers import handler
from ..mathtext import build_equation
from .spec import (
    halving_sums,
    hand_angles,
    hypotenuse_tex,
    minutes_between,
    rotation_angle,
    sum_tex,
    symmetry_axes,
)

# Unit-coordinate shapes (fit to the stage afterwards); vertex angle of the first corner.
POLYGONS = {"triangle": (3, 90), "square": (4, 45), "pentagon": (5, 90), "hexagon": (6, 0),
            "octagon": (8, 22.5)}
RADIUS = 2.0  # circumradius of every shape in unit coordinates
LABEL_H = 0.42  # screen units (~25 px at 480p): labels smaller than this are not drawn
PAD = 0.08  # screen units between a side and its label


# -- shared pieces -----------------------------------------------------------------
def _wide(director) -> bool:  # noqa: ANN001
    """Room to put a side panel to the right (landscape) instead of below (vertical/square)."""
    return director.max_w > director.max_h * 1.35


def _fit(director, layout: VGroup) -> Callable[[Any], np.ndarray]:  # noqa: ANN001
    """Fit ``layout`` to the stage; return the map from its unit coordinates to the screen."""
    before = layout.get_center().copy()
    size = max(layout.width, layout.height, 1e-6)
    director.fit(layout)
    scale = max(layout.width, layout.height) / size
    after = layout.get_center().copy()
    return lambda p: after + (np.asarray(p, dtype=float) - before) * scale


def _tex(tex: str, color: str, height: float) -> VGroup:
    mob, _ = build_equation(tex, color, [], color)
    return mob.scale_to_fit_height(height)


def _reach(mob: VMobject, direction: np.ndarray) -> float:
    """Half the extent of ``mob``'s box along the unit ``direction``."""
    return (mob.width * abs(direction[0]) + mob.height * abs(direction[1])) / 2


def _side_by_side(director, figure: VGroup, panel: VGroup, buff: float = 0.8) -> VGroup:  # noqa: ANN001
    return VGroup(figure, panel).arrange(RIGHT if _wide(director) else DOWN, buff=buff)


def _glow(director, mob: VMobject, color: str) -> VGroup:  # noqa: ANN001
    return style.halo(mob, color) if director.theme.glow else VGroup()


def _trace(director, mob: VMobject, color: str, fill: float = 0.15, seconds: float = 1.4) -> VGroup:  # noqa: ANN001
    """Light-pen the outline of ``mob``, then light its fill and halo. Returns the halo."""
    director.play(style.light_trace(mob, director.theme, color, run_time=director.t(seconds)))
    glow = _glow(director, mob, color)
    glow.save_state()
    glow.set_opacity(0)
    director.scene.add(glow)
    director.play(Restore(glow), mob.animate.set_fill(color, opacity=fill), run_time=0.6)
    return glow


def _show(director, *mobs, seconds: float = 0.8, seed: int = 7) -> None:  # noqa: ANN001, ANN002
    """Materialize ``mobs`` together (they are added after the animations are built)."""
    group = VGroup(*mobs)
    entrance = style.materialize(group, run_time=director.t(seconds), seed=seed)
    director.scene.add(group)
    director.play(entrance)


def _grow_from_side(mob: VMobject, anchor: np.ndarray, normal: np.ndarray) -> Restore:
    """``mob`` starts flat on the line through ``anchor`` and grows out along ``normal``."""
    n = np.asarray(normal, dtype=float)
    n = n / np.linalg.norm(n)
    mob.save_state()
    mob.apply_matrix(np.eye(3) - 0.98 * np.outer(n, n), about_point=anchor)
    mob.set_opacity(0)
    return Restore(mob, rate_func=style.snap)


def _dashed(start, end, color: str, width: float = 3.0) -> DashedLine:  # noqa: ANN001
    return DashedLine(start, end, dash_length=0.18).set_stroke(color, width=width)


def _finish(director, stage: VGroup, hold: float = 0.8) -> None:  # noqa: ANN001
    director.stage = stage
    director.scene.wait(director.t(hold))


# -- geometry: shapes, symmetry, fractions ---------------------------------------------
def _body(shape: str) -> VMobject:
    if shape == "circle":
        return Circle(radius=RADIUS)
    if shape == "rectangle":
        return Rectangle(width=RADIUS * 2, height=RADIUS * 1.2)
    n, start = POLYGONS[shape]
    a0 = math.radians(start)
    return Polygon(
        *[RADIUS * np.array([math.cos(a0 + 2 * math.pi * k / n), math.sin(a0 + 2 * math.pi * k / n), 0])
          for k in range(n)]
    )


def _slices(shape: str, body: VMobject, slices: int, shade: int, color: str):  # noqa: ANN202
    """(cut lines, shaded pieces) of a sliced circle (sectors) or square/rectangle (strips)."""
    cuts, pieces = VGroup(), VGroup()
    if shape == "circle":
        step = 2 * math.pi / slices
        for k in range(slices):
            angle = math.pi / 2 + k * step
            cuts.add(Line(ORIGIN, RADIUS * np.array([math.cos(angle), math.sin(angle), 0])))
        for k in range(shade):
            pieces.add(AnnularSector(inner_radius=0, outer_radius=RADIUS, angle=step,
                                     start_angle=math.pi / 2 + k * step))
    else:
        left, right = body.get_left()[0], body.get_right()[0]
        top, bottom = body.get_top()[1], body.get_bottom()[1]
        width = (right - left) / slices
        for k in range(1, slices):
            x = left + k * width
            cuts.add(Line([x, top, 0], [x, bottom, 0]))
        for k in range(shade):
            pieces.add(Rectangle(width=width, height=top - bottom).move_to(
                [left + (k + 0.5) * width, (top + bottom) / 2, 0]))
    cuts.set_stroke(color, width=3.5)
    pieces.set_stroke(width=0).set_fill(color, opacity=0.55).set_z_index(-1)  # under the cuts
    return cuts, pieces


@handler("geometry")
def geometry(director, shape: str, reflect: int, rotate: bool, slices: int | None,  # noqa: ANN001
             shade: int | None, label: str | None, color: str) -> None:
    director.clear_stage()
    theme = director.theme
    stroke = director.role(color)
    body = _body(shape).set_stroke(stroke, width=5).set_fill(stroke, opacity=0)
    span = max(body.width, body.height) / 2

    cuts = pieces = None
    if slices:
        shade = shade or 1
        cuts, pieces = _slices(shape, body, slices, shade, theme.accent)
    axes_angles = symmetry_axes(shape, reflect)
    axes = VGroup(*[
        _dashed(-span * 1.25 * _dir(a), span * 1.25 * _dir(a), theme.accent, width=2.5)
        for a in axes_angles
    ])
    # a marker off every mirror line, so the flip and the spin are visible
    marker = style.glow_dot(theme.secondary if color != "secondary" else theme.accent, radius=0.09)
    marker.move_to(0.45 * min(body.width, body.height) / 2 * _dir(math.pi / 2 + math.pi / 5))
    arc = degrees = None
    if rotate:
        turn = rotation_angle(shape)
        arc = Arc(radius=span * 1.12, start_angle=math.pi / 2, angle=turn).set_stroke(theme.accent, width=3)
        deg = round(math.degrees(turn))
        degrees = _tex(rf"{deg}^\circ", theme.accent, 0.42).move_to(
            span * 1.38 * _dir(math.pi / 2 + turn / 2))

    figure = VGroup(body, axes, marker)
    for extra in (cuts, pieces, arc, degrees):
        if extra is not None:
            figure.add(extra)
    content = figure
    fraction = None
    if slices:
        fraction = _tex(rf"\frac{{{shade}}}{{{slices}}}", theme.accent, 1.3)
        content = _side_by_side(director, figure, fraction, buff=1.0)
    layout = VGroup(content)
    caption = None
    if label:
        caption = director.text(label, 30)
        layout.add(caption)
        layout.arrange(DOWN, buff=0.45)
    _fit(director, layout)
    center = body.get_center()

    glow = _trace(director, body, stroke)
    stage = VGroup(glow, body)
    moving = VGroup(glow, body)
    if caption is not None:
        _show(director, caption, seconds=0.7)
        stage.add(caption)
    if slices:
        anims = [GrowFromPoint(cut, center if shape == "circle" else cut.get_top(), rate_func=style.snap)
                 for cut in cuts]
        director.scene.add(cuts)
        director.play(LaggedStart(*anims, lag_ratio=0.35), run_time=0.5 + 0.25 * len(anims))
        pieces.save_state()
        pieces.set_fill(opacity=0)
        director.scene.add(pieces)
        director.play(Restore(pieces), run_time=0.7)
        _show(director, fraction, seconds=0.8)
        stage.add(cuts, pieces, fraction)
        moving.add(cuts, pieces)
        director.scene.wait(director.t(0.6))
    if reflect:
        first, rest = axes[0], axes[1:]
        _show(director, marker, seconds=0.5)
        moving.add(marker)
        stage.add(marker)
        director.scene.add(first)
        director.play(GrowFromCenter(first, rate_func=style.snap), run_time=0.7)
        director.play(_flip(moving, center, axes_angles[0]), run_time=1.6)
        if len(rest):
            director.scene.add(rest)
            director.play(LaggedStart(*[GrowFromCenter(a, rate_func=style.snap) for a in rest],
                                      lag_ratio=0.3), run_time=0.6 + 0.2 * len(rest))
        stage.add(axes)
    if rotate:
        if not reflect:
            _show(director, marker, seconds=0.5)
            moving.add(marker)
            stage.add(marker)
        director.play(style.light_trace(arc, theme, theme.accent, run_time=director.t(0.8)))
        director.play(Rotate(moving, rotation_angle(shape), about_point=center,
                             rate_func=rate_functions.smooth), run_time=1.6)
        _show(director, degrees, seconds=0.6)
        stage.add(arc, degrees)
    _finish(director, stage)


def _dir(angle: float) -> np.ndarray:
    return np.array([math.cos(angle), math.sin(angle), 0.0])


def _flip(mob: VGroup, center: np.ndarray, axis_angle: float) -> UpdateFromAlphaFunc:
    """Mirror ``mob`` across the line through ``center`` at ``axis_angle`` (a 3D-like flip)."""
    normal = _dir(axis_angle + math.pi / 2)
    original = mob.copy()

    def update(m: VGroup, alpha: float) -> None:
        m.become(original)
        squash = math.cos(math.pi * rate_functions.smooth(alpha))
        m.apply_matrix(np.eye(3) + (squash - 1) * np.outer(normal, normal), about_point=center)

    return UpdateFromAlphaFunc(mob, update)


# -- geometry_clock --------------------------------------------------------------------
@handler("geometry_clock")
def geometry_clock(director, times: list[str]) -> None:  # noqa: ANN001
    director.clear_stage()
    theme = director.theme
    face = Circle(radius=RADIUS).set_stroke(theme.primary, width=5).set_fill(theme.primary, opacity=0)
    ticks, numbers = VGroup(), VGroup()
    for k in range(60):
        angle = math.pi / 2 - k * math.pi / 30
        inner = 0.84 if k % 5 == 0 else 0.92
        ticks.add(Line(RADIUS * inner * _dir(angle), RADIUS * 0.97 * _dir(angle))
                  .set_stroke(theme.text if k % 5 == 0 else theme.muted, width=3 if k % 5 == 0 else 1.5))
    for hour in range(1, 13):
        angle = math.pi / 2 - hour * math.pi / 6
        numbers.add(director.text(str(hour), 30).move_to(RADIUS * 0.68 * _dir(angle)))
    hour_hand = Line(ORIGIN, UP * RADIUS * 0.45).set_stroke(theme.text, width=9)
    minute_hand = Line(ORIGIN, UP * RADIUS * 0.78).set_stroke(theme.accent, width=6)
    hub = style.glow_dot(theme.accent, radius=0.08)
    widest = max(times, key=len)
    slot = director.text(widest.replace("1", "0"), 64)
    card = style.glass_card(slot, theme)
    panel = VGroup(card, slot)
    clock = VGroup(face, ticks, numbers, hour_hand, minute_hand, hub)
    layout = _side_by_side(director, clock, panel, buff=1.0)
    _fit(director, layout)
    center = face.get_center()
    scale = face.width / (2 * RADIUS)

    glow = _trace(director, face, theme.primary, fill=0.08)
    _show(director, ticks, numbers, seconds=0.9)
    _show(director, hour_hand, minute_hand, hub, seconds=0.6, seed=3)
    director.scene.add(card)
    director.play(style.unfold(card), run_time=0.6)
    stage = VGroup(glow, clock, card)
    digital = None
    current = "12:00"
    for time in times:
        minutes = minutes_between(current, time)
        director.play(
            Rotate(minute_hand, -math.radians(minutes * 6), about_point=center),
            Rotate(hour_hand, -math.radians(minutes * 0.5), about_point=center),
            run_time=min(1.2 + minutes / 180, 3.5),
        )
        hour_deg, minute_deg = hand_angles(time)  # snap exactly onto the reading
        hour_hand.put_start_and_end_on(center, center + scale * RADIUS * 0.45 * _dir(math.pi / 2 - math.radians(hour_deg)))
        minute_hand.put_start_and_end_on(center, center + scale * RADIUS * 0.78 * _dir(math.pi / 2 - math.radians(minute_deg)))
        reading = director.text(time, 64, theme.accent)
        reading.scale_to_fit_height(slot.height).move_to(slot)
        anims = [style.materialize(reading, run_time=director.t(0.7))]
        if digital is not None:
            anims.append(style.dissolve(digital, run_time=director.t(0.5)))
        director.scene.add(reading)
        director.play(*anims)
        if digital is not None:
            director.scene.remove(*digital.get_family())
        digital = reading
        current = time
        director.scene.wait(director.t(1.0))
    stage.add(digital)
    _finish(director, stage, hold=0.4)


# -- geometry_pythagoras -------------------------------------------------------------------
def _unit_grid(corner, u, v, n: int, color: str) -> VGroup:  # noqa: ANN001
    """Grid lines of an n x n square at ``corner`` spanned by unit vectors ``u``, ``v``."""
    corner, u, v = (np.asarray(x, dtype=float) for x in (corner, u, v))
    lines = VGroup()
    for k in range(1, n):
        lines.add(Line(corner + k * u, corner + k * u + n * v))
        lines.add(Line(corner + k * v, corner + k * v + n * u))
    return lines.set_stroke(color, width=1.4, opacity=0.6)


@handler("geometry_pythagoras")
def geometry_pythagoras(director, legs: list[int], grid: bool) -> None:  # noqa: ANN001
    director.clear_stage()
    theme = director.theme
    a, b = legs
    c2 = a * a + b * b
    c = math.sqrt(c2)
    C, A, B = np.array([0.0, 0, 0]), np.array([float(a), 0, 0]), np.array([0.0, float(b), 0])
    normal = np.array([b / c, a / c, 0.0])  # away from the right angle
    triangle = Polygon(C, A, B).set_stroke(theme.text, width=4).set_fill(theme.text, opacity=0)
    colors = (theme.primary, theme.secondary, theme.accent)
    corners = (
        (C, A, A + DOWN * a, C + DOWN * a),  # on leg a (below)
        (B, C, C + RIGHT * -b, B + RIGHT * -b),  # on leg b (left)
        (A, B, B + normal * c, A + normal * c),  # on the hypotenuse
    )
    squares = VGroup(*[
        Polygon(*pts).set_stroke(col, width=4).set_fill(col, opacity=0.25)
        for pts, col in zip(corners, colors)
    ])
    grids = VGroup()
    if grid:
        grids.add(_unit_grid(C + DOWN * a, RIGHT, UP, a, colors[0]))
        grids.add(_unit_grid(C + LEFT * b, RIGHT, UP, b, colors[1]))
        if math.isqrt(c2) ** 2 == c2:
            grids.add(_unit_grid(A, (B - A) / c, normal, int(c), colors[2]))
        else:
            grids.add(VGroup())
    hyp = hypotenuse_tex(a, b)
    figure = VGroup(squares, grids, triangle)
    hyp_sq = f"({hyp})^2" if hyp.startswith("\\") else f"{hyp}^2"
    formula = VGroup(
        _tex("a^2 + b^2 = c^2", theme.text, 1.0),
        _tex(rf"{a}^2 + {b}^2 = {hyp_sq}", theme.text, 1.0),
        _tex(rf"{a * a} + {b * b} = {c2}", theme.accent, 0.8),
    ).arrange(DOWN, buff=0.5)
    formula.scale_to_fit_height(figure.height * 0.45)
    _fit(director, _side_by_side(director, figure, formula, buff=1.2))
    C, A, B = triangle.get_vertices()  # now on screen
    unit = float(np.linalg.norm(A - C)) / a
    # Labels are sized on screen. A side length hugs its side inside the square (the
    # triangle is too small to hold three labels) and the area takes the depth left over;
    # when that depth is too thin for a readable area, a leg's length moves into the triangle.
    sides, areas = VGroup(), VGroup()
    for (p, q), out, side, length, value, col, leg in zip(
        ((C, A), (B, C), (A, B)), (DOWN, LEFT, normal), (a, b, c), (str(a), str(b), hyp),
        (a * a, b * b, c2), colors, (True, True, False),
    ):
        depth, mid = side * unit, (p + q) / 2
        label = _tex(length, theme.text, LABEL_H)
        reach = _reach(label, out)
        start = 2 * PAD + 2 * reach
        if leg and depth - start - PAD < 2 * _reach(_tex(str(value), col, LABEL_H), out):
            label.move_to(mid - out * (PAD + reach))
            start = PAD
        else:
            label.move_to(mid + out * (PAD + reach))
        sides.add(label.set_z_index(1))  # above the square that grows under it
        room = depth - start - PAD
        area = _tex(str(value), col, max(LABEL_H, depth * 0.28))
        fit = min(1.0, room / max(2 * _reach(area, out), 1e-6), depth * 0.8 / max(area.width, 1e-6))
        area.scale(fit).move_to(mid + out * (start + room / 2))
        areas.add(area if area.height >= LABEL_H * 0.95 else VGroup())

    glow = _trace(director, triangle, theme.text, fill=0.1)
    _show(director, sides, seconds=0.7)
    stage = VGroup(glow, triangle, sides)
    for k, (square, normal_k) in enumerate(zip(squares, (DOWN, LEFT, normal))):
        piece = VGroup(square, grids[k]) if grid else VGroup(square)
        anchor = (square.get_vertices()[0] + square.get_vertices()[1]) / 2
        grow = _grow_from_side(piece, anchor, normal_k)
        director.scene.add(piece)
        director.play(grow, run_time=1.0)
        if areas[k].family_members_with_points():
            _show(director, areas[k], seconds=0.6, seed=k)
        stage.add(piece, areas[k])
    for row in formula:
        _show(director, row, seconds=0.8)
    stage.add(formula)
    ring, breathe = style.spotlight(formula[-1], theme)
    director.scene.add(ring)
    director.play(breathe)
    stage.add(ring)
    _finish(director, stage, hold=1.0)


# -- geometry_rearrange ---------------------------------------------------------------------
FORMULAS = {
    "triangle": r"A = \frac{1}{2}\,b\,h",
    "parallelogram": r"A = b\,h",
    "circle": r"A = \pi r \cdot r = \pi r^2",
}


@handler("geometry_rearrange")
def geometry_rearrange(director, proof: str, pieces: int) -> None:  # noqa: ANN001
    director.clear_stage()
    {"triangle": _triangle_proof, "parallelogram": _parallelogram_proof,
     "circle": _circle_proof}[proof](director, pieces)


def _labels(director, items) -> VGroup:  # noqa: ANN001
    """Side labels: (mathtext, unit-coordinate position) pairs."""
    return VGroup(*[_tex(tex, director.theme.text, 0.42).move_to(p) for tex, p in items])


def _triangle_proof(director, pieces: int) -> None:  # noqa: ANN001, ARG001
    theme = director.theme
    b, h, p = 5.0, 3.2, 1.8  # base, height, apex x
    P0, P1, apex = np.array([0.0, 0, 0]), np.array([b, 0, 0]), np.array([p, h, 0])
    triangle = Polygon(P0, P1, apex).set_stroke(theme.primary, width=4).set_fill(theme.primary, opacity=0)
    rect = Rectangle(width=b, height=h).move_to([b / 2, h / 2, 0]).set_stroke(theme.muted, width=2.5)
    altitude = _dashed(apex, [p, 0, 0], theme.accent, width=2.5)
    left = Polygon(P0, [0, h, 0], apex).set_stroke(width=0).set_fill(theme.secondary, opacity=0.6)
    right = Polygon(P1, apex, [b, h, 0]).set_stroke(width=0).set_fill(theme.accent, opacity=0.6)
    labels = _labels(director, (("b", [b / 2, -0.4, 0]), ("h", [b + 0.4, h / 2, 0])))
    figure = VGroup(rect, triangle, altitude, left, right, labels)
    formula = _tex(FORMULAS["triangle"], theme.accent, 1.1)
    _fit(director, _side_by_side(director, figure, formula, buff=1.2))
    mid_left = (triangle.get_vertices()[0] + triangle.get_vertices()[2]) / 2
    mid_right = (triangle.get_vertices()[1] + triangle.get_vertices()[2]) / 2

    glow = _trace(director, triangle, theme.primary, fill=0.12)
    director.play(style.light_trace(rect, theme, theme.muted, run_time=director.t(1.2)))
    _show(director, labels, seconds=0.6)
    director.scene.add(altitude)
    director.play(GrowFromPoint(altitude, altitude.get_start(), rate_func=style.snap), run_time=0.6)
    _show(director, left, right, seconds=0.8, seed=4)
    # each outside piece turns half a turn about a side's midpoint and covers half the triangle
    director.play(Rotate(left, math.pi, about_point=mid_left), Rotate(right, math.pi, about_point=mid_right),
                  run_time=1.8)
    director.scene.wait(director.t(0.6))
    director.play(Rotate(left, -math.pi, about_point=mid_left), Rotate(right, -math.pi, about_point=mid_right),
                  run_time=1.4)
    _show(director, formula, seconds=0.9)
    _finish(director, VGroup(glow, rect, triangle, altitude, left, right, labels, formula), hold=1.0)


def _parallelogram_proof(director, pieces: int) -> None:  # noqa: ANN001, ARG001
    theme = director.theme
    b, h, s = 4.5, 3.0, 1.5
    shape = Polygon([0, 0, 0], [b, 0, 0], [b + s, h, 0], [s, h, 0])
    shape.set_stroke(theme.primary, width=4).set_fill(theme.primary, opacity=0)
    cut = _dashed([s, h, 0], [s, 0, 0], theme.accent, width=2.5)
    piece = Polygon([0, 0, 0], [s, 0, 0], [s, h, 0]).set_stroke(width=0).set_fill(theme.accent, opacity=0.6)
    target = Rectangle(width=b, height=h).move_to([s + b / 2, h / 2, 0]).set_stroke(theme.muted, width=2)
    labels = _labels(director, (("b", [s + b / 2, -0.4, 0]), ("h", [s - 0.4, h / 2, 0])))
    figure = VGroup(shape, cut, piece, target, labels)
    formula = _tex(FORMULAS["parallelogram"], theme.accent, 1.0)
    _fit(director, _side_by_side(director, figure, formula, buff=1.2))
    slide = shape.get_vertices()[1] - shape.get_vertices()[0]  # one base length

    glow = _trace(director, shape, theme.primary, fill=0.12)
    _show(director, labels, seconds=0.6)
    director.scene.add(cut)
    director.play(GrowFromPoint(cut, cut.get_start(), rate_func=style.snap), run_time=0.6)
    _show(director, piece, seconds=0.6)
    director.play(piece.animate(rate_func=style.snap).shift(slide), run_time=1.6)
    director.play(style.light_trace(target, theme, theme.accent, run_time=director.t(1.0)))
    _show(director, formula, seconds=0.9)
    _finish(director, VGroup(glow, shape, cut, piece, target, labels, formula), hold=1.0)


def _circle_proof(director, pieces: int) -> None:  # noqa: ANN001
    theme = director.theme
    r = RADIUS
    step = 2 * math.pi / pieces
    sectors = VGroup()
    for k in range(pieces):
        color = theme.primary if k < pieces // 2 else theme.secondary
        sectors.add(AnnularSector(inner_radius=0, outer_radius=r, angle=step, start_angle=math.pi / 2 + k * step)
                    .set_stroke(theme.background, width=1.2).set_fill(color, opacity=0.75))
    outline = Circle(radius=r).set_stroke(theme.primary, width=4).set_fill(opacity=0)
    # target: half the sectors point down (arc at the bottom), the other half point up
    arc = r * step
    width = pieces / 2 * arc + arc / 2
    origin_x = 0.0
    plan = []  # per sector: (apex target, mid-angle target)
    half = pieces // 2
    for k in range(pieces):
        if k < half:  # first half of the circle: apex up, arc at the bottom
            apex = np.array([origin_x + k * arc + arc / 2, r / 2, 0])
            plan.append((apex, -math.pi / 2))
        else:
            j = k - half
            apex = np.array([origin_x + j * arc + arc, -r / 2, 0])
            plan.append((apex, math.pi / 2))
    shadow = Rectangle(width=width, height=r).move_to([origin_x + width / 2, 0, 0]).set_stroke(opacity=0)
    labels = _labels(director, ((r"\pi r", [origin_x + width / 2, -r / 2 - 0.45, 0]),
                                ("r", [origin_x - 0.4, 0, 0])))
    circle = VGroup(outline, sectors)
    rearranged = VGroup(shadow, labels)
    figure = _side_by_side(director, circle, rearranged, buff=1.0)
    formula = _tex(FORMULAS["circle"], theme.accent, 0.8)
    if formula.width > figure.width:
        formula.scale_to_fit_width(figure.width)
    to_screen = _fit(director, VGroup(figure, formula).arrange(DOWN, buff=0.7))
    # unit-coordinate targets (before the fit moved the shadow) mapped to the screen
    shadow_unit_left = np.array([origin_x, 0, 0])
    shift = shadow.get_left() - to_screen(shadow_unit_left)
    center = outline.get_center()
    starts = [(center.copy(), math.pi / 2 + (k + 0.5) * step) for k in range(pieces)]
    targets = [(to_screen(apex) + shift, angle) for apex, angle in plan]

    glow = _trace(director, outline, theme.primary, fill=0.0)
    sectors.save_state()
    sectors.set_fill(opacity=0)
    director.scene.add(sectors)
    director.play(Restore(sectors), run_time=0.8)
    originals = [s.copy() for s in sectors]

    def unroll(group: VGroup, alpha: float) -> None:
        t = rate_functions.smooth(alpha)
        for sector, original, (p0, a0), (p1, a1) in zip(group, originals, starts, targets):
            turn = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
            sector.become(original)
            sector.rotate(turn * t, about_point=p0)
            sector.shift((p1 - p0) * t)

    director.play(UpdateFromAlphaFunc(sectors, unroll), run_time=2.6)
    _show(director, labels, seconds=0.6)
    _show(director, formula, seconds=0.9)
    _finish(director, VGroup(glow, outline, sectors, labels, formula), hold=1.0)


# -- geometry_halving -------------------------------------------------------------------------
@handler("geometry_halving")
def geometry_halving(director, terms: int, whole: bool) -> None:  # noqa: ANN001
    director.clear_stage()
    theme = director.theme
    side = 3.0
    squares = VGroup(*[Rectangle(width=side, height=side) for _ in range(2 if whole else 1)])
    squares.arrange(RIGHT, buff=0).set_stroke(theme.text, width=3).set_fill(opacity=0)
    halves = squares[-1]
    region = [halves.get_left()[0], halves.get_top()[1], side, side]  # left, top, w, h still empty
    cells, tags = VGroup(), VGroup()
    if whole:
        cells.add(squares[0].copy().set_stroke(width=0))
        tags.add(_tex("1", theme.text, 0.9).move_to(squares[0]))
    for k in range(1, (terms - 1 if whole else terms) + 1):
        left, top, w, h = region
        if k % 2:  # split vertically: the left half
            cell = Rectangle(width=w / 2, height=h).move_to([left + w / 4, top - h / 2, 0])
            region = [left + w / 2, top, w / 2, h]
        else:  # split horizontally: the top half
            cell = Rectangle(width=w, height=h / 2).move_to([left + w / 2, top - h / 4, 0])
            region = [left, top - h / 2, w, h / 2]
        cells.add(cell.set_stroke(theme.background, width=2))
        tag = _tex(rf"\frac{{1}}{{{2 ** k}}}", theme.text, min(0.9, cell.height * 0.45))
        if tag.width > cell.width * 0.8:
            tag.scale_to_fit_width(cell.width * 0.8)
        tags.add(tag.move_to(cell))
    for i, cell in enumerate(cells):
        cell.set_fill(_shade(theme, i, len(cells)), opacity=0.8)
    series = (r"1 + \frac{1}{2} + \frac{1}{4} + \frac{1}{8} + \cdots = 2" if whole
              else r"\frac{1}{2} + \frac{1}{4} + \frac{1}{8} + \frac{1}{16} + \cdots = 1")
    # build_equation keeps one glyph size, so every partial sum shares the same scale
    total = build_equation(series, theme.accent, [], theme.accent)[0]
    readings = VGroup(*[
        build_equation(sum_tex(n, d), theme.text, [], theme.text)[0]
        for n, d in halving_sums(terms, whole)
    ])
    for reading in readings:
        reading.move_to(ORIGIN)
    shrink = min(1.0, squares.width * 1.4 / max(readings.width, total.width))
    readings.scale(shrink)
    total.scale(shrink)
    # the total's spotlight enters at 1.6x (style.spotlight): leave it room under the last sum
    bottom = VGroup(readings, total).arrange(DOWN, buff=0.3 * total.height + 0.45)
    _fit(director, VGroup(VGroup(squares, cells, tags), bottom).arrange(DOWN, buff=0.6))
    for k, tag in enumerate(tags):  # a square too small for a readable label stays bare
        if tag.height < LABEL_H:
            tags.submobjects[k] = VGroup()

    director.play(*[style.light_trace(sq, theme, theme.text, run_time=director.t(1.0)) for sq in squares])
    stage = VGroup(squares)
    shown = None
    for i, (cell, tag, reading) in enumerate(zip(cells, tags, readings)):
        anims = [style.materialize(m, run_time=director.t(0.6), seed=i + j)
                 for j, m in enumerate((cell, tag, reading)) if m.family_members_with_points()]
        if shown is not None:
            anims.append(style.dissolve(shown, run_time=director.t(0.4)))
        director.scene.add(cell, tag, reading)
        director.play(*anims)
        if shown is not None:
            director.scene.remove(*shown.get_family())
        shown = reading
        stage.add(cell, tag)
        director.scene.wait(director.t(0.5))
    stage.add(shown)
    _show(director, total, seconds=0.9)
    stage.add(total)
    ring, breathe = style.spotlight(total, theme)
    director.scene.add(ring)
    director.play(breathe)
    stage.add(ring)
    _finish(director, stage, hold=1.0)


def _shade(theme, index: int, count: int) -> ManimColor:  # noqa: ANN001
    t = index / max(count - 1, 1)
    return ManimColor(theme.primary).interpolate(ManimColor(theme.secondary), t)


# -- geometry_unit_circle ------------------------------------------------------------------------
@handler("geometry_unit_circle")
def geometry_unit_circle(director, turns: float, waves: bool) -> None:  # noqa: ANN001
    director.clear_stage()
    theme = director.theme
    r = RADIUS
    circle = Circle(radius=r).set_stroke(theme.primary, width=4).set_fill(opacity=0)
    x_axis = Line(LEFT * r * 1.25, RIGHT * r * 1.25).set_stroke(theme.muted, width=2)
    y_axis = Line(DOWN * r * 1.25, UP * r * 1.25).set_stroke(theme.muted, width=2)
    one = _tex("1", theme.muted, 0.35).move_to([r + 0.25, -0.3, 0])
    figure = VGroup(x_axis, y_axis, circle, one)
    total = 2 * math.pi * turns
    panel = VGroup()
    wave_w = r * 2.2 * min(turns, 1.5) + r * 0.6
    if waves:
        axis = Line([0, 0, 0], [wave_w + 0.2, 0, 0]).set_stroke(theme.muted, width=2)
        up = Line([0, -r * 1.1, 0], [0, r * 1.1, 0]).set_stroke(theme.muted, width=2)
        ticks = VGroup()
        for m in range(1, int(turns * 2 + 1e-9) + 1):
            x = wave_w * (m * math.pi) / total
            tex = r"\pi" if m == 1 else rf"{m}\pi"
            ticks.add(VGroup(Line([x, -0.08, 0], [x, 0.08, 0]).set_stroke(theme.muted, width=2),
                             _tex(tex, theme.muted, 0.32).move_to([x, -0.35, 0])))
        legend = VGroup(_tex(r"\sin\theta", theme.accent, 0.4), _tex(r"\cos\theta", theme.secondary, 0.4))
        legend.arrange(RIGHT, buff=0.5).move_to([wave_w / 2, r * 1.35, 0])
        panel = VGroup(axis, up, ticks, legend)
        layout = _side_by_side(director, figure, panel, buff=1.0)
        if _wide(director):  # wave axis level with the circle center: sin links stay horizontal
            panel.shift(UP * (circle.get_center()[1] - axis.get_start()[1]))
    else:
        layout = figure
    _fit(director, VGroup(layout))
    center = circle.get_center()
    scale = circle.width / (2 * r)
    origin = panel[0].get_start() if waves else None
    unit_w = (panel[0].get_length() - 0.2 * scale) if waves else 0.0

    def point(theta: float) -> np.ndarray:
        return center + scale * r * _dir(theta)

    def wave(fn, theta: float) -> np.ndarray:  # noqa: ANN001
        return origin + np.array([unit_w * theta / total, scale * r * fn(theta), 0])

    radius = Line(center, point(0)).set_stroke(theme.primary, width=4)
    cos_seg = Line(center, point(0)).set_stroke(theme.secondary, width=6)
    sin_seg = Line(point(0), point(0)).set_stroke(theme.accent, width=6)
    angle = VMobject().set_stroke(theme.text, width=2)
    dot = style.glow_dot(theme.accent, radius=0.08).move_to(point(0))
    moving = VGroup(radius, cos_seg, sin_seg, angle, dot)
    sin_curve = VMobject().set_stroke(theme.accent, width=4)
    cos_curve = VMobject().set_stroke(theme.secondary, width=4)
    link = VMobject().set_stroke(theme.accent, width=1.5, opacity=0.6)
    if waves:
        moving.add(sin_curve, cos_curve)
        if _wide(director):
            moving.add(link)

    def draw(theta: float) -> None:
        p = point(theta)
        foot = np.array([p[0], center[1], 0])
        radius.set_points_as_corners([center, p])
        cos_seg.set_points_as_corners([center, foot])
        sin_seg.set_points_as_corners([foot, p])
        sweep = theta % (2 * math.pi) or (2 * math.pi if theta > 0 else 0)
        small = Arc(radius=scale * r * 0.22, start_angle=0, angle=max(sweep, 1e-3), arc_center=center)
        angle.set_points(small.points)
        dot.move_to(p)
        if waves:
            samples = np.linspace(0, theta, max(2, int(120 * theta / math.pi) + 2))
            sin_curve.set_points_as_corners([wave(math.sin, s) for s in samples])
            cos_curve.set_points_as_corners([wave(math.cos, s) for s in samples])
            link.set_points_as_corners([p, wave(math.sin, theta)])

    draw(0.0)
    director.play(style.light_trace(circle, theme, theme.primary, run_time=director.t(1.2)))
    _show(director, x_axis, y_axis, one, seconds=0.7)
    stage = VGroup(figure)
    if waves:
        _show(director, panel, seconds=0.8, seed=5)
        stage.add(panel)
    director.scene.add(moving)
    _show(director, VGroup(radius, dot), seconds=0.5, seed=2)

    def run(mob: VGroup, alpha: float) -> None:  # noqa: ARG001
        draw(total * alpha)

    director.play(UpdateFromAlphaFunc(moving, run, rate_func=rate_functions.linear),
                  run_time=4.5 * turns)
    stage.add(moving)
    _finish(director, stage, hold=0.8)

