"""Render handlers of the axes engine (see colabgram.handlers).

Conventions shared with the core primitives: clear the stage first, lay out *before*
``materialize`` scatters the parts, animate whatever changes inside one animated group (so
the renderer redraws it every frame) and leave ``director.stage`` pointing at everything on
stage. All user values are math units; ``_Plane`` maps them into the stage box of the
current format.
"""

from __future__ import annotations

import math
from typing import Any, Callable

import numpy as np
from manim import (
    DOWN,
    LEFT,
    PI,
    RIGHT,
    UP,
    DashedLine,
    Line,
    ManimColor,
    Polygon,
    Rectangle,
    ReplacementTransform,
    Restore,
    Rotate,
    Text,
    Transform,
    UpdateFromAlphaFunc,
    VGroup,
    VMobject,
    interpolate_color,
    rate_functions,
)

from .. import style
from ..director import _nice_step, reading_time
from ..handlers import handler
from ..mathtext import build_equation
from ..safe_math import ExpressionError, compile_expression
from .spec import (
    POPULATION_STATS,
    area_window,
    axes_window,
    bind,
    blend,
    derivative,
    draw_samples,
    fmt,
    histogram,
    integral,
    live_tex,
    normal_pdf,
    pmf,
    riemann,
    slope,
    sweep_frames,
    within,
)

SAMPLES = 320  # points per drawn curve
HEADER = 0.95  # height of the formula/readout band above the axes
TALL_HEADER = 1.35  # band for tall formulas (integrals, densities): their glyphs stay readable
CAPTION_SIZE = 30
TICK_SIZE = 24  # ~14 px digits at 854x480
TICK_GAP = 0.95  # minimum scene units between tick labels
SERIES_SCALE = 0.75  # glyph scale of every term in a partial-sum header
ROOM = 1.4  # sampling panels: headroom above the tallest bar for the panel name


# -- layout -----------------------------------------------------------------------------
class _Box:
    def __init__(self, center: np.ndarray, width: float, height: float, header: np.ndarray,
                 legend_y: float = 0.0, head: float = HEADER) -> None:
        self.center, self.width, self.height, self.header = center, width, height, header
        self.legend_y = legend_y
        self.head = head  # height of the header band


def _layout(d: Any, caption: str | None, header: bool | float = False,
            legend: bool = False) -> tuple[_Box, Any]:
    """Stage box for the axes, the header slot above it and the caption below it.

    ``header``: True for the standard band, or the band height for taller formulas.
    """
    theme = d.theme
    cap = d.text(caption, CAPTION_SIZE, theme.muted, width=48) if caption else None
    if cap is not None and cap.width > d.max_w:
        cap.scale_to_fit_width(d.max_w)
    cx = d.stage_center[0]
    top = d.stage_center[1] + d.max_h / 2
    bottom = d.stage_center[1] - d.max_h / 2
    if cap is not None:
        cap.move_to([cx, bottom + cap.height / 2 + 0.1, 0])
        bottom = cap.get_top()[1] + 0.35
    if legend:
        bottom += 0.5
    head = (HEADER if header is True else float(header)) if header else 0.0
    plot_top = top - head - 0.15
    plot_bottom = bottom + 0.45  # x tick labels
    height = max(plot_top - plot_bottom, 1.0)
    width = d.max_w - 0.7  # y tick labels on the left
    box = _Box(
        np.array([cx + 0.3, (plot_top + plot_bottom) / 2, 0.0]),
        width,
        height,
        np.array([cx, top - head / 2, 0.0]),
        bottom - 0.3,
        head or HEADER,
    )
    return box, cap


def _fit_into(mob: Any, width: float, height: float, center: np.ndarray) -> Any:
    k = min(1.0, width / max(mob.width, 1e-6), height / max(mob.height, 1e-6))
    return mob.scale(k).move_to(center)


class _Plane:
    """Math -> scene coordinates for a window fitted into a box."""

    def __init__(self, xr: list[float], yr: list[float], box: _Box, equal: bool = False) -> None:
        self.x0, self.x1 = xr
        self.y0, self.y1 = yr
        sx = box.width / (self.x1 - self.x0)
        sy = box.height / (self.y1 - self.y0)
        if equal:
            sx = sy = min(sx, sy)
        self.sx, self.sy = sx, sy
        self.center = box.center
        self.mx, self.my = (self.x0 + self.x1) / 2, (self.y0 + self.y1) / 2
        # where the axes cross: the origin when visible, else the window edge
        self.ax = 0.0 if self.x0 <= 0 <= self.x1 else self.x0
        self.ay = 0.0 if self.y0 <= 0 <= self.y1 else self.y0

    def p(self, x: float, y: float) -> np.ndarray:
        return self.center + np.array([(x - self.mx) * self.sx, (y - self.my) * self.sy, 0.0])

    def clamp_y(self, y: float) -> float:
        return min(max(y, self.y0), self.y1)


