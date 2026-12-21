"""Render handlers for the v0.6.0 `motionfx` effects (see colabgram.handlers).

Each primitive in ``spec.PRIMITIVES`` registers its handler here with ``@handler("<name>")``.
Conventions are the ones of colabgram.fx: clear the stage, lay out and fit *before* any
entrance scatters the parts, and leave ``director.stage`` pointing at everything on stage.
Every motion keeps its parts inside the fitted layout at any moment, so the whole animation
stays inside the Director's stage band.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from manim import (
    DOWN,
    TAU,
    Arc,
    Circle,
    Ellipse,
    Rectangle,
    Restore,
    RoundedRectangle,
    Text,
    UpdateFromAlphaFunc,
    VGroup,
    VMobject,
    rate_functions,
)

from .. import style
from ..handlers import handler
from ..icons import icon

MONO_FONT = "JetBrains Mono"  # mono text when the theme has no mono font


def _reading_time(text: str) -> float:
    return max(1.2, 0.8 + len(text.split()) * 0.3)


def _smooth(t: float) -> float:
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


# -- waveform ------------------------------------------------------------------------------
BAR_PITCH = 0.42  # natural distance between bar centers (before the fit)
BAR_FILL = 0.55  # bar width / pitch
WAVE_HEIGHT = 2.8  # natural height of the tallest possible bar
MIN_LEVEL = 0.06  # shortest bar, as a share of the tallest


def _pill(x: float, y: float, width: float, height: float, color: str) -> RoundedRectangle:
    height = max(height, width)
    bar = RoundedRectangle(corner_radius=width / 2 * 0.999, width=width, height=height)
    return bar.set_fill(color, opacity=1).set_stroke(width=0).move_to([x, y, 0])


@handler("waveform")
def waveform(d: Any, bars: int, seconds: float, color: str, label: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    tint = d.role(color)
    cap = d.text(label, 28, theme.muted, width=56) if label else None
    slot = Rectangle(width=bars * BAR_PITCH, height=WAVE_HEIGHT)
    layout = VGroup(slot, *([cap] if cap else [])).arrange(DOWN, buff=0.45)
    d.fit(layout)

    pitch = slot.width / bars
    width = pitch * BAR_FILL
    tallest = slot.height
    y = slot.get_center()[1]
    xs = [slot.get_left()[0] + pitch * (i + 0.5) for i in range(bars)]
    rng = np.random.default_rng(bars)
    mid = (bars - 1) / 2
    envelope = [0.3 + 0.7 * math.exp(-(((i - mid) / (0.38 * bars)) ** 2)) for i in range(bars)]
    rest = [e * (0.35 + 0.3 * rng.uniform()) for e in envelope]
    speeds = rng.uniform(0.9, 2.2, bars)
    phases = rng.uniform(0, TAU, bars)

    shapes = VGroup(*[_pill(x, y, width, tallest * MIN_LEVEL, tint) for x in xs])
    glow = VGroup()
    group = VGroup(glow, shapes)
    group.bars = shapes

    def draw(levels: list[float]) -> None:
        for bar, x, level in zip(shapes, xs, levels):
            level = min(max(level, MIN_LEVEL), 1.0)
            bar.become(_pill(x, y, width, tallest * level, tint))
        if theme.glow:
            glow.become(style.halo(shapes, tint, layers=3, width=1.5))

    def grow(_: VMobject, alpha: float) -> None:
        draw([MIN_LEVEL + (r - MIN_LEVEL) * _smooth((alpha - 0.4 * i / bars) / 0.6)
              for i, r in enumerate(rest)])

    def talk(_: VMobject, alpha: float) -> None:
        t = alpha * seconds
        settle = _smooth((alpha - 0.8) / 0.2)
        levels = []
        for i in range(bars):
            moving = envelope[i] * (0.25 + 0.75 * abs(math.sin(TAU * speeds[i] * t / 2 + phases[i])))
            levels.append(moving * (1 - settle) + rest[i] * settle)
        draw(levels)

    draw([MIN_LEVEL] * bars)
    d.scene.add(group)
    d.play(UpdateFromAlphaFunc(group, grow, rate_func=rate_functions.linear), run_time=0.9)
    if cap:
        entrance = style.materialize(cap, run_time=d.t(0.7), seed=3)
        d.scene.add(cap)
        d.play(entrance)
    d.play(UpdateFromAlphaFunc(group, talk, rate_func=rate_functions.linear), run_time=seconds)
    stage = VGroup(group, *([cap] if cap else []))
    stage.bars = shapes
    d.stage = stage
    d.scene.wait(d.t(0.6 + (_reading_time(label) if label else 0.0)))


# -- orbit -----------------------------------------------------------------------------------
NODE_RADIUS = 0.42
NODE_ROLES = ("secondary", "primary", "accent")


def _node(name: str, color: str, theme: Any) -> VGroup:
    disc = Circle(radius=NODE_RADIUS).set_fill(theme.card, opacity=0.9)
    disc.set_stroke(color, width=2, opacity=0.9)
    parts = [disc, icon(name, color, NODE_RADIUS * 1.05)]
    if theme.glow:
        parts.insert(0, style.halo(disc, color, layers=3, width=1.0))
    return VGroup(*parts)


def _cycle_pill(text: str, theme: Any) -> tuple[VGroup, VGroup]:
    """A gradient-bordered mono pill and two circular arrows around it: (pill, arrows)."""
    word = Text(text, font=theme.mono_font or MONO_FONT, font_size=26, color=theme.text)
    h = word.height + 0.3
    box = RoundedRectangle(corner_radius=h / 2, width=word.width + 0.5, height=h)
    box.set_fill(theme.secondary, opacity=0.12)
    box.set_stroke([theme.secondary, theme.primary], width=2.5)
    box.move_to(word)
    radius = box.width / 2 + 0.28
    arrows = VGroup()
    for start in (0.25, 0.25 + math.pi):
        arc = Arc(radius=radius, start_angle=start, angle=math.pi * 0.75, arc_center=word.get_center())
        arc.set_stroke(theme.secondary, width=3)
        arc.add_tip(tip_length=0.18, tip_width=0.18)
        arc.get_tip().set_fill(theme.secondary, opacity=1).set_stroke(theme.secondary, width=1)
        arrows.add(arc)
    return VGroup(box, word), arrows


@handler("orbit")
def orbit(d: Any, text: str, nodes: list[str], pill: str | None, seconds: float) -> None:
    d.clear_stage()
    theme = d.theme
    word = d.text(text, 40, theme.text, width=60)
    buff = 0.35
    card_w, card_h = word.width + 2 * buff, word.height + 2 * buff
    b = card_h / 2 + NODE_RADIUS * 2 + 0.3  # a node at the top clears the card
    a = max(card_w / 2 + NODE_RADIUS * 2 + 0.6, b * 2.2)
    ellipse = Ellipse(width=2 * a, height=2 * b)
    ellipse.set_stroke([theme.accent, theme.primary, theme.secondary], width=4)
    room = Rectangle(width=2 * (a + NODE_RADIUS), height=2 * (b + NODE_RADIUS))
    boxes = [room]
    loop = None
    if pill:
        pill_group, arrows = _cycle_pill(pill, theme)
        loop = VGroup(arrows, pill_group)
        side = 2 * (arrows[0].radius + 0.2)
        boxes.append(Rectangle(width=side, height=side))
    layout = VGroup(*boxes).arrange(DOWN, buff=0.35)
    ellipse.move_to(room)
    word.move_to(room)
    icons = VGroup(*[_node(name, d.role(NODE_ROLES[i % len(NODE_ROLES)]), theme)
                     for i, name in enumerate(nodes)])
    content = VGroup(layout, ellipse, word, icons)
    if loop is not None:
        loop.move_to(boxes[1])
        content.add(loop)
    d.fit(content)

    k = ellipse.width / (2 * a)  # the fit's shrink
    center = ellipse.get_center()
    a, b = ellipse.width / 2, ellipse.height / 2
    starts = [3 * math.pi / 4 + TAU * i / len(nodes) for i in range(len(nodes))]

    def place(turn: float) -> None:
        for node, angle in zip(icons, starts):
            theta = angle - TAU * turn  # clockwise
            node.move_to(center + np.array([a * math.cos(theta), b * math.sin(theta), 0.0]))

    place(0.0)
    card = style.glass_card(word, theme, buff=buff * k)
    glow = style.halo(ellipse, theme.primary, layers=4, width=2.0) if theme.glow else VGroup()

    d.scene.add(ellipse)
    d.play(style.light_trace(ellipse, theme, theme.primary, run_time=d.t(1.4)))
    glow.save_state()
    glow.set_opacity(0)
    opening = style.unfold(card)
    d.scene.add(glow, card)
    d.scene.bring_to_front(ellipse)
    d.play(opening, Restore(glow), run_time=0.6)
    entrance = style.materialize(word, run_time=d.t(0.8))
    d.scene.add(word)
    d.play(entrance)
    entrance = style.materialize(icons, run_time=d.t(0.9), seed=5)
    d.scene.add(icons)
    d.play(entrance)
    moving = VGroup(icons)
    if loop is not None:
        arrows, pill_group = loop
        entrance = style.materialize(pill_group, run_time=d.t(0.7), seed=9)
        d.scene.add(pill_group)
        d.play(entrance)
        entrance = style.materialize(arrows, run_time=d.t(0.6), seed=11)
        d.scene.add(arrows)
        d.play(entrance)
        hub = pill_group[1].get_center()
        arrows.save_state()
        moving.add(arrows)

    def cycle(_: VMobject, alpha: float) -> None:
        place(alpha)
        if loop is not None:
            arrows.restore()
            arrows.rotate(-TAU * alpha, about_point=hub)

    d.play(UpdateFromAlphaFunc(moving, cycle, rate_func=rate_functions.linear), run_time=seconds)
    stage = VGroup(glow, ellipse, card, word, icons, *([loop] if loop is not None else []))
    stage.ellipse, stage.card, stage.nodes, stage.pill = ellipse, card, icons, loop
    d.stage = stage
    d.scene.wait(d.t(0.6))
