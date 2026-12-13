"""Render handlers of the array engine (see colabgram.handlers).

Same conventions as the other engines: clear the stage, compute the whole layout (every
box, bar, pointer and text slot) and its glass card *before* anything materializes, draw
boxes with the light pen, and leave ``director.stage`` pointing at everything still on
stage. Layout is in abstract units fitted into the Director band (``Director.fit``), so it
works in landscape, vertical and square frames; every color comes from the theme.

Changing texts (counters, readouts) morph in place with ``Transform``: the on-screen
mobject is the one that changes, so no replaced copy stays drawn during the animation.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from manim import (
    DOWN,
    LEFT,
    PI,
    RIGHT,
    UP,
    Line,
    ManimColor,
    Mobject,
    MoveToTarget,
    Rectangle,
    ReplacementTransform,
    RoundedRectangle,
    Transform,
    Triangle,
    VGroup,
)

from .. import style
from ..director import CARD_MARGIN, reading_time
from ..handlers import handler
from ..mathtext import build_equation
from .spec import (
    binary_search_steps,
    bubble_steps,
    hash_chains,
    hash_tex,
    merge_sort_plan,
    quicksort_steps,
)

VALUE_SIZE = 34  # numbers inside boxes
LABEL_SIZE = 26  # indices, pointer names, bar values
READOUT_SIZE = 30  # counters and readouts
CAPTION_SIZE = 28
EQ_SCALE = 0.8  # build_equation scale of complexity / hash formulas
CAPTION_GAP = 0.4


# -- shared helpers ----------------------------------------------------------------------------
def _show(d: Any, mob: Mobject, run_time: float = 0.8, seed: int = 7) -> None:
    entrance = style.materialize(mob, run_time=d.t(run_time), seed=seed)
    d.scene.add(mob)
    d.play(entrance)


def _trace(d: Any, paths: list[Any], color: str, run_time: float = 0.8) -> None:
    """The light pen draws every path at once."""
    d.scene.add(*paths)
    d.play(*[style.light_trace(p, d.theme, color, run_time=d.t(run_time)) for p in paths])


def _mix(a: str, b: str, t: float) -> str:
    return ManimColor(a).interpolate(ManimColor(b), t).to_hex()


def _label(d: Any, value: Any, size: int = LABEL_SIZE, color: str | None = None) -> Mobject:
    return d.text(str(value), size, color or d.theme.text, width=200)


def _holder(texts: list[Mobject]) -> Rectangle:
    """Invisible slot as large as the largest text that will ever show in it."""
    w = max(t.width for t in texts)
    h = max(t.height for t in texts)
    return Rectangle(width=w, height=h).set_stroke(opacity=0).set_fill(opacity=0)


class _Board:
    """The fitted layout of one scene: body + optional caption on a glass card.

    ``k`` is the scale the fit applied; texts created later are scaled by it so they match.
    """

    def __init__(self, d: Any, body: Mobject, caption: str | None) -> None:
        self.cap = d.text(caption, CAPTION_SIZE, d.theme.muted, width=56) if caption else None
        before = body.width
        room_w = d.max_w - 2 * CARD_MARGIN
        if self.cap is not None and self.cap.width > room_w:  # a wide font: wrap sooner, keep the size
            self.cap = d.text(caption, CAPTION_SIZE, d.theme.muted, width=int(56 * room_w / self.cap.width))
        room_h = d.max_h - 2 * CARD_MARGIN - (self.cap.height + CAPTION_GAP if self.cap else 0.0)
        body.scale(min(1.0, room_w / body.width, room_h / body.height))  # the caption keeps its size
        layout = VGroup(body, self.cap).arrange(DOWN, buff=CAPTION_GAP) if self.cap else VGroup(body)
        d.fit(layout, card=True, margin=CARD_MARGIN)
        self.k = body.width / before
        self.card = style.glass_card(layout, d.theme, buff=CARD_MARGIN)
        opening = style.unfold(self.card)
        d.scene.add(self.card)
        d.play(opening, run_time=0.6)

    def text(self, d: Any, value: str, size: int, color: str | None = None) -> Mobject:
        return _label(d, value, size, color).scale(self.k)

    def equation(self, d: Any, tex: str, color: str) -> Mobject:
        return build_equation(tex, color, [], color, scale=EQ_SCALE)[0].scale(self.k)

    def finish(self, d: Any, *live: Mobject) -> None:
        """Show the caption, then leave the card and every live part as the stage."""
        parts = [self.card, *live]
        if self.cap is not None:
            _show(d, self.cap, 0.7, seed=3)
            parts.append(self.cap)
        d.stage = VGroup(*parts)
        d.scene.wait(d.t(1.0 + (reading_time(self.cap.text) if self.cap is not None else 0.0)))


def _retext(slot: Mobject, new: Mobject, anchor: np.ndarray) -> Transform:
    """Morph the on-screen text ``slot`` into ``new`` (centered on ``anchor``)."""
    new.move_to(anchor)
    return Transform(slot, new)


def _cell(d: Any, value: Any, width: float, height: float, size: int = VALUE_SIZE) -> VGroup:
    box = RoundedRectangle(corner_radius=0.08, width=width, height=height)
    box.set_stroke(d.theme.primary, width=2.5).set_fill(d.theme.card, opacity=0.6)
    return VGroup(box, _label(d, value, size))


def _cell_width(d: Any, values: list[Any], base: float, size: int = VALUE_SIZE, pad: float = 0.3) -> float:
    return max(base, max(_label(d, v, size).width for v in values) + pad)


def _row(cells: list[VGroup], gap: float) -> list[VGroup]:
    for i, c in enumerate(cells):
        c.move_to(RIGHT * i * (c.width + gap))
    return cells


def _pointer(d: Any, color: str, down: bool, label: str | None = None) -> VGroup:
    """A small triangle aiming at a box (down: it stands above it), optional name beside."""
    tip = Triangle().set_fill(color, opacity=1).set_stroke(width=0).scale(0.13)
    if down:
        tip.rotate(PI)
    parts = [tip]
    if label:
        parts.append(_label(d, label, LABEL_SIZE, color).next_to(tip, UP if down else DOWN, buff=0.08))
    return VGroup(*parts)


def _paint(cell: VGroup, stroke: str, fill: str, opacity: float, width: float = 2.5, fade: float = 1.0) -> list:
    """Animations restyling one cell (box and its text); one call per cell per play."""
    return [
        cell[0].animate.set_stroke(stroke, width=width, opacity=fade).set_fill(fill, opacity=opacity * fade),
        cell[1].animate.set_opacity(fade),
    ]


# -- array: store, access, iterate, append -----------------------------------------------------
@handler("array")
def array(d: Any, values: list[Any], access: int | None, iterate: bool, append: Any, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    every = values + ([append] if append is not None else [])
    width = _cell_width(d, every, 0.95)
    cells = _row([_cell(d, v, width, 0.95) for v in every], 0.14)
    indices = [_label(d, i, LABEL_SIZE, theme.muted).next_to(c[0], DOWN, buff=0.18) for i, c in enumerate(cells)]
    top = cells[0][0].get_top()[1]
    pointer = None
    if iterate:
        pointer = _pointer(d, theme.accent, down=True, label="i")
        pointer.next_to(cells[0][0], UP, buff=0.12)
        top = pointer.get_top()[1]
    readouts = []
    if access is not None:
        readouts.append(f"a[{access}] = {values[access]}")
    if iterate:
        readouts += [f"a[{i}] = {v}" for i, v in enumerate(values)]
    if append is not None:
        readouts.append(f"a[{len(values)}] = {append}")
    body = VGroup(*cells, *indices)
    holder = None
    if readouts:
        holder = _holder([_label(d, r, READOUT_SIZE) for r in readouts])
        holder.move_to([body.get_center()[0], top + 0.3 + holder.height / 2, 0])
        body.add(holder)
    if pointer is not None:
        body.add(pointer)
    board = _Board(d, body, caption)

    n = len(values)
    _trace(d, [c[0] for c in cells[:n]], theme.primary)
    _show(d, VGroup(*indices[:n]), 0.6, seed=2)
    for i in range(n):  # storing: each value drops into its box
        _show(d, cells[i][1], 0.35, seed=i)
    live: list[Mobject] = [*cells[:n], *indices[:n]]
    readout = None

    def say(text: str, extra: list) -> None:
        nonlocal readout
        new = board.text(d, text, READOUT_SIZE)
        if readout is None:
            readout = new.move_to(holder)
            entrance = style.materialize(readout, run_time=d.t(0.5))
            d.scene.add(readout)
            d.play(entrance, *extra)
            live.append(readout)
        else:
            d.play(_retext(readout, new, holder.get_center()), *extra, run_time=0.5)

    lit = None
    if access is not None:
        say(readouts[0], _paint(cells[access], theme.accent, theme.accent, 0.3, width=5))
        lit = access
        d.scene.wait(d.t(0.8))
    if iterate:
        _show(d, pointer, 0.5)
        live.append(pointer)
        for i in range(n):
            extra = [pointer.animate.set_x(cells[i].get_center()[0])]
            if lit is not None and lit != i:
                extra += _paint(cells[lit], theme.primary, theme.card, 0.6)
            if lit != i:
                extra += _paint(cells[i], theme.accent, theme.accent, 0.3, width=5)
            say(f"a[{i}] = {values[i]}", extra)
            lit = i
    if append is not None:
        if lit is not None:
            d.play(*_paint(cells[lit], theme.primary, theme.card, 0.6), run_time=0.3)
        new_cell = cells[n]
        _trace(d, [new_cell[0]], theme.accent)
        _show(d, VGroup(new_cell[1], indices[n]), 0.5, seed=5)
        say(readouts[-1], [])
        live += [new_cell, indices[n]]
    board.finish(d, *live)


# -- bubble sort on bars ---------------------------------------------------------------------
@handler("array_bubble")
def array_bubble(d: Any, values: list[int], complexity: bool, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    n, top_value = len(values), max(values)
    ranks = sorted(range(n), key=lambda i: values[i])
    colors = [""] * n
    for r, i in enumerate(ranks):
        colors[i] = _mix(theme.secondary, theme.primary, r / max(n - 1, 1))
    bar_w, gap = 0.8, 0.32
    bars = []
    for i, v in enumerate(values):
        rect = Rectangle(width=bar_w, height=0.4 + 2.8 * v / top_value)
        rect.set_stroke(colors[i], width=2.5).set_fill(colors[i], opacity=0.35)
        rect.move_to(RIGHT * i * (bar_w + gap), aligned_edge=DOWN)
        label = _label(d, v, LABEL_SIZE).next_to(rect, DOWN, buff=0.15)
        bars.append(VGroup(rect, label))
    events = bubble_steps(values)
    passes = max(e[1] for e in events if e[0] == "compare")
    swaps = sum(1 for e in events if e[0] == "compare" and e[3])
    pass_texts = [_label(d, f"pasada: {p}", READOUT_SIZE) for p in range(1, passes + 1)]
    swap_texts = [_label(d, f"intercambios: {s}", READOUT_SIZE) for s in range(swaps + 1)]
    slots = [_holder(pass_texts), _holder(swap_texts)]
    eq_tex = "O(n^{2})"
    if complexity:
        slots.append(_holder([build_equation(eq_tex, theme.accent, [], theme.accent, scale=EQ_SCALE)[0]]))
    header = VGroup(*slots).arrange(RIGHT, buff=0.8)
    plot = VGroup(*bars)
    header.next_to(plot, UP, buff=0.5)
    body = VGroup(plot, header)
    board = _Board(d, body, caption)

    _show(d, plot, 1.0)
    counters = [board.text(d, "pasada: 1", READOUT_SIZE).move_to(slots[0]),
                board.text(d, "intercambios: 0", READOUT_SIZE).move_to(slots[1])]
    _show(d, VGroup(*counters), 0.5, seed=4)
    order = list(range(n))  # bar index at each position
    done: set[int] = set()
    lit: list[int] = []
    step = (bar_w + gap) * board.k
    current_pass, count = 1, 0

    def base(b: int) -> list:
        return [bars[b][0].animate.set_stroke(colors[b], width=2.5)
                .set_fill(colors[b], opacity=0.85 if b in done else 0.35)]

    for event in events:
        if event[0] == "sorted":
            b = order[event[1]]
            done.add(b)
            if b in lit:
                lit.remove(b)
            d.play(*base(b), run_time=0.3)
            continue
        _, p, i, swap = event
        pair = [order[i], order[i + 1]]
        anims = [a for b in lit if b not in pair for a in base(b)]
        anims += [bars[b][0].animate.set_stroke(theme.text, width=5).set_fill(colors[b], opacity=0.75) for b in pair]
        if p != current_pass:
            current_pass = p
            anims.append(_retext(counters[0], board.text(d, f"pasada: {p}", READOUT_SIZE), slots[0].get_center()))
        d.play(*anims, run_time=0.35)
        lit = pair
        if swap:
            count += 1
            left, right = bars[pair[0]], bars[pair[1]]
            d.play(
                left[0].animate.set_fill(theme.accent, opacity=0.8),
                right[0].animate.set_fill(theme.accent, opacity=0.8),
                run_time=0.2,
            )
            d.play(
                left.animate(path_arc=-PI / 2).shift(RIGHT * step),
                right.animate(path_arc=-PI / 2).shift(LEFT * step),
                _retext(counters[1], board.text(d, f"intercambios: {count}", READOUT_SIZE), slots[1].get_center()),
                run_time=0.5,
            )
            order[i], order[i + 1] = order[i + 1], order[i]
    live: list[Mobject] = [plot, *counters]
    if complexity:
        eq = board.equation(d, eq_tex, theme.accent).move_to(slots[2])
        _show(d, eq, 0.8, seed=9)
        live.append(eq)
    board.finish(d, *live)


# -- binary search ----------------------------------------------------------------------------
@handler("array_binary_search")
def array_binary_search(d: Any, values: list[int], target: int, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    n = len(values)
    size = 0.9 if n <= 10 else 0.66
    value_size = VALUE_SIZE if n <= 10 else 28
    width = _cell_width(d, values, size, value_size, pad=0.2)
    cells = _row([_cell(d, v, width, size, value_size) for v in values], 0.06 if n > 10 else 0.12)
    indices = [_label(d, i, 24, theme.muted).next_to(c[0], DOWN, buff=0.14) for i, c in enumerate(cells)]
    steps = binary_search_steps(values, target)
    found = values.index(target)

    def compare(mid: int) -> str:
        sign = "<" if values[mid] < target else ">" if values[mid] > target else "="
        return f"a[{mid}] = {values[mid]} {sign} {target}"

    pointer = _pointer(d, theme.accent, down=True).next_to(cells[0][0], UP, buff=0.12)
    readout_slot = _holder([_label(d, compare(m), READOUT_SIZE) for _, _, m in steps])
    row = VGroup(*cells, *indices)
    readout_slot.move_to([row.get_center()[0], pointer.get_top()[1] + 0.3 + readout_slot.height / 2, 0])
    bracket_y = VGroup(*indices).get_bottom()[1] - 0.2

    def span(lo: int, hi: int) -> Line:
        return Line([cells[lo].get_left()[0], bracket_y, 0], [cells[hi].get_right()[0], bracket_y, 0])

    bracket = span(0, n - 1).set_stroke(theme.primary, width=4)
    step_texts = [_label(d, f"pasos: {k}", READOUT_SIZE) for k in range(len(steps) + 1)]
    linear = _label(d, f"lineal: {found + 1} pasos", READOUT_SIZE, theme.muted)
    counter_row = VGroup(_holder(step_texts), _holder([linear])).arrange(RIGHT, buff=1.0)
    counter_row.next_to(bracket, DOWN, buff=0.35)
    body = VGroup(row, pointer, readout_slot, bracket, counter_row)
    board = _Board(d, body, caption)
    bracket_y = bracket.get_y()  # span() draws the shrinking ranges where the fit put the bracket

    _trace(d, [c[0] for c in cells], theme.primary)
    _show(d, VGroup(*[c[1] for c in cells], *indices), 0.8)
    _trace(d, [bracket], theme.primary, run_time=0.6)
    counter = board.text(d, "pasos: 0", READOUT_SIZE).move_to(counter_row[0])
    _show(d, counter, 0.4, seed=4)
    readout = None
    for k, (lo, hi, mid) in enumerate(steps, start=1):
        text = board.text(d, compare(mid), READOUT_SIZE)
        anims = [*_paint(cells[mid], theme.accent, theme.accent, 0.3, width=5),
                 _retext(counter, board.text(d, f"pasos: {k}", READOUT_SIZE), counter_row[0].get_center())]
        if readout is None:
            pointer.set_x(cells[mid].get_center()[0])
            readout = text.move_to(readout_slot)
            entrances = [style.materialize(pointer, run_time=d.t(0.5)),
                         style.materialize(readout, run_time=d.t(0.5), seed=2)]
            d.scene.add(pointer, readout)
            d.play(*entrances, *anims)
        else:
            d.play(pointer.animate.set_x(cells[mid].get_center()[0]),
                   _retext(readout, text, readout_slot.get_center()), *anims, run_time=0.6)
        d.scene.wait(d.t(0.5))
        if mid == found:
            d.play(cells[mid][0].animate.set_fill(theme.accent, opacity=0.6), run_time=0.4)
            break
        new_lo, new_hi = (mid + 1, hi) if values[mid] < target else (lo, mid - 1)
        gone = [i for i in range(lo, hi + 1) if not new_lo <= i <= new_hi]
        fades = [a for i in gone for a in _paint(cells[i], theme.muted, theme.card, 0.6, fade=0.25)]
        fades += [indices[i].animate.set_opacity(0.25) for i in gone]
        target_line = span(new_lo, new_hi).set_stroke(theme.primary, width=4)
        d.play(*fades, Transform(bracket, target_line), run_time=0.7)
    lin = board.text(d, f"lineal: {found + 1} pasos", READOUT_SIZE, theme.muted).move_to(counter_row[1])
    _show(d, lin, 0.6, seed=6)
    board.finish(d, *cells, *indices, bracket, pointer, readout, counter, lin)


# -- quicksort ------------------------------------------------------------------------------
@handler("array_quicksort")
def array_quicksort(d: Any, values: list[int], complexity: bool, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    n = len(values)
    width = _cell_width(d, values, 0.95)
    gap = 0.2
    cells = _row([_cell(d, v, width, 0.95) for v in values], gap)
    slot_x = [c.get_center()[0] for c in cells]
    pitch = width + gap
    j_ptr = _pointer(d, theme.secondary, down=True, label="j").next_to(cells[0][0], UP, buff=0.12)
    i_ptr = _pointer(d, theme.primary, down=False, label="i").next_to(cells[0][0], DOWN, buff=0.12)
    events, _ = quicksort_steps(values)
    a = list(values)
    pivots = []
    for e in events:  # the pivot value of each partition, in order
        if e[0] == "range":
            pivots.append(a[e[2]])
        elif e[0] == "swap":
            a[e[1]], a[e[2]] = a[e[2]], a[e[1]]
    readout_slot = _holder([_label(d, f"pivote = {p}", READOUT_SIZE) for p in pivots] or [_label(d, "pivote", READOUT_SIZE)])
    row = VGroup(*cells)
    readout_slot.move_to([row.get_center()[0], j_ptr.get_top()[1] + 0.3 + readout_slot.height / 2, 0])
    parts: list[Mobject] = [row, i_ptr, j_ptr, readout_slot]
    rows_tex = [("promedio", "O(n \\log n)"), ("peor caso", "O(n^{2})")]
    table = None
    if complexity:
        table = VGroup(*[
            VGroup(_label(d, name, LABEL_SIZE, theme.muted),
                   build_equation(tex, theme.accent, [], theme.accent, scale=EQ_SCALE)[0]).arrange(RIGHT, buff=0.3)
            for name, tex in rows_tex
        ]).arrange(RIGHT, buff=0.9)
        table.next_to(i_ptr, DOWN, buff=0.45).set_x(row.get_center()[0])
        parts.append(table)
    body = VGroup(*parts)
    board = _Board(d, body, caption)
    slot_x = [c.get_center()[0] for c in cells]
    pitch *= board.k

    _trace(d, [c[0] for c in cells], theme.primary)
    _show(d, VGroup(*[c[1] for c in cells]), 0.7)
    pos = list(range(n))  # cell index at each position
    placed: set[int] = set()
    styles: dict[int, tuple] = {}  # pending restyle per cell
    moves: dict[int, float] = {}  # pending pointer x: 0 = i, 1 = j
    readout = None
    shown_pointers = False
    pointers = (i_ptr, j_ptr)

    def flush(run_time: float = 0.35) -> None:
        anims = [x for c, s in styles.items() for x in _paint(cells[c], *s)]
        anims += [pointers[p].animate.set_x(x) for p, x in moves.items()]
        styles.clear()
        moves.clear()
        if anims:
            d.play(*anims, run_time=run_time)

    neutral = (theme.primary, theme.card, 0.6)
    for e in events:
        kind = e[0]
        if kind == "range":
            flush()
            lo, hi = e[1], e[2]
            for p, c in enumerate(pos):
                if c in placed:
                    continue
                inside = lo <= p <= hi
                if p == hi:
                    styles[c] = (theme.accent, theme.card, 0.6, 6)
                else:
                    styles[c] = (*neutral, 2.5, 1.0 if inside else 0.3)
            text = board.text(d, f"pivote = {cells[pos[hi]][1].text}", READOUT_SIZE)
            if readout is None:
                readout = text.move_to(readout_slot)
                entrance = style.materialize(readout, run_time=d.t(0.5))
                d.scene.add(readout)
                d.play(entrance)
            else:
                d.play(_retext(readout, text, readout_slot.get_center()), run_time=0.4)
            flush(0.5)
        elif kind in ("i", "j"):
            which = 0 if kind == "i" else 1
            if not shown_pointers:
                pointers[which].set_x(x_at_fitted(slot_x, pitch, e[1]))
            else:
                moves[which] = x_at_fitted(slot_x, pitch, e[1])
            if kind == "j" and not shown_pointers:
                shown_pointers = True
                for p in pointers:
                    entrance = style.materialize(p, run_time=d.t(0.5))
                    d.scene.add(p)
                    d.play(entrance)
            elif shown_pointers:
                flush()
        elif kind in ("low", "high"):
            color = theme.primary if kind == "low" else theme.secondary
            styles[pos[e[1]]] = (color, color, 0.45)
        elif kind == "swap":
            flush()
            p, q = e[1], e[2]
            cp, cq = cells[pos[p]], cells[pos[q]]
            d.play(cp.animate(path_arc=-PI / 2).set_x(slot_x[q]),
                   cq.animate(path_arc=-PI / 2).set_x(slot_x[p]), run_time=0.6)
            pos[p], pos[q] = pos[q], pos[p]
        elif kind == "place":
            flush()
            c = pos[e[1]]
            placed.add(c)
            styles[c] = (theme.accent, theme.accent, 0.55, 3)
            flush(0.4)
    flush()
    if shown_pointers:
        d.play(style.dissolve(i_ptr), style.dissolve(j_ptr), run_time=0.6)
        d._remove(i_ptr)
        d._remove(j_ptr)
    live: list[Mobject] = [*cells]
    if readout is not None:
        live.append(readout)
    if table is not None:
        _show(d, table, 0.9, seed=9)
        live.append(table)
    board.finish(d, *live)


def x_at_fitted(slot_x: list[float], pitch: float, k: int) -> float:
    """x of slot ``k`` on the fitted row (k may be -1 or len: one step outside)."""
    return float(slot_x[0] + k * pitch)


# -- merge sort ------------------------------------------------------------------------------
@handler("array_merge_sort")
def array_merge_sort(d: Any, values: list[int], complexity: bool, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    rows, merged, picks = merge_sort_plan(values)
    depth = len(rows) - 1
    size, gap, split_gap, row_step = 0.72, 0.1, 0.4, 1.35
    width = _cell_width(d, values, size, 30)

    def slot(d_row: int, k: int) -> np.ndarray:
        starts = [lo for lo, _ in rows[d_row]]
        breaks = sum(1 for s in starts if 0 < s <= k)
        last = len(values) - 1
        breaks_total = len(starts) - 1
        row_w = last * (width + gap) + breaks_total * split_gap
        x = k * (width + gap) + breaks * split_gap - row_w / 2
        return np.array([x, -d_row * row_step, 0.0])

    grid = [[_cell(d, values[k], width, size, 30).move_to(slot(r, k)) for k in range(len(values))]
            for r in range(depth + 1)]
    branches: list[list[Line]] = [[] for _ in rows]
    for r in range(1, depth + 1):
        for lo, hi in rows[r]:
            parent = next(g for g in rows[r - 1] if g[0] <= lo and hi <= g[1])
            top = VGroup(*[grid[r - 1][k] for k in range(*parent)])
            child = VGroup(*[grid[r][k] for k in range(lo, hi)])
            line = Line(top.get_bottom(), child.get_top(), buff=0.08).set_stroke(theme.muted, width=3, opacity=0.8)
            branches[r].append(line)
    tree = VGroup(*[c for row in grid for c in row], *[b for bs in branches for b in bs])
    body = VGroup(tree)
    holder = None
    eq_tex = "O(n \\log n)"
    if complexity:
        holder = _holder([build_equation(eq_tex, theme.accent, [], theme.accent, scale=EQ_SCALE)[0]])
        wide = d.max_w > 1.5 * d.max_h
        holder.next_to(tree, RIGHT if wide else DOWN, buff=0.8)
        body.add(holder)
    board = _Board(d, body, caption)
    centers = [[c.get_center() for c in row] for row in grid]  # fitted slots, before anything moves

    _trace(d, [c[0] for c in grid[0]], theme.primary)
    _show(d, VGroup(*[c[1] for c in grid[0]]), 0.7)
    for r in range(1, depth + 1):  # divide: the light pen splits every group of the row
        _trace(d, branches[r], theme.primary, run_time=0.6)
        _trace(d, [c[0] for c in grid[r]], theme.primary, run_time=0.5)
        _show(d, VGroup(*[c[1] for c in grid[r]]), 0.5, seed=r)
        d.scene.wait(d.t(0.3))
    live_rows = [list(row) for row in grid]
    for r in range(depth - 1, -1, -1):  # merge: bottom-up, the sorted values climb a row
        d.play(*[style.dissolve(c) for c in live_rows[r]], run_time=0.6)
        for c in live_rows[r]:
            d._remove(c)
        new_row: list[Any] = [None] * len(values)
        longest = max(len(seq) for seq in picks[r])
        for t in range(longest):
            anims = []
            for (lo, _), seq in zip(rows[r], picks[r]):
                if t >= len(seq):
                    continue
                source = live_rows[r + 1][seq[t]]
                climber = source.copy()
                d.scene.add(climber)
                climber.generate_target()  # only the box takes the merged fill: the digit stays text
                climber.target.move_to(centers[r][lo + t])
                climber.target[0].set_fill(theme.primary, opacity=0.45)
                anims.append(MoveToTarget(climber))
                anims.append(source.animate.set_opacity(0.3))
                new_row[lo + t] = climber
            d.play(*anims, run_time=0.45)
        live_rows[r] = new_row
    live: list[Mobject] = [c for row in live_rows for c in row] + [b for bs in branches for b in bs]
    if complexity:
        eq = board.equation(d, eq_tex, theme.accent).move_to(holder)
        _show(d, eq, 0.8, seed=9)
        live.append(eq)
    board.finish(d, *live)


# -- hash table ---------------------------------------------------------------------------------
@handler("array_hash")
def array_hash(d: Any, items: dict[str, Any], buckets: int, lookup: str | None, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    chains = hash_chains(items, buckets)
    longest = max(len(c) for c in chains)
    node_texts = {k: _label(d, f"{k}: {v}", LABEL_SIZE) for k, v in items.items()}
    node_w = max(t.width for t in node_texts.values()) + 0.4
    node_h, row_h, link = 0.56, 0.72, 0.5
    heads = []
    for b in range(buckets):
        box = RoundedRectangle(corner_radius=0.08, width=0.62, height=node_h)
        box.set_stroke(theme.primary, width=2.5).set_fill(theme.card, opacity=0.6).move_to(DOWN * b * row_h)
        heads.append(VGroup(box, _label(d, b, LABEL_SIZE, theme.muted).move_to(box)))

    def chain_x(t: int) -> float:
        return 0.31 + link + node_w / 2 + t * (node_w + link)

    spots = {}  # key -> (bucket, position in chain)
    for b, chain in enumerate(chains):
        for t, key in enumerate(chain):
            spots[key] = (b, t)
    reserve = Rectangle(width=chain_x(longest - 1) + node_w / 2 - 0.31, height=node_h)
    reserve.set_stroke(opacity=0).set_fill(opacity=0)
    reserve.move_to([0.31 + reserve.width / 2, 0, 0])
    table = VGroup(*heads, reserve)

    def node(text: str, stroke: str) -> VGroup:
        box = RoundedRectangle(corner_radius=0.12, width=node_w, height=node_h)
        box.set_stroke(stroke, width=2.5).set_fill(theme.card, opacity=0.8)
        return VGroup(box, _label(d, text, LABEL_SIZE).move_to(box))

    keys = list(items) + ([lookup] if lookup else [])
    key_slot = _holder([node("x", theme.primary)])
    eq_slot = _holder([build_equation(hash_tex(k, buckets), theme.text, [], theme.text, scale=EQ_SCALE)[0]
                       for k in keys])
    notes = []
    for key in items:
        b, t = spots[key]
        notes.append(f"cubeta {b}" + (": colisión,\nencadenar" if t > 0 else ""))  # 2 lines: a narrow panel
    if lookup:
        notes.append(f"cubeta {spots[lookup][0]}: {lookup} → {items[lookup]}")
    note_slot = _holder([_label(d, n, READOUT_SIZE) for n in notes])
    panel = VGroup(key_slot, eq_slot, note_slot).arrange(DOWN, buff=0.35)
    wide = d.max_w > 1.5 * d.max_h
    body = VGroup(panel, table).arrange(RIGHT if wide else DOWN, buff=1.0)
    board = _Board(d, body, caption)
    k = board.k
    fit_w, fit_link = node_w * k, link * k

    def place(key: str) -> np.ndarray:
        b, t = spots[key]
        head = heads[b][0]
        return head.get_center() + RIGHT * (head.width / 2 + fit_link + fit_w / 2 + t * (fit_w + fit_link))

    _trace(d, [h[0] for h in heads], theme.primary)
    _show(d, VGroup(*[h[1] for h in heads]), 0.6)
    nodes: dict[str, VGroup] = {}
    links: list[Mobject] = []
    eq = note = None

    def explain(key: str, text: str, color: str, extra: list) -> None:
        nonlocal eq, note
        new_eq = board.equation(d, hash_tex(key, buckets), theme.text).move_to(eq_slot)
        new_note = board.text(d, text, READOUT_SIZE, color).move_to(note_slot)
        if eq is None:
            eq, note = new_eq, new_note
            entrances = [style.materialize(eq, run_time=d.t(0.7)), style.materialize(note, run_time=d.t(0.7), seed=3)]
            d.scene.add(eq, note)
            d.play(*entrances, *extra)
        else:
            d.play(ReplacementTransform(eq, new_eq), _retext(note, new_note, note_slot.get_center()), *extra,
                   run_time=0.7)
            eq = new_eq

    for i, (key, value) in enumerate(items.items()):
        b, t = spots[key]
        card = node(f"{key}: {value}", theme.primary).scale(k).move_to(key_slot)
        _show(d, card, 0.5, seed=i)
        head = heads[b][0]
        explain(key, notes[i], theme.accent if t > 0 else theme.text,
                [head.animate.set_stroke(theme.accent, width=5)])
        end = place(key)
        start = (nodes[chains[b][t - 1]][0].get_right() if t > 0 else head.get_right())
        wire = Line(start, end + LEFT * fit_w / 2).set_stroke(theme.muted, width=3)
        _trace(d, [wire], theme.accent, run_time=0.4)
        links.append(wire)
        d.play(card.animate(path_arc=-PI / 4).move_to(end), head.animate.set_stroke(theme.primary, width=2.5),
               run_time=0.6)
        nodes[key] = card
        d.scene.wait(d.t(0.3))
    live: list[Mobject] = [*heads, *nodes.values(), *links]
    if lookup:
        b, t = spots[lookup]
        probe = node(f"{lookup}?", theme.accent).scale(k).move_to(key_slot)
        _show(d, probe, 0.5, seed=8)
        explain(lookup, f"cubeta {b}", theme.text, [heads[b][0].animate.set_stroke(theme.accent, width=5)])
        for key in chains[b][: t + 1]:  # walk the chain until the key matches
            d.play(nodes[key][0].animate.set_stroke(theme.accent, width=5), run_time=0.4)
            if key != lookup:
                d.play(nodes[key][0].animate.set_stroke(theme.primary, width=2.5), run_time=0.25)
        d.play(nodes[lookup][0].animate.set_fill(theme.accent, opacity=0.35),
               _retext(note, board.text(d, notes[-1], READOUT_SIZE, theme.accent), note_slot.get_center()),
               run_time=0.6)
        live.append(probe)
    live += [m for m in (eq, note) if m is not None]
    board.finish(d, *live)

