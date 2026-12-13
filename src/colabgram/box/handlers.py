"""Render handlers of the box engine (see colabgram.handlers).

Same recipe as the motion engine, whose card, clock and entrance helpers are reused: the
container, the particles at t = 0 and every label are laid out in design units (the spec's
positions are design units inside the container) and fitted with the glass card in the
stage band; ``_card`` returns the design -> screen map; ``_run_clock`` plays the seeded
motion and ``step(t)`` moves the particles and rewrites what changes (the state's name, the
thermometer, the side counts, the lit macrostate bar, Ω and S). Labels sit under the
container or beside it, never on its lines.

Colors come from the theme: a solid's particles ``secondary``, a liquid's ``primary``, a
gas's ``accent`` (blended while heating), the container and labels ``text``.
"""

from __future__ import annotations

import math
from typing import Any

from manim import (
    DOWN,
    LEFT,
    RIGHT,
    UP,
    Circle,
    DashedLine,
    Line,
    ManimColor,
    Mobject,
    Polygon,
    Rectangle,
    RoundedRectangle,
    VGroup,
    interpolate_color,
)

from .. import style
from ..handlers import handler
from ..mathtext import build_equation
from ..motion.handlers import _card, _finish, _run_clock, _show
from .spec import (
    BOX,
    ENTROPY_BOX,
    RADIUS,
    box_state_at,
    entropy_lines,
    entropy_positions,
    left_count,
    microstates,
    side_counts,
    states_duration,
)

LABEL_SIZE = 30
CAPTION_SIZE = 34
LINE_SCALE = 0.48  # Ω and S lines
WALL = 4  # container stroke
TUBE = (0.24, 0.2)  # thermometer tube width, bulb radius
CHART = (3.4, 2.5)  # macrostate bars: width, height


# -- shared pieces ------------------------------------------------------------------------
def _mark(mob: Mobject, role: str | None = None, label: bool = False) -> Mobject:
    if role:
        mob.box_role = role
    if label:
        mob.box_label = True
    return mob


def _text(d: Any, value: str, color: str, size: int = LABEL_SIZE) -> Mobject:
    return _mark(d.text(value, size, color, width=200), label=True)


def _caption(d: Any, caption: str | None) -> Mobject | None:
    if not caption:
        return None
    return _mark(d.text(caption, CAPTION_SIZE, d.theme.muted if d.theme.glow else d.theme.text, width=48),
                 label=True)


def _relabel(d: Any, mob: Mobject, value: str, color: str, scale: float) -> None:
    """Rewrite a centred label in place (one new Text per distinct value)."""
    if mob.text == "".join(value.split()):
        return
    new = d.text(value, LABEL_SIZE, color, width=200).scale(scale).move_to(mob.get_center())
    mob.become(new)
    mob.text, mob.original_text = new.text, new.original_text


def _math(d: Any, tex: str, scale: float) -> Mobject:
    eq, _ = build_equation(tex, d.theme.text, [], d.theme.accent, scale=LINE_SCALE * scale)
    eq.box_tex = tex
    return _mark(eq, label=True)


def _container(w: float, h: float, color: str) -> Rectangle:
    box = Rectangle(width=w, height=h).move_to([w / 2, h / 2, 0])
    box.set_stroke(color, width=WALL, opacity=1).set_fill(opacity=0)
    return _mark(box, role="container")


def _particle(x: float, y: float, color: str) -> Circle:
    dot = Circle(radius=RADIUS, stroke_width=0).set_fill(color, opacity=0.95).move_to([x, y, 0])
    return _mark(dot, role="particle")


# -- box_states: solid, liquid, gas and heating -------------------------------------------
def _flames(w: float, color: str) -> VGroup:
    """Small flames under the container; they show while heating."""
    flames = VGroup()
    for x in (w * 0.3, w * 0.5, w * 0.7):
        flame = Polygon([x - 0.13, -0.42, 0], [x + 0.13, -0.42, 0], [x, -0.1, 0], stroke_width=0)
        flames.add(flame.set_fill(color, opacity=0))
    return _mark(flames, role="flame")


def _thermometer(x: float, h: float, theme: Any) -> tuple[VGroup, Rectangle, tuple[float, float]]:
    """Tube and bulb beside the container; the fill rises from ``base`` over ``span``."""
    width, bulb_r = TUBE
    base = 2 * bulb_r
    tube = RoundedRectangle(corner_radius=width / 2, width=width, height=h - bulb_r).move_to(
        [x, bulb_r + (h - bulb_r) / 2, 0])
    tube.set_stroke(theme.text, width=2.5, opacity=0.9).set_fill(opacity=0)
    bulb = Circle(radius=bulb_r).move_to([x, bulb_r, 0]).set_stroke(theme.text, width=2.5)
    bulb.set_fill(theme.accent, opacity=0.95)
    fill = Rectangle(width=width * 0.5, height=0.01, stroke_width=0).set_fill(theme.accent, opacity=0.95)
    fill.move_to([x, base, 0])
    group = _mark(VGroup(tube, bulb, fill), role="thermometer")
    return group, fill, (base, h - base - width / 2)


