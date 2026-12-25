"""Render handlers for the v0.6.0 `icons` effects (see colabgram.handlers).

Same conventions as colabgram.fx: clear the stage (``stamp`` keeps it), lay out and fit into
the Director's stage band *before* any entrance scatters the parts, leave ``director.stage``
pointing at everything on stage. Colors come from the theme roles; mono text uses
``theme.mono_font`` (or the brand frame's font).
"""

from __future__ import annotations

import math
import textwrap
from html import escape
from typing import Any

import numpy as np
from manim import (
    BOLD,
    DEGREES,
    DOWN,
    ITALIC,
    LEFT,
    RIGHT,
    TAU,
    ArcBetweenPoints,
    Circle,
    DashedVMobject,
    GrowFromCenter,
    MarkupText,
    Restore,
    Rotate,
    RoundedRectangle,
    SingleStringMathTex,
    Text,
    VGroup,
    VMobject,
    config,
    rate_functions,
)

from .. import style
from ..director import reading_time, wrap_width
from ..handlers import handler
from ..icons import icon as line_icon

FX_TIME = 1.0  # seconds held after an effect without a label
FILL = 0.85  # share of the stage band's width or height (whichever binds first) content takes


def _fill(d: Any, mob: Any, most: float) -> Any:
    """Scale ``mob`` up or down to ``FILL`` of the stage band, at most ``most`` times its
    designed size (a single short item stays readable, not huge), then center it there."""
    factor = min(most, FILL * d.max_w / max(mob.width, 1e-6), FILL * d.max_h / max(mob.height, 1e-6))
    mob.scale(factor)
    return d.fit(mob)


def _mono_caps(d: Any, text: str, size: int, color: str) -> MarkupText:
    """Letter-spaced mono caps (labels under heroes, numbers and tiles)."""
    return MarkupText(
        f'<span letter_spacing="3072">{escape(text.upper())}</span>',
        font=d.theme.mono_font or style.BRAND_FONT,
        font_size=size,
        color=color,
    )


def _appear(mob: Any, scale: float = 0.3) -> Restore:
    """``mob`` pops from small and transparent to its place (caller adds it to the scene)."""
    mob.save_state()
    mob.scale(scale).set_opacity(0)
    return Restore(mob, rate_func=style.snap)


def _enter_label(d: Any, label: Any) -> None:
    if label is not None:
        entrance = style.materialize(label, run_time=d.t(0.7), seed=5)
        d.scene.add(label)
        d.play(entrance)


def _hold(d: Any, text: str | None) -> None:
    d.scene.wait(d.t(FX_TIME + (reading_time(text) if text else 0.0)))


# -- hero ---------------------------------------------------------------------------------------
@handler("hero")
def hero(d: Any, icon: str, label: str | None, color: str, orbit: bool, seconds: float) -> None:
    d.clear_stage()
    theme = d.theme
    tint = d.role(color)
    radius, ring_radius, dot_radius = 1.0, 1.45, 0.06
    disc = Circle(radius=radius, stroke_width=0).set_fill(tint, opacity=1)
    glow = style.halo(disc, tint, layers=5, width=4.0) if theme.glow else VGroup()
    glyph = line_icon(icon, theme.background, size=radius * 1.05)
    ring = DashedVMobject(Circle(radius=ring_radius), num_dashes=40, dashed_ratio=0.55)
    ring.set_stroke(tint, width=3, opacity=0.85)
    dots = VGroup()
    if orbit:
        dot_color = theme.accent if color != "accent" else theme.secondary
        for k in range(3):
            angle = TAU * k / 3 + TAU / 4
            spot = ring_radius * np.array([math.cos(angle), math.sin(angle), 0.0])
            dots.add(style.glow_dot(dot_color, radius=dot_radius).move_to(spot))
    # the dots' glow reaches 4.5 radii past the ring at every angle they turn through
    reach = Circle(radius=ring_radius + (4.5 * dot_radius if orbit else 0.0)).set_stroke(opacity=0)
    medal = VGroup(reach, glow, disc, glyph, ring, dots)
    cap = _mono_caps(d, label, 26, theme.text) if label else None
    VGroup(medal, *([cap] if cap else [])).arrange(DOWN, buff=0.45)
    _fill(d, VGroup(medal, *([cap] if cap else [])), most=2.0)
    center = disc.get_center()

    core = VGroup(glow, disc)
    opening = GrowFromCenter(core, rate_func=style.snap)
    d.scene.add(core)
    d.play(opening, run_time=0.6)
    entrance = style.materialize(glyph, run_time=d.t(0.8))
    d.scene.add(glyph)
    d.play(entrance)
    turning = VGroup(ring, dots)
    popping = _appear(turning, 0.6)
    d.scene.add(turning)
    d.play(popping, run_time=0.6)
    _enter_label(d, cap)
    d.play(Rotate(turning, angle=-TAU * seconds / 8, about_point=center,
                  rate_func=rate_functions.linear), run_time=seconds)
    d.stage = VGroup(core, glyph, turning, *([cap] if cap else []))
    _hold(d, label)


