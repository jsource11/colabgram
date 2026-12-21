"""Render handlers for the v0.6.0 `panels` effects (see colabgram.handlers).

Each primitive in ``spec.PRIMITIVES`` registers its handler here with ``@handler("<name>")``.
Colors come from the theme roles; mono texts use ``theme.mono_font`` (or JetBrains Mono).
Layout is computed first and scaled to use the Director stage band (``_fill``), then animated.
"""

from __future__ import annotations

import math
from html import escape
from typing import Any

from manim import (
    BOLD,
    DOWN,
    LEFT,
    RIGHT,
    AnimationGroup,
    DashedVMobject,
    LaggedStart,
    MarkupText,
    Restore,
    RoundedRectangle,
    Text,
    UpdateFromAlphaFunc,
    VGroup,
)

from .. import style
from ..director import reading_time
from ..handlers import handler
from ..icons import icon
from .spec import ROLE_CYCLE, status_color

PULSE_SECONDS, PULSE_CYCLES, PULSE_LOW = 2.4, 2, 0.35  # the glow dims to 35% twice
FILL = 0.88  # the content grows to this share of the band width or height, whichever binds first
MAX_GROW = 2.2  # ...but to at most 2.2x its built size (a 30 pt title tops at 66 pt)


def _fill(d: Any, mob: VGroup) -> VGroup:
    """Scale ``mob`` up or down to use the stage band (L33 P1), then center it there (``d.fit``)."""
    grow = min(MAX_GROW, FILL * d.max_w / max(mob.width, 1e-6), FILL * d.max_h / max(mob.height, 1e-6))
    return d.fit(mob.scale(grow))


def _mono(d: Any, text: str, size: int, color: str, weight: str = "NORMAL") -> Text:
    return Text(text, font=d.theme.mono_font or style.BRAND_FONT, font_size=size, color=color,
                weight=weight)


def _caps(text: str, font: str, size: int, color: str, spacing: int, weight: str = "NORMAL") -> MarkupText:
    """Letter-spaced caps (``spacing`` in Pango units, 1024 = 1 pt)."""
    return MarkupText(f'<span letter_spacing="{spacing}">{escape(text.upper())}</span>',
                      font=font, font_size=size, color=color, weight=weight)


def _chip(d: Any, text: str, icon_name: str | None, color: str, size: int = 22) -> VGroup:
    """Boxed mono chip with a tinted fill; with an icon it is a rounded status pill."""
    label = _mono(d, text, size, color)
    content = label
    if icon_name:
        content = VGroup(icon(icon_name, color, size=label.height * 1.25), label).arrange(RIGHT, buff=0.12)
    height = content.height + 0.22
    box = RoundedRectangle(width=content.width + 0.36, height=height,
                           corner_radius=height / 2 if icon_name else 0.08)
    box.set_fill(color, opacity=0.14).set_stroke(color, width=1.5, opacity=0.8)
    content.move_to(box)
    glow = style.halo(box, color, layers=2, width=1.0) if d.theme.glow else VGroup()
    return VGroup(glow, box, content)


def _breathe(shells: list[VGroup]) -> AnimationGroup:
    """The glow of each shell (its first part) dims and comes back; nothing moves."""
    anims = []
    for shell in shells:
        parts = shell[0].family_members_with_points()
        base = [p.get_stroke_opacity() for p in parts]

        def update(_mob: Any, alpha: float, parts=parts, base=base) -> None:  # noqa: ANN401
            k = PULSE_LOW + (1 - PULSE_LOW) * (0.5 + 0.5 * math.cos(2 * math.pi * PULSE_CYCLES * alpha))
            for part, b in zip(parts, base):
                part.set_stroke(opacity=b * k)

        anims.append(UpdateFromAlphaFunc(shell, update))
    return AnimationGroup(*anims)


# -- cardlist -----------------------------------------------------------------------------
@handler("cardlist")
def cardlist(d: Any, items: list[dict[str, Any]], pulse: bool) -> None:
    d.clear_stage()
    theme = d.theme
    mono = theme.mono_font or style.BRAND_FONT
    heads, pills, colors = [], [], []
    for i, item in enumerate(items):
        color = d.role(item.get("color") or ROLE_CYCLE[i % len(ROLE_CYCLE)])
        texts = VGroup(Text(item["title"], font=theme.font, font_size=30, color=theme.text, weight=BOLD))
        if item.get("subtitle"):
            texts.add(_caps(item["subtitle"], mono, 15, theme.muted, 2048))
        texts.arrange(DOWN, buff=0.1, aligned_edge=LEFT)
        head = VGroup(*([icon(item["icon"], color, size=0.46)] if item.get("icon") else []), texts)
        head.arrange(RIGHT, buff=0.3)
        pill = None
        if item.get("status"):
            mark = item.get("status_icon") or "check"
            pill = _chip(d, item["status"], mark, d.role(status_color(mark)), size=16)
        heads.append(head)
        pills.append(pill)
        colors.append(color)

    pad, gap = 0.45, 0.5  # card edge to the content; head to pill
    width = max(h.width + (p.width + gap if p else 0.0) for h, p in zip(heads, pills)) + 2 * pad
    cards = VGroup()
    for head, pill, color in zip(heads, pills, colors):
        height = max(head.height, pill.height if pill else 0.0) + 0.42
        bg = RoundedRectangle(width=width, height=height, corner_radius=0.14)
        bg.set_fill(theme.card, opacity=0.9).set_stroke(width=0)
        tint = bg.copy().set_fill(color, opacity=0.1).set_stroke(color, width=1.4, opacity=0.55)
        bar = RoundedRectangle(width=0.07, height=height - 0.2, corner_radius=0.035)
        bar.set_fill(color, opacity=1).set_stroke(width=0)
        bar.move_to(bg.get_left() + RIGHT * 0.16)
        glow = style.halo(tint, color, layers=3, width=1.0) if theme.glow else tint.copy().set_fill(opacity=0)
        head.move_to(bg).align_to(bg.get_left() + RIGHT * pad, LEFT)
        content = VGroup(head)
        if pill:
            content.add(pill.move_to(bg).align_to(bg.get_right() + LEFT * 0.3, RIGHT))
        cards.add(VGroup(VGroup(glow, bg, tint, bar), content))
    cards.arrange(DOWN, buff=0.24)
    _fill(d, cards)

    shells = []
    for i, (shell, content) in enumerate(cards):
        opening = style.unfold(shell, run_time=0.45)
        d.scene.add(shell)
        d.play(opening, run_time=0.45)
        entrance = style.materialize(content, run_time=d.t(0.7), seed=i)
        d.scene.add(content)
        d.play(entrance)
        shells.append(shell)
        d.scene.wait(d.t(0.2 + reading_time(items[i]["title"]) * 0.5))
    d.stage = cards
    if pulse:
        d.play(_breathe(shells), run_time=PULSE_SECONDS)
    d.scene.wait(d.t(0.4))


