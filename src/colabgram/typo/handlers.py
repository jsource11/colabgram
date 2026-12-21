"""Render handlers for the v0.6.0 `typo` effects (see colabgram.handlers).

Conventions shared with the fx handlers: clear the stage first, compute the layout (``d.fit``,
cards) before an entrance scatters the parts, and leave ``d.stage`` pointing at everything still
on stage. Colors come from the theme roles; mono text uses ``theme.mono_font`` (or the bundled
JetBrains Mono).
"""

from __future__ import annotations

import math
import textwrap
from html import escape
from typing import Any

from manim import (
    BOLD,
    DOWN,
    LEFT,
    RIGHT,
    Animation,
    MarkupText,
    Rectangle,
    Restore,
    Text,
    VGroup,
    VMobject,
    config,
    rate_functions,
)

from .. import style
from ..director import wrap_width
from ..fx.spec import word_key
from ..handlers import handler

HEAD_SIZE = 64  # headline lines (font points, before fitting)
KICKER_SIZE = 26
CAPS_SIZE = 22  # headline subtitle
SECTION_SIZE = 36
TYPE_SIZE = 32
TRACKING = 3072  # letter spacing of the mono caps (Pango units, 1/1024 pt)
SECONDS_PER_CHAR = 0.05


def _reading_time(text: str) -> float:
    return max(1.2, 0.8 + len(text.split()) * 0.3)


def _mono(d: Any) -> str:
    return d.theme.mono_font or style.BRAND_FONT


def _spans(line: str, hot: set[str], tint: str, base: str, all_hot: bool = False) -> str:
    """Pango markup of ``line``: words in ``hot`` (or every word) in ``tint``, the rest in ``base``."""
    return " ".join(
        f'<span foreground="{tint if all_hot or word_key(w) in hot else base}">{escape(w)}</span>'
        for w in line.split()
    )


def _caps(d: Any, text: str, size: int, color: str) -> MarkupText:
    """Letter-spaced mono caps."""
    return MarkupText(f'<span letter_spacing="{TRACKING}">{escape(text.upper())}</span>',
                      font=_mono(d), font_size=size, color=color)


def _tinted(mob: VMobject, tint: str) -> list[VMobject]:
    return [g for g in style.leaves(mob) if g.get_fill_color().to_hex().lower() == tint.lower()]


def _glow(d: Any, parts: list[VMobject], tint: str) -> VGroup:
    return style.halo(VGroup(*parts), tint, layers=3, width=1.0) if d.theme.glow and parts else VGroup()


def _light_up(d: Any, glow: VGroup) -> None:
    if not len(glow):
        return
    glow.save_state()
    glow.set_stroke(opacity=0)
    d.scene.add(glow)
    d.play(Restore(glow, rate_func=rate_functions.smooth), run_time=0.5)


class _Typing(Animation):
    """``glyphs`` appear one by one; ``cursor`` (optional) rides right after the last one.

    ``rows[i]`` is the y of the row of ``glyphs[i]`` (the cursor's center line).
    """

    typing = True

    def __init__(self, group: VGroup, glyphs: list[VMobject], rows: list[float],
                 cursor: VMobject | None, gap: float, **kwargs: Any) -> None:
        self.glyphs, self.rows, self.cursor, self.gap = glyphs, rows, cursor, gap
        self.opacity = [g.get_fill_opacity() for g in glyphs]
        super().__init__(group, rate_func=rate_functions.linear, **kwargs)

    def interpolate_mobject(self, alpha: float) -> None:
        shown = min(len(self.glyphs), math.ceil(alpha * len(self.glyphs) - 1e-9))
        for i, glyph in enumerate(self.glyphs):
            glyph.set_fill(opacity=self.opacity[i] if i < shown else 0.0)
        if self.cursor is None:
            return
        if shown:
            x = self.glyphs[shown - 1].get_right()[0] + self.gap + self.cursor.width / 2
            y = self.rows[shown - 1]
        else:
            x = self.glyphs[0].get_left()[0] + self.cursor.width / 2
            y = self.rows[0]
        self.cursor.move_to([x, y, 0])


