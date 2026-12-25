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


# Content grows into the Director's stage band, not only shrinks: it takes FILL of the band
# width or height, whichever binds first; texts and icons grow at most TEXT_GROW times their
# natural size, so one short item fills the band with shapes, never with huge letters.
FILL = 0.85
TEXT_GROW = 1.5


def _smooth(t: float) -> float:
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


# -- waveform ------------------------------------------------------------------------------
BAR_FILL = 0.55  # bar width / distance between bar centers
WAVE_ASPECT = 0.6  # tallest bar at most this share of the row width (no needle bars in vertical)
MIN_LEVEL = 0.06  # shortest bar, as a share of the tallest
LABEL_GAP = 0.45  # gap between the bars and their label at natural label size (x TEXT_GROW)
GROW_TIME = 0.9  # seconds of the grow phase
GROW_STAGGER = 0.4  # share of the grow phase by which the last bar starts (left to right)
ENVELOPE_FLOOR = 0.3  # loudness of the outer bars; the middle bars reach 1.0
ENVELOPE_SPREAD = 0.38  # width of the loud middle, as a share of the bar count
REST_LOW, REST_SPREAD = 0.35, 0.3  # resting level: envelope * (REST_LOW + REST_SPREAD * random)
TALK_FLOOR = 0.25  # quietest level while talking, as a share of the envelope
SPEED_RANGE = (0.9, 2.2)  # talk cycles per two seconds, one random speed per bar
SETTLE_FROM = 0.8  # share of the talk phase after which the bars glide back to rest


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
    gap = 0.0
    if cap:  # the label grows with the band too, up to TEXT_GROW
        cap.scale(min(TEXT_GROW, FILL * d.max_w / cap.width))
        gap = LABEL_GAP * TEXT_GROW
    slot_w = FILL * d.max_w  # the row fills the band width
    slot_h = min(FILL * d.max_h - (cap.height + gap if cap else 0.0), WAVE_ASPECT * slot_w)
    slot = Rectangle(width=slot_w, height=slot_h)
    layout = VGroup(slot, *([cap] if cap else [])).arrange(DOWN, buff=gap)
    d.fit(layout)

    pitch = slot.width / bars
    width = pitch * BAR_FILL
    tallest = slot.height
    y = slot.get_center()[1]
    xs = [slot.get_left()[0] + pitch * (i + 0.5) for i in range(bars)]
    rng = np.random.default_rng(bars)
    mid = (bars - 1) / 2
    spread = ENVELOPE_SPREAD * bars
    envelope = [ENVELOPE_FLOOR + (1 - ENVELOPE_FLOOR) * math.exp(-(((i - mid) / spread) ** 2))
                for i in range(bars)]
    rest = [e * (REST_LOW + REST_SPREAD * rng.uniform()) for e in envelope]
    speeds = rng.uniform(*SPEED_RANGE, bars)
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
        """Phase 1: each bar rises from MIN_LEVEL to its rest level, staggered left to right."""
        span = 1 - GROW_STAGGER
        draw([MIN_LEVEL + (r - MIN_LEVEL) * _smooth((alpha - GROW_STAGGER * i / bars) / span)
              for i, r in enumerate(rest)])

    def talk(_: VMobject, alpha: float) -> None:
        """Phase 2: every bar bounces at its own speed under the envelope; phase 3 (the last
        1 - SETTLE_FROM of it): the bars settle back to their rest levels."""
        t = alpha * seconds
        settle = _smooth((alpha - SETTLE_FROM) / (1 - SETTLE_FROM))
        levels = []
        for i in range(bars):
            bounce = abs(math.sin(TAU * speeds[i] * t / 2 + phases[i]))
            moving = envelope[i] * (TALK_FLOOR + (1 - TALK_FLOOR) * bounce)
            levels.append(moving * (1 - settle) + rest[i] * settle)
        draw(levels)

    draw([MIN_LEVEL] * bars)
    d.scene.add(group)
    d.play(UpdateFromAlphaFunc(group, grow, rate_func=rate_functions.linear), run_time=GROW_TIME)
    if cap:
        entrance = style.materialize(cap, run_time=d.t(0.7), seed=3)
        d.scene.add(cap)
        d.play(entrance)
    d.play(UpdateFromAlphaFunc(group, talk, rate_func=rate_functions.linear), run_time=seconds)
    stage = VGroup(group, *([cap] if cap else []))
    stage.bars, stage.label = shapes, cap
    d.stage = stage
    d.scene.wait(d.t(0.6 + (_reading_time(label) if label else 0.0)))