# -- numbered -----------------------------------------------------------------------------
@handler("numbered")
def numbered(d: Any, items: list[str], colors: list[str]) -> None:
    d.clear_stage()
    theme = d.theme
    rows = VGroup()
    for i, item in enumerate(items):
        number = _mono(d, f"{i + 1:02d}", 30, d.role(colors[i % len(colors)]), weight=BOLD)
        dot = _mono(d, "•", 30, theme.muted)
        body = d.text(item, 30, theme.text, width=48)
        rows.add(VGroup(number, dot, body).arrange(RIGHT, buff=0.22))
    rows.arrange(DOWN, buff=0.34, aligned_edge=LEFT)
    _fill(d, rows)
    for i, row in enumerate(rows):
        entrance = style.materialize(row, run_time=d.t(0.7), seed=i)
        d.scene.add(row)
        d.play(entrance)
        d.scene.wait(d.t(0.2 + reading_time(items[i]) * 0.6))
    d.stage = rows


# -- chips --------------------------------------------------------------------------------
@handler("chips")
def chips(d: Any, items: list[dict[str, Any]]) -> None:
    d.clear_stage()
    boxes = [_chip(d, c["text"], c.get("icon"), d.role(c.get("color") or status_color(c.get("icon"))))
             for c in items]
    # greedy rows within the stage width, then centered
    space, limit = 0.25, d.max_w
    lines, line, width = VGroup(), VGroup(), 0.0
    for box in boxes:
        if len(line) and width + space + box.width > limit:
            lines.add(line)
            line, width = VGroup(), 0.0
        width += (space if len(line) else 0.0) + box.width
        line.add(box)
    lines.add(line)
    for row in lines:
        row.arrange(RIGHT, buff=space)
    lines.arrange(DOWN, buff=0.3)
    _fill(d, lines)
    anims = []
    for box in boxes:
        box.save_state()
        box.scale(0.6).set_opacity(0)
        anims.append(Restore(box, rate_func=style.snap))
    d.scene.add(*boxes)
    d.play(LaggedStart(*anims, lag_ratio=0.18), run_time=0.4 + 0.15 * len(boxes))
    d.stage = lines
    d.scene.wait(d.t(reading_time(" ".join(c["text"] for c in items))))


# -- cta ----------------------------------------------------------------------------------
def _icon(name: str, color: str, size: float) -> VGroup:
    """``icon`` for ``cta``, whose ``icon`` parameter shadows the function."""
    return icon(name, color, size=size)


@handler("cta")
def cta(d: Any, text: str, icon: str | None, color: str) -> None:  # noqa: A002 - param name
    d.clear_stage()
    theme = d.theme
    tint = d.role(color)
    label = _caps(text, theme.font, 36, theme.text, 3072, weight=BOLD)
    content = VGroup(label)
    if icon:
        content = VGroup(_icon(icon, tint, label.height * 1.4), label).arrange(RIGHT, buff=0.3)
    box = RoundedRectangle(width=content.width + 0.9, height=content.height + 0.6, corner_radius=0.2)
    box.set_fill(tint, opacity=0.06).set_stroke(width=0)
    border = DashedVMobject(box.copy().set_stroke(tint, width=2.5, opacity=1),
                            num_dashes=max(12, int(2 * (box.width + box.height) / 0.22)), dashed_ratio=0.55)
    glow = style.halo(box, tint, layers=4, width=1.5) if theme.glow else VGroup()
    content.move_to(box)
    shell = VGroup(glow, box, border)
    _fill(d, VGroup(shell, content))
    opening = style.unfold(shell, run_time=0.6)
    d.scene.add(shell)
    d.play(opening, run_time=0.6)
    entrance = style.materialize(content, run_time=d.t(0.8))
    d.scene.add(content)
    d.play(entrance)
    d.stage = VGroup(shell, content)
    d.scene.wait(d.t(reading_time(text) + 0.6))