def _palette(theme: Any, count: int, distinct: bool = False) -> list[str]:
    """Theme colors, then tints between two of them. ``distinct``: the 4th-6th are halfway
    between two theme colors (curves told apart by color; a tint would read as the same curve)."""
    base = [theme.primary, theme.secondary, theme.accent]
    colors = []
    for i in range(count):
        a, b = base[i % 3], base[(i + 1) % 3]
        t = 0.0 if i < 3 else 0.5 if distinct and i < 6 else 0.5 / (1 + i // 3)
        colors.append(interpolate_color(ManimColor(a), ManimColor(b), t).to_hex())
    return colors


def _ticks(lo: float, hi: float, length: float) -> list[float]:
    step = _nice_step(hi - lo)
    while (hi - lo) / step * TICK_GAP > length:  # fewer, larger labels kept apart
        step = _nice_step(step * 12)
    first = math.ceil(lo / step - 1e-9)
    return [k * step for k in range(first, math.floor(hi / step + 1e-9) + 1)]


def _frame(d: Any, plane: _Plane, grid: bool = True, names: bool = True,
           x_name: str = "x", y_name: str = "y") -> tuple[VGroup, VGroup]:
    """(scenery, axis lines): grid, ticks and numbers; the two axes drawn by the light pen.
    ``names``: name the axes ``x_name`` and ``y_name`` (mathtext), the last two parts of the scenery."""
    theme = d.theme
    xs = _ticks(plane.x0, plane.x1, plane.sx * (plane.x1 - plane.x0))
    ys = _ticks(plane.y0, plane.y1, plane.sy * (plane.y1 - plane.y0))
    scenery = VGroup()
    if grid:
        lines = VGroup(
            *[Line(plane.p(x, plane.y0), plane.p(x, plane.y1)) for x in xs],
            *[Line(plane.p(plane.x0, y), plane.p(plane.x1, y)) for y in ys],
        ).set_stroke(theme.muted, width=1, opacity=0.22)
        scenery.add(lines)
    x_axis = Line(plane.p(plane.x0, plane.ay), plane.p(plane.x1, plane.ay))
    y_axis = Line(plane.p(plane.ax, plane.y0), plane.p(plane.ax, plane.y1))
    axes = VGroup(x_axis, y_axis).set_stroke(theme.text, width=2.2, opacity=0.75)
    marks = VGroup()
    for x in xs:
        if abs(x - plane.ax) < 1e-9 and plane.ax == 0.0 and plane.ay == 0.0:
            continue
        marks.add(Line(plane.p(x, plane.ay) + DOWN * 0.06, plane.p(x, plane.ay) + UP * 0.06))
        marks.add(d.text(fmt(x), TICK_SIZE, theme.muted, width=200).next_to(plane.p(x, plane.ay), DOWN, buff=0.12))
    for y in ys:
        if abs(y - plane.ay) < 1e-9 and plane.ax == 0.0 and plane.ay == 0.0:
            continue
        marks.add(Line(plane.p(plane.ax, y) + LEFT * 0.06, plane.p(plane.ax, y) + RIGHT * 0.06))
        marks.add(d.text(fmt(y), TICK_SIZE, theme.muted, width=200).next_to(plane.p(plane.ax, y), LEFT, buff=0.12))
    if plane.ax == 0.0 and plane.ay == 0.0:
        marks.add(d.text("0", TICK_SIZE, theme.muted).next_to(plane.p(0, 0), DOWN + LEFT, buff=0.08))
    for part in marks:
        if isinstance(part, Line):
            part.set_stroke(theme.text, width=1.6, opacity=0.7)
    scenery.add(marks)
    if names:
        x_tag, _ = build_equation(x_name, theme.math, [], theme.accent, scale=0.55)
        y_tag, _ = build_equation(y_name, theme.math, [], theme.accent, scale=0.55)
        x_tag.next_to(x_axis.get_end(), UP + LEFT, buff=0.08)
        y_tag.next_to(y_axis.get_end(), RIGHT, buff=0.12).shift(DOWN * 0.1)
        scenery.add(x_tag, y_tag)
    return scenery, axes


def _enter_frame(d: Any, scenery: VGroup, axes: VGroup) -> None:
    entrance = style.materialize(scenery, run_time=d.t(0.9))
    d.scene.add(scenery)
    color = d.theme.text
    d.play(
        entrance,
        style.light_trace(axes[0], d.theme, color, run_time=d.t(0.9)),
        style.light_trace(axes[1], d.theme, color, run_time=d.t(0.9)),
    )


def _enter_caption(d: Any, cap: Any) -> VGroup:
    if cap is None:
        return VGroup()
    card = style.glass_card(cap, d.theme, buff=0.18)
    opening = style.unfold(card)
    d.scene.add(card)
    d.play(opening, run_time=0.5)
    entrance = style.materialize(cap, run_time=d.t(0.6), seed=3)
    d.scene.add(cap)
    d.play(entrance)
    return VGroup(card, cap)


def _show(d: Any, mob: Any, run_time: float = 0.8, seed: int = 7) -> None:
    entrance = style.materialize(mob, run_time=d.t(run_time), seed=seed)
    d.scene.add(mob)
    d.play(entrance)


def _evaluator(fn: str) -> Callable[[float], float | None]:
    f = compile_expression(fn)

    def safe(x: float) -> float | None:
        try:
            y = f(x)
        except (ValueError, ZeroDivisionError, OverflowError, TypeError):
            return None
        return y if math.isfinite(y) else None

    return safe


def _curve(plane: _Plane, f: Callable[[float], float | None], x0: float | None = None,
           x1: float | None = None, color: str = "#ffffff", width: float = 4.0) -> VMobject:
    """Polyline of f clipped to the window: breaks where f leaves it or jumps."""
    lo = plane.x0 if x0 is None else x0
    hi = plane.x1 if x1 is None else x1
    jump = (plane.y1 - plane.y0) * 0.5
    runs: list[list[np.ndarray]] = []
    run: list[np.ndarray] = []
    prev: tuple[float, float] | None = None  # last defined sample
    prev_ok = False
    for i in range(SAMPLES + 1):
        x = lo + (hi - lo) * i / SAMPLES
        y = f(x)
        ok = y is not None and plane.y0 <= y <= plane.y1
        jumped = prev is not None and y is not None and abs(y - prev[1]) > jump
        if jumped and run:  # a discontinuity: never join across it
            runs.append(run)
            run = []
        if ok:
            if not run and prev is not None and not prev_ok and not jumped:
                run.append(plane.p(*_edge(prev, (x, y), plane)))  # entering the window
            run.append(plane.p(x, y))
        elif run:
            if y is not None and not jumped:
                run.append(plane.p(*_edge((x, y), prev, plane)))  # leaving the window
            runs.append(run)
            run = []
        prev = (x, y) if y is not None else None
        prev_ok = ok
    if run:
        runs.append(run)
    mob = VMobject()
    drawn = [r for r in runs if len(r) >= 2]
    if not drawn:  # nothing visible: an invisible stub keeps animations valid
        mob.set_points_as_corners([plane.center, plane.center + RIGHT * 1e-3])
        return mob.set_stroke(color, width=width, opacity=0)
    for r in drawn:
        mob.start_new_path(r[0])
        mob.add_points_as_corners(r[1:])
    return mob.set_stroke(color, width=width)


def _edge(outside: tuple[float, float], inside: tuple[float, float], plane: _Plane) -> tuple[float, float]:
    """Where the segment from an outside sample to an inside one crosses the window edge."""
    (xa, ya), (xb, yb) = outside, inside
    edge = plane.y1 if ya > plane.y1 else plane.y0
    t = (edge - ya) / (yb - ya) if yb != ya else 0.0
    return xa + (xb - xa) * t, edge


def _swap(group: VGroup, new: VGroup) -> None:
    """Replace the parts of an on-stage group (works when the part count changes).

    During play() manim's Cairo renderer keeps the flattened family it collected at begin()
    and draws it every frame, so a part merely removed from ``group`` would stay drawn over
    the live ones; emptying its points takes it off screen (the camera skips pointless ones).
    """
    old = list(group.submobjects)  # remove() empties the list in place
    group.remove(*old)
    group.add(*new.submobjects)
    for part in old:
        for member in part.get_family():
            member.clear_points()


def _single_path(dashes: VMobject) -> VMobject:
    """The dashes of a dashed mobject as one path (light_trace needs a single VMobject)."""
    out = VMobject()
    for dash in dashes.family_members_with_points():
        out.append_points(dash.points)
    return out


def _dash(a: np.ndarray, b: np.ndarray, color: str, width: float = 2.0) -> VMobject:
    if np.linalg.norm(b - a) < 0.05:  # too short to dash
        return Line(a, a + RIGHT * 1e-3).set_stroke(color, width=width, opacity=0)
    return _single_path(DashedLine(a, b, dash_length=0.1)).set_stroke(color, width=width, opacity=0.8)


def _glow(d: Any, mob: VMobject, color: str) -> VGroup:
    return style.halo(mob, color, layers=3) if d.theme.glow else VGroup()


def _trace(d: Any, mob: VMobject, color: str, run_time: float = 1.6) -> VGroup:
    d.play(style.light_trace(mob, d.theme, color, run_time=d.t(run_time)))
    glow = _glow(d, mob, color)
    if len(glow):
        glow.save_state()
        glow.set_opacity(0)
        d.scene.add(glow)
        d.scene.bring_to_front(mob)
        d.play(Restore(glow), run_time=0.4)
    return VGroup(glow, mob)


def _math(d: Any, tex: str, color: str, height: float = 0.55) -> VGroup:
    eq, _ = build_equation(tex, color, [], d.theme.accent, scale=1.0)
    return eq.scale(height / max(eq.height, 1e-6)) if eq.height > height else eq


def _header(d: Any, box: _Box, mob: Any) -> Any:
    return _fit_into(mob, d.max_w, box.head - 0.15, box.header)


def _y_bounds(values: list[float], include_zero: bool = False, pad: float = 0.12) -> list[float]:
    values = [v for v in values if v is not None]
    if include_zero:
        values.append(0.0)
    lo, hi = min(values), max(values)
    if hi - lo < 1e-9:
        return [lo - 1.0, hi + 1.0]
    margin = (hi - lo) * pad
    return [lo - (margin if lo < 0 or not include_zero else 0.0), hi + margin]


def _clash(a: Any, b: Any, pad: float = 0.06) -> bool:
    """Do the bounding boxes of ``a`` and ``b`` overlap (with a small gap)?"""
    return not (
        a.get_right()[0] + pad <= b.get_left()[0] or b.get_right()[0] + pad <= a.get_left()[0]
        or a.get_top()[1] + pad <= b.get_bottom()[1] or b.get_top()[1] + pad <= a.get_bottom()[1]
    )


CORNERS = (UP + LEFT, DOWN + RIGHT, UP + RIGHT, DOWN + LEFT, LEFT, RIGHT, UP, DOWN)
# tops of the x tick numbers lie this far under the x axis (_frame: 0.12 below, the origin 0 0.08)
X_NUMBER_TOP = (0.05, 0.15)
# _place cost of a candidate spot; a label never enters the keep-out strip while another spot
# stays out, overlapping a label/tick/name is worse than leaving the plot by up to ten units, and
# covering curve points is the mildest fault (counted per point)
KEEP_OUT_COST = 1e6  # the keep-out strip (x tick numbers), once
CLASH_COST = 10000  # each mobject of ``avoid`` it overlaps
OUTSIDE_COST = 1000  # per scene unit it pokes out of the plot box
COVERED_COST = 1  # per curve or axis point under it


def _x_tick_band(scenery: VGroup, plane: _Plane) -> np.ndarray | None:
    """(left, bottom, right, top) of the strip holding the x tick numbers, across the plot;
    None when the x axis shows no numbers."""
    y = plane.p(plane.ax, plane.ay)[1]
    near, far = X_NUMBER_TOP
    ticks = [t for t in scenery.get_family() if isinstance(t, Text) and y - far < t.get_top()[1] < y - near]
    if not ticks:
        return None
    return np.array([min(plane.p(plane.x0, 0)[0], *[t.get_left()[0] for t in ticks]),
                     min(t.get_bottom()[1] for t in ticks),
                     max(plane.p(plane.x1, 0)[0], *[t.get_right()[0] for t in ticks]),
                     max(t.get_top()[1] for t in ticks)])


def _place(label: Any, anchors: list[np.ndarray], box: _Box, avoid: list[Any],
           paths: list[np.ndarray], directions: tuple = CORNERS, keep_out: np.ndarray | None = None) -> Any:
    """Put ``label`` next to the first anchor/direction that stays in the box, clears every
    mobject in ``avoid`` and covers no point of ``paths`` (curves, axes); else the least bad.
    ``keep_out`` (left, bottom, right, top) is never entered while any candidate stays out."""
    left, right = box.center[0] - box.width / 2 - 0.7, box.center[0] + box.width / 2
    bottom, top = box.center[1] - box.height / 2 - 0.45, box.center[1] + box.height / 2
    points = np.vstack(paths) if paths else np.zeros((0, 3))
    best: tuple[float, np.ndarray] | None = None
    for anchor in anchors:
        for direction in directions:
            label.next_to(anchor, direction, buff=0.15)
            lo, hi = label.get_corner(DOWN + LEFT), label.get_corner(UP + RIGHT)
            outside = max(0.0, left - lo[0], hi[0] - right, bottom - lo[1], hi[1] - top)
            covered = np.count_nonzero(
                (points[:, 0] > lo[0] - 0.05) & (points[:, 0] < hi[0] + 0.05)
                & (points[:, 1] > lo[1] - 0.05) & (points[:, 1] < hi[1] + 0.05)
            )
            cost = (OUTSIDE_COST * outside + CLASH_COST * sum(_clash(label, m) for m in avoid)
                    + COVERED_COST * covered)
            if keep_out is not None and not (hi[0] <= keep_out[0] or keep_out[2] <= lo[0]
                                             or hi[1] <= keep_out[1] or keep_out[3] <= lo[1]):
                cost += KEEP_OUT_COST
            if cost == 0:
                return label
            if best is None or cost < best[0]:
                best = (cost, label.get_center())
    assert best is not None
    return label.move_to(best[1])


def _samples(mob: VMobject, count: int = 80) -> np.ndarray:
    """Points along ``mob`` (its anchors plus evenly spread samples, for straight lines)."""
    if not mob.has_points():
        return np.zeros((0, 3))
    return np.vstack([mob.points, [mob.point_from_proportion(t) for t in np.linspace(0, 1, count)]])


def _along(curve: VMobject) -> list[np.ndarray]:
    """Label anchors on a curve, from its end backwards."""
    return [curve.point_from_proportion(t) for t in np.linspace(0.97, 0.1, 12)]


def _mirrored(mob: VMobject, origin: np.ndarray) -> VMobject:
    """Reflection of ``mob`` across the 45° line through ``origin`` (y = x on equal axes)."""
    return mob.copy().apply_function(lambda p: origin + np.array([p[1] - origin[1], p[0] - origin[0], 0.0]))


# -- axes ----------------------------------------------------------------------------------
@handler("axes")
def axes(
    d: Any,
    curves: list[str],
    labels: list[str],
    points: list[list[float]],
    guides: bool,
    grid: bool,
    quadrants: bool,
    mirror: bool,
    inverse_label: str | None,
    x_range: list[float],
    y_range: list[float] | None,
    x_label: str | None,
    y_label: str | None,
    caption: str | None,
) -> None:
    d.clear_stage()
    theme = d.theme
    xr, yr = axes_window({"x_range": x_range, "y_range": y_range, "curves": curves,
                          "points": points, "mirror": mirror})
    box, cap = _layout(d, caption)
    plane = _Plane(xr, yr, box, equal=mirror or not curves)
    scenery, lines = _frame(d, plane, grid, x_name=x_label or "x", y_name=y_label or "y")
    _enter_frame(d, scenery, lines)
    stage = VGroup(scenery, lines)

    numerals = VGroup()
    if quadrants and plane.ax == 0.0 and plane.ay == 0.0:
        for numeral, (qx, qy) in zip(("I", "II", "III", "IV"), ((1, 1), (-1, 1), (-1, -1), (1, -1))):
            x = (plane.x1 if qx > 0 else plane.x0) / 2
            y = (plane.y1 if qy > 0 else plane.y0) / 2
            numerals.add(d.text(numeral, 34, theme.muted, width=200).move_to(plane.p(x, y)).set_opacity(0.6))
        _show(d, numerals, 0.8, seed=2)
        stage.add(numerals)

    # Lay out every label first (points, curve names, y = x, the inverse) so none overlaps
    # another, a tick, an axis name or a curve; then animate them in story order.
    colors = _palette(theme, len(curves) + 1, distinct=True)
    drawn = [_curve(plane, _evaluator(fn), color=colors[i]) for i, fn in enumerate(curves)]
    lo, hi = plane.x0, plane.x1
    diagonal = _dash(plane.p(lo, lo), plane.p(hi, hi), theme.muted) if mirror else None
    image = _mirrored(drawn[0], plane.p(lo, lo)).set_stroke(colors[len(curves)]) if mirror else None
    paths = [_samples(m) for m in (*drawn, diagonal, image, *lines) if m is not None]
    if guides:
        paths += [_samples(Line(plane.p(x, y), end)) for x, y in points
                  for end in (plane.p(x, plane.ay), plane.p(plane.ax, y))]
    avoid = [m for m in scenery.get_family() if isinstance(m, Text)] + list(scenery[-2:]) + list(numerals)
    band = _x_tick_band(scenery, plane)  # curve names never sit on the x axis numbers

    tags = []
    for x, y in points:
        at = plane.p(x, y)
        dot = style.glow_dot(theme.accent, radius=0.07).move_to(at)
        away = (RIGHT if x >= plane.ax else LEFT) + (UP if y >= plane.ay else DOWN)
        label = d.text(f"({fmt(x)}, {fmt(y)})", 24, theme.text, width=200)
        _place(label, [at], box, avoid, paths, (away, *[c for c in CORNERS if not np.array_equal(c, away)]))
        avoid += [dot[1], label]
        tags.append(VGroup(dot, label))
    curve_names = [_math(d, labels[i], colors[i], 0.45) for i in range(len(drawn) if labels else 0)]
    # a curve that never rises a name's height above the x axis numbers has no room for its name
    # beside it: those names stand in a column at the right end, first curve lowest, as low as
    # no curve passes; where curves cross the right end it slides left until free (L14, L16 c).
    # The other names are placed around that column; one that finds no spot beside its curve
    # free of the other curves has no room either and joins the column (L16 c).
    flat = [i for i, graph in enumerate(drawn[:len(curve_names)]) if band is not None and graph.has_points()
            and graph.get_top()[1] < band[3] + curve_names[i].height + 0.15]
    around = avoid
    while True:
        avoid = list(around)
        if flat:
            stack = VGroup(*[curve_names[i] for i in flat]).arrange(UP, aligned_edge=RIGHT, buff=0.1)
            # next_to(UP + LEFT) keeps 0.15 off the anchor; 1e-6 inside so rounding never counts as outside
            end = plane.p(plane.x1, plane.ay) + RIGHT * (0.15 - 1e-6)
            _place(stack, [end + LEFT * dx + UP * h for dx in np.arange(0.0, box.width - stack.width, 0.05)
                           for h in np.arange(0.0, box.height, 0.05)], box, avoid, paths, (UP + LEFT,),
                   keep_out=band)
            avoid += [curve_names[i] for i in flat]
        stuck = []
        for i, graph in enumerate(drawn[:len(curve_names)]):
            if i not in flat:
                _place(curve_names[i], _along(graph), box, avoid, paths, keep_out=band)
                avoid.append(curve_names[i])
                # another curve runs through it: its points inside span a tenth of the name or more
                a, b = curve_names[i].get_corner(DOWN + LEFT), curve_names[i].get_corner(UP + RIGHT)
                for j, p in enumerate(paths[:len(drawn)]):
                    inside = p[(p[:, 0] > a[0]) & (p[:, 0] < b[0]) & (p[:, 1] > a[1]) & (p[:, 1] < b[1]), 0]
                    if j != i and len(inside) and np.ptp(inside) >= 0.1 * curve_names[i].width:
                        stuck.append(i)
                        break
        if not stuck or band is None:
            break
        flat = sorted(flat + stuck)
    if mirror:
        diagonal_name = _place(_math(d, "y = x", theme.muted, 0.4), _along(diagonal), box, avoid, paths,
                               keep_out=band)
        avoid.append(diagonal_name)
        if inverse_label:
            inverse = _place(_math(d, inverse_label, colors[len(curves)], 0.45), _along(image), box, avoid,
                             paths, keep_out=band)

    for i, graph in enumerate(drawn):
        stage.add(_trace(d, graph, colors[i]))
        if curve_names:
            _show(d, curve_names[i], 0.6, seed=i)
            stage.add(curve_names[i])

    if mirror:
        d.play(style.light_trace(diagonal, theme, theme.muted, run_time=d.t(1.0)))
        _show(d, diagonal_name, 0.5)
        stage.add(diagonal, diagonal_name)
        color = colors[len(curves)]
        image = drawn[0].copy().set_stroke(color)
        axis = (plane.p(hi, hi) - plane.p(lo, lo)) / np.linalg.norm(plane.p(hi, hi) - plane.p(lo, lo))
        d.scene.add(image)
        d.play(Rotate(image, angle=PI, axis=axis, about_point=plane.p(lo, lo), rate_func=style.snap),
               run_time=1.6)
        glow = _glow(d, image, color)
        d.scene.add(glow)
        d.scene.bring_to_front(image)
        stage.add(glow, image)
        if inverse_label:
            _show(d, inverse, 0.6)
            stage.add(inverse)

    for i, (x, y) in enumerate(points):
        at = plane.p(x, y)
        group = VGroup()
        if guides:
            for end in (plane.p(x, plane.ay), plane.p(plane.ax, y)):
                if np.linalg.norm(end - at) > 0.05:
                    guide = _dash(at, end, theme.accent)
                    d.play(style.light_trace(guide, theme, theme.accent, run_time=d.t(0.5)))
                    group.add(guide)
        tag = tags[i]
        _show(d, tag, 0.6, seed=i)
        group.add(tag)
        stage.add(group)
        d.scene.wait(d.t(0.5))

    stage.add(_enter_caption(d, cap))
    d.stage = stage
    d.scene.wait(d.t(0.8 + (reading_time(caption) if caption else 0.0)))


# -- axes_sweep ------------------------------------------------------------------------------
def _turning_point(f: Callable[[float], float | None], lo: float, hi: float) -> tuple[float, float] | None:
    xs = [lo + (hi - lo) * i / SAMPLES for i in range(SAMPLES + 1)]
    ys = [f(x) for x in xs]
    for i in range(1, SAMPLES):
        a, b, c = ys[i - 1], ys[i], ys[i + 1]
        if None in (a, b, c):
            continue
        if (b - a) * (c - b) < 0 or (b - a) * (c - b) == 0 and b != a:
            return xs[i], b
    return None


@handler("axes_sweep")
def axes_sweep(
    d: Any,
    fn: str,
    start: dict[str, float],
    steps: list[dict[str, float]],
    tex: str | None,
    marker: str,
    x_range: list[float],
    y_range: list[float] | None,
    caption: str | None,
) -> None:
    d.clear_stage()
    theme = d.theme
    yr = y_range or x_range
    box, cap = _layout(d, caption, header=bool(tex))
    plane = _Plane(x_range, yr, box)
    scenery, lines = _frame(d, plane)
    _enter_frame(d, scenery, lines)
    frames = sweep_frames(start, steps)
    color = theme.primary

    def curve_at(values: dict[str, float]) -> VMobject | None:
        try:
            f = _evaluator(bind(fn, values))
        except ExpressionError:
            return None
        return _curve(plane, f, color=color)

    graph = curve_at(frames[0])
    traced = _trace(d, graph, color, run_time=1.4)
    glow = traced[0]

    formula = VGroup()
    if tex:
        formula = _header(d, box, _math(d, live_tex(tex, frames[0]), theme.math, 0.6))
        _show(d, formula, 0.8)
    height = formula.height if tex else 0.0

    span = x_range[1] - x_range[0]
    run_dx = 1.0 if span <= 20 else _nice_step(span)
    x0 = 0.0 if x_range[0] <= 0 <= x_range[1] - run_dx else x_range[0] + span * 0.2

    def slope_marker(values: dict[str, float]) -> VGroup:
        f = _evaluator(bind(fn, values))
        ya, yb = f(x0), f(x0 + run_dx)
        if ya is None or yb is None:
            return VGroup()
        ya_c, yb_c = plane.clamp_y(ya), plane.clamp_y(yb)
        run_line = Line(plane.p(x0, ya_c), plane.p(x0 + run_dx, ya_c)).set_stroke(theme.secondary, width=3)
        rise_line = Line(plane.p(x0 + run_dx, ya_c), plane.p(x0 + run_dx, yb_c)).set_stroke(theme.accent, width=3)
        run_tag = d.text(f"run = {fmt(run_dx)}", TICK_SIZE, theme.secondary, width=200)
        run_tag.next_to(run_line, DOWN if yb >= ya else UP, buff=0.08)
        rise_tag = d.text(f"rise = {fmt(round(yb - ya, 2))}", TICK_SIZE, theme.accent, width=200)
        rise_tag.next_to(rise_line, RIGHT, buff=0.08)
        return VGroup(run_line, rise_line, run_tag, rise_tag)

    def vertex_marker(values: dict[str, float]) -> VGroup:
        f = _evaluator(bind(fn, values))
        point = _turning_point(f, *x_range)
        if point is None or not plane.y0 <= point[1] <= plane.y1:
            return VGroup()
        return VGroup(style.glow_dot(theme.accent, radius=0.08).move_to(plane.p(*point)))

    build_marker = {"slope": slope_marker, "vertex": vertex_marker}.get(marker)
    mark = build_marker(frames[0]) if build_marker else VGroup()
    if len(mark):
        _show(d, mark, 0.6)
    trail = VMobject().set_stroke(theme.accent, width=2.5, opacity=0.7)
    trail_points: list[np.ndarray] = []
    if marker == "vertex" and len(mark):
        trail_points.append(mark.get_center())

    live = VGroup(graph, glow, formula, mark, trail)
    d.scene.add(live)
    for a, b in zip(frames, frames[1:]):
        def update(_: Any, alpha: float, a: dict[str, float] = a, b: dict[str, float] = b) -> None:
            values = blend(a, b, alpha)
            new = curve_at(values)
            if new is None:
                return
            graph.become(new)
            _swap(glow, _glow(d, graph, color))
            if tex:
                text = _math(d, live_tex(tex, values), theme.math, 0.6)
                _swap(formula, _fit_into(text.scale(height / max(text.height, 1e-6)), d.max_w,
                                         box.head - 0.15, box.header))
            if build_marker:
                _swap(mark, build_marker(values))
                if marker == "vertex" and len(mark):
                    trail_points.append(mark.get_center())
                    if len(trail_points) >= 2:
                        trail.set_points_as_corners(trail_points)

        d.play(UpdateFromAlphaFunc(live, update, rate_func=rate_functions.ease_in_out_sine), run_time=2.4)
        d.scene.wait(d.t(0.6))

    d.stage = VGroup(scenery, lines, live, _enter_caption(d, cap))
    d.scene.wait(d.t(0.6 + (reading_time(caption) if caption else 0.0)))


# -- axes_tangent ---------------------------------------------------------------------------
@handler("axes_tangent")
def axes_tangent(
    d: Any,
    fn: str,
    at: float,
    h: float,
    x_range: list[float],
    y_range: list[float] | None,
    caption: str | None,
) -> None:
    d.clear_stage()
    theme = d.theme
    f = _evaluator(fn)
    xs = [x_range[0] + (x_range[1] - x_range[0]) * i / 200 for i in range(201)]
    yr = y_range or _y_bounds([f(x) for x in xs])
    box, cap = _layout(d, caption, header=True)
    plane = _Plane(x_range, yr, box)
    scenery, lines = _frame(d, plane)
    _enter_frame(d, scenery, lines)
    graph = _trace(d, _curve(plane, f, color=theme.primary), theme.primary)

    y0 = f(at)
    p_dot = style.glow_dot(theme.accent, radius=0.08).move_to(plane.p(at, plane.clamp_y(y0)))
    _show(d, p_dot, 0.5)

    def secant(width: float) -> VGroup:
        m = slope(fn, at, width)
        line = _curve(plane, lambda x: y0 + m * (x - at), color=theme.secondary, width=3.5)
        q = plane.p(at + width, plane.clamp_y(f(at + width)))
        q_dot = style.glow_dot(theme.secondary, radius=0.07).move_to(q)
        corner = plane.p(at + width, plane.clamp_y(y0))
        run = _dash(plane.p(at, plane.clamp_y(y0)), corner, theme.muted)
        rise = _dash(corner, q, theme.muted)
        h_tag = _math(d, "h", theme.muted, 0.3).next_to(run, DOWN, buff=0.08)
        return VGroup(line, run, rise, q_dot, h_tag)

    def readout(width: float) -> VGroup:
        m = slope(fn, at, width)
        return _header(d, box, _math(d, f"h = {width:.3f} \\qquad m_{{sec}} = {m:.3f}", theme.math, 0.5))

    sec = secant(h)
    d.play(style.light_trace(sec[0], theme, theme.secondary, run_time=d.t(0.9)))
    _show(d, VGroup(*sec[1:]), 0.6)
    info = readout(h)
    _show(d, info, 0.6)
    live = VGroup(sec, info)

    def shrink(_: Any, alpha: float) -> None:
        width = h * 10 ** (-3 * alpha)
        _swap(sec, secant(width))
        _swap(info, readout(width))

    d.play(UpdateFromAlphaFunc(live, shrink, rate_func=rate_functions.ease_in_out_sine), run_time=3.2)
    d.scene.wait(d.t(0.4))

    slope_at = derivative(fn, at)
    tangent = _curve(plane, lambda x: y0 + slope_at * (x - at), color=theme.accent, width=4)
    d.play(style.light_trace(tangent, theme, theme.accent, run_time=d.t(1.0)), style.dissolve(sec, run_time=0.8))
    d.scene.remove(*sec.get_family())
    result = _header(d, box, _math(d, f"f'({fmt(at)}) = {fmt(round(slope_at, 4))}", theme.accent, 0.6))
    d.play(ReplacementTransform(info, result, rate_func=style.snap), run_time=0.8)
    glow = _glow(d, tangent, theme.accent)
    d.scene.add(glow)
    d.scene.bring_to_front(tangent, p_dot)
    d.stage = VGroup(scenery, lines, graph, glow, tangent, p_dot, result, _enter_caption(d, cap))
    d.scene.wait(d.t(0.8 + (reading_time(caption) if caption else 0.0)))


# -- axes_area -----------------------------------------------------------------------------
def _rectangles(d: Any, plane: _Plane, rects: list[tuple[float, float, float]]) -> VGroup:
    theme = d.theme
    group = VGroup()
    count = len(rects)
    for i, (x, w, h) in enumerate(rects):
        top = plane.clamp_y(h)
        corner_a, corner_b = plane.p(x, plane.clamp_y(0.0)), plane.p(x + w, top)
        width = max(abs(corner_b[0] - corner_a[0]), 1e-3)
        height = max(abs(corner_b[1] - corner_a[1]), 1e-3)
        tint = interpolate_color(ManimColor(theme.primary), ManimColor(theme.secondary), i / max(count - 1, 1))
        rect = Rectangle(width=width, height=height).move_to((corner_a + corner_b) / 2)
        rect.set_fill(tint, opacity=0.45).set_stroke(theme.accent, width=1.2 if count > 16 else 2, opacity=0.8)
        group.add(rect)
    return group


@handler("axes_area")
def axes_area(
    d: Any,
    fn: str,
    interval: list[float],
    n: list[int],
    rule: str,
    x_range: list[float] | None,
    y_range: list[float] | None,
    caption: str | None,
) -> None:
    d.clear_stage()
    theme = d.theme
    a, b = interval
    window = area_window({"interval": interval, "x_range": x_range})
    f = _evaluator(fn)
    xs = [window[0] + (window[1] - window[0]) * i / 200 for i in range(201)]
    yr = y_range or _y_bounds([f(x) for x in xs], include_zero=True)
    box, cap = _layout(d, caption, header=TALL_HEADER)
    plane = _Plane(window, yr, box)
    scenery, lines = _frame(d, plane)
    _enter_frame(d, scenery, lines)
    graph = _trace(d, _curve(plane, f, color=theme.text, width=3.5), theme.text)

    exact = integral(fn, a, b)
    current: VGroup | None = None
    info: Any = None
    for i, count in enumerate(n):
        rects, total = riemann(fn, a, b, count, rule)
        bars = _rectangles(d, plane, rects)
        text = _header(d, box, _math(d, f"n = {count} \\qquad S_{{{count}}} \\approx {total:.3f}", theme.math, 0.5))
        if current is None:
            _show(d, bars, 1.0, seed=i)
            _show(d, text, 0.6)
        else:
            d.play(Transform(current, bars, rate_func=style.snap),
                   ReplacementTransform(info, text, rate_func=style.snap), run_time=1.1)
            d.scene.remove(*current.get_family())
            d.scene.add(bars)
        d.scene.bring_to_front(graph)
        current, info = bars, text
        d.scene.wait(d.t(0.9))

    region = Polygon(
        plane.p(a, plane.clamp_y(0.0)),
        *[plane.p(a + (b - a) * k / 120, plane.clamp_y(f(a + (b - a) * k / 120) or 0.0)) for k in range(121)],
        plane.p(b, plane.clamp_y(0.0)),
    ).set_fill(theme.accent, opacity=0.4).set_stroke(width=0)
    result = _header(d, box, _math(d, f"\\int_{{{fmt(a)}}}^{{{fmt(b)}}} f(x)\\,dx = {fmt(round(exact, 4))}",
                                   theme.accent, box.head - 0.15))
    region.save_state()
    region.set_opacity(0)
    d.scene.add(region)
    d.play(Restore(region), style.dissolve(current, run_time=0.9),
           ReplacementTransform(info, result, rate_func=style.snap), run_time=0.9)
    d.scene.remove(*current.get_family())
    d.scene.bring_to_front(graph)
    d.stage = VGroup(scenery, lines, region, graph, result, _enter_caption(d, cap))
    d.scene.wait(d.t(0.8 + (reading_time(caption) if caption else 0.0)))


# -- axes_series -----------------------------------------------------------------------------
@handler("axes_series")
def axes_series(
    d: Any,
    terms: list[str],
    labels: list[str],
    target: str | None,
    show_terms: bool,
    x_range: list[float],
    y_range: list[float] | None,
    caption: str | None,
) -> None:
    d.clear_stage()
    theme = d.theme
    parts = [_evaluator(t) for t in terms]

    def partial(k: int) -> Callable[[float], float | None]:
        def total(x: float) -> float | None:
            values = [g(x) for g in parts[:k]]
            return None if None in values else sum(values)

        return total

    goal = _evaluator(target) if target else None
    xs = [x_range[0] + (x_range[1] - x_range[0]) * i / 200 for i in range(201)]
    if y_range:
        yr = y_range
    else:
        lo, hi = _y_bounds([(goal or partial(len(terms)))(x) for x in xs], pad=0.0)
        margin = max((hi - lo) * 0.25, 0.5)
        yr = [lo - margin, hi + margin]
    box, cap = _layout(d, caption, header=bool(labels))
    plane = _Plane(x_range, yr, box)
    scenery, lines = _frame(d, plane)
    _enter_frame(d, scenery, lines)
    stage = VGroup(scenery, lines)

    if goal is not None:
        aim = _curve(plane, goal, color=theme.muted, width=3)
        aim = _dashed(aim, theme.muted)
        d.play(style.light_trace(aim, theme, theme.muted, run_time=d.t(1.2)))
        stage.add(aim)

    colors = _palette(theme, len(terms))
    formula = VGroup()
    pieces: list[Any] = []
    if labels:  # one glyph scale for every term, as large as the header band allows
        for k, (piece, color) in enumerate(zip(labels, colors)):
            if k and not piece.lstrip().startswith(("-", "+")):
                piece = "+ " + piece
            pieces.append(build_equation(piece, color, [], theme.accent, scale=1.0)[0])
        glyphs = min(SERIES_SCALE, (box.head - 0.15) / max(max(p.height for p in pieces), 1e-6))
        for p in pieces:
            p.scale(glyphs)
    total_curve: VMobject | None = None
    total_glow = VGroup()
    for k, color in enumerate(colors, 1):
        if labels:
            row = _series_row(d, box, pieces[:k], glyphs)
            if len(formula):
                d.play(Transform(formula, row, rate_func=style.snap), run_time=0.7)
            else:
                formula = row
                _show(d, formula, 0.7)
        new_total = _curve(plane, partial(k), color=color, width=4)
        if show_terms:
            term = _curve(plane, parts[k - 1], color=color, width=2.5).set_stroke(opacity=0.7)
            d.play(style.light_trace(term, theme, color, run_time=d.t(0.9)))
            d.scene.wait(d.t(0.3))
        if total_curve is None:
            if show_terms:
                d.play(ReplacementTransform(term, new_total, rate_func=style.snap), run_time=1.0)
            else:
                d.play(style.light_trace(new_total, theme, color, run_time=d.t(1.2)))
            total_curve = new_total
        else:
            anims = [Transform(total_curve, new_total, rate_func=style.snap)]
            if show_terms:
                anims.append(style.dissolve(term, run_time=0.9))
            d.play(*anims, run_time=1.1)
            if show_terms:
                d.scene.remove(*term.get_family())
        d.scene.remove(*total_glow.get_family())
        total_glow = _glow(d, total_curve, color)
        d.scene.add(total_glow)
        d.scene.bring_to_front(total_curve)
        d.scene.wait(d.t(0.6))

    stage.add(formula, total_glow, total_curve, _enter_caption(d, cap))
    d.stage = stage
    d.scene.wait(d.t(0.6 + (reading_time(caption) if caption else 0.0)))


def _series_row(d: Any, box: _Box, pieces: list[Any], glyphs: float) -> VGroup:
    """The first ``len(pieces)`` terms side by side; when they do not fit the header, the
    oldest ones fold into a leading ⋯ so the newest terms keep their size."""
    budget = d.max_w * 0.9
    shown = list(pieces)
    while True:
        parts = [p.copy() for p in shown]
        if len(shown) < len(pieces):
            dots = build_equation(r"\cdots", d.theme.muted, [], d.theme.accent, scale=1.0)[0]
            parts.insert(0, dots.scale(glyphs))
        row = VGroup(*parts).arrange(RIGHT, buff=0.14)
        if row.width <= budget or len(shown) == 1:
            return _fit_into(row, budget, box.head - 0.15, box.header)
        shown = shown[1:]


def _dashed(mob: VMobject, color: str) -> VMobject:
    """A dashed copy of ``mob`` as one path (light_trace needs a single VMobject)."""
    from manim import DashedVMobject

    if mob.get_stroke_opacity() == 0:
        return mob
    dashed = DashedVMobject(mob, num_dashes=60, dashed_ratio=0.55)
    return _single_path(dashed).set_stroke(color, width=3, opacity=0.8)


# -- axes_dist -------------------------------------------------------------------------------
FORMULAS = {
    # exp(...) keeps the exponent at fraction size instead of a script-size nested fraction
    "normal": r"f(x) = \frac{1}{\sigma\sqrt{2\pi}}\,\exp\left(-\frac{(x-\mu)^2}{2\sigma^2}\right)",
    "binomial": r"P(X=k) = \binom{n}{k}\ p^k (1-p)^{n-k}",
    "poisson": r"P(X=k) = \frac{\lambda^k e^{-\lambda}}{k!}",
}


@handler("axes_dist")
def axes_dist(
    d: Any,
    kind: str,
    mean: float,
    sd: float,
    n: int,
    p: float,
    rate: float,
    shade: list[float],
    formula: bool,
    caption: str | None,
) -> None:
    d.clear_stage()
    theme = d.theme
    box, cap = _layout(d, caption, header=TALL_HEADER if formula else False, legend=bool(shade))
    stage = VGroup()
    if kind == "normal":
        xr = [mean - 4 * sd, mean + 4 * sd]
        yr = [0.0, normal_pdf(mean, mean, sd) * 1.18]
    else:
        values = pmf(kind, n, p, rate)
        xr = [-0.6, values[-1][0] + 0.6]
        yr = [0.0, max(v for _, v in values) * 1.18]
    plane = _Plane(xr, yr, box)
    scenery, lines = _frame(d, plane, grid=False, names=False)
    _enter_frame(d, scenery, lines)
    stage.add(scenery, lines)

    if formula:
        head = _math(d, FORMULAS[kind], theme.math, box.head - 0.15)
        params = {"normal": f"\\mu = {fmt(mean)},\\ \\sigma = {fmt(sd)}",
                  "binomial": f"n = {n},\\ p = {fmt(p)}",
                  "poisson": f"\\lambda = {fmt(rate)}"}[kind]
        tail = _math(d, params, theme.muted, 0.5)
        # side by side, or the parameters under the formula when that keeps it larger
        side = VGroup(head.copy(), tail.copy()).arrange(RIGHT, buff=0.5)
        under = VGroup(head, tail).arrange(DOWN, buff=0.12)
        fit = [min(1.0, d.max_w / g.width, (box.head - 0.15) / g.height) for g in (side, under)]
        head = _header(d, box, side if fit[0] >= fit[1] else under)
        _show(d, head, 0.9)
        stage.add(head)

    if kind == "normal":
        bell = _curve(plane, lambda x: normal_pdf(x, mean, sd), color=theme.primary)
        stage.add(_trace(d, bell, theme.primary))
        colors = _palette(theme, len(shade))
        regions = VGroup()
        legend = VGroup(*[
            d.text(f"±{fmt(k)}σ: {within(k) * 100:.1f}%", 24, colors[i], width=200)
            for i, k in enumerate(shade)
        ]).arrange(RIGHT, buff=0.5)
        if len(legend):
            _fit_into(legend, d.max_w, 0.45, np.array([d.stage_center[0], box.legend_y, 0.0]))
        for i, k in enumerate(shade):
            lo, hi = mean - k * sd, mean + k * sd
            region = Polygon(
                plane.p(lo, 0),
                *[plane.p(lo + (hi - lo) * j / 100, normal_pdf(lo + (hi - lo) * j / 100, mean, sd))
                  for j in range(101)],
                plane.p(hi, 0),
            ).set_fill(colors[i], opacity=0.5 - 0.1 * i).set_stroke(width=0)
            region.save_state()
            region.stretch(0.01, 0, about_point=plane.p(mean, 0)).set_opacity(0)
            d.scene.add(region)
            d.scene.bring_to_front(bell)
            d.play(Restore(region, rate_func=style.snap), run_time=1.0)
            regions.add_to_back(region)
            _show(d, legend[i], 0.6, seed=i)
            d.scene.wait(d.t(0.6))
        stage.add(regions, legend, bell)
    else:
        bars = VGroup()
        for k, prob in values:
            top = plane.p(k, prob)
            base = plane.p(k, 0)
            rect = Rectangle(width=max(plane.sx * 0.72, 0.02), height=max(top[1] - base[1], 1e-3))
            rect.move_to((top + base) / 2)
            rect.set_fill(theme.primary, opacity=0.55).set_stroke(theme.accent, width=1.5, opacity=0.8)
            bars.add(rect)
        _show(d, bars, 1.3)
        peak = max(range(len(values)), key=lambda i: values[i][1])
        ring, breathe = style.spotlight(bars[peak], theme)
        d.scene.add(ring)
        d.play(breathe)
        stage.add(bars, ring)

    stage.add(_enter_caption(d, cap))
    d.stage = stage
    d.scene.wait(d.t(1.0 + (reading_time(caption) if caption else 0.0)))


# -- axes_sampling ---------------------------------------------------------------------------
def _bars(plane: _Plane, counts: list[int], lo: float, width: float, color: str, edge: str) -> VGroup:
    group = VGroup()
    for i, c in enumerate(counts):
        base = plane.p(lo + (i + 0.5) * width, 0)
        top = plane.p(lo + (i + 0.5) * width, c)
        rect = Rectangle(width=max(width * plane.sx * 0.92, 0.01), height=max(top[1] - base[1], 1e-3))
        rect.move_to((top + base) / 2)
        rect.set_fill(color, opacity=0.6 if c else 0).set_stroke(edge, width=1.2, opacity=0.8 if c else 0)
        group.add(rect)
    return group


@handler("axes_sampling")
def axes_sampling(
    d: Any,
    population: str,
    n: int,
    samples: int,
    bins: int,
    seed: int,
    caption: str | None,
) -> None:
    d.clear_stage()
    theme = d.theme
    mu, sigma, (p_lo, p_hi) = POPULATION_STATS[population]
    drawn = draw_samples(population, n, samples, seed)
    means = [sum(s) / n for s in drawn]
    se = sigma / math.sqrt(n)
    lo, hi = max(p_lo, mu - 4 * se), min(p_hi, mu + 4 * se)
    width = (hi - lo) / bins
    final = histogram(means, bins, lo, hi)

    box, cap = _layout(d, caption, header=True)
    wide = box.width > box.height * 1.6
    if wide:  # population on the left, means on the right
        w = (box.width - 0.8) / 2
        left = _Box(box.center + LEFT * (w / 2 + 0.4), w, box.height, box.header)
        right = _Box(box.center + RIGHT * (w / 2 + 0.4), w, box.height, box.header)
    else:  # population on top, means below
        h = (box.height - 0.9) / 2
        left = _Box(box.center + UP * (h / 2 + 0.45), box.width, h, box.header)
        right = _Box(box.center + DOWN * (h / 2 + 0.45), box.width, h, box.header)

    pool = [x for s in draw_samples(population, 1, 1500, seed + 1) for x in s]
    p_bins = 12
    p_counts = histogram(pool, p_bins, p_lo, p_hi)
    pop_top = max(p_counts) * ROOM
    pop_plane = _Plane([p_lo, p_hi], [0.0, pop_top], left)
    pop_scenery, pop_axes = _frame(d, pop_plane, grid=False, names=False)
    pop_bars = _bars(pop_plane, p_counts, p_lo, (p_hi - p_lo) / p_bins, theme.secondary, theme.secondary)
    pop_name = d.text("población", 26, theme.text, width=200)
    pop_name.next_to(pop_plane.p(p_hi, pop_top), DOWN + LEFT, buff=0.05)

    mean_top = max(final) * ROOM
    mean_plane = _Plane([lo, hi], [0.0, mean_top], right)
    mean_scenery, mean_axes = _frame(d, mean_plane, grid=False, names=False)
    mean_name = d.text(f"medias (n = {n})", 26, theme.text, width=200)
    mean_name.next_to(mean_plane.p(hi, mean_top), DOWN + LEFT, buff=0.05)

    _enter_frame(d, VGroup(pop_scenery, pop_bars, pop_name), pop_axes)
    _enter_frame(d, VGroup(mean_scenery, mean_name), mean_axes)

    counter = _header(d, box, d.text(f"0 / {samples}", 30, theme.text, width=200))
    _show(d, counter, 0.5)
    bars = _bars(mean_plane, [0] * bins, lo, width, theme.primary, theme.accent)
    d.scene.add(bars)
    done = 0
    batches = [1, 1, 1, 4, 13]
    while sum(batches) < samples:
        batches.append(min(samples - sum(batches), max(20, sum(batches))))
    batches[-1] -= sum(batches) - samples
    for b, size in enumerate(batches):
        if size <= 0:
            continue
        if b < 3:  # one sample in slow motion: its values light up, then its mean drops down
            dots = VGroup(*[
                style.glow_dot(theme.accent, radius=0.045).move_to(pop_plane.p(x, 0) + UP * 0.12)
                for x in drawn[done]
            ])
            _show(d, dots, 0.6, seed=b)
            m = means[done]
            target = mean_plane.p(min(max(m, lo), hi), 0)
            spark = style.glow_dot(theme.accent, radius=0.08).move_to(pop_plane.p(m, 0) + UP * 0.3)
            d.play(Transform(dots, spark.copy(), rate_func=style.snap), run_time=0.5)
            d.scene.remove(*dots.get_family())
            d.scene.add(spark)
            d.play(spark.animate(rate_func=rate_functions.ease_in_cubic).move_to(target), run_time=0.6)
            d.scene.remove(*spark.get_family())
        done += size
        counts = histogram(means[:done], bins, lo, hi)
        new_bars = _bars(mean_plane, counts, lo, width, theme.primary, theme.accent)
        new_counter = _header(d, box, d.text(f"{done} / {samples}", 30, theme.text, width=200))
        d.play(Transform(bars, new_bars, rate_func=style.snap), Transform(counter, new_counter), run_time=0.5)

    bell = _curve(mean_plane, lambda x: samples * width * normal_pdf(x, mu, se), color=theme.accent, width=4)
    traced = _trace(d, bell, theme.accent, run_time=1.4)
    note = _header(d, box, _math(d, f"\\bar{{x}} \\sim N(\\mu,\\ \\sigma/\\sqrt{{{n}}})", theme.accent, 0.55))
    d.play(ReplacementTransform(counter, note, rate_func=style.snap), run_time=0.7)
    d.stage = VGroup(pop_scenery, pop_axes, pop_bars, pop_name, mean_scenery, mean_axes, mean_name,
                     bars, traced, note, _enter_caption(d, cap))
    d.scene.wait(d.t(1.0 + (reading_time(caption) if caption else 0.0)))
