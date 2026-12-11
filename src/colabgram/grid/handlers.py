"""Render handlers of the grid engine (see colabgram.handlers).

Countable things on a grid, in colabgram's motion language: outlines are drawn by the light
pen, parts materialize, counters and labels sit on a glass card under the figure, and the
stage leaves through the director's light sweep. Layout is automatic: the footer card is
built first and the figure is sized to the stage area left above it, in every format.
"""

from __future__ import annotations

import math
from typing import Any

from manim import (
    DOWN,
    LEFT,
    RIGHT,
    UP,
    Dot,
    LaggedStart,
    Line,
    Rectangle,
    Restore,
    RoundedRectangle,
    Square,
    VGroup,
    VMobject,
)

from .. import style
from ..handlers import handler
from ..mathtext import build_equation

GAP = 0.45  # between the figure and its footer card
CARD_BUFF = 0.25
MAX_STEPS = 24  # at most this many fill steps are played; more cells are batched


# -- shared pieces ------------------------------------------------------------------------
class _Slot:
    """A text whose place and scale are fixed at layout time from its widest value."""

    def __init__(self, d: Any, values: list[str], size: int = 34, color: str | None = None) -> None:
        self.d, self.size, self.color = d, size, color
        self.ref = max((self._make(v) for v in values), key=lambda m: m.width)
        self.width0 = self.ref.width
        self.mob: VMobject | None = None

    def _make(self, value: str) -> VMobject:
        return self.d.text(value, self.size, self.color, width=60)

    def set(self, value: str, seed: int = 3) -> None:
        """Show ``value``: the first time it materializes, later it replaces the old text."""
        k = self.ref.width / max(self.width0, 1e-6)
        new = self._make(value).scale(k).move_to(self.ref)
        if self.mob is None:
            self.mob = new
            entrance = style.materialize(new, run_time=self.d.t(0.5), seed=seed)
            self.d.scene.add(new)
            self.d.play(entrance)
        else:
            self.mob.become(new)


def _palette(d: Any) -> list[str]:
    t = d.theme
    return [t.primary, t.secondary, t.accent, t.text]


def _footer(d: Any, slots: list[_Slot], label: str | None, caption: str | None):  # noqa: ANN202
    """(footer group or None, label mobject or None, caption mobject or None)."""
    parts: list[VMobject] = [s.ref for s in slots]
    eq = cap = None
    if label:
        eq, _ = build_equation(label, d.theme.text, [], d.theme.accent, scale=1.1)
        parts.append(eq)
    if caption:
        cap = d.text(caption, 26, d.theme.muted, width=56)
        parts.append(cap)
    footer = VGroup(*parts).arrange(DOWN, buff=0.3) if parts else None
    return footer, eq, cap


def _place(d: Any, figure: VMobject, footer: VGroup | None) -> None:
    """Shrink ``figure`` to the stage area above the footer (never enlarge it, so a scene
    keeps the engine's unit size), then fit the whole layout."""
    reserved = footer.height + GAP + 2 * CARD_BUFF if footer is not None else 0.0
    avail_h = max(d.max_h - reserved, d.max_h * 0.4)
    figure.scale(min(1.0, d.max_w / max(figure.width, 1e-6), avail_h / max(figure.height, 1e-6)))
    layout = VGroup(figure, *([footer] if footer is not None else []))
    layout.arrange(DOWN, buff=GAP + CARD_BUFF)
    d.fit(layout)


def _open_card(d: Any, footer: VGroup | None) -> VGroup:
    if footer is None:
        return VGroup()
    card = style.glass_card(footer, d.theme, buff=CARD_BUFF)
    opening = style.unfold(card)
    d.scene.add(card)
    d.play(opening, run_time=0.5)
    return card


def _reveal(d: Any, *mobs: VMobject | None) -> list[VMobject]:
    shown = []
    for i, mob in enumerate(m for m in mobs if m is not None):
        entrance = style.materialize(mob, run_time=d.t(0.8), seed=5 + i)
        d.scene.add(mob)
        d.play(entrance)
        shown.append(mob)
    return shown


