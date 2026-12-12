"""Render handlers of the numberline engine (see colabgram.handlers).

Layout is built in design units (a 12-unit line), then fitted to the stage as a whole, so
it works in landscape, vertical and square frames. Everything that will ever be on stage
(arcs, markers, every version of the live equation) is part of the fitted layout; only
what is actually shown is added to the scene and kept in ``director.stage``.
Motion: glass card unfolds, the light pen traces lines and arcs, labels materialize,
the old equation dissolves.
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
    ArcBetweenPoints,
    Circle,
    Dot,
    GrowFromCenter,
    Line,
    Mobject,
    MoveAlongPath,
    Triangle,
    VGroup,
    VMobject,
    rate_functions,
)

from .. import style
from ..director import CARD_MARGIN, _nice_step, reading_time
from ..handlers import handler
from ..mathtext import build_equation
from .spec import chain_labels, chain_values, hop_equation, sum_equation

LENGTH = 12.0  # design length of a single number line
CHAIN_LENGTH = 9.0  # wide stages; tall ones use CHAIN_LENGTH_TALL so the numerals stay larger
CHAIN_LENGTH_TALL = 6.0
CHAIN_GAP = 1.25  # between stacked chain lines
LABEL_SIZE = 26
DOTS_LABEL_SIZE = 30  # 0-10 (at most 0-20): room for larger numerals
CHAIN_LABEL_SIZE = 32
CHAIN_CAPTION_SIZE = 32
FACTOR_SIZE = 34
RESULT_SHARE = 0.55  # the result's width per line length: its spotlight enters 1.6x larger
TICK = 0.12
LABEL_GAP = 0.42  # line to the center of its numerals


# -- shared pieces ------------------------------------------------------------------------
def _mapper(line: Line, lo: float, hi: float) -> Callable[[float], np.ndarray]:
    """Value -> point on ``line``; follows the line when the layout is fitted."""

    def at(value: float) -> np.ndarray:
        a, b = line.get_start(), line.get_end()
        return a + (b - a) * (value - lo) / (hi - lo)

    return at


def _ruler(
    d: Any, lo: float, hi: float, length: float, ticks: list[float], labelled: list[float],
    fmt: Callable[[float], str], font: int = LABEL_SIZE,
) -> tuple[Line, VGroup, dict[float, VMobject], Callable[[float], np.ndarray]]:
    theme = d.theme
    line = Line(LEFT * length / 2, RIGHT * length / 2, stroke_width=3).set_stroke(theme.text)
    at = _mapper(line, lo, hi)
    marks = VGroup()
    for v in ticks:
        size = TICK * (1.6 if v in labelled else 1.0)
        marks.add(Line(at(v) + DOWN * size, at(v) + UP * size, stroke_width=2).set_stroke(theme.text))
    labels = {}
    for v in labelled:
        label = d.text(fmt(v), font, theme.muted if theme.glow else theme.text, width=200)
        labels[v] = label.move_to(at(v) + DOWN * LABEL_GAP)
    return line, marks, labels, at


def _integers(lo: int, hi: int) -> list[int]:
    return list(range(lo, hi + 1))


def _show(d: Any, mob: Mobject, run_time: float = 0.8, seed: int = 7) -> None:
    entrance = style.materialize(mob, run_time=d.t(run_time), seed=seed)
    d.scene.add(mob)
    d.play(entrance)


def _swap(d: Any, old: Mobject | None, new: Mobject, run_time: float = 0.7,
          also: list[Mobject] = ()) -> None:
    """The old equation dissolves while the new one materializes (with ``also``)."""
    anims = [style.dissolve(old, run_time=d.t(run_time))] if old is not None else []
    entrances = [style.materialize(mob, run_time=d.t(run_time), seed=7 + i)
                 for i, mob in enumerate([new, *also])]
    d.scene.add(new, *also)
    d.play(*anims, *entrances)
    if old is not None:
        d.scene.remove(*old.get_family())


def _arc(a: np.ndarray, b: np.ndarray, rise: float) -> ArcBetweenPoints:
    """Arc from ``a`` to ``b`` bulging upwards by ``rise``."""
    chord = float(np.linalg.norm(b - a))
    angle = 4 * math.atan(2 * rise / max(chord, 1e-6))
    return ArcBetweenPoints(a, b, angle=-angle if b[0] > a[0] else angle)


def _tip(arc: VMobject, color: str, size: float) -> VMobject:
    end = arc.get_end()
    direction = end - arc.point_from_proportion(0.95)
    tip = Triangle(stroke_width=0).set_fill(color, opacity=1).scale(size)
    tip.rotate(math.atan2(direction[1], direction[0]) - PI / 2)
    return tip.move_to(end)


def _card(d: Any, layout: Mobject) -> VGroup:
    """Fit ``layout`` so its glass card, not just the content, stays in the stage band.

    ``d.fit`` would let the card's margin reach over the title's subtitle.
    """
    room_w, room_h = d.max_w - 2 * CARD_MARGIN, d.max_h - 2 * CARD_MARGIN
    layout.scale(min(1.0, room_w / max(layout.width, 1e-6), room_h / max(layout.height, 1e-6)))
    layout.move_to(d.stage_center)
    card = style.glass_card(layout, d.theme, buff=CARD_MARGIN)
    opening = style.unfold(card)
    d.scene.add(card)
    d.play(opening, run_time=0.6)
    return card


def _pulse(d: Any, target: Mobject, color: str) -> None:
    ring = Circle(radius=max(target.width, target.height) * 0.7, stroke_width=4)
    ring.set_stroke(color, opacity=0.9).move_to(target)
    d.scene.add(ring)
    d.play(ring.animate(rate_func=rate_functions.ease_out_cubic).scale(2.2).set_stroke(opacity=0),
           run_time=0.5)
    d.scene.remove(*ring.get_family())


# -- numberline ------------------------------------------------------------------------------
@handler("numberline")
def numberline(
    d: Any,
    range: list[int],  # noqa: A002
    start: int | None,
    hops: list[int],
    marks: list[int],
    mirror: list[int],
    equation: bool,
    caption: str | None,
) -> None:
    d.clear_stage()
    theme = d.theme
    lo, hi = range
    span = hi - lo
    unit = LENGTH / span
    every = 1 if span <= 20 else (2 if span <= 30 else 5)
    stops = [start] if start is not None else []
    for hop in hops:
        stops.append(stops[-1] + hop)
    important = {*stops, *marks, *mirror, *(-n for n in mirror)}
    integers = _integers(lo, hi)
    labelled = sorted({v for v in integers if v % every == 0} | {lo, hi} | important)
    line, ticks, labels, at = _ruler(d, lo, hi, LENGTH, integers, labelled, lambda v: f"{int(v)}")

    arcs, tips = [], []
    for i, hop in enumerate(hops):
        rise = unit * min(0.5 * abs(hop), 1.5)
        arc = _arc(at(stops[i]), at(stops[i + 1]), rise)
        color = theme.primary if hop > 0 else theme.secondary
        arc.set_stroke(color, width=4)
        arcs.append(arc)
        tips.append(_tip(arc, color, 0.11))
    mirror_arcs = []
    for n in mirror:
        arc = _arc(at(n), at(-n), unit * min(0.35 * n, 2.0))
        mirror_arcs.append(arc.set_stroke(theme.secondary, width=3))
    top = max([0.7, *(a.get_top()[1] for a in arcs + mirror_arcs)])
    axis = None
    if mirror:
        axis = Line(at(0) + DOWN * 0.3, at(0) + UP * (top + 0.1), stroke_width=2.5)
        axis.set_stroke(theme.accent, opacity=0.8)
    mark_dots = [style.glow_dot(theme.accent, radius=0.09).move_to(at(m)) for m in marks]
    mirror_dots = [style.glow_dot(theme.primary, radius=0.09).move_to(at(n)) for n in mirror]
    marker = None
    if hops:  # rides above the arcs it draws
        marker = style.glow_dot(theme.accent, radius=0.1).move_to(at(start)).set_z_index(1)

    eqs: list[VMobject] = []
    if hops and equation:
        texts = [str(start)] + [hop_equation(start, s - start) for s in stops[1:]]
        for tex in texts:
            eq, _ = build_equation(tex, theme.text, [], theme.accent, scale=1.3)
            eqs.append(eq.move_to(UP * (top + 0.4 + eq.height / 2)))
    cap = d.text(caption, 30, theme.muted, width=56) if caption else None
    if cap:
        cap.next_to(VGroup(*labels.values()), DOWN, buff=0.45)

    layout = VGroup(line, ticks, *labels.values(), *arcs, *tips, *mirror_arcs, *mark_dots,
                    *mirror_dots, *eqs, *([axis] if axis else []), *([marker] if marker else []),
                    *([cap] if cap else []))
    card = _card(d, layout)
    shown: list[Mobject] = [card]

    d.play(style.light_trace(line, theme, theme.primary, run_time=d.t(1.2)))
    numerals = VGroup(ticks, *labels.values())
    _show(d, numerals, run_time=0.9)
    shown += [line, numerals]
    if cap:
        _show(d, cap, run_time=0.7, seed=3)
        shown.append(cap)

    if mirror:
        d.play(style.light_trace(axis, theme, theme.accent, run_time=d.t(0.6)))
        shown.append(axis)
    for n, dot, arc in zip(mirror, mirror_dots, mirror_arcs):
        _show(d, dot, run_time=0.5)
        d.play(labels[n].animate.set_color(theme.primary).scale(1.2), run_time=0.4)
        twin = dot.copy()
        path = arc.copy()
        d.scene.add(twin)
        d.play(style.light_trace(arc, theme, theme.secondary, run_time=d.t(1.0)),
               MoveAlongPath(twin, path, rate_func=style.glide), run_time=1.0)
        d.play(labels[-n].animate.set_color(theme.secondary).scale(1.2), run_time=0.4)
        _pulse(d, twin, theme.secondary)
        shown += [dot, arc, twin]

    for m, dot in zip(marks, mark_dots):
        _show(d, dot, run_time=0.5)
        d.play(labels[m].animate.set_color(theme.accent).scale(1.25), run_time=0.4)
        shown.append(dot)

    if hops:
        _show(d, marker, run_time=0.6)
        shown.append(marker)
        current = None
        if eqs:
            _swap(d, None, eqs[0])
            current = eqs[0]
        for i, (arc, tip) in enumerate(zip(arcs, tips)):
            path = arc.copy()
            color = arc.get_stroke_color()
            d.play(style.light_trace(arc, theme, color, run_time=d.t(0.8)),
                   MoveAlongPath(marker, path, rate_func=style.glide), run_time=0.8)
            d.play(GrowFromCenter(tip, rate_func=style.snap), run_time=0.3)
            shown += [arc, tip]
            if eqs:
                _swap(d, current, eqs[i + 1], run_time=0.5)
                current = eqs[i + 1]
        _pulse(d, marker, theme.accent)
        d.play(labels[stops[-1]].animate.set_color(theme.accent).scale(1.3), run_time=0.4)
        if current is not None:
            ring, breathe = style.spotlight(current, theme)
            d.scene.add(ring)
            d.play(breathe)
            shown += [current, ring]
    d.stage = VGroup(*shown)
    d.scene.wait(d.t(0.8 + (reading_time(caption) if caption else 0.0)))


# -- numberline_dots --------------------------------------------------------------------------
@handler("numberline_dots")
def numberline_dots(d: Any, groups: list[int], caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    total = sum(groups)
    hi = max(10, total)
    unit = LENGTH / hi
    values = _integers(0, hi)
    line, ticks, labels, at = _ruler(d, 0, hi, LENGTH, values, values, lambda v: f"{int(v)}",
                                     font=DOTS_LABEL_SIZE)
    colors = (theme.primary, theme.secondary, theme.accent)
    radius = min(0.24, unit * 0.3)
    dot_y = 0.45 + radius
    rows, brackets, numerals, sums = [], [], [], []
    n = 0
    for i, size in enumerate(groups):
        color = colors[i % len(colors)]
        row = VGroup(*[
            Dot(at(k) + UP * dot_y, radius=radius, color=color) for k in range(n + 1, n + size + 1)
        ])
        y = dot_y + radius + 0.25
        bracket = Line(at(n + 0.6) + UP * y, at(n + size + 0.4) + UP * y, stroke_width=4)
        bracket.set_stroke(color)
        numeral = d.text(str(size), 34, color, width=200).next_to(bracket, UP, buff=0.15)
        rows.append(row)
        brackets.append(bracket)
        numerals.append(numeral)
        n += size
    top = max(m.get_top()[1] for m in numerals)
    for i in range(len(groups)):
        eq, _ = build_equation(sum_equation(groups[: i + 1]), theme.text, [], theme.accent, scale=1.3)
        sums.append(eq.move_to(UP * (top + 0.45 + eq.height / 2)))
    cap = d.text(caption, 30, theme.muted, width=56) if caption else None
    if cap:
        cap.next_to(VGroup(*labels.values()), DOWN, buff=0.45)

    layout = VGroup(line, ticks, *labels.values(), *rows, *brackets, *numerals, *sums,
                    *([cap] if cap else []))
    card = _card(d, layout)
    shown: list[Mobject] = [card]
    d.play(style.light_trace(line, theme, theme.primary, run_time=d.t(1.0)))
    marks = VGroup(ticks, *labels.values())
    _show(d, marks, run_time=0.9)
    shown += [line, marks]
    if cap:
        _show(d, cap, run_time=0.7, seed=3)
        shown.append(cap)

    current = None
    n = 0
    for i, (row, bracket, numeral) in enumerate(zip(rows, brackets, numerals)):
        # the sum on screen always counts the dots on screen
        _swap(d, current, sums[i], run_time=0.9, also=[row])
        current = sums[i]
        counted = [labels[k] for k in range(n + 1, n + len(row) + 1)]
        d.play(*[label.animate.set_color(row[0].get_color()) for label in counted], run_time=0.4)
        d.play(style.light_trace(bracket, theme, bracket.get_stroke_color(), run_time=d.t(0.5)))
        _show(d, numeral, run_time=0.5, seed=i + 11)
        shown += [row, bracket, numeral]
        n += len(row)
    _pulse(d, labels[total], theme.accent)
    ring, breathe = style.spotlight(labels[total], theme)
    d.scene.add(ring)
    d.play(breathe)
    shown += [current, ring]
    d.stage = VGroup(*shown)
    d.scene.wait(d.t(0.8 + (reading_time(caption) if caption else 0.0)))


# -- numberline_chain -------------------------------------------------------------------------
def _decimals(step: float) -> int:
    dec = max(0, math.ceil(-math.log10(step) - 1e-9))
    return dec + (1 if abs(round(step * 10**dec) - step * 10**dec) > 1e-9 else 0)


def _fmt(value: float, dec: int) -> str:
    text = f"{value:.{dec}f}"
    return text[1:] if text.startswith("-") and float(text) == 0 else text


@handler("numberline_chain")
def numberline_chain(
    d: Any, functions: list[str], x: float, dx: float, labels: list[str], caption: str | None
) -> None:
    d.clear_stage()
    theme = d.theme
    values = chain_values(functions, x, dx)
    names = labels or chain_labels(len(functions))
    deltas = [b - a for a, b in values]
    window = max(abs(v) for v in deltas) * 2.4
    step = _nice_step(window)
    dec = _decimals(step)
    colors = (theme.primary, theme.secondary, theme.accent)
    wide = d.max_w > 1.5 * d.max_h  # landscape: names beside the lines, result beside the caption
    length = CHAIN_LENGTH if wide else CHAIN_LENGTH_TALL
    gap = CHAIN_GAP if wide else 1.6

    lines, rulers, bars, dots, name_labels = [], [], [], [], []
    for i, ((a, b), name) in enumerate(zip(values, names)):
        mid = (a + b) / 2
        lo, hi = mid - window / 2, mid + window / 2
        ticks = [k * step for k in np.arange(math.ceil(lo / step), math.floor(hi / step) + 1)]
        line, marks, numerals, at = _ruler(
            d, lo, hi, length, ticks, ticks, lambda v: _fmt(v, dec), font=CHAIN_LABEL_SIZE
        )
        group = VGroup(line, marks, *numerals.values()).shift(DOWN * gap * i)
        color = colors[i % len(colors)]
        bar = Line(at(a), at(b) if b != a else at(a) + RIGHT * 1e-3, stroke_width=9)
        bar.set_stroke(color, opacity=0.9)
        dot = style.glow_dot(color, radius=0.08).move_to(at(a))
        label = d.text(name, CHAIN_LABEL_SIZE, color, width=200)
        if wide:
            label.next_to(line, LEFT, buff=0.4)
        else:
            label.next_to(line.get_left(), UP, buff=0.3).align_to(line, LEFT)
        lines.append(line)
        rulers.append(group)
        bars.append(bar)
        dots.append(dot)
        name_labels.append(label)
    connectors, factors = [], []
    for i in range(len(values) - 1):
        pair = VGroup(*[
            Line(bars[i].get_start(), bars[i + 1].get_start(), stroke_width=2),
            Line(bars[i].get_end(), bars[i + 1].get_end(), stroke_width=2),
        ]).set_stroke(theme.muted if theme.glow else theme.text, opacity=0.7)
        connectors.append(pair)
        ratio = deltas[i + 1] / deltas[i] if deltas[i] else 0.0
        factor = d.text(f"× {ratio:.2f}", FACTOR_SIZE, colors[(i + 1) % len(colors)], width=200)
        if wide:  # beside the lines, clear of the last numerals
            factor.next_to(lines[i].get_right() + DOWN * gap / 2, RIGHT, buff=0.6)
        else:
            factor.move_to(lines[i].get_right() + DOWN * gap / 2 + LEFT * factor.width / 2)
        factors.append(factor)
    ratios = [f"{deltas[i + 1] / deltas[i]:.2f}" if deltas[i] else "0.00"
              for i in range(len(values) - 1)]
    tex = r"\frac{\Delta y}{\Delta x} \approx " + r" \times ".join(ratios)
    if len(ratios) > 1:
        tex += f" = {deltas[-1] / deltas[0]:.2f}"
    result, _ = build_equation(tex, theme.text, [], theme.accent, scale=1.1)
    if result.width > RESULT_SHARE * length:
        result.scale_to_fit_width(RESULT_SHARE * length)
    cap = (d.text(caption, CHAIN_CAPTION_SIZE, theme.muted, width=30 if wide else 40)
           if caption else None)
    if wide:  # one row under the lines: result, then the caption beside it
        row = VGroup(result, *([cap] if cap else [])).arrange(RIGHT, buff=0.6)
        row.next_to(VGroup(*rulers), DOWN, buff=0.45)
    else:
        result.next_to(rulers[-1], DOWN, buff=0.5)
        if cap:
            cap.next_to(result, DOWN, buff=0.35)

    layout = VGroup(*rulers, *bars, *dots, *name_labels, *connectors, *factors, result,
                    *([cap] if cap else []))
    card = _card(d, layout)
    shown: list[Mobject] = [card]
    for i, (line, ruler, label) in enumerate(zip(lines, rulers, name_labels)):
        rest = VGroup(*ruler[1:], label)
        entrance = style.materialize(rest, run_time=d.t(0.8), seed=i)
        d.scene.add(rest)
        d.play(style.light_trace(line, theme, theme.primary, run_time=d.t(0.8)), entrance)
        shown += [line, rest]
    dots_group = VGroup(*dots)
    _show(d, dots_group, run_time=0.6)
    shown.append(dots_group)

    d.play(style.light_trace(bars[0], theme, bars[0].get_stroke_color(), run_time=d.t(0.8)))
    shown.append(bars[0])
    for i, (pair, factor) in enumerate(zip(connectors, factors)):
        d.play(*[style.light_trace(c, theme, theme.accent, run_time=d.t(0.7)) for c in pair])
        d.play(style.light_trace(bars[i + 1], theme, bars[i + 1].get_stroke_color(),
                                 run_time=d.t(0.8)))
        _show(d, factor, run_time=0.5, seed=i + 5)
        shown += [pair, bars[i + 1], factor]
    _show(d, result, run_time=0.9)
    ring, breathe = style.spotlight(result, theme)
    d.scene.add(ring)
    d.play(breathe)
    shown += [result, ring]
    if cap:
        _show(d, cap, run_time=0.7, seed=3)
        shown.append(cap)
    d.stage = VGroup(*shown)
    d.scene.wait(d.t(1.0 + (reading_time(caption) if caption else 0.0)))
