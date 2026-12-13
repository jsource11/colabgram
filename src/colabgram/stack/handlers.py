"""Render handlers of the stack engine (see colabgram.handlers).

Same conventions as the other engines: clear the stage, compute the whole layout and its
glass card *before* ``materialize`` scatters the parts, and leave ``director.stage``
pointing at everything still on stage. Layout is in abstract units scaled to the stage
band (``Director.max_w``/``max_h``, ``Director.fit``), never screen coordinates; the
drawing picks the arrangement (side by side or stacked) that keeps it largest, and the
caption keeps its readable size under it. Every color comes from the theme.

Nothing leaves the screen without its own animation: a popped frame dissolves, a value flies
along its own copy and the copies are removed once they landed, so no part replaced during
a play stays drawn (v0.5.0 L23).
"""

from __future__ import annotations

from typing import Any

from manim import (
    DOWN,
    LEFT,
    RIGHT,
    UP,
    Circle,
    Line,
    Mobject,
    RoundedRectangle,
    VGroup,
    rate_functions,
)

from .. import style
from ..director import CARD_MARGIN
from ..handlers import handler
from ..mathtext import build_equation
from ..tree.spec import tree_x
from .spec import HIT, LINEAR_COST, NAIVE_COST, REPEAT, call_frames, fib_calls, table_values

CAPTION_SIZE = 30
CAPTION_GAP = 0.4
LABEL_SIZE = 34  # values, node arguments
FRAME_SIZE = 36  # call-stack frame names and expressions (a tall stack shrinks the most)
INDEX_SIZE = 30  # table / cache indices (muted)
GAP = 0.6  # between the drawing and its side parts


# -- shared ------------------------------------------------------------------------------
def _show(d: Any, mob: Mobject, run_time: float = 0.7, seed: int = 7) -> None:
    entrance = style.materialize(mob, run_time=d.t(run_time), seed=seed)
    d.scene.add(mob)
    d.play(entrance)


def _pulse(mob: Mobject, scale: float = 1.2) -> Any:
    return mob.animate(rate_func=rate_functions.there_and_back).scale(scale)


def _caption(d: Any, caption: str | None) -> Mobject | None:
    if not caption:
        return None
    wide = d.max_w > 1.5 * d.max_h  # landscape: one long line keeps more height for the drawing
    return d.text(caption, CAPTION_SIZE, d.theme.muted, width=56 if wide else 40)


def _badge(d: Any, tex: str, color: str) -> VGroup:
    eq, _ = build_equation(tex, color, [], color, scale=1.2)
    return eq


def _room(d: Any, cap: Mobject | None) -> tuple[float, float]:
    """Width and height the drawing may use inside the card (the caption keeps its size)."""
    room_w = d.max_w - 2 * CARD_MARGIN
    room_h = d.max_h - 2 * CARD_MARGIN
    if cap is not None:
        room_h -= cap.height + CAPTION_GAP
    return room_w, room_h


def _scale(w: float, h: float, room: tuple[float, float]) -> float:
    return min(1.0, room[0] / max(w, 1e-6), room[1] / max(h, 1e-6))


def _arrange(d: Any, main: Mobject, side: list[Mobject], cap: Mobject | None) -> VGroup:
    """Main drawing with its side parts beside it or under it, whichever is larger."""
    room = _room(d, cap)
    drawing = VGroup(main)
    if side:
        column = VGroup(*side).arrange(DOWN, buff=GAP)
        best = None
        for direction in (RIGHT, DOWN):
            trial = VGroup(main.copy(), column.copy()).arrange(direction, buff=GAP)
            k = _scale(trial.width, trial.height, room)
            if best is None or k > best[0] + 1e-6:
                best = (k, direction)
        drawing = VGroup(main, column).arrange(best[1], buff=GAP)
    drawing.scale(_scale(drawing.width, drawing.height, room))
    layout = VGroup(drawing)
    if cap is not None:
        if cap.width > room[0]:  # a very long word in a narrow frame
            cap.scale_to_fit_width(room[0])
        layout.add(cap)
        layout.arrange(DOWN, buff=CAPTION_GAP)
    return layout


def _open_card(d: Any, layout: Mobject) -> VGroup:
    d.fit(layout, card=True, margin=CARD_MARGIN)
    card = style.glass_card(layout, d.theme, buff=CARD_MARGIN)
    opening = style.unfold(card)
    d.scene.add(card)
    d.play(opening, run_time=0.6)
    return card