def _trace(d: Any, outline: VMobject, color: str, run_time: float = 1.2) -> VGroup:
    """Draw ``outline`` with the light pen; returns it with its glow (glow themes)."""
    d.play(style.light_trace(outline, d.theme, color, run_time=d.t(run_time)))
    glow = style.halo(outline, color, layers=3) if d.theme.glow else VGroup()
    d.scene.add(glow)
    return VGroup(glow, outline)


def _hold(d: Any, *texts: str | None) -> None:
    words = sum(len(t.split()) for t in texts if t)
    d.scene.wait(d.t(1.0 + 0.3 * words))


# -- grid_groups ---------------------------------------------------------------------------
def _cluster(size: int, color: str, spacing: float, radius: float) -> VGroup:
    cols = math.ceil(math.sqrt(size))
    dots = VGroup(*[Dot(radius=radius, color=color) for _ in range(size)])
    dots.arrange_in_grid(cols=cols, buff=spacing - 2 * radius)
    return dots


@handler("grid_groups")
def grid_groups(
    d: Any, groups: int, size: int, arrange: bool, label: str | None, caption: str | None
) -> None:
    d.clear_stage()
    colors = _palette(d)[:3]
    spacing, radius = 0.5, 0.15
    clusters = [_cluster(size, colors[i % 3], spacing, radius) for i in range(groups)]
    rings = VGroup()
    for i, dots in enumerate(clusters):
        ring = RoundedRectangle(corner_radius=0.2, width=dots.width + 0.4, height=dots.height + 0.4)
        ring.move_to(dots).set_stroke(colors[i % 3], width=2.5, opacity=0.8)
        ring.set_fill(colors[i % 3], opacity=0.08)
        rings.add(ring)
    boxes = VGroup(*[VGroup(r, c) for r, c in zip(rings, clusters)])
    per_row = groups if groups <= 5 else math.ceil(groups / 2)
    boxes.arrange_in_grid(cols=per_row, buff=0.45)
    array = VGroup(*[Dot(radius=radius) for _ in range(groups * size)])
    array.arrange_in_grid(rows=groups, cols=size, buff=spacing - 2 * radius)
    slot = Rectangle(
        width=max(boxes.width, array.width if arrange else 0.0),
        height=max(boxes.height, array.height if arrange else 0.0),
    )

    sums = [" + ".join([str(size)] * n) for n in range(1, groups + 1)]
    sums[-1] += f" = {groups * size}"
    counter = _Slot(d, sums)
    footer, eq, cap = _footer(d, [counter], label, caption)
    width0 = slot.width
    _place(d, slot, footer)
    k = slot.width / width0
    boxes.scale(k).move_to(slot)
    array.scale(k).move_to(slot)

    card = _open_card(d, footer)
    for i, (ring, dots) in enumerate(zip(rings, clusters)):
        opening = style.unfold(ring, run_time=0.4)
        d.scene.add(ring)
        entrance = style.materialize(dots, run_time=d.t(0.7), seed=i)
        d.scene.add(dots)
        d.play(opening, entrance)
        counter.set(sums[i], seed=i)
        d.scene.wait(d.t(0.3))
    stage = VGroup(card, *clusters)
    if arrange:
        moves = []
        for g, dots in enumerate(clusters):
            for j, dot in enumerate(dots):
                moves.append(dot.animate(rate_func=style.snap).move_to(array[g * size + j]))
        leave = style.dissolve(rings, run_time=0.6)
        d.play(leave, LaggedStart(*moves, lag_ratio=min(0.02, 1.0 / len(moves))), run_time=1.4)
        d.scene.remove(*rings.get_family())
    else:
        stage.add(rings)
    stage.add(counter.mob, *_reveal(d, eq, cap))
    d.stage = stage
    _hold(d, caption)