# -- tiles --------------------------------------------------------------------------------------
def _auto_columns(d: Any, count: int) -> int:
    aspect = d.max_w / max(d.max_h, 1e-6)
    return min(count, 4 if aspect > 1.4 else 3 if aspect > 0.8 else 2)


@handler("tiles")
def tiles(d: Any, items: list[Any], columns: int | None, color: str) -> None:
    d.clear_stage()
    theme = d.theme
    tint = d.role(color)
    side = 1.6
    cells, boxes, glyphs, labels = VGroup(), [], [], []
    for item in items:
        name, text = (item, None) if isinstance(item, str) else (item["icon"], item["label"])
        tile = RoundedRectangle(corner_radius=0.3, width=side, height=side)
        tile.set_fill(tint, opacity=0.12).set_stroke(tint, width=2.5, opacity=0.9)
        box = VGroup(style.halo(tile, tint, layers=3, width=1.5), tile) if theme.glow else VGroup(tile)
        glyph = line_icon(name, tint, size=side * 0.45).move_to(tile)
        parts = [VGroup(box, glyph)]
        label = None
        if text:
            label = Text(text, font=theme.mono_font or style.BRAND_FONT, font_size=24,
                         color=theme.muted)
            parts.append(label)
        cells.add(VGroup(*parts).arrange(DOWN, buff=0.25))
        boxes.append(box)
        glyphs.append(glyph)
        labels.append(label)
    cols = min(columns or _auto_columns(d, len(items)), len(items))
    cells.arrange_in_grid(cols=cols, buff=(0.6, 0.5))
    _fill(d, cells, most=1.8)

    for box, glyph, label in zip(boxes, glyphs, labels):
        opening = _appear(box)
        d.scene.add(box)
        d.play(opening, run_time=0.45)
        entrance = style.materialize(glyph, run_time=d.t(0.5))
        d.scene.add(glyph)
        d.play(entrance)
        _enter_label(d, label)
    d.stage = cells
    _hold(d, " ".join(item["label"] for item in items if isinstance(item, dict)) or None)


# -- bignum -------------------------------------------------------------------------------------
def _swoosh(start: np.ndarray, end: np.ndarray, color: str) -> tuple[VMobject, VMobject]:
    """A smile-shaped curve from ``start`` to ``end`` and the arrow head at its end."""
    curve = ArcBetweenPoints(start, end, angle=0.5).set_stroke(color, width=6)
    tip = curve.get_end()
    back = curve.point_from_proportion(0.97) - tip
    back = back / max(np.linalg.norm(back), 1e-6) * 0.32
    rot = lambda v, a: np.array([v[0] * math.cos(a) - v[1] * math.sin(a),  # noqa: E731
                                 v[0] * math.sin(a) + v[1] * math.cos(a), 0.0])
    head = VMobject().set_points_as_corners([tip + rot(back, 0.5), tip, tip + rot(back, -0.5)])
    return curve, head.set_stroke(color, width=6)


@handler("bignum")
def bignum(d: Any, text: str, prefix: str | None, label: str | None, swoosh: bool,
           color: str) -> None:
    d.clear_stage()
    theme = d.theme
    tint = d.role(color)
    main = Text(text, font=theme.font, weight=BOLD, font_size=200, color=tint)
    pre = None
    if prefix:
        pre = Text(prefix, font=theme.font, weight=BOLD, font_size=200, color=tint)
        pre.set_fill(opacity=0.4)
    word = VGroup(*([pre] if pre else []), main).arrange(RIGHT, buff=0.15, aligned_edge=DOWN)
    curve = head = None
    if swoosh:
        y = word.get_bottom()[1] - 0.35
        curve, head = _swoosh(np.array([word.get_left()[0] + 0.2 * word.width, y, 0.0]),
                              np.array([word.get_right()[0], y + 0.15, 0.0]), theme.accent)
    cap = _mono_caps(d, label, 30, theme.muted) if label else None
    body = VGroup(word, *([curve, head] if swoosh else []))
    _fill(d, VGroup(body, *([cap] if cap else [])).arrange(DOWN, buff=0.45), most=1.6)
    glow = style.halo(main, tint, layers=5, width=4.0) if theme.glow else VGroup()

    entrance = style.materialize(word, run_time=d.t(1.0))
    d.scene.add(word)
    d.play(entrance)
    shine = _appear(glow, 1.15)
    d.scene.add(glow)
    d.scene.bring_to_front(word)
    d.play(shine, run_time=0.6)
    if swoosh:
        d.scene.add(curve)  # drawn by the trace, kept on stage after it
        d.play(style.light_trace(curve, theme, theme.accent, run_time=d.t(0.8)))
        opening = GrowFromCenter(head, rate_func=style.snap)
        d.scene.add(head)
        d.play(opening, run_time=0.3)
    _enter_label(d, cap)
    d.stage = VGroup(glow, word, *([curve, head] if swoosh else []), *([cap] if cap else []))
    _hold(d, label)