@handler("box_states")
def box_states(d: Any, states: list[str], particles: int, seconds: float, seed: int, thermometer: bool,
               caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    w, h = BOX
    palette = {"solid": theme.secondary, "liquid": theme.primary, "gas": theme.accent}
    colors = [ManimColor(palette[s]) for s in states]
    start = box_state_at(states, particles, seed, seconds, 0.0)
    container = _container(w, h, theme.text)
    dots = [_particle(x, y, palette[states[0]]) for x, y in start["positions"]]
    heating = len(states) > 1
    flames = _flames(w, theme.accent) if heating else None
    name = _text(d, start["label"], theme.text)
    name.next_to([w / 2, -0.55 if heating else -0.2, 0], DOWN, buff=0)
    parts = [container, *dots, *([flames] if flames else []), name]
    gauge = None
    if thermometer:
        gauge, fill, (base, span) = _thermometer(w + 0.5, h, theme)
        parts.append(gauge)
    figure = VGroup(*parts)
    cap = _caption(d, caption)
    if cap:
        cap.next_to(figure, DOWN, buff=0.45)
    layout = VGroup(figure, *([cap] if cap else []))
    card, to, scale = _card(d, layout)

    d.play(style.light_trace(container, theme, theme.text, run_time=d.t(0.8)))
    _show(d, name, *([gauge] if gauge else []), run_time=0.6)
    _show(d, *dots, run_time=0.7, seed=4)
    if flames:
        d.scene.add(flames)
    moving = VGroup(*dots, name, *([gauge] if gauge else []), *([flames] if flames else []))

    def step(t: float) -> None:
        now = box_state_at(states, particles, seed, seconds, t)
        i = min(int(now["phase"]), len(states) - 1)
        blend = now["phase"] - i
        color = colors[i] if blend <= 0 else interpolate_color(colors[i], colors[i + 1], blend)
        for dot, p in zip(dots, now["positions"]):
            dot.move_to(to(p)).set_fill(color)
        _relabel(d, name, now["label"], theme.text, scale)
        if flames:
            flames.set_fill(opacity=0.9 * math.sin(math.pi * blend))
        if gauge:
            level = max(now["heat"] * span, 0.01)
            new = Rectangle(width=TUBE[0] * 0.5 * scale, height=level * scale, stroke_width=0)
            new.set_fill(theme.accent, opacity=0.95).move_to(to((w + 0.5, base + level / 2)))
            fill.become(new)

    _run_clock(d, moving, states_duration(states, seconds), step, seconds=states_duration(states, seconds))
    shown = [card, container, *dots, name, *([gauge] if gauge else []), *([flames] if flames else [])]
    _finish(d, shown, caption, cap)


# -- box_entropy: microstates and macrostates --------------------------------------------------
def _chart(d: Any, n: int) -> tuple[VGroup, list[Rectangle]]:
    """Bars of Ω for every macrostate (particles on the left: 0 to n), tallest = the even split."""
    theme = d.theme
    cw, ch = CHART
    slot = cw / (n + 1)
    top = microstates(n, n // 2)
    bars = []
    for k in range(n + 1):
        height = max(ch * microstates(n, k) / top, 0.03)
        bar = Rectangle(width=slot * 0.72, height=height, stroke_width=0)
        bar.set_fill(theme.muted, opacity=0.8).move_to([slot * (k + 0.5), height / 2, 0])
        bars.append(_mark(bar, role="bar"))
    base = Line([0, 0, 0], [cw, 0, 0]).set_stroke(theme.text, width=2, opacity=0.8)
    head = _text(d, "Ω por macroestado", theme.text)
    head.next_to([cw / 2, ch + 0.2, 0], UP, buff=0)
    ends = [_text(d, "0", theme.muted), _text(d, str(n), theme.muted)]
    ends[0].next_to([slot / 2, -0.12, 0], DOWN, buff=0)
    ends[1].next_to([cw - slot / 2, -0.12, 0], DOWN, buff=0)
    axis = _text(d, "a la izquierda", theme.muted)
    axis.next_to([cw / 2, ends[0].get_bottom()[1] - 0.12, 0], DOWN, buff=0)
    return VGroup(base, *bars, head, *ends, axis), bars


def _arrange(d: Any, box: Mobject, lines: Mobject | None, graph: Mobject | None) -> None:
    """Place the Ω/S lines and the chart around the box, whichever way the stage shows them
    biggest: chart beside (box over lines), all stacked, or chart and lines side by side
    under the box."""
    lw, lh = (lines.width, lines.height + 0.4) if lines else (0.0, 0.0)
    if graph is None:
        if lines:
            lines.next_to(box, DOWN, buff=0.4)
        return
    gw, gh = graph.width, graph.height
    sizes = {
        "beside": (max(box.width, lw) + 0.8 + gw, max(box.height + lh, gh)),
        "stacked": (max(box.width, lw, gw), box.height + lh + 0.5 + gh),
        "paired": (max(box.width, gw + (lw + 0.6 if lines else 0.0)), box.height + 0.5 + max(gh, lh)),
    }
    way = max(sizes, key=lambda k: min(d.max_w / sizes[k][0], d.max_h / sizes[k][1]))
    if way == "paired":
        graph.next_to(box, DOWN, buff=0.5)
        if lines:
            VGroup(graph, lines).arrange(RIGHT, buff=0.6).next_to(box, DOWN, buff=0.5)
        return
    if lines:
        lines.next_to(box, DOWN, buff=0.4)
    rest = VGroup(box, *([lines] if lines else []))
    graph.next_to(rest, RIGHT if way == "beside" else DOWN, buff=0.8 if way == "beside" else 0.5)


def _light(bars: list[Rectangle], k: int, theme: Any) -> None:
    for i, bar in enumerate(bars):
        bar.box_lit = i == k
        bar.set_fill(theme.accent if i == k else theme.muted, opacity=1.0 if i == k else 0.8)


@handler("box_entropy")
def box_entropy(d: Any, particles: int, seconds: float, seed: int, chart: bool, formula: bool,
                caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    w, h = ENTROPY_BOX
    start = entropy_positions(particles, seed, 0.0)
    k = left_count(start)
    container = _container(w, h, theme.text)
    midline = DashedLine([w / 2, 0, 0], [w / 2, h, 0], dash_length=0.12).set_stroke(theme.muted, width=2, opacity=0.6)
    wall = _mark(Line([w / 2, 0, 0], [w / 2, h, 0]).set_stroke(theme.accent, width=6), role="wall")
    dots = [_particle(x, y, theme.primary) for x, y in start]
    counts = [_text(d, value, theme.text) for value in side_counts(particles, k)]
    for count, x in zip(counts, (w / 4, 3 * w / 4)):
        count.next_to([x, -0.2, 0], DOWN, buff=0)
    left = VGroup(container, midline, wall, *dots, *counts)
    widest = entropy_lines(particles, particles // 2)  # the layout keeps room for the largest Ω and S
    lines = [_math(d, tex, 1.0) for tex in widest] if formula else []
    side = []
    bars: list[Rectangle] = []
    if chart:
        graph, bars = _chart(d, particles)
        _light(bars, k, theme)
        side.append(graph)
    stack = VGroup(*lines).arrange(DOWN, buff=0.22, aligned_edge=LEFT) if lines else None
    _arrange(d, left, stack, side[0] if side else None)
    figure = VGroup(left, *lines, *side)
    cap = _caption(d, caption)
    if cap:
        cap.next_to(figure, DOWN, buff=0.45)
    layout = VGroup(figure, *([cap] if cap else []))
    card, to, scale = _card(d, layout)

    def rewrite(texes: list[str]) -> None:
        for line, tex in zip(lines, texes):
            new = _math(d, tex, scale).move_to(line.get_left(), aligned_edge=LEFT)
            line.become(new)
            line.box_tex = tex

    rewrite(entropy_lines(particles, k))
    d.play(style.light_trace(container, theme, theme.text, run_time=d.t(0.8)))
    _show(d, midline, *counts, *lines, *side, run_time=0.7)
    entrance = style.materialize(wall, run_time=d.t(0.5), seed=2)
    d.scene.add(wall)  # on its own, so lifting it takes it off the scene
    d.play(entrance)
    _show(d, *dots, run_time=0.7, seed=4)
    d.scene.wait(d.t(0.5))
    d.play(style.dissolve(wall, run_time=d.t(0.5)))
    d.scene.remove(*wall.get_family())
    moving = VGroup(*dots, *counts, *bars, *lines)
    shown_k = [k]

    def step(t: float) -> None:
        points = entropy_positions(particles, seed, t)
        for dot, p in zip(dots, points):
            dot.move_to(to(p))
        now = left_count(points)
        if now == shown_k[0]:
            return
        shown_k[0] = now
        for count, value in zip(counts, side_counts(particles, now)):
            _relabel(d, count, value, theme.text, scale)
        if bars:
            _light(bars, now, theme)
        rewrite(entropy_lines(particles, now))

    _run_clock(d, moving, seconds, step, seconds=seconds)
    shown = [card, container, midline, *dots, *counts, *lines, *side]
    _finish(d, shown, caption, cap)