def _box(width: float, height: float, color: str, theme: Any, fill: float = 0.35) -> RoundedRectangle:
    box = RoundedRectangle(corner_radius=0.12, width=width, height=height, stroke_width=2.5)
    return box.set_stroke(color, opacity=0.9).set_fill(theme.card, opacity=fill)


def _leave(d: Any, *mobs: Mobject) -> None:
    for mob in mobs:
        d.scene.remove(*mob.get_family())


# -- call stack --------------------------------------------------------------------------
FRAME_H, FRAME_GAP, PAD = 0.8, 0.16, 0.3
RETURNED = 0.6  # opacity of a returned frame's text


@handler("stack_calls")
def stack_calls(d: Any, n: int, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    frames = call_frames(n)  # push order: bottom (n) to top (base case)
    base = len(frames) - 1
    names, pending, slots, eqs, nums, children = [], [], [], [], [], []
    for i, (k, value) in enumerate(frames):
        names.append(d.text(f"factorial({k})", FRAME_SIZE, theme.text))
        if i < base:
            pending.append(d.text(f"{k} ×", FRAME_SIZE, theme.text))
            slots.append(d.text("?", FRAME_SIZE, theme.accent))
            children.append(d.text(str(frames[i + 1][1]), FRAME_SIZE, theme.secondary))
        else:
            pending.append(None)
            slots.append(None)
            children.append(None)
        eqs.append(d.text("=", FRAME_SIZE, theme.text))
        nums.append(d.text(str(value), FRAME_SIZE, theme.accent))
    rights = []
    for i in range(len(frames)):
        parts = [pending[i], children[i], eqs[i], nums[i]] if i < base else [eqs[i], nums[i]]
        rights.append(VGroup(*parts).arrange(RIGHT, buff=0.18))
    width = max(m.width for m in names) + max(r.width for r in rights) + 3 * PAD + 0.3
    boxes = []
    for i in range(len(frames)):
        color = theme.accent if i == base else theme.primary
        box = _box(width, FRAME_H, color, theme).move_to(UP * i * (FRAME_H + FRAME_GAP))
        names[i].move_to(box).align_to(box, LEFT).shift(RIGHT * PAD)
        rights[i].move_to(box).align_to(box, RIGHT).shift(LEFT * PAD)
        if slots[i] is not None:
            slots[i].move_to(children[i])
        boxes.append(box)
    column = VGroup(*boxes, *names, *rights, *[s for s in slots if s is not None])
    result_name = d.text(f"factorial({n}) =", FRAME_SIZE, theme.text)
    result_num = d.text(str(frames[0][1]), FRAME_SIZE + 4, theme.accent)
    result = VGroup(result_name, result_num).arrange(RIGHT, buff=0.2)
    cap = _caption(d, caption)
    layout = _arrange(d, column, [result], cap)
    card = _open_card(d, layout)

    # push: every call opens a frame on top of the stack
    # Pieces are added and removed as the same top-level groups, so a pop takes exactly them.
    rings, heads, tails = [], [], []
    for i in range(len(frames)):
        head = VGroup(names[i], pending[i]) if i < base else VGroup(names[i], eqs[i], nums[i])
        anims = [style.unfold(boxes[i]), style.materialize(head, run_time=d.t(0.6), seed=i)]
        d.scene.add(boxes[i], head)
        if i < base:
            anims.append(style.materialize(slots[i], run_time=d.t(0.6), seed=i + 20))
            d.scene.add(slots[i])
        d.play(*anims, run_time=0.6)
        heads.append(head)
        if i == base:  # the base case answers without calling again
            ring, breathe = style.spotlight(boxes[i], theme)
            d.scene.add(ring)
            d.play(breathe)
            rings.append(ring)
        d.scene.wait(d.t(0.25))
    d.scene.wait(d.t(0.6))

    # unwind: each frame returns and hands its value to the frame below (the last one: the result)
    _show(d, result_name, 0.6, seed=3)
    for i in range(base, -1, -1):
        if i < base:
            tail = VGroup(eqs[i], nums[i])
            _show(d, tail, 0.6, seed=i)
            d.play(_pulse(nums[i]), run_time=0.5)
            tails.append(tail)
        # a copy of its value flies into the waiting slot below; a returned frame dims but stays
        # readable (the base case keeps its highlight), so the unwound stack shows every value
        target = children[i - 1] if i > 0 else result_num
        flight = nums[i].copy()
        d.scene.add(flight)
        exits = [flight.animate(path_arc=0.6, rate_func=style.snap).become(target)]
        if i < base:
            exits.append(boxes[i].animate.set_stroke(theme.muted, opacity=0.5))
            exits += [m.animate.set_opacity(RETURNED) for m in (names[i], pending[i], children[i], eqs[i])]
        if i > 0:
            exits.append(style.dissolve(slots[i - 1], run_time=d.t(0.5)))
        d.play(*exits, run_time=0.9)
        _leave(d, flight, *([slots[i - 1]] if i > 0 else []))
        d.scene.add(target)
    d.play(_pulse(result_num, 1.15), run_time=0.6)
    shown = [card, *boxes, *heads, *tails, *[c for c in children if c is not None], *rings,
             result_name, result_num]
    if cap is not None:
        _show(d, cap, 0.7, seed=5)
        shown.append(cap)
    d.stage = VGroup(*shown)
    d.scene.wait(d.t(1.2))


# -- Fibonacci call tree -----------------------------------------------------------------
NODE_R, SLOT, LEVEL = 0.36, 0.95, 1.05
CELL = 0.78


def _cache_row(d: Any, n: int) -> tuple[VGroup, list[RoundedRectangle]]:
    theme = d.theme
    cells = [_box(CELL, CELL, theme.secondary, theme, fill=0.2) for _ in range(n + 1)]
    VGroup(*cells).arrange(RIGHT, buff=0.12)
    indices = [d.text(str(k), INDEX_SIZE, theme.muted).next_to(c, DOWN, buff=0.15)
               for k, c in enumerate(cells)]
    head = d.text("memo", INDEX_SIZE, theme.muted).next_to(cells[0], LEFT, buff=0.3)
    return VGroup(head, *cells, *indices), cells


def _corner(tree: Mobject, badge: Mobject, blockers: list[Mobject], lines: list[Line]) -> bool:
    """Put ``badge`` in the free bottom-right corner of ``tree`` if nothing is there."""
    badge.move_to(tree.get_corner(DOWN + RIGHT), aligned_edge=DOWN + RIGHT)
    pad = 0.15
    x0, y0 = badge.get_left()[0] - pad, badge.get_bottom()[1] - pad
    x1, y1 = badge.get_right()[0] + pad, badge.get_top()[1] + pad

    def clear(m: Mobject) -> bool:
        return (m.get_right()[0] <= x0 or m.get_left()[0] >= x1
                or m.get_top()[1] <= y0 or m.get_bottom()[1] >= y1)

    if not all(clear(m) for m in blockers):
        return False
    for line in lines:
        a, b = line.get_start(), line.get_end()
        for t in [i / 30 for i in range(31)]:
            p = a + (b - a) * t
            if x0 < p[0] < x1 and y0 < p[1] < y1:
                return False
    return True


@handler("stack_fib")
def stack_fib(d: Any, n: int, memo: bool, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    nodes, returns = fib_calls(n, memo)
    xs = tree_x([(k, parent, depth) for k, parent, depth, _ in nodes])
    color_of = {REPEAT: theme.accent, HIT: theme.secondary}
    rings, labels = [], []
    for (k, _, depth, kind), x in zip(nodes, xs):
        color = color_of.get(kind, theme.primary)
        center = [x * SLOT, -depth * LEVEL, 0]
        ring = Circle(radius=NODE_R, stroke_width=3).set_stroke(color)
        ring.set_fill(color, opacity=0.3 if kind in color_of else 0.12).move_to(center)
        rings.append(ring)
        labels.append(d.text(str(k), LABEL_SIZE, theme.text).move_to(center))
    branches = {
        i: Line(rings[p].get_center(), rings[i].get_center(), buff=NODE_R + 0.05, stroke_width=3)
        .set_stroke(theme.muted, opacity=0.8)
        for i, (_, p, _, _) in enumerate(nodes) if p is not None
    }
    tree = VGroup(*branches.values(), *rings, *labels)
    badge = _badge(d, LINEAR_COST if memo else NAIVE_COST, theme.primary if memo else theme.accent)
    side: list[Mobject] = []
    if not _corner(tree, badge, rings, list(branches.values())):
        side.append(badge)
    else:
        tree.add(badge)
    cells, values = [], {}
    if memo:
        row, cells = _cache_row(d, n)
        side.append(row)
    cap = _caption(d, caption)
    layout = _arrange(d, tree, side, cap)
    card = _open_card(d, layout)
    if memo:
        values = {k: d.text(str(v), LABEL_SIZE, theme.text).move_to(cells[k])
                  for k, v in enumerate(table_values(n))}
        for v in values.values():  # the cell size bounds the value (n <= 5: one digit)
            v.scale(min(1.0, 0.8 * cells[0].width / max(v.width, 1e-6)))
        _show(d, row, 0.7, seed=9)

    shown: list[Mobject] = [card, layout]

    def give_back(j: int) -> None:  # call j returns: with memo its value lands in the cache
        v = values.pop(nodes[j][0], None)
        if v is not None:
            _show(d, v, 0.4, seed=j)
            shown.append(v)

    done = 0  # returns[:done] already happened
    for i, (k, parent, _, kind) in enumerate(nodes):
        callers = set()
        while parent is not None:
            callers.add(parent)
            parent = nodes[parent][1]
        while done < len(returns) and returns[done] < i and returns[done] not in callers:
            give_back(returns[done])  # finished calls return before the next call
            done += 1
        node = VGroup(rings[i], labels[i])
        if i in branches:
            d.play(style.light_trace(branches[i], theme, theme.primary, run_time=d.t(0.45)))
        entrance = style.materialize(node, run_time=d.t(0.45), seed=i)
        d.scene.add(node)
        anims = [entrance]
        if kind == HIT:  # the answer is read from the cache: its cell lights up
            anims.append(_pulse(cells[k], 1.15))
        d.play(*anims, run_time=0.45)
        if kind == REPEAT:  # after its entrance: a pulse built on the hidden ring would keep it hidden
            d.play(_pulse(rings[i], 1.2), run_time=0.35)
    for j in returns[done:]:  # the recursion unwinds
        give_back(j)
    _show(d, badge, 0.8, seed=6)
    d.play(_pulse(badge, 1.15), run_time=0.7)
    if cap is not None:
        _show(d, cap, 0.7, seed=3)
    d.stage = VGroup(*shown)
    d.scene.wait(d.t(1.2))


# -- bottom-up DP table ------------------------------------------------------------------
@handler("stack_dp")
def stack_dp(d: Any, n: int, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    values = table_values(n)
    cells = [_box(CELL + 0.12, CELL + 0.12, theme.primary, theme, fill=0.2) for _ in values]
    cap = _caption(d, caption)
    room = _room(d, cap)
    step = cells[0].width + 0.18
    cols = max(2, min(len(cells), int((room[0] + 0.18) // step)))
    rows = -(-len(cells) // cols)
    cols = -(-len(cells) // rows)  # balanced rows
    grid = VGroup(*cells).arrange_in_grid(cols=cols, buff=(0.18, 0.75))
    indices = [d.text(str(k), INDEX_SIZE, theme.muted).next_to(c, DOWN, buff=0.12)
               for k, c in enumerate(cells)]
    table = VGroup(grid, *indices)
    badge = _badge(d, LINEAR_COST, theme.primary)
    layout = _arrange(d, table, [badge], cap)
    card = _open_card(d, layout)
    nums = []
    for k, v in enumerate(values):
        num = d.text(str(v), LABEL_SIZE, theme.accent if k < 2 else theme.text).move_to(cells[k])
        num.scale(min(1.0, 0.8 * cells[k].width / max(num.width, 1e-6)))
        nums.append(num)

    _show(d, table, 0.8, seed=2)
    _show(d, VGroup(nums[0], nums[1]), 0.6, seed=4)  # base cases F(0), F(1)
    for k in range(2, len(values)):
        sources = (nums[k - 1], nums[k - 2])
        flights = [s.copy() for s in sources]
        d.scene.add(*flights)
        moves = [f.animate(path_arc=-2.1, rate_func=style.snap).move_to(cells[k]).scale(0.6).set_opacity(0)
                 for f in flights]
        entrance = style.materialize(nums[k], run_time=d.t(0.6), seed=k)
        d.scene.add(nums[k])
        d.play(*[_pulse(cells[k - j], 1.08) for j in (1, 2)], *moves, entrance, run_time=0.6)
        _leave(d, *flights)
    _show(d, badge, 0.8, seed=6)
    d.play(_pulse(nums[-1], 1.2), _pulse(badge, 1.15), run_time=0.7)
    if cap is not None:
        _show(d, cap, 0.7, seed=3)
    d.stage = VGroup(card, layout, *nums)
    d.scene.wait(d.t(1.2))