# -- orbit -----------------------------------------------------------------------------------
NODE_RADIUS = 0.42
NODE_ROLES = ("secondary", "primary", "accent")
PILL_GAP = 0.35  # natural gap between the orbit and the pill row under it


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
    natural_h = word.height
    buff = 0.35
    card_w, card_h = word.width + 2 * buff, word.height + 2 * buff
    # natural semi-axes: a node at the top clears the card, the ellipse is at least 2.2:1
    semi_y = card_h / 2 + NODE_RADIUS * 2 + 0.3
    semi_x = max(card_w / 2 + NODE_RADIUS * 2 + 0.6, semi_y * 2.2)
    loop, side = None, 0.0
    if pill:
        pill_group, arrows = _cycle_pill(pill, theme)
        loop = VGroup(arrows, pill_group)
        side = 2 * (arrows[0].radius + 0.2)
    below = (PILL_GAP + side) if loop is not None else 0.0  # pill row under the orbit
    # grow into the band: the ellipse grows by `grow`, the card text, the nodes and the pill
    # only by `small` = min(grow, TEXT_GROW); a bigger ellipse around them keeps them clear
    w1 = 2 * (semi_x + NODE_RADIUS)
    h1 = 2 * (semi_y + NODE_RADIUS) + below
    grow = max(1.0, FILL / max(w1 / d.max_w, h1 / d.max_h))
    if grow > TEXT_GROW:  # past the cap only the ellipse grows: solve each side for it
        fixed_w, fixed_h = 2 * NODE_RADIUS * TEXT_GROW, (2 * NODE_RADIUS + below) * TEXT_GROW
        grow = max(TEXT_GROW, min((FILL * d.max_w - fixed_w) / (2 * semi_x),
                                  (FILL * d.max_h - fixed_h) / (2 * semi_y)))
    small = min(grow, TEXT_GROW)
    ellipse = Ellipse(width=2 * semi_x * grow, height=2 * semi_y * grow)
    ellipse.set_stroke([theme.accent, theme.primary, theme.secondary], width=4)
    room = Rectangle(width=2 * (semi_x * grow + NODE_RADIUS * small),
                     height=2 * (semi_y * grow + NODE_RADIUS * small))
    boxes = [room]
    if loop is not None:
        loop.scale(small)
        boxes.append(Rectangle(width=side * small, height=side * small))
    layout = VGroup(*boxes).arrange(DOWN, buff=PILL_GAP * small)
    word.scale(small)
    ellipse.move_to(room)
    word.move_to(room)
    icons = VGroup(*[_node(name, d.role(NODE_ROLES[i % len(NODE_ROLES)]), theme).scale(small)
                     for i, name in enumerate(nodes)])
    content = VGroup(layout, ellipse, word, icons)
    if loop is not None:
        loop.move_to(boxes[1])
        content.add(loop)
    d.fit(content)

    rx, ry = ellipse.width / 2, ellipse.height / 2  # fitted semi-axes
    center = ellipse.get_center()
    starts = [3 * math.pi / 4 + TAU * i / len(nodes) for i in range(len(nodes))]

    def place(turn: float) -> None:
        for node, angle in zip(icons, starts):
            theta = angle - TAU * turn  # clockwise
            node.move_to(center + np.array([rx * math.cos(theta), ry * math.sin(theta), 0.0]))

    place(0.0)
    card = style.glass_card(word, theme, buff=buff * word.height / natural_h)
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
    stage.ellipse, stage.card, stage.nodes, stage.pill, stage.label = ellipse, card, icons, loop, word
    d.stage = stage
    d.scene.wait(d.t(0.6))
