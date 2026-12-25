"""Render handlers of the flow engine (see colabgram.handlers).

Same conventions as the other engines: clear the stage, build the whole diagram in abstract
units, fit it (with its caption kept at full size) into the Director band and unfold the glass
card *before* ``materialize`` scatters the parts; connectors are drawn by the light pen and a
glowing token travels along them. Parts that change while the scene runs (the loop counter,
the pipeline contents, the machine's chips) are all built and fitted up front; each one is on
the scene only while it is live, so a replaced part never stays drawn, and ``director.stage``
holds only what is still on stage. Every color comes from the theme.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from manim import (
    DOWN,
    LEFT,
    UP,
    DashedLine,
    Mobject,
    Polygon,
    Restore,
    RoundedRectangle,
    VGroup,
    VMobject,
    rate_functions,
)

from .. import style
from ..director import CARD_MARGIN
from ..handlers import handler
from .spec import END, NO, YES, function_outputs, loop_texts, number_text, parse_message, rule_text

NODE_SIZE = 30  # text inside nodes and message labels
EDGE_SIZE = 28  # branch labels, stage headers, secondary lines
CAPTION_SIZE = 28
COUNTER_SIZE = 44
NODE_WRAP = 16  # characters per line inside a node (16:9; narrower frames wrap sooner)
PAD_X, PAD_Y = 0.35, 0.25
GAP_X, GAP_Y = 1.0, 0.9  # free length of a connector between two nodes
CAP_GAP = 0.45
STROKE = 3.0
SLANT = 0.25  # a message drops this much while it travels (time goes down)


# -- building blocks -----------------------------------------------------------------------
def _point(*xy: float) -> np.ndarray:
    return np.array([float(xy[0]), float(xy[1]), 0.0])


def _node(d: Any, text: str, shape: str = "box", color: str | None = None, wrap: int = NODE_WRAP) -> VGroup:
    """``VGroup(outline, label)``; box, pill (start/end) or diamond (decision)."""
    label = d.text(text, NODE_SIZE, d.theme.text, width=wrap)
    w, h = label.width + 2 * PAD_X, label.height + 2 * PAD_Y
    if shape == "pill":
        h = max(h, 0.75)
        body = RoundedRectangle(corner_radius=h / 2, width=w + 0.4 * h, height=h)
    elif shape == "diamond":  # the label's corners stay well inside the edges
        w, h = 2 * label.width + 0.9, 2 * label.height + 0.6
        body = Polygon(_point(w / 2, 0), _point(0, h / 2), _point(-w / 2, 0), _point(0, -h / 2))
    else:
        body = RoundedRectangle(corner_radius=0.14, width=w, height=h)
    body.set_stroke(color or d.theme.primary, width=STROKE).set_fill(d.theme.card, opacity=0.85)
    label.move_to(body)
    return VGroup(body, label)


def _link(points: list[np.ndarray], color: str) -> tuple[VMobject, Polygon]:
    """A connector through ``points`` (corners) and its arrowhead at the last point."""
    line = VMobject()
    line.set_points_as_corners(points)
    line.set_stroke(color, width=STROKE, opacity=0.9)
    tip, before = points[-1], points[-2]
    direction = (tip - before) / np.linalg.norm(tip - before)
    normal = np.array([-direction[1], direction[0], 0.0])
    base = tip - direction * 0.22
    head = Polygon(tip, base + normal * 0.12, base - normal * 0.12)
    head.set_stroke(color, width=1).set_fill(color, opacity=1)
    return line, head


def _edge_label(d: Any, text: str) -> Mobject:
    return d.text(text, EDGE_SIZE, d.theme.muted, width=200)


def _place(d: Any, diagram: Mobject, caption: str | None) -> tuple[VGroup, VGroup, Mobject | None]:
    """Fit ``diagram`` and its caption into the band, unfold the glass card.

    The caption keeps its size: only the diagram shrinks to leave it room.
    Returns (card, layout, caption).
    """
    cap = d.text(caption, CAPTION_SIZE, d.theme.muted, width=44) if caption else None
    room_w = d.max_w - 2 * CARD_MARGIN
    room_h = d.max_h - 2 * CARD_MARGIN - (cap.height + CAP_GAP if cap else 0.0)
    if cap is not None and cap.width > room_w:
        cap.scale_to_fit_width(room_w)
    diagram.scale(min(1.0, room_w / diagram.width, max(room_h, 0.1) / diagram.height))
    layout = VGroup(diagram, cap).arrange(DOWN, buff=CAP_GAP) if cap else VGroup(diagram)
    d.fit(layout, card=True, margin=CARD_MARGIN)
    card = style.glass_card(layout, d.theme, buff=CARD_MARGIN)
    opening = style.unfold(card)
    d.scene.add(card)
    d.play(opening, run_time=0.6)
    return card, layout, cap


def _show(d: Any, mob: Mobject, run_time: float = 0.7, seed: int = 7) -> None:
    entrance = style.materialize(mob, run_time=d.t(run_time), seed=seed)
    d.scene.add(mob)
    d.play(entrance)


def _swap(d: Any, old: Mobject | None, new: Mobject, run_time: float = 0.7) -> None:
    """``old`` evaporates while ``new`` materializes; ``old`` then leaves the scene."""
    anims = [style.dissolve(old, run_time=d.t(run_time))] if old is not None else []
    entrance = style.materialize(new, run_time=d.t(run_time))
    d.scene.add(new)
    d.play(*anims, entrance)
    if old is not None:
        d.scene.remove(*old.get_family())


def _draw(d: Any, links: list[tuple[VMobject, Polygon]], color: str, run_time: float = 0.6) -> None:
    """The light pen draws the connectors, then their heads pop in."""
    d.play(*[style.light_trace(line, d.theme, color, run_time=d.t(run_time)) for line, _ in links])
    heads = [head for _, head in links]
    pops = []
    for head in heads:
        head.save_state()
        head.scale(1.8).set_opacity(0)
        pops.append(Restore(head, rate_func=style.snap))
    d.scene.add(*heads)
    d.play(*pops, run_time=0.3)


def _travel(d: Any, line: VMobject, run_time: float = 0.6) -> None:
    """A glowing token runs along a connector once."""
    dot, run = style.comet(line, d.theme.accent, run_time=d.t(run_time))
    d.scene.add(dot)
    d.play(run)
    d.scene.remove(*dot.get_family())


def _mark(d: Any, node: VGroup, run_time: float = 0.35) -> None:
    """A node lights up in the accent color with a small bounce."""
    d.play(node.animate(rate_func=rate_functions.there_and_back).scale(1.08), run_time=run_time)
    node[0].set_stroke(d.theme.accent, width=STROKE + 1)


def _wide(d: Any) -> bool:
    return d.max_w > 1.5 * d.max_h


# -- flowchart of steps ------------------------------------------------------------------------
def _columns(d: Any, count: int, cell_w: float, cell_h: float, caption: bool) -> int:
    """Columns of the snake layout that keep the nodes largest (then match the band's shape)."""
    room_w, room_h = d.max_w - 2 * CARD_MARGIN, d.max_h - 2 * CARD_MARGIN - (0.8 if caption else 0.0)

    def score(cols: int) -> tuple[float, float]:
        rows = math.ceil(count / cols)
        w, h = cols * cell_w - GAP_X, rows * cell_h - GAP_Y
        k = min(1.0, room_w / w, room_h / h)
        return round(k, 3), -abs(math.log((w / h) / (room_w / room_h)))

    return max(range(1, min(4, count) + 1), key=score)


def _snake(index: int, cols: int) -> tuple[int, int]:
    """(row, column): rows run left to right, then right to left (boustrophedon)."""
    row, col = divmod(index, cols)
    return row, (cols - 1 - col if row % 2 else col)


def _connect(a: VGroup, b: VGroup, color: str) -> tuple[VMobject, Polygon]:
    if abs(a.get_center()[1] - b.get_center()[1]) < 1e-6:  # same row
        if b.get_center()[0] > a.get_center()[0]:
            return _link([a[0].get_right(), b[0].get_left()], color)
        return _link([a[0].get_left(), b[0].get_right()], color)
    return _link([a[0].get_bottom(), b[0].get_top()], color)


@handler("flow_steps")
def flow_steps(d: Any, steps: list[str], start: str, end: str, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    nodes = [_node(d, start, "pill")] + [_node(d, step) for step in steps] + [_node(d, end, "pill")]
    cell_w = max(n.width for n in nodes) + GAP_X
    cell_h = max(n.height for n in nodes) + GAP_Y
    cols = _columns(d, len(nodes), cell_w, cell_h, bool(caption))
    for i, node in enumerate(nodes):
        row, col = _snake(i, cols)
        node.move_to(_point(col * cell_w, -row * cell_h))
    links = [_connect(a, b, theme.muted) for a, b in zip(nodes, nodes[1:])]
    diagram = VGroup(*[m for link in links for m in link], *nodes)
    card, layout, cap = _place(d, diagram, caption)

    _show(d, nodes[0], 0.7)
    for i, link in enumerate(links):
        _draw(d, [link], theme.primary, run_time=0.5)
        _show(d, nodes[i + 1], 0.6, seed=i)
    d.scene.wait(d.t(0.4))
    _mark(d, nodes[0])  # the computer follows every step, exactly in order
    d.begin_steps()
    for i, (line, _) in enumerate(links):
        _travel(d, line, 0.45)
        _mark(d, nodes[i + 1])
        d.step_pause(0.0)  # no built-in pause: only a scene step_hold adds one
    if cap:
        _show(d, cap, 0.7, seed=3)
    d.stage = VGroup(card, layout)
    d.scene.wait(d.t(1.0))


# -- if / else ------------------------------------------------------------------------------------
@handler("flow_decision")
def flow_decision(d: Any, question: str, if_yes: str, if_no: str, answer: bool, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    diamond = _node(d, question, "diamond", theme.accent, wrap=12)
    yes_n, no_n = _node(d, if_yes), _node(d, if_no)
    wd, hd = diamond[0].width, diamond[0].height
    reach = max(wd / 2 + 0.8, max(yes_n.width, no_n.width) / 2 + 0.45)
    box_y = -(hd / 2 + 1.0 + max(yes_n.height, no_n.height) / 2)
    branches = []
    for side, box, text in ((-1, yes_n, YES), (1, no_n, NO)):
        box.move_to(_point(side * reach, box_y))
        vertex = diamond[0].get_left() if side < 0 else diamond[0].get_right()
        line, head = _link([vertex, _point(side * reach, 0), box[0].get_top()], theme.muted)
        label = _edge_label(d, text)
        label.move_to(_point(side * (wd / 2 + reach) / 2, label.height / 2 + 0.14))
        branches.append((line, head, label, box))
    diagram = VGroup(*[m for branch in branches for m in branch], diamond)
    card, layout, cap = _place(d, diagram, caption)

    _show(d, diamond, 0.8)
    _draw(d, [(line, head) for line, head, _, _ in branches], theme.primary)
    _show(d, VGroup(*[VGroup(label, box) for _, _, label, box in branches]), 0.8, seed=5)
    d.scene.wait(d.t(0.4))
    taken, other = (branches[0], branches[1]) if answer else (branches[1], branches[0])
    _mark(d, diamond)
    _travel(d, taken[0], 0.8)
    d.play(other[0].animate.set_stroke(opacity=0.3),  # a connector has no fill: keep it a line
           *[m.animate.set_opacity(0.3) for m in other[1:]],
           taken[2].animate.set_color(theme.accent), run_time=0.5)
    _mark(d, taken[3], 0.5)
    if cap:
        _show(d, cap, 0.7, seed=3)
    d.stage = VGroup(card, layout)
    d.scene.wait(d.t(1.0))


# -- while loop -------------------------------------------------------------------------------------
@handler("flow_loop")
def flow_loop(d: Any, limit: int, var: str, initial: int, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    init_t, cond_t, body_t = loop_texts(var, initial, limit)
    init = _node(d, init_t)
    wrap = 24 if _wide(d) else 12  # wide stages: one-line nodes keep the column short
    diamond = _node(d, cond_t, "diamond", theme.accent, wrap=wrap)
    body = _node(d, body_t, wrap=wrap)
    end = _node(d, END, "pill")
    wd, hd = diamond[0].width, diamond[0].height
    gap = 0.6 if _wide(d) else GAP_Y  # wide stages are short: a tighter column
    init.move_to(_point(0, hd / 2 + gap + init.height / 2))
    body.move_to(_point(0, -(hd / 2 + gap + body.height / 2)))
    end.move_to(_point(wd / 2 + 1.2 + end.width / 2, 0))
    back = max(wd, body.width) / 2 + 0.7
    by = body.get_center()[1]

    enter = _link([init[0].get_bottom(), diamond[0].get_top()], theme.muted)
    yes_link = _link([diamond[0].get_bottom(), body[0].get_top()], theme.muted)
    loop_link = _link([body[0].get_left(), _point(-back, by), _point(-back, 0), diamond[0].get_left()], theme.muted)
    no_link = _link([diamond[0].get_right(), end[0].get_left()], theme.muted)
    yes_l, no_l = _edge_label(d, YES), _edge_label(d, NO)
    yes_l.move_to(_point(yes_l.width / 2 + 0.18, -(hd / 2 + gap / 2)))
    no_l.move_to(_point(wd / 2 + 0.6, no_l.height / 2 + 0.14))

    # the counter: its name over a slot; every value is built (and fitted) now, shown when live
    name = _edge_label(d, var)
    values = [d.text(str(v), COUNTER_SIZE, theme.accent, width=200) for v in range(initial, limit + 1)]
    slot = RoundedRectangle(corner_radius=0.14, width=max(v.width for v in values) + 0.6,
                            height=max(v.height for v in values) + 0.4)
    slot.set_stroke(theme.secondary, width=STROKE).set_fill(theme.card, opacity=0.85)
    chip = VGroup(name, slot).arrange(DOWN, buff=0.15)
    chip.move_to(_point(end.get_center()[0], by))
    for value in values:
        value.move_to(slot)
    digits = VGroup(*values)

    static = VGroup(*enter, *yes_link, *loop_link, *no_link, yes_l, no_l, init, diamond, body, end, chip)
    diagram = VGroup(static, digits)
    card, layout, cap = _place(d, diagram, caption)
    diagram.remove(digits)  # the values are not on stage until they are live

    _show(d, init, 0.6)
    _draw(d, [enter], theme.primary, run_time=0.4)
    _show(d, diamond, 0.6, seed=3)
    _draw(d, [yes_link, no_link], theme.primary, run_time=0.5)
    _show(d, VGroup(yes_l, body, no_l, end), 0.7, seed=5)
    _draw(d, [loop_link], theme.secondary, run_time=0.7)
    live = values[0]
    entrances = [style.materialize(m, run_time=d.t(0.6), seed=9) for m in (chip, live)]
    d.scene.add(chip, live)  # separately: the live value leaves the scene on its own
    d.play(*entrances)
    d.scene.wait(d.t(0.3))
    for turn in range(1, len(values)):
        _travel(d, yes_link[0], 0.5)  # still below the limit: run the body
        _mark(d, body, 0.3)
        _swap(d, live, values[turn], run_time=0.5)
        live = values[turn]
        _travel(d, loop_link[0], 0.6)  # back to the question
    _travel(d, no_link[0], 0.6)  # the condition is false: leave the loop
    _mark(d, end, 0.5)
    if cap:
        _show(d, cap, 0.7, seed=3)
    d.stage = VGroup(card, layout, live)
    d.scene.wait(d.t(1.0))


# -- input -> process -> output -------------------------------------------------------------------
@handler("flow_pipeline")
def flow_pipeline(d: Any, examples: list[list[str]], labels: list[str], caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    wide = _wide(d)
    contents = [[d.text(text, NODE_SIZE, theme.text, width=12) for text in ex] for ex in examples]
    heads = [_edge_label(d, label) for label in labels]
    w = max([t.width for ex in contents for t in ex] + [h.width for h in heads]) + 2 * PAD_X
    h = max(t.height for ex in contents for t in ex) + 2 * PAD_Y
    boxes = []
    for i, head in enumerate(heads):
        box = RoundedRectangle(corner_radius=0.14, width=w, height=h)
        box.set_stroke(theme.accent if i == 1 else theme.primary, width=STROKE)
        box.set_fill(theme.card, opacity=0.85)
        if wide:
            box.move_to(_point(i * (w + 1.1), 0))
        else:
            box.move_to(_point(0, -i * (h + head.height + 0.2 + GAP_Y)))
        head.next_to(box, UP, buff=0.2)
        boxes.append(box)
        for ex in contents:
            ex[i].move_to(box)
    if wide:
        links = [_link([a.get_right(), b.get_left()], theme.muted) for a, b in zip(boxes, boxes[1:])]
    else:
        links = [_link([a.get_bottom(), hb.get_top() + UP * 0.15], theme.muted)
                 for a, hb in zip(boxes, heads[1:])]
    static = VGroup(*boxes, *heads, *[m for link in links for m in link])
    shown = VGroup(*[t for ex in contents for t in ex])
    diagram = VGroup(static, shown)
    card, layout, cap = _place(d, diagram, caption)
    diagram.remove(shown)

    _show(d, VGroup(*[VGroup(b, hd) for b, hd in zip(boxes, heads)]), 0.9)
    _draw(d, links, theme.primary)
    live: list[Mobject] = []
    d.begin_steps()
    for e, ex in enumerate(contents):
        if live:  # the previous example leaves before the next one enters
            old = VGroup(*live)
            d.play(style.dissolve(old, run_time=d.t(0.6)))
            d.scene.remove(*old.get_family())
        _show(d, ex[0], 0.6, seed=e)
        _travel(d, links[0][0], 0.6)
        d.play(boxes[1].animate(rate_func=rate_functions.there_and_back).scale(1.06), run_time=0.3)
        _show(d, ex[1], 0.6, seed=e + 3)
        _travel(d, links[1][0], 0.6)
        _show(d, ex[2], 0.6, seed=e + 5)
        live = list(ex)
        d.step_pause(0.6)
    if cap:
        _show(d, cap, 0.7, seed=3)
    d.stage = VGroup(card, layout, *live)
    d.scene.wait(d.t(1.0))


# -- function machine ---------------------------------------------------------------------------------
def _chip(d: Any, value: float, color: str) -> VGroup:
    text = d.text(number_text(value), NODE_SIZE + 4, color, width=200)
    box = RoundedRectangle(corner_radius=0.14, width=text.width + 0.5, height=text.height + 0.4)
    box.set_stroke(color, width=STROKE).set_fill(d.theme.card, opacity=0.85)
    return VGroup(box, text.move_to(box))


@handler("flow_function")
def flow_function(d: Any, rule: str, name: str, inputs: list[float], caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    outputs = function_outputs(rule, inputs)  # plain floats
    head = d.text(f"{name}(x)", 34, theme.text, width=200)
    shown_rule = d.text(rule_text(rule), EDGE_SIZE, theme.muted, width=200)
    inner = VGroup(head, shown_rule).arrange(DOWN, buff=0.15)
    shell = RoundedRectangle(corner_radius=0.22, width=inner.width + 1.0, height=inner.height + 0.8)
    shell.set_stroke(theme.accent, width=STROKE + 1).set_fill(theme.card, opacity=0.9)
    machine = VGroup(shell, inner.move_to(shell))
    ins = [_chip(d, x, theme.primary) for x in inputs]
    outs = [_chip(d, y, theme.secondary) for y in outputs]
    chip_w = max(c.width for c in ins + outs)
    reach = shell.width / 2 + 1.3 + chip_w / 2
    for c in ins:
        c.move_to(_point(-reach, 0))
    for c in outs:
        c.move_to(_point(reach, 0))
    in_link = _link([_point(-reach + chip_w / 2 + 0.15, 0), shell.get_left()], theme.muted)
    out_link = _link([shell.get_right(), _point(reach - chip_w / 2 - 0.15, 0)], theme.muted)
    calls = VGroup(*[
        d.text(f"{name}({number_text(x)}) = {number_text(y)}", EDGE_SIZE, theme.text, width=200)
        for x, y in zip(inputs, outputs)
    ])
    calls.arrange_in_grid(cols=min(len(calls), 2), buff=(0.9, 0.25), cell_alignment=LEFT)  # table rows
    calls.next_to(machine, DOWN, buff=0.7)
    chips = VGroup(*ins, *outs)
    diagram = VGroup(VGroup(machine, *in_link, *out_link, calls), chips)
    card, layout, cap = _place(d, diagram, caption)
    diagram.remove(chips)
    center = shell.get_center()

    _show(d, machine, 0.8)
    _draw(d, [in_link, out_link], theme.primary, run_time=0.5)
    live: Mobject | None = None
    for i, (chip_in, chip_out) in enumerate(zip(ins, outs)):
        _swap(d, live, chip_in, run_time=0.5)  # the last output leaves, the next input arrives
        d.play(chip_in.animate(rate_func=rate_functions.ease_in_cubic).move_to(center).scale(0.4).set_opacity(0),
               run_time=0.6)
        d.scene.remove(*chip_in.get_family())
        d.play(machine.animate(rate_func=rate_functions.there_and_back).scale(1.06), run_time=0.35)
        chip_out.save_state()
        chip_out.move_to(center).scale(0.4).set_opacity(0)
        d.scene.add(chip_out)
        d.play(Restore(chip_out, rate_func=style.snap), run_time=0.6)
        live = chip_out
        _show(d, calls[i], 0.5, seed=i)
    if cap:
        _show(d, cap, 0.7, seed=3)
    d.stage = VGroup(card, layout, live)
    d.scene.wait(d.t(1.0))


# -- sequence diagram ---------------------------------------------------------------------------------
@handler("flow_sequence")
def flow_sequence(d: Any, messages: list[str], left: str, right: str, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    parsed = [parse_message(m) for m in messages]
    labels = [d.text(text, NODE_SIZE, theme.text, width=40) for _, text in parsed]
    heads = [_node(d, left), _node(d, right)]
    lab_w = max(lab.width for lab in labels)
    lab_h = max(lab.height for lab in labels)
    span = max(5.5, lab_w + 1.6, (heads[0].width + heads[1].width) / 2 + 1.0)
    xs = (-span / 2, span / 2)
    for x, head in zip(xs, heads):
        head.move_to(_point(x, 0))
    top = -max(hd.height for hd in heads) / 2 - 0.3
    row = lab_h + SLANT + 0.4
    arrows = []
    for i, ((direction, _), label) in enumerate(zip(parsed, labels)):
        y = top - (lab_h + 0.25) - i * row
        x0, x1 = (xs[0], xs[1]) if direction == "right" else (xs[1], xs[0])
        color = theme.primary if direction == "right" else theme.secondary
        arrows.append(_link([_point(x0, y), _point(x1, y - SLANT)], color))
        rise = SLANT * (label.width / 2) / span  # the arrow at the label's ends
        label.move_to(_point(0, y - SLANT / 2 + rise + 0.12 + label.height / 2))
    bottom = top - (lab_h + 0.25) - (len(parsed) - 1) * row - SLANT - 0.4
    lifelines = VGroup(*[
        DashedLine(head[0].get_bottom(), _point(x, bottom), dash_length=0.12).set_stroke(theme.muted, width=2,
                                                                                           opacity=0.7)
        for x, head in zip(xs, heads)
    ])
    diagram = VGroup(lifelines, *heads, *[m for arrow in arrows for m in arrow], *labels)
    card, layout, cap = _place(d, diagram, caption)

    _show(d, VGroup(*heads), 0.8)
    _show(d, lifelines, 0.6, seed=4)
    d.begin_steps()
    for i, ((direction, _), arrow, label) in enumerate(zip(parsed, arrows, labels)):
        color = theme.primary if direction == "right" else theme.secondary
        _draw(d, [arrow], color, run_time=0.8)  # the pen tip is the packet on the wire
        _show(d, label, 0.5, seed=i)
        d.step_pause(0.3)
    if cap:
        _show(d, cap, 0.7, seed=3)
    d.stage = VGroup(card, layout)
    d.scene.wait(d.t(1.0))