# -- stamp --------------------------------------------------------------------------------------
@handler("stamp")
def stamp(d: Any, text: str, angle: float, color: str) -> None:
    theme = d.theme
    tint = d.role(color)
    word = Text(text.upper(), font=theme.mono_font or style.BRAND_FONT, weight=BOLD,
                font_size=44, color=tint)
    inner = RoundedRectangle(corner_radius=0.1, width=word.width + 0.6, height=word.height + 0.45)
    inner.set_fill(tint, opacity=0.1).set_stroke(tint, width=4)
    outer = RoundedRectangle(corner_radius=0.16, width=inner.width + 0.24, height=inner.height + 0.24)
    outer.set_stroke(tint, width=2, opacity=0.7)
    glow = style.halo(outer, tint, layers=3, width=2.0) if theme.glow else VGroup()
    badge = VGroup(glow, outer, inner, word).rotate(angle * DEGREES)
    badge.scale(min(1.0, d.max_w * 0.7 / badge.width, d.max_h * 0.35 / badge.height))

    under = d.stage
    if under is None:
        badge.move_to(d.stage_center)
    else:
        _place_clear_of_text(d, badge, under)

    slam = _appear(badge, 2.4)
    d.scene.add(badge)
    d.play(slam, run_time=0.45)
    d.stage = badge if under is None else VGroup(under, badge)
    _hold(d, None)


def _box(mob: Any) -> tuple[float, float, float, float]:
    return mob.get_left()[0], mob.get_bottom()[1], mob.get_right()[0], mob.get_top()[1]


def _overlap(a: tuple[float, ...], b: tuple[float, ...]) -> float:
    """Area shared by two (left, bottom, right, top) boxes."""
    return max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[1], b[1]))


def _place_clear_of_text(d: Any, badge: Any, under: Any) -> None:
    """Put ``badge`` inside the stage band where it covers none of ``under``'s text: first over
    the lower right corner of ``under``, then each corner of the band; when every spot covers
    text the badge shrinks (down to 40%) and tries again, else the least covering spot wins."""
    left, right = d.stage_center[0] - d.max_w / 2, d.stage_center[0] + d.max_w / 2
    low, high = d.stage_center[1] - d.max_h / 2, d.stage_center[1] + d.max_h / 2
    texts = [_box(p) for p in under.get_family()
             if isinstance(p, (Text, MarkupText, SingleStringMathTex))]

    def spots() -> list[np.ndarray]:
        w, h = badge.width, badge.height
        x0, y0 = under.get_corner(DOWN + RIGHT)[:2]
        x0 -= w * 0.3
        wanted = [(x0, y0)] + [(x, y) for y in (low + h / 2, high - h / 2)
                               for x in (right - w / 2, left + w / 2)]
        return [np.array([min(max(x, left + w / 2), right - w / 2),
                          min(max(y, low + h / 2), high - h / 2), 0.0]) for x, y in wanted]

    best = None
    for _ in range(5):
        for spot in spots():
            badge.move_to(spot)
            covered = sum(_overlap(_box(badge), t) for t in texts)
            if covered == 0.0:
                return
            if best is None or covered < best[0]:
                best = (covered, spot, badge.width)
        badge.scale(0.8)
    badge.scale(best[2] / badge.width).move_to(best[1])


# -- highlight ----------------------------------------------------------------------------------
@handler("highlight")
def highlight(d: Any, text: str, color: str) -> None:
    d.clear_stage()
    theme = d.theme
    tint = d.role(color)
    wrapped = textwrap.fill(text, wrap_width(24, config.frame_width))
    words = Text(wrapped, font=theme.font, weight=BOLD, slant=ITALIC, font_size=64,
                 color=theme.background, line_spacing=0.9)
    band = RoundedRectangle(corner_radius=0.18, width=words.width + 0.7, height=words.height + 0.45)
    band.set_fill(tint, opacity=1).set_stroke(width=0).move_to(words)
    glow = style.halo(band, tint, layers=4, width=3.0) if theme.glow else VGroup()
    _fill(d, VGroup(glow, band, words), most=1.5)

    marker = VGroup(glow, band)
    marker.save_state()
    marker.stretch(0.02, 0, about_edge=LEFT)
    d.scene.add(marker)
    d.play(Restore(marker, rate_func=style.glide), run_time=0.7)
    entrance = style.materialize(words, run_time=d.t(0.9))
    d.scene.add(words)
    d.play(entrance)
    d.stage = VGroup(marker, words)
    _hold(d, text)