# -- grid_fill -------------------------------------------------------------------------
def _fill_steps(rows: int, cols: int, fill: int, by: str) -> list[list[tuple[int, int]]]:
    if by == "column":
        order = [[(r, c) for r in range(rows)] for c in range(cols)]
    elif by == "row":
        order = [[(r, c) for c in range(cols)] for r in range(rows)]
    else:
        order = [[(r, c)] for r in range(rows) for c in range(cols)]
    steps, left = [], fill
    for group in order:
        if left <= 0:
            break
        steps.append(group[:left])
        left -= len(steps[-1])
    if len(steps) > MAX_STEPS:  # batch: never more than MAX_STEPS plays
        size = math.ceil(len(steps) / MAX_STEPS)
        steps = [sum(steps[i : i + size], []) for i in range(0, len(steps), size)]
    return steps


def _amount(n: int, total: int, count: str) -> str:
    if count == "percent":
        return f"{round(100 * n / total, 1):g}%"
    return str(n)


@handler("grid_fill")
def grid_fill(
    d: Any,
    rows: int,
    cols: int,
    fill: int | None,
    by: str,
    count: str,
    walk: bool,
    sides: bool,
    label: str | None,
    caption: str | None,
) -> None:
    d.clear_stage()
    theme = d.theme
    total = rows * cols
    fill = total if fill is None else fill
    unit = 0.8
    cells = [[Square(unit) for _ in range(cols)] for _ in range(rows)]
    grid = VGroup(*[c for row in cells for c in row]).arrange_in_grid(rows=rows, cols=cols, buff=0)
    grid.set_stroke(theme.muted, width=1.5, opacity=0.6).set_fill(theme.primary, opacity=0)
    outline = Rectangle(width=grid.width, height=grid.height).move_to(grid)
    outline.set_stroke(theme.primary, width=4)
    figure = VGroup(grid, outline)
    marks = VGroup()
    if sides or walk:
        top = d.text(str(cols), 30, theme.text).next_to(outline, UP, buff=0.2)
        left = d.text(str(rows), 30, theme.text).next_to(outline, LEFT, buff=0.2)
        marks.add(top, left)
        figure.add(marks)

    lengths = [cols, rows, cols, rows]
    walks = [" + ".join(str(x) for x in lengths[: i + 1]) for i in range(4)]
    walks[-1] += f" = {2 * (rows + cols)}"
    shown = [_amount(n, total, count) for n in (0, fill)] if count != "none" and fill else []
    counter = _Slot(d, (walks if walk else []) + shown) if (walk or shown) else None
    footer, eq, cap = _footer(d, [counter] if counter else [], label, caption)
    _place(d, figure, footer)

    card = _open_card(d, footer)
    lines = _trace(d, outline, theme.primary)
    entrance = style.materialize(grid, run_time=d.t(0.9))
    d.scene.add(grid)
    d.play(entrance)
    stage = VGroup(card, grid, lines)
    if len(marks):
        stage.add(*_reveal(d, marks))

    if walk:
        corners = [outline.get_corner(UP + LEFT), outline.get_corner(UP + RIGHT),
                   outline.get_corner(DOWN + RIGHT), outline.get_corner(DOWN + LEFT)]
        dot = style.glow_dot(theme.accent, radius=0.08).move_to(corners[0])
        d.scene.add(dot)
        path = VGroup()
        for i in range(4):
            side = Line(corners[i], corners[(i + 1) % 4]).set_stroke(theme.accent, width=6)
            d.play(style.light_trace(side, theme, theme.accent, run_time=d.t(0.8)),
                   dot.animate(rate_func=style.glide).move_to(corners[(i + 1) % 4]),
                   run_time=0.8)
            path.add(side)
            counter.set(walks[i], seed=i)
            d.scene.wait(d.t(0.25))
        stage.add(path, dot)
        d.scene.wait(d.t(0.6))

    steps = _fill_steps(rows, cols, fill, by)
    done = 0
    for i, step in enumerate(steps):
        parts = [cells[r][c] for r, c in step]
        lit = [
            p.animate(rate_func=style.snap).set_fill(theme.primary, opacity=0.75)
            .set_stroke(theme.primary, opacity=0.9)
            for p in parts
        ]
        d.play(LaggedStart(*lit, lag_ratio=min(0.1, 1.0 / len(lit))),
               run_time=max(0.15, min(0.6, 6.0 / len(steps))))
        done += len(step)
        if counter is not None and shown:
            counter.set(_amount(done, total, count), seed=i)
    if counter is not None:
        stage.add(counter.mob)
    stage.add(*_reveal(d, eq, cap))
    d.stage = stage
    _hold(d, caption)


