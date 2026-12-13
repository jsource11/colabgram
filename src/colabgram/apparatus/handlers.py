"""Render handlers of the apparatus engine (see colabgram.handlers).

Same recipe as the motion engine: the spec gives every point in design units; the handler
lays out the whole diagram (its parts at their start, an invisible box around where moving
parts go, the readout and the caption) and fits it once with its glass card inside the stage
band (``_card`` returns the design -> screen map). Rays and wires are drawn by the light pen,
then whatever moves is played on one ``UpdateFromAlphaFunc``. Labels are short (a name, a
math symbol) and placed beside, never on, the lines; the numbers go to a readout line.

Colors come from the theme: light rays and the effort ``accent``, angle arcs, water and the
current arrow ``primary``, loads, ramps, the narrow section and the resistor ``secondary``,
mirrors, ground and wires ``text``.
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
    Arc,
    Arrow,
    Circle,
    DashedLine,
    Dot,
    Line,
    Mobject,
    Polygon,
    Rectangle,
    ReplacementTransform,
    RoundedRectangle,
    Square,
    UpdateFromAlphaFunc,
    VGroup,
    VMobject,
    rate_functions,
)

from .. import style
from ..director import CARD_MARGIN, reading_time
from ..handlers import handler
from ..mathtext import build_equation
from .spec import (
    APERTURE,
    ARC_R,
    ARROW,
    BEAM,
    FOCAL,
    LOOP,
    MATH_LABELS,
    MIRROR_HALF,
    PIVOT_H,
    RAY,
    STRAND_GAP,
    circuit_labels,
    flow_speeds,
    fmt,
    focus_label_point,
    focus_rays,
    incline,
    label_points,
    lever,
    loop_point,
    machine_lines,
    mirror_x,
    ohm_line,
    pulley,
    reflect,
    reflect_line,
)

LABEL_SIZE = 30  # names (≈ 24 pt or more once fitted in landscape)
CAPTION_SIZE = 34
LABEL_SCALE = 0.55  # math labels (≈ 30 pt)
LINE_SCALE = 0.55  # readout lines
RAY_WIDTH = 6
HEAD = 0.14  # half length of a ray's arrowhead
FLOW_SECONDS = 2.4  # screen seconds each pressure / voltage step flows
DROPS = 16  # water drops / charges around the loop


def _p(x: float, y: float) -> np.ndarray:
    return np.array([float(x), float(y), 0.0])


# -- shared pieces ------------------------------------------------------------------------
def _mark(mob: Mobject, role: str | None = None, label: bool = False) -> Mobject:
    if role:
        mob.apparatus_role = role
    if label:
        mob.apparatus_label = True
    return mob


def _text(d: Any, value: str, color: str, width: int = 200) -> Mobject:
    return _mark(d.text(value, LABEL_SIZE, color, width=width), label=True)


def _math(d: Any, tex: str, color: str, scale: float = LABEL_SCALE) -> Mobject:
    eq, _ = build_equation(tex, color, [], d.theme.accent, scale=scale)
    return _mark(eq, label=True)


def _caption(d: Any, caption: str | None) -> Mobject | None:
    if not caption:
        return None
    return _mark(d.text(caption, CAPTION_SIZE, d.theme.muted if d.theme.glow else d.theme.text, width=48),
                 label=True)


def _readout(d: Any, texes: list[str]) -> VGroup:
    return VGroup(*(_math(d, t, d.theme.text, LINE_SCALE) for t in texes)).arrange(DOWN, buff=0.22,
                                                                                   aligned_edge=LEFT)


def _bounds(points: list) -> VMobject:
    """Invisible box around ``points``: room a moving part needs inside the card."""
    pts = np.array([[p[0], p[1]] for p in points], dtype=float)
    (x0, y0), (x1, y1) = pts.min(axis=0), pts.max(axis=0)
    box = VMobject().set_points_as_corners([[x0, y0, 0], [x1, y0, 0], [x1, y1, 0], [x0, y1, 0], [x0, y0, 0]])
    return box.set_stroke(width=0, opacity=0).set_fill(opacity=0)


def _card(d: Any, layout: Mobject) -> tuple[VGroup, Callable[[Any], np.ndarray], float]:
    """Fit ``layout`` (card margin included), open the glass card; return the card, the
    design -> screen map and the scale."""
    before = layout.get_center().copy()
    size = max(layout.width, layout.height, 1e-6)
    d.fit(layout, card=True, margin=CARD_MARGIN)
    scale = max(layout.width, layout.height) / size
    after = layout.get_center().copy()

    def to(p: Any) -> np.ndarray:
        return after + (np.array([p[0], p[1], 0.0]) - before) * scale

    card = style.glass_card(layout, d.theme, buff=CARD_MARGIN)
    opening = style.unfold(card)
    d.scene.add(card)
    d.play(opening, run_time=0.6)
    return card, to, scale


def _below(figure: Mobject, *parts: Mobject | None) -> VGroup:
    """Stack ``parts`` (readout, caption; None skipped) under ``figure``; return the layout."""
    layout = VGroup(figure)
    for part in parts:
        if part is not None:
            part.next_to(layout, DOWN, buff=0.4)
            layout.add(part)
    return layout


def _show(d: Any, *mobs: Mobject, run_time: float = 0.8, seed: int = 7) -> None:
    group = VGroup(*mobs)
    entrance = style.materialize(group, run_time=d.t(run_time), seed=seed)
    d.scene.add(group)
    d.play(entrance)


def _trace(d: Any, *paths: VMobject, color: str, run_time: float = 0.9) -> None:
    d.play(*[style.light_trace(p, d.theme, color, run_time=d.t(run_time)) for p in paths])


def _pulse(d: Any, at: np.ndarray, color: str, radius: float = 0.3) -> None:
    ring = Circle(radius=radius, stroke_width=4).set_stroke(color, opacity=0.9).move_to(at)
    d.scene.add(ring)
    d.play(ring.animate(rate_func=rate_functions.ease_out_cubic).scale(2.2).set_stroke(opacity=0), run_time=0.5)
    d.scene.remove(*ring.get_family())


def _finish(d: Any, shown: list[Mobject], caption: str | None, cap: Mobject | None, base: float = 0.8) -> None:
    if cap is not None:
        _show(d, cap, run_time=0.7, seed=3)
        shown.append(cap)
    d.stage = VGroup(*shown)
    d.scene.wait(d.t(base + (reading_time(caption) if caption else 0.0)))


def _head(a: Any, b: Any, color: str) -> Polygon:
    """Arrowhead halfway along the segment a -> b, pointing to b."""
    a, b = _p(*a[:2]), _p(*b[:2])
    u = (b - a) / max(float(np.linalg.norm(b - a)), 1e-9)
    n = _p(-u[1], u[0])
    mid = (a + b) / 2
    head = Polygon(mid + u * HEAD, mid - u * HEAD + n * HEAD * 0.8, mid - u * HEAD - n * HEAD * 0.8)
    return _mark(head.set_stroke(color, width=1).set_fill(color, opacity=1), "head")


def _ray(a: Any, b: Any, color: str, width: float = RAY_WIDTH) -> Line:
    return _mark(Line(_p(*a), _p(*b)).set_stroke(color, width=width, opacity=1), "ray")


def _hatch(d: Any, points: list, normal: Any, length: float = 0.25) -> VGroup:
    """Short slanted strokes from each point, toward ``normal`` (the back of a surface)."""
    n = _p(*normal)
    marks = [Line(_p(*p), _p(*p) + n * length + _p(-length * 0.6, 0) * (1 if n[1] else 0))
             for p in points]
    return _mark(VGroup(*marks).set_stroke(d.theme.text, width=2, opacity=0.45), "hatch")


def _bracket(d: Any, a: Any, b: Any) -> VGroup:
    """A dimension line from a to b with end ticks."""
    a, b = _p(*a[:2]), _p(*b[:2])
    u = (b - a) / max(float(np.linalg.norm(b - a)), 1e-9)
    n = _p(-u[1], u[0]) * 0.12
    group = VGroup(Line(a, b), Line(a - n, a + n), Line(b - n, b + n))
    return _mark(group.set_stroke(d.theme.text, width=2.5, opacity=0.8), "bracket")


def _effort_arrow(start: Any, end: Any, color: str) -> Arrow:
    arrow = Arrow(_p(*start[:2]), _p(*end[:2]), buff=0, stroke_width=6, max_tip_length_to_length_ratio=0.3,
                  max_stroke_width_to_length_ratio=20)
    return arrow.set_color(color)


# -- apparatus_reflect: the law of reflection -----------------------------------------------
@handler("apparatus_reflect")
def apparatus_reflect(d: Any, angle: float, arcs: bool, normal: str, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    ray = reflect(angle)
    mirror = _mark(Line(_p(-MIRROR_HALF, 0), _p(MIRROR_HALF, 0)).set_stroke(theme.text, width=6), "mirror")
    hatch = _hatch(d, [(x, 0.0) for x in np.arange(-MIRROR_HALF + 0.3, MIRROR_HALF, 0.4)], (0, -1))
    norm = _mark(DashedLine(_p(0, 0), _p(0, RAY), dash_length=0.14).set_stroke(theme.text, width=3, opacity=0.7),
                 "normal")
    name = _text(d, normal, theme.text)
    name.move_to(_p(0, RAY + 0.2 + name.height / 2))
    incoming = _ray(ray["start"], ray["hit"], theme.accent)
    outgoing = _ray(ray["hit"], ray["end"], theme.accent)
    heads = [_head(ray["start"], ray["hit"], theme.accent), _head(ray["hit"], ray["end"], theme.accent)]
    angles: list[Mobject] = []
    law = None
    if arcs:
        a = math.radians(angle)
        arc_i = _mark(Arc(radius=ARC_R, start_angle=PI / 2, angle=a), "arc")
        arc_r = _mark(Arc(radius=ARC_R, start_angle=PI / 2 - a, angle=a), "arc")
        for arc in (arc_i, arc_r):
            arc.set_stroke(theme.primary, width=4, opacity=1)
        names = [_math(d, MATH_LABELS["incidence"], theme.primary), _math(d, MATH_LABELS["reflection"], theme.primary)]
        half = max(math.hypot(m.width, m.height) for m in names) / 2
        for label, point in zip(names, label_points(angle, half)):
            label.move_to(_p(*point))
        angles = [arc_i, arc_r, *names]
        law = _math(d, reflect_line(angle), theme.text, LINE_SCALE)
    figure = VGroup(mirror, hatch, norm, name, incoming, outgoing, *heads, *angles)
    cap = _caption(d, caption)
    card, to, scale = _card(d, _below(figure, law, cap))

    _show(d, mirror, hatch, run_time=0.7)
    _show(d, norm, name, run_time=0.6, seed=5)
    _trace(d, incoming, color=theme.accent, run_time=0.9)
    _pulse(d, to(ray["hit"]), theme.accent, radius=0.25 * scale)
    _trace(d, outgoing, color=theme.accent, run_time=0.9)
    _show(d, *heads, run_time=0.4, seed=2)
    shown: list[Mobject] = [card, mirror, hatch, norm, name, incoming, outgoing, *heads]
    if arcs:
        _trace(d, *angles[:2], color=theme.primary, run_time=0.6)
        _show(d, *angles[2:], run_time=0.6, seed=4)
        _show(d, law, run_time=0.7, seed=6)
        shown += [*angles, law]
    _finish(d, shown, caption, cap)


# -- apparatus_focus: a curved mirror brings parallel rays to its focus -----------------------
@handler("apparatus_focus")
def apparatus_focus(d: Any, rays: int, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    paths = focus_rays(rays)
    reach = APERTURE + 0.4
    ys = np.linspace(-reach, reach, 33)
    curve = VMobject().set_points_smoothly([_p(mirror_x(y), y) for y in ys])
    curve = _mark(curve.set_stroke(theme.text, width=6, opacity=1).set_fill(opacity=0), "mirror")
    hatch = _hatch(d, [(mirror_x(y) + 0.04, y) for y in np.arange(-reach + 0.15, reach, 0.4)], (1, 0))
    incoming = [_ray(p["start"], p["hit"], theme.accent, width=4) for p in paths]
    reflected = [_ray(p["hit"], p["focus"], theme.accent, width=4) for p in paths]
    for ray in reflected:
        ray.reflected = True
    heads = [_head(p["start"], p["hit"], theme.accent) for p in paths]
    focus = _mark(Dot(_p(-FOCAL, 0), radius=0.09).set_fill(theme.accent, opacity=1).set_stroke(width=0), "focus")
    name = _text(d, "F", theme.accent)
    name.move_to(_p(*focus_label_point()))
    figure = VGroup(curve, hatch, *incoming, *reflected, *heads, focus, name)
    cap = _caption(d, caption)
    card, to, scale = _card(d, _below(figure, cap))

    _show(d, curve, hatch, run_time=0.7)
    _trace(d, *incoming, color=theme.accent, run_time=1.0)
    _show(d, *heads, run_time=0.4, seed=2)
    _trace(d, *reflected, color=theme.accent, run_time=1.0)
    _pulse(d, focus.get_center(), theme.accent, radius=0.25 * scale)
    _show(d, focus, name, run_time=0.5, seed=4)
    _finish(d, [card, curve, hatch, *incoming, *heads, *reflected, focus, name], caption, cap)


# -- apparatus_machine: lever, pulley, inclined plane --------------------------------------
def _load_box(d: Any, load: float, min_width: float = 0.0) -> VGroup:
    weight = _text(d, f"{fmt(load)} N", d.theme.background)
    box = RoundedRectangle(corner_radius=0.08, width=max(weight.width + 0.4, min_width), height=0.8)
    box.set_fill(d.theme.secondary, opacity=1).set_stroke(d.theme.secondary, width=2, opacity=1)
    weight.move_to(box)
    return _mark(VGroup(box, weight), "load")


def _lever(d: Any, load: float, advantage: float) -> dict[str, Any]:
    theme = d.theme
    g = lever(advantage)
    a_l, a_e, tilt = g["load_arm"], g["effort_arm"], math.radians(g["tilt"])
    top = PIVOT_H + 0.14
    fulcrum = Polygon(_p(0, PIVOT_H), _p(-0.45, 0), _p(0.45, 0))
    fulcrum.set_fill(theme.secondary, opacity=0.35).set_stroke(theme.secondary, width=3, opacity=1)
    beam = Rectangle(width=BEAM, height=0.14).move_to(_p((a_e - a_l) / 2, PIVOT_H + 0.07))
    beam = _mark(beam.set_fill(theme.text, opacity=0.85).set_stroke(theme.text, width=2, opacity=1), "beam")
    box = _load_box(d, load)
    box.move_to(_p(-a_l, top + 0.4))
    arrow = _mark(_effort_arrow((a_e, top + 0.05 + ARROW), (a_e, top + 0.05), theme.accent), "effort")
    force = _math(d, "F", theme.accent)
    force.next_to(arrow, UP, buff=0.12)
    rise, drop = g["rise"], g["drop"]
    load_move = _p(a_l * (1 - math.cos(tilt)), rise)
    effort_move = _p(-a_e * (1 - math.cos(tilt)), -drop)
    hx = -a_l - box.width / 2 - 0.3
    h = _bracket(d, (hx, top), (hx, top + rise))
    h_name = _math(d, MATH_LABELS["height"], theme.text)
    h_name.next_to(h, LEFT, buff=0.15)
    dx = a_e + 0.45
    d_br = _bracket(d, (dx, PIVOT_H - drop), (dx, PIVOT_H))
    d_name = _math(d, MATH_LABELS["distance"], theme.text)
    d_name.next_to(d_br, RIGHT, buff=0.15)
    ground = Line(_p(hx - 0.8, 0), _p(dx + 0.8, 0)).set_stroke(theme.text, width=3)
    room = _bounds([(hx, top + rise + 0.9), (dx, top + ARROW + 0.6)])

    def place(alpha: float, to: Callable, scale: float, starts: dict) -> None:
        beam.become(beam.saved).rotate(-tilt * alpha, about_point=to((0, PIVOT_H)))
        box.move_to(starts["load"] + load_move * scale * alpha)
        VGroup(arrow, force).move_to(starts["effort"] + effort_move * scale * alpha)

    return {"static": [ground, fulcrum], "beam": [beam], "load": box, "effort": VGroup(arrow, force),
            "arrow": arrow, "brackets": [h, d_br], "names": [h_name, d_name], "room": room, "place": place,
            "parts": [box, arrow, force]}


def _pulley(d: Any, load: float, advantage: float) -> dict[str, Any]:
    theme = d.theme
    g = pulley(advantage)
    xs, xf, rise, pull, hand = g["strands"], g["free"], g["rise"], g["pull"], g["hand"]
    ropes = [*xs, xf]
    n = len(xs)
    ceil, block_y = 4.6, 4.1
    rope_top = block_y if n == 1 else block_y - 0.25
    if n == 1:
        top_block = VGroup(Circle(radius=STRAND_GAP / 2).move_to(_p((xs[0] + xf) / 2, block_y)))
    else:
        top_block = VGroup(RoundedRectangle(corner_radius=0.08, width=xf - xs[0] + 0.5, height=0.5)
                           .move_to(_p((xs[0] + xf) / 2, block_y)))
        top_block.add(*(Circle(radius=STRAND_GAP / 2 - 0.06).move_to(_p((ropes[k] + ropes[k + 1]) / 2, block_y))
                        for k in range(0, len(ropes) - 1, 2)))
    top_block.set_fill(theme.card, opacity=1).set_stroke(theme.secondary, width=3, opacity=1)
    center = (xs[0] + xf) / 2
    hanger = Line(_p(center, block_y + 0.25), _p(center, ceil)).set_stroke(theme.text, width=3)
    left, right = xs[0] - 1.4, xf + 1.6
    ceiling = Line(_p(left, ceil), _p(right, ceil)).set_stroke(theme.text, width=3)
    ceil_hatch = _hatch(d, [(x, ceil) for x in np.arange(left + 0.2, right, 0.4)], (0, 1))
    mid = sum(xs) / n
    box = _load_box(d, load, min_width=xs[-1] - xs[0] + 0.6)
    box.move_to(_p(mid, 0.6))
    hang = [box]
    attach = 1.0
    if n > 1:
        lower = RoundedRectangle(corner_radius=0.08, width=xs[-1] - xs[0] + 0.5, height=0.5).move_to(_p(mid, 1.35))
        lower.set_fill(theme.card, opacity=1).set_stroke(theme.secondary, width=3, opacity=1)
        hook = Line(_p(mid, 1.0), _p(mid, 1.1)).set_stroke(theme.text, width=3)
        hang += [hook, lower]
        attach = 1.6
    load_group = VGroup(*hang)
    strands = [Line(_p(x, rope_top), _p(x, attach)).set_stroke(theme.text, width=3) for x in xs]
    free = Line(_p(xf, rope_top), _p(xf, hand)).set_stroke(theme.text, width=3)
    for rope in (*strands, free):
        _mark(rope, "rope")
    grip = Dot(_p(xf, hand), radius=0.08).set_fill(theme.text, opacity=1).set_stroke(width=0)
    arrow = _mark(_effort_arrow((xf, hand), (xf, hand - ARROW), theme.accent), "effort")
    force = _math(d, "F", theme.accent)
    force.next_to(arrow, RIGHT, buff=0.12)
    effort = VGroup(grip, arrow, force)
    hx = box.get_left()[0] - 0.3
    h = _bracket(d, (hx, 0.2), (hx, 0.2 + rise))
    h_name = _math(d, MATH_LABELS["height"], theme.text)
    h_name.next_to(h, LEFT, buff=0.15)
    dx = xf + 0.4
    d_br = _bracket(d, (dx, hand - pull), (dx, hand))
    d_name = _math(d, MATH_LABELS["distance"], theme.text)
    d_name.next_to(d_br, RIGHT, buff=0.15)
    ground = Line(_p(left, 0), _p(right, 0)).set_stroke(theme.text, width=3)
    room = _bounds([(left, hand - pull - ARROW), (right, 1.6 + rise)])

    def place(alpha: float, to: Callable, scale: float, starts: dict) -> None:
        up = rise * alpha
        load_group.move_to(starts["hang"] + _p(0, up) * scale)
        for x, rope in zip(xs, strands):
            rope.put_start_and_end_on(to((x, rope_top)), to((x, attach + up)))
        free.put_start_and_end_on(to((xf, rope_top)), to((xf, hand - pull * alpha)))
        effort.move_to(starts["effort"] + _p(0, -pull * alpha) * scale)

    return {"static": [ground, ceiling, ceil_hatch, hanger, top_block], "beam": [],
            "load": box, "hang": load_group, "effort": effort, "arrow": arrow, "brackets": [h, d_br],
            "names": [h_name, d_name], "room": room, "place": place,
            "parts": [*hang, *strands, free, grip, arrow, force]}


def _incline(d: Any, load: float, advantage: float) -> dict[str, Any]:
    theme = d.theme
    g = incline(advantage)
    length, height, base, angle = g["length"], g["height"], g["base"], math.radians(g["angle"])
    u, n = _p(math.cos(angle), math.sin(angle)), _p(-math.sin(angle), math.cos(angle))
    ramp = Polygon(_p(0, 0), _p(base, 0), _p(base, height))
    ramp = _mark(ramp.set_fill(theme.secondary, opacity=0.2).set_stroke(theme.secondary, width=3, opacity=1), "ramp")
    side = 0.6
    s0, s1 = side / 2 + 0.1 + ARROW + 0.15, length - side / 2 - 0.05
    block = Square(side_length=side).rotate(angle)
    block = _mark(block.set_fill(theme.secondary, opacity=1).set_stroke(theme.secondary, width=2, opacity=1), "load")
    block.move_to(u * s0 + n * side / 2)
    tail = u * (s0 - side / 2 - 0.08 - ARROW) + n * side / 2
    arrow = _mark(_effort_arrow(tail, tail + u * ARROW, theme.accent), "effort")
    force = _math(d, "F", theme.accent)
    reach = (force.width * abs(n[0]) + force.height * abs(n[1])) / 2
    force.move_to(tail + u * ARROW / 2 + n * (0.22 + reach))
    hx = base + 0.3
    h = _bracket(d, (hx, 0), (hx, height))
    h_name = _math(d, MATH_LABELS["height"], theme.text)
    h_name.next_to(h, RIGHT, buff=0.15)
    off = side + 0.35
    d_br = _bracket(d, n * off, u * length + n * off)
    d_name = _math(d, MATH_LABELS["distance"], theme.text)
    reach = (d_name.width * abs(n[0]) + d_name.height * abs(n[1])) / 2
    d_name.move_to(u * length / 2 + n * (off + 0.15 + reach))
    ground = Line(_p(-0.8, 0), _p(base + 0.9, 0)).set_stroke(theme.text, width=3)
    room = _bounds([(-0.8, 0), (base + 0.9, height)])
    effort = VGroup(arrow, force)

    def place(alpha: float, to: Callable, scale: float, starts: dict) -> None:
        shift = u * (s1 - s0) * alpha * scale
        block.move_to(starts["load"] + shift)
        effort.move_to(starts["effort"] + shift)

    return {"static": [ground, ramp], "beam": [], "load": block, "effort": effort, "arrow": arrow,
            "brackets": [h, d_br], "names": [h_name, d_name], "room": room, "place": place,
            "parts": [block, arrow, force]}


MACHINES = {"lever": _lever, "pulley": _pulley, "incline": _incline}


def _beside_fits_bigger(d: Any, figure: Mobject, lines: Mobject, cap: Mobject | None) -> bool:
    """Is the diagram drawn bigger with its readout beside it than under it?"""
    room_w, room_h = d.max_w - 2 * CARD_MARGIN, d.max_h - 2 * CARD_MARGIN
    extra = cap.height + 0.4 if cap is not None else 0.0

    def fit(w: float, h: float) -> float:
        return min(room_w / w, room_h / h)

    beside = fit(figure.width + 0.6 + lines.width, max(figure.height, lines.height) + extra)
    below = fit(max(figure.width, lines.width), figure.height + 0.4 + lines.height + extra)
    return beside > below


@handler("apparatus_machine")
def apparatus_machine(d: Any, kind: str, load: float, advantage: float, lift: float, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    parts = MACHINES[kind](d, load, advantage)
    figure = VGroup(parts["room"], *parts["static"], *parts["beam"], *parts["parts"], *parts["brackets"],
                    *parts["names"])
    lines = _readout(d, machine_lines(load, advantage, lift))
    cap = _caption(d, caption)
    if _beside_fits_bigger(d, figure, lines, cap):
        lines.next_to(figure, RIGHT, buff=0.6)
        layout = _below(VGroup(figure, lines), cap)
    else:
        layout = _below(figure, lines, cap)
    card, to, scale = _card(d, layout)
    for mob in parts["beam"]:
        mob.saved = mob.copy()
    starts = {"load": parts["load"].get_center().copy(), "effort": parts["effort"].get_center().copy()}
    if "hang" in parts:
        starts["hang"] = parts["hang"].get_center().copy()
    parts["load"].start = starts["load"]
    parts["arrow"].start = parts["arrow"].get_center().copy()

    _show(d, *parts["static"], run_time=0.8)
    _show(d, *parts["beam"], *parts["parts"], run_time=0.8, seed=4)
    moving = VGroup(*parts["beam"], *parts["parts"])
    d.play(UpdateFromAlphaFunc(moving, lambda _, alpha: parts["place"](alpha, to, scale, starts),
                               rate_func=style.glide), run_time=2.2)
    _show(d, *parts["brackets"], *parts["names"], run_time=0.7, seed=5)
    _show(d, lines[0], run_time=0.7, seed=6)
    _show(d, lines[1], run_time=0.7, seed=8)
    shown = [card, *parts["static"], *parts["beam"], *parts["parts"], *parts["brackets"], *parts["names"],
             lines]
    _finish(d, shown, caption, cap, base=1.0)


# -- apparatus_pipe and apparatus_circuit: the same loop -----------------------------------------
def _loop_corners(theme_color: str, width: float, w: float, h: float, opacity: float = 1.0) -> VMobject:
    path = VMobject().set_points_as_corners([_p(-w / 2, 0), _p(-w / 2, h / 2), _p(w / 2, h / 2), _p(w / 2, -h / 2),
                                             _p(-w / 2, -h / 2), _p(-w / 2, 0)])
    return path.set_stroke(theme_color, width=width, opacity=opacity).set_fill(opacity=0)


def _drops(color: str) -> list[Dot]:
    return [_mark(Dot(_p(*loop_point(k / DROPS)), radius=0.07).set_fill(color, opacity=1).set_stroke(width=0), "charge")
            for k in range(DROPS)]


def _flow(d: Any, drops: list[Dot], to: Callable, phase: list[float], speed: float) -> None:
    """Drops run clockwise round the loop at ``speed`` laps per second for FLOW_SECONDS."""
    begin = phase[0]
    laps = speed * FLOW_SECONDS

    def move(_: Mobject, alpha: float) -> None:
        for k, drop in enumerate(drops):
            drop.move_to(to(loop_point(k / DROPS + begin + laps * alpha)))
        phase[0] = begin + laps * alpha

    d.play(UpdateFromAlphaFunc(VGroup(*drops), move, rate_func=rate_functions.linear), run_time=FLOW_SECONDS)


def _flow_arrow(d: Any, color: str, label: Mobject) -> tuple[Arrow, Mobject]:
    h = LOOP[1]
    arrow = _mark(_effort_arrow((-0.9, h / 2 + 0.45), (0.9, h / 2 + 0.45), color), "flow")
    label.next_to(arrow, UP, buff=0.12)
    return arrow, label


@handler("apparatus_pipe")
def apparatus_pipe(d: Any, pressure: list[float], labels: list[str], caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    w, h = LOOP
    water = _mark(_loop_corners(theme.primary, 26, w, h, opacity=0.25), "pipe")
    walls = VGroup(_loop_corners(theme.primary, 2.5, w + 0.36, h + 0.36), _loop_corners(theme.primary, 2.5, w - 0.36,
                                                                                         h - 0.36))
    _mark(walls, "wall")
    pump = Circle(radius=0.5).move_to(_p(-w / 2, 0)).set_fill(theme.card, opacity=1)
    pump.set_stroke(theme.accent, width=4, opacity=1)
    blade = Polygon(_p(-w / 2, 0.28), _p(-w / 2 - 0.22, -0.18), _p(-w / 2 + 0.22, -0.18))
    blade.set_fill(theme.accent, opacity=1).set_stroke(theme.accent, width=1)
    pump_group = _mark(VGroup(pump, blade), "pump").set_z_index(1)
    narrow = VGroup(*(Rectangle(width=0.13, height=1.1).move_to(_p(w / 2 + side * 0.125, 0)) for side in (-1, 1)))
    narrow = _mark(narrow.set_fill(theme.secondary, opacity=1).set_stroke(theme.secondary, width=1), "narrow")
    narrow.set_z_index(1)
    gauge = VGroup(*(Rectangle(width=0.36, height=0.16).move_to(_p(-w / 2 + 0.95, -0.44 + 0.22 * k)) for k in range(5)))
    gauge = _mark(gauge.set_stroke(theme.accent, width=1.5, opacity=1).set_fill(theme.accent, opacity=0), "gauge")
    pump_name = _text(d, labels[0], theme.text, width=14)
    pump_name.next_to(pump_group, LEFT, buff=0.3)
    narrow_name = _text(d, labels[2], theme.text, width=14)
    narrow_name.next_to(narrow, RIGHT, buff=0.35)
    arrow, flow_name = _flow_arrow(d, theme.primary, _text(d, labels[1], theme.primary, width=28))
    drops = _drops(theme.primary)
    figure = VGroup(water, walls, pump_group, narrow, gauge, pump_name, narrow_name, arrow, flow_name, *drops)
    cap = _caption(d, caption)
    card, to, scale = _card(d, _below(figure, cap))

    _show(d, water, walls, run_time=0.8)
    _show(d, pump_group, narrow, gauge, run_time=0.6, seed=4)
    _show(d, pump_name, narrow_name, arrow, flow_name, run_time=0.7, seed=5)
    _show(d, *drops, run_time=0.5, seed=6)
    phase = [0.0]
    for level, speed in zip(pressure, flow_speeds(pressure)):
        lit = round(level)
        d.play(*[seg.animate.set_fill(opacity=1.0 if k < lit else 0.0) for k, seg in enumerate(gauge)], run_time=0.3)
        _flow(d, drops, to, phase, speed)
    _finish(d, [card, water, walls, pump_group, narrow, gauge, pump_name, narrow_name, arrow, flow_name, *drops],
            caption, cap)


def _zigzag(w: float, color: str) -> VMobject:
    x, top, bottom, teeth = w / 2, 0.8, -0.8, 6
    points = [_p(x, top), _p(x, top - 0.1)]
    step = (top - bottom - 0.2) / teeth
    for k in range(teeth):
        points.append(_p(x + (0.22 if k % 2 == 0 else -0.22), top - 0.1 - step * (k + 0.5)))
    points += [_p(x, bottom + 0.1), _p(x, bottom)]
    return VMobject().set_points_as_corners(points).set_stroke(color, width=4, opacity=1).set_fill(opacity=0)


@handler("apparatus_circuit")
def apparatus_circuit(d: Any, voltage: list[float], resistance: float, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    w, h = LOOP
    wire = VGroup(
        VMobject().set_points_as_corners([_p(-w / 2, 0.3), _p(-w / 2, h / 2), _p(w / 2, h / 2), _p(w / 2, 0.8)]),
        VMobject().set_points_as_corners([_p(w / 2, -0.8), _p(w / 2, -h / 2), _p(-w / 2, -h / 2), _p(-w / 2, -0.3)]),
    )
    wire = _mark(wire.set_stroke(theme.text, width=4, opacity=1).set_fill(opacity=0), "wire")
    battery = VGroup(
        Line(_p(-w / 2 - 0.45, 0.12), _p(-w / 2 + 0.45, 0.12)).set_stroke(theme.text, width=6),
        Line(_p(-w / 2 - 0.22, -0.12), _p(-w / 2 + 0.22, -0.12)).set_stroke(theme.text, width=10),
        Line(_p(-w / 2, 0.12), _p(-w / 2, 0.3)).set_stroke(theme.text, width=4),
        Line(_p(-w / 2, -0.3), _p(-w / 2, -0.12)).set_stroke(theme.text, width=4),
        Line(_p(-w / 2 + 0.6, 0.42), _p(-w / 2 + 0.84, 0.42)).set_stroke(theme.accent, width=4),  # + terminal
        Line(_p(-w / 2 + 0.72, 0.3), _p(-w / 2 + 0.72, 0.54)).set_stroke(theme.accent, width=4),
    )
    battery = _mark(battery, "battery")
    resistor = _mark(_zigzag(w, theme.secondary), "resistor")

    def names(v: float) -> tuple[Mobject, Mobject, Mobject, Mobject]:
        texts = circuit_labels(v, resistance)
        return (_math(d, texts["battery"], theme.text), _math(d, texts["resistor"], theme.secondary),
                _math(d, texts["current"], theme.primary), _math(d, ohm_line(v, resistance), theme.text, LINE_SCALE))

    batt_name, res_name, cur_name, law = names(voltage[0])
    widest = max(names(v)[3].width for v in voltage)
    batt_name.next_to(battery, LEFT, buff=0.3)
    res_name.next_to(resistor, RIGHT, buff=0.3)
    arrow, cur_name = _flow_arrow(d, theme.primary, cur_name)
    charges = _drops(theme.accent)
    figure = VGroup(wire, battery, resistor, batt_name, res_name, arrow, cur_name, *charges)
    inside = widest <= w - 1.6  # the readout fits inside the loop, else it goes under it
    if inside:
        law.move_to(_p(0.1, 0))
    cap = _caption(d, caption)
    layout = VGroup(figure, law) if inside else VGroup(figure)
    card, to, scale = _card(d, _below(layout, None if inside else law, cap))

    _trace(d, *wire, color=theme.text, run_time=0.9)
    _show(d, battery, resistor, run_time=0.6, seed=4)
    _show(d, batt_name, res_name, run_time=0.6, seed=5)
    _show(d, *charges, run_time=0.5, seed=6)
    _show(d, arrow, cur_name, law, run_time=0.7, seed=8)
    phase = [0.0]
    current = [batt_name, cur_name, law]
    for step, (v, speed) in enumerate(zip(voltage, flow_speeds(voltage))):
        if step:
            fresh = list(names(v))
            fresh = [fresh[0], fresh[2], fresh[3]]
            aligns = (RIGHT, DOWN, None)
            swaps = []
            for old, new, edge in zip(current, fresh, aligns):
                new.scale(scale)
                if edge is None:
                    new.move_to(old)
                else:
                    new.move_to(old, aligned_edge=edge)
                swaps.append(ReplacementTransform(old, new))
            d.play(*swaps, run_time=0.5)
            current = fresh
        _flow(d, charges, to, phase, speed)
    shown = [card, wire, battery, resistor, res_name, arrow, *charges, *current]
    _finish(d, shown, caption, cap)