# -- headline ------------------------------------------------------------------------------
@handler("headline")
def headline(d: Any, lines: list[str], accent: list[str], kicker: str | None,
             subtitle: str | None, two_tone: bool, color: str, gradient: bool) -> None:
    d.clear_stage()
    theme = d.theme
    tint = d.role(color)
    hot = {word_key(w) for w in accent}
    width = wrap_width(26, config.frame_width)
    rows = VGroup()
    flat = VGroup()  # rows with flat colors: their accent words glow
    for index, line in enumerate(lines):
        colored = two_tone and index == len(lines) - 1
        ramp = gradient and (colored or not two_tone)  # an accent line: text white -> tint
        for row in textwrap.wrap(line, width) or [line]:
            text = MarkupText(_spans(row, hot, tint, theme.text, colored), font=theme.font,
                              font_size=HEAD_SIZE, weight=BOLD, color=theme.text)
            if ramp:
                glyphs = sorted(style.leaves(text), key=lambda g: g.get_center()[0])
                VGroup(*glyphs).set_color_by_gradient(theme.text, tint)
            else:
                flat.add(text)
            rows.add(text)
    rows.arrange(DOWN, buff=0.18)
    top = Text(f"// {kicker}", font=_mono(d), font_size=KICKER_SIZE, color=tint) if kicker else None
    caps = _caps(d, subtitle, CAPS_SIZE, theme.muted) if subtitle else None
    for line in (top, caps):  # the small lines never set the headline's size
        if line is not None and line.width > rows.width:
            line.scale_to_fit_width(rows.width)
    layout = VGroup(*[m for m in (top, rows, caps) if m is not None]).arrange(DOWN, buff=0.4)
    d.fit(layout)
    glow = _glow(d, _tinted(flat, tint), tint)

    if top is not None:
        entrance = style.materialize(top, run_time=d.t(0.6), seed=3)
        d.scene.add(top)
        d.play(entrance)
    entrance = style.materialize(rows, run_time=d.t(1.1))
    d.scene.add(rows)
    d.play(entrance)
    _light_up(d, glow)
    if caps is not None:
        entrance = style.materialize(caps, run_time=d.t(0.7), seed=5)
        d.scene.add(caps)
        d.play(entrance)
    d.stage = VGroup(glow, layout)
    d.scene.wait(d.t(_reading_time(" ".join([*lines, kicker or "", subtitle or ""]))))


# -- section -------------------------------------------------------------------------------
@handler("section")
def section(d: Any, label: str, color: str) -> None:
    d.clear_stage()
    tint = d.role(color)
    dot = style.glow_dot(tint, radius=0.08)
    name = _caps(d, f"// {label}", SECTION_SIZE, tint)
    layout = VGroup(dot, name).arrange(RIGHT, buff=0.35)
    d.fit(layout)

    dot.save_state()
    dot.scale(0.05).set_opacity(0)
    d.scene.add(dot)
    d.play(Restore(dot, rate_func=style.snap), run_time=0.5)
    glyphs = style.leaves(name)
    y = name.get_center()[1]
    d.scene.add(name)
    d.play(_Typing(name, glyphs, [y] * len(glyphs), None, 0.0,
                   run_time=d.t(max(0.5, SECONDS_PER_CHAR * len(glyphs)))))
    d.stage = layout
    d.scene.wait(d.t(_reading_time(label)))


# -- typewriter ----------------------------------------------------------------------------
@handler("typewriter")
def typewriter(d: Any, text: str, highlight: list[str], color: str) -> None:
    d.clear_stage()
    theme = d.theme
    tint = d.role(color)
    hot = {word_key(w) for w in highlight}
    font = _mono(d)
    width = wrap_width(34, config.frame_width)
    rows = VGroup(*[
        MarkupText(_spans(row, hot, tint, theme.text), font=font, font_size=TYPE_SIZE,
                   color=theme.text)
        for line in text.splitlines() for row in textwrap.wrap(line, width)
    ]).arrange(DOWN, buff=0.22, aligned_edge=LEFT)
    probe = Text("M", font=font, font_size=TYPE_SIZE)
    gap = probe.width * 0.25
    cursor = Rectangle(width=probe.width * 0.9, height=probe.height * 1.35, stroke_width=0)
    cursor.set_fill(theme.text, opacity=0.85)
    # room for the cursor right of the widest row and half a cursor above/below the rows
    room = Rectangle(width=rows.width + gap + cursor.width, height=rows.height + cursor.height)
    room.move_to(rows, LEFT)
    cursor.move_to(rows[0].get_left() + RIGHT * cursor.width / 2)
    before = room.width
    d.fit(VGroup(room, rows, cursor), card=True)
    gap *= room.width / before
    card = style.glass_card(room, theme)

    glyphs, ys = [], []
    for row in rows:
        parts = style.leaves(row)
        glyphs += parts
        ys += [row.get_center()[1]] * len(parts)
    opening = style.unfold(card)
    d.scene.add(card)
    d.play(opening, run_time=0.6)
    typed = VGroup(rows, cursor)
    d.scene.add(typed)
    d.play(_Typing(typed, glyphs, ys, cursor, gap,
                   run_time=d.t(min(6.0, max(0.8, SECONDS_PER_CHAR * len(glyphs))))))
    glow = _glow(d, _tinted(rows, tint), tint)
    _light_up(d, glow)
    for _ in range(3):  # the block cursor blinks
        d.play(cursor.animate(rate_func=rate_functions.there_and_back).set_fill(opacity=0),
               run_time=0.5)
    d.stage = VGroup(card, glow, rows, cursor)
    d.scene.wait(d.t(_reading_time(text)))