# -- grid_blocks -------------------------------------------------------------------------
def _block(place: str, unit: float, color: str) -> VGroup:
    """One place-value block: a unit square, a rod of ten or a hundred square."""
    w, h = {"ones": (1, 1), "tens": (1, 10), "hundreds": (10, 10)}[place]
    body = Rectangle(width=w * unit, height=h * unit)
    body.set_fill(color, opacity=0.55).set_stroke(color, width=2)
    lines = VGroup()
    x0, y0 = body.get_left()[0], body.get_bottom()[1]
    for i in range(1, w):
        lines.add(Line([x0 + i * unit, y0, 0], [x0 + i * unit, y0 + h * unit, 0]))
    for j in range(1, h):
        lines.add(Line([x0, y0 + j * unit, 0], [x0 + w * unit, y0 + j * unit, 0]))
    lines.set_stroke(color, width=1, opacity=0.7)
    return VGroup(body, lines)


@handler("grid_blocks")
def grid_blocks(d: Any, number: int, labels: list[str], caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    digits = [int(c) for c in str(number)]
    places = ("hundreds", "tens", "ones")[3 - len(digits):]
    values = {"hundreds": 100, "tens": 10, "ones": 1}
    colors = dict(zip(("hundreds", "tens", "ones"), _palette(d)))
    names = labels[3 - len(digits):] if labels else []
    unit = 0.2
    columns = []
    for p, (place, digit) in enumerate(zip(places, digits)):
        blocks = VGroup(*[_block(place, unit, colors[place]) for _ in range(digit)])
        if place == "hundreds" and digit:
            blocks.arrange_in_grid(cols=min(digit, 3), buff=0.15)
        elif place == "tens" and digit:
            blocks.arrange(RIGHT, buff=0.08)
        elif digit:
            blocks.arrange_in_grid(cols=min(digit, 3), buff=0.08)
        holder = blocks if digit else Rectangle(width=unit * 3, height=unit).set_opacity(0)
        value = _Slot(d, [str(values[place] * digit)], size=32, color=colors[place])
        value.ref.next_to(holder, DOWN, buff=0.3)
        column = VGroup(holder, value.ref)
        head = None
        if names:
            head = d.text(names[p], 28, theme.muted)
            head.next_to(holder, UP, buff=0.3)
            column.add(head)
        columns.append((place, digit, blocks, value, head, column))
    figure = VGroup(*[c[-1] for c in columns]).arrange(RIGHT, buff=0.9, aligned_edge=DOWN)

    terms = [str(values[pl] * dg) for pl, dg in zip(places, digits) if dg]
    total = f"{' + '.join(terms)} = {number}" if len(terms) > 1 else str(number)
    result = _Slot(d, [total], size=40)
    footer, _, cap = _footer(d, [result], None, caption)
    _place(d, figure, footer)

    card = _open_card(d, footer)
    stage = VGroup(card)
    for i, (place, digit, blocks, value, head, column) in enumerate(columns):
        stage.add(*_reveal(d, head))
        for n, block in enumerate(blocks):
            entrance = style.materialize(block, run_time=d.t(0.45), seed=n)
            d.scene.add(block)
            d.play(entrance)
            value.set(str(values[place] * (n + 1)), seed=n)
        if not digit:
            value.set("0")
        stage.add(blocks, value.mob)
        d.scene.wait(d.t(0.3))
    result.set(total)
    stage.add(result.mob, *_reveal(d, cap))
    d.stage = stage
    _hold(d, caption)


# -- grid_bars -------------------------------------------------------------------------
def _ratio(parts: list[int], k: int) -> str:
    return " : ".join(str(p * k) for p in parts)


@handler("grid_bars")
def grid_bars(
    d: Any, parts: list[int], names: list[str], scale: list[int], caption: str | None
) -> None:
    d.clear_stage()
    theme = d.theme
    colors = _palette(d)
    unit, height, gap = 0.42, 0.55, 0.1
    top_k = max([1, *scale])
    bars, counts, rows = [], [], VGroup()
    for i, p in enumerate(parts):
        color = colors[i % len(colors)]
        cells = VGroup()
        for j in range(p * top_k):
            cell = Rectangle(width=unit, height=height)
            cell.set_fill(color, opacity=0.7).set_stroke(color, width=1.5)
            cell.move_to(RIGHT * (j * unit + (j // p) * gap))
            cells.add(cell)
        bars.append(cells)
        counts.append(_Slot(d, [str(p * k) for k in [1, *scale]], size=30, color=color))
    track = max(c.width for c in bars)
    name_mobs = [d.text(n, 30, theme.text) for n in names] if names else []
    for i, cells in enumerate(bars):
        cells.shift(UP * -i * (height + 0.35) - cells[0].get_left() * RIGHT)
        row = VGroup(cells)
        if name_mobs:
            name_mobs[i].move_to([-0.35 - name_mobs[i].width / 2, cells.get_y(), 0])
            row.add(name_mobs[i])
        counts[i].ref.move_to([track + 0.35 + counts[i].ref.width / 2, cells.get_y(), 0])
        row.add(counts[i].ref)
        rows.add(row)

    chain = [_ratio(parts, 1)]
    for k in scale:
        chain.append(f"{chain[-1]} = {_ratio(parts, k)}")
    ratio = _Slot(d, chain, size=36)
    footer, _, cap = _footer(d, [ratio], None, caption)
    _place(d, rows, footer)

    card = _open_card(d, footer)
    stage = VGroup(card)
    for i, p in enumerate(parts):
        stage.add(*_reveal(d, name_mobs[i] if name_mobs else None))
        first = VGroup(*bars[i][:p])
        entrance = style.materialize(first, run_time=d.t(0.7), seed=i)
        d.scene.add(first)
        d.play(entrance)
        counts[i].set(str(p), seed=i)
    ratio.set(chain[0])
    d.scene.wait(d.t(0.6))
    current = 1
    for step, k in enumerate(scale, start=1):
        anims = []
        for i, p in enumerate(parts):
            cells = bars[i]
            if k > current:
                for j in range(p * current, p * k):
                    cell = cells[j]
                    cell.save_state()
                    cell.move_to(cells[j % p]).set_opacity(0.2)
                    d.scene.add(cell)
                    anims.append(Restore(cell, rate_func=style.snap))
            else:
                anims.append(style.dissolve(VGroup(*cells[p * k : p * current]), run_time=0.6))
        d.play(LaggedStart(*anims, lag_ratio=min(0.08, 1.0 / len(anims))), run_time=1.2)
        if k < current:
            for i, p in enumerate(parts):
                d.scene.remove(*VGroup(*bars[i][p * k : p * current]).get_family())
        current = k
        for i, p in enumerate(parts):
            counts[i].set(str(p * k))
        ratio.set(chain[step])
        d.scene.wait(d.t(0.6))
    stage.add(*[VGroup(*b[: p * current]) for b, p in zip(bars, parts)])
    stage.add(*[c.mob for c in counts], ratio.mob, *_reveal(d, cap))
    d.stage = stage
    _hold(d, caption)
