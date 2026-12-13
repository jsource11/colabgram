"""Render handlers of the bits engine (see colabgram.handlers).

Layout is built in design units and fitted to the stage as a whole (``Director.fit`` with a
glass card margin), so it works in landscape, vertical and square frames. Every version of a
changing value (digit, sum, wire badge, chip) is part of the fitted layout; only the one on
screen is added to the scene and kept in ``director.stage``. A replaced value dissolves while
its successor materializes, and is taken off the scene once that play ends, so it is never in
the family a later play draws. Switches, bulbs, wires and the table marker are persistent and
only animate their state. Colors come from the theme: 1 lights up in ``primary``, 0 dims to
``muted``.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from manim import (
    DOWN,
    LEFT,
    RIGHT,
    UP,
    Arrow,
    Circle,
    Line,
    Mobject,
    Polygon,
    RoundedRectangle,
    VGroup,
    VMobject,
    rate_functions,
)

from .. import style
from ..director import CARD_MARGIN, reading_time
from ..handlers import handler
from ..mathtext import build_equation
from .spec import (
    bit_digits,
    gate_inputs,
    gate_output,
    place_sum,
    place_values,
    rsa_exchange,
    rsa_key_lines,
    rsa_keys,
    truth_table,
)

LABEL_SIZE = 32  # wire names, table cells, place values, people
DIGIT_SIZE = 38
CAPTION_SIZE = 32
KEY_LABELS = ("clave pública", "clave privada")


# -- shared pieces ------------------------------------------------------------------------
def _show(d: Any, mob: Mobject, run_time: float = 0.8, seed: int = 7) -> None:
    entrance = style.materialize(mob, run_time=d.t(run_time), seed=seed)
    d.scene.add(mob)
    d.play(entrance)


def _swap(d: Any, pairs: list[tuple[Mobject | None, Mobject]], run_time: float = 0.6,
          also: list = ()) -> None:
    """Each old value dissolves while its new one materializes (plus ``also`` animations);
    the old ones leave the scene when the play ends."""
    anims = list(also)
    for i, (old, new) in enumerate(pairs):
        if old is not None:
            anims.append(style.dissolve(old, run_time=d.t(run_time), seed=11 + i))
        anims.append(style.materialize(new, run_time=d.t(run_time), seed=7 + i))
    d.scene.add(*(new for _, new in pairs))
    d.play(*anims)
    for old, _ in pairs:
        if old is not None:
            d.scene.remove(*old.get_family())


def _card(d: Any, layout: Mobject) -> VGroup:
    """Fit ``layout`` so its glass card, not just the content, stays in the stage band."""
    d.fit(layout, card=True, margin=CARD_MARGIN)
    card = style.glass_card(layout, d.theme, buff=CARD_MARGIN)
    opening = style.unfold(card)
    d.scene.add(card)
    d.play(opening, run_time=0.6)
    return card


def _pulse(d: Any, target: Mobject, color: str) -> None:
    ring = Circle(radius=max(target.width, target.height) * 0.6, stroke_width=4)
    ring.set_stroke(color, opacity=0.9).move_to(target)
    d.scene.add(ring)
    d.play(ring.animate(rate_func=rate_functions.ease_out_cubic).scale(1.8).set_stroke(opacity=0),
           run_time=0.5)
    d.scene.remove(*ring.get_family())


def _caption(d: Any, caption: str | None) -> Mobject | None:
    return d.text(caption, CAPTION_SIZE, d.theme.muted if d.theme.glow else d.theme.text,
                  width=48) if caption else None


def _bit_color(d: Any, bit: int) -> str:
    return d.theme.primary if bit else d.theme.text


def _wide(d: Any) -> bool:
    return d.max_w > 1.3 * d.max_h


def _finish(d: Any, shown: list[Mobject], caption: str | None, base: float = 0.8) -> None:
    d.stage = VGroup(*shown)
    d.scene.wait(d.t(base + (reading_time(caption) if caption else 0.0)))


# -- bits: binary as light switches -------------------------------------------------------
COLUMN = 1.7
BULB_R = 0.38
TRACK = (0.55, 1.1)


def _bulb_style(d: Any, bulb: Circle, glow: Circle, label: Mobject, bit: int) -> list:
    """Target state of one switch's bulb, halo and place value as animations."""
    theme = d.theme
    lit = theme.primary if bit else theme.muted
    return [
        bulb.animate.set_fill(lit, opacity=0.95 if bit else 0.25).set_stroke(lit, opacity=0.9),
        glow.animate.set_fill(theme.primary, opacity=0.25 if bit and theme.glow else 0.0),
        label.animate.set_color(theme.accent if bit else theme.text),
    ]


@handler("bits")
def bits(d: Any, values: list[int], width: int, sum: bool, caption: str | None) -> None:  # noqa: A002
    d.clear_stage()
    theme = d.theme
    places = place_values(width)
    xs = [(i - (width - 1) / 2) * COLUMN for i in range(width)]
    labels, bulbs, glows, tracks, knobs = [], [], [], [], []
    digits: list[dict[int, Mobject]] = []
    for x, place in zip(xs, places):
        labels.append(d.text(str(place), LABEL_SIZE, theme.text, width=200).move_to([x, 2.0, 0]))
        glows.append(Circle(radius=BULB_R * 1.45, stroke_width=0).set_fill(theme.primary, opacity=0)
                     .move_to([x, 1.0, 0]))
        bulbs.append(Circle(radius=BULB_R, stroke_width=2).set_stroke(theme.muted, opacity=0.9)
                     .set_fill(theme.muted, opacity=0.25).move_to([x, 1.0, 0]))
        track = RoundedRectangle(corner_radius=TRACK[0] / 2, width=TRACK[0], height=TRACK[1])
        tracks.append(track.set_stroke(theme.text, width=2, opacity=0.9).set_fill(theme.card, opacity=0.6)
                      .move_to([x, -0.4, 0]))
        knobs.append(Circle(radius=0.2, stroke_width=0).set_fill(theme.text, opacity=1))
        versions = {}
        for bit in (0, 1):
            digit = d.text(str(bit), DIGIT_SIZE, _bit_color(d, bit), width=200).move_to([x, -1.45, 0])
            digit.bits_role = "digit"
            versions[bit] = digit
        digits.append(versions)
    sums = {}
    if sum:
        for v in dict.fromkeys(values):
            eq, _ = build_equation(place_sum(v, width), theme.text, [], theme.accent, scale=0.7)
            sums[v] = eq
        # a long sum (128 + 64 + ... = 255) shrinks to the row, not the whole row to the sum
        room = max((width - 1) * COLUMN + 1.0, 6.0)
        widest = max(eq.width for eq in sums.values())
        for eq in sums.values():
            eq.scale(min(1.0, room / widest)).move_to([0, -2.55, 0])
    cap = _caption(d, caption)
    row = VGroup(*labels, *bulbs, *tracks, *(v for col in digits for v in col.values()))
    if cap:
        cap.next_to(VGroup(row, *sums.values()), DOWN, buff=0.45)
    layout = VGroup(row, *glows, *sums.values(), *([cap] if cap else []))
    card = _card(d, layout)

    def knob_at(i: int, bit: int):  # noqa: ANN202
        track = tracks[i]
        return track.get_center() + (UP if bit else DOWN) * track.height * 0.25

    for i, knob in enumerate(knobs):
        knob.scale(tracks[i].width / TRACK[0]).move_to(knob_at(i, 0))
    d.play(*[style.light_trace(t, theme, theme.primary, run_time=d.t(0.9)) for t in tracks])
    parts = VGroup(*labels, *bulbs, *knobs)
    _show(d, parts, run_time=0.9)
    d.scene.add(*glows)
    shown_digits: list[Mobject | None] = [None] * width
    state = [0] * width
    current_sum = None
    first = True
    for v in values:
        bits_now = bit_digits(v, width)
        toggles = []
        for i, bit in enumerate(bits_now):
            if bit != state[i] or first:
                toggles.append(knobs[i].animate.move_to(knob_at(i, bit)))
                toggles += _bulb_style(d, bulbs[i], glows[i], labels[i], bit)
        if toggles:
            d.play(*toggles, run_time=0.6)
        changed = [i for i, bit in enumerate(bits_now) if bit != state[i] or first]
        # copies: a value shown again must not reuse the parts that dissolved
        pairs = [(shown_digits[i], digits[i][bits_now[i]].copy()) for i in changed]
        if sum:
            pairs.append((current_sum, sums[v].copy()))
        _swap(d, pairs, run_time=0.7)
        for i, (_, new) in zip(changed, pairs):
            shown_digits[i] = new
        if sum:
            current_sum = pairs[-1][1]
        state, first = bits_now, False
        d.scene.wait(d.t(0.9))
    if current_sum is not None:
        _pulse(d, current_sum, theme.accent)
    shown: list[Mobject] = [card, *tracks, *glows, *bulbs, *labels, *knobs, *shown_digits]
    if current_sum is not None:
        shown.append(current_sum)
    if cap:
        _show(d, cap, run_time=0.7, seed=3)
        shown.append(cap)
    _finish(d, shown, caption)


# -- bits_gate: gate symbol + truth table, row by row -------------------------------------
HALF = 0.8  # half the height of a gate body
WIRE = 1.6  # length of an input or output wire
CELL = (0.95, 0.66)  # truth table column and row pitch


def _and_body(left: float) -> VMobject:
    """D shape: straight back at ``left``, round front; returns the outline as one path."""
    body = VMobject()
    right = left + 1.0
    body.set_points_as_corners([[right, -HALF, 0], [left, -HALF, 0], [left, HALF, 0], [right, HALF, 0]])
    arc = np.array([[right + HALF * np.sin(a), HALF * np.cos(a), 0] for a in np.linspace(0, np.pi, 33)])
    for point in arc[1:]:
        body.add_line_to(point)
    return body


def _or_body(left: float) -> VMobject:
    body = VMobject()
    tip = left + 2.0
    body.start_new_path(np.array([left, -HALF, 0]))
    body.add_quadratic_bezier_curve_to(np.array([left + 0.4, 0, 0]), np.array([left, HALF, 0]))
    body.add_cubic_bezier_curve_to(np.array([left + 0.8, HALF, 0]), np.array([tip - 0.4, 0.5, 0]),
                                   np.array([tip, 0, 0]))
    body.add_cubic_bezier_curve_to(np.array([tip - 0.4, -0.5, 0]), np.array([left + 0.8, -HALF, 0]),
                                   np.array([left, -HALF, 0]))
    return body


def _not_body(left: float) -> tuple[VMobject, Circle, float]:
    """Triangle and bubble starting at ``left``; returns them and the output x."""
    tri = Polygon([left, 0.6, 0], [left, -0.6, 0], [left + 1.2, 0, 0])
    bubble = Circle(radius=0.15).move_to([left + 1.35, 0, 0])
    return tri, bubble, left + 1.5


def _gate_parts(gate: str) -> tuple[list[VMobject], list[tuple[float, float]], float, float | None]:
    """Outline paths, input wire ends (x, y), output x, and the NAND middle wire start x."""
    if gate == "not":
        tri, bubble, out = _not_body(-0.6)
        return [tri, bubble], [(-0.6, 0.0)], out, None
    if gate == "or":
        return [_or_body(-1.0)], [(-0.85, 0.4), (-0.85, -0.4)], 1.0, None
    if gate == "and":
        return [_and_body(-0.9)], [(-0.9, 0.4), (-0.9, -0.4)], 0.9, None
    body = _and_body(-2.4)  # nand: an AND, a short wire, a NOT
    tri, bubble, out = _not_body(0.2)
    return [body, tri, bubble], [(-2.4, 0.4), (-2.4, -0.4)], out, -0.6


def _wire_style(d: Any, wire: Line, bit: int) -> Any:
    theme = d.theme
    return wire.animate.set_stroke(theme.primary if bit else theme.muted, width=6 if bit else 3,
                                   opacity=1.0 if bit else 0.9)


def _badges(d: Any, wire: Line, at: float) -> dict[int, Mobject]:
    """'0' and '1' over ``wire`` at proportion ``at`` (only one is ever shown)."""
    out = {}
    for bit in (0, 1):
        badge = d.text(str(bit), LABEL_SIZE, _bit_color(d, bit), width=200)
        out[bit] = badge.next_to(wire.point_from_proportion(at), UP, buff=0.14)
    return out


@handler("bits_gate")
def bits_gate(d: Any, gate: str, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    names = gate_inputs(gate)
    outline, ends, out_x, middle_x = _gate_parts(gate)
    for path in outline:
        path.set_stroke(theme.text, width=4, opacity=1.0).set_fill(theme.primary, opacity=0.08)
    inputs = [Line([x - WIRE, y, 0], [x, y, 0]) for x, y in ends]
    output = Line([out_x, 0, 0], [out_x + WIRE, 0, 0])
    wires = [*inputs, output]
    middle = Line([middle_x, 0, 0], [0.2, 0, 0]) if middle_x is not None else None
    if middle is not None:
        wires.append(middle)
    for wire in wires:
        wire.set_stroke(theme.muted, width=3, opacity=0.9)
    in_names = [d.text(n, LABEL_SIZE, theme.text, width=200).next_to(w.get_start(), LEFT, buff=0.2)
                for n, w in zip(names, inputs)]
    out_name = d.text("Q", LABEL_SIZE, theme.text, width=200).next_to(output.get_end(), RIGHT, buff=0.2)
    in_badges = [_badges(d, w, 0.35) for w in inputs]
    out_badges = _badges(d, output, 0.5)
    mid_badges = _badges(d, middle, 0.5) if middle is not None else None
    symbol = VGroup(*outline, *wires, *in_names, out_name,
                    *(b for badges in in_badges for b in badges.values()), *out_badges.values(),
                    *(mid_badges.values() if mid_badges else []))

    rows = truth_table(gate)
    columns = [*names, "Q"]
    header = [d.text(c, LABEL_SIZE, theme.accent, width=200).move_to([j * CELL[0], 0, 0])
              for j, c in enumerate(columns)]
    cells: list[list[Mobject]] = []
    for r, (ins, q) in enumerate(rows, start=1):
        row = [d.text(str(b), LABEL_SIZE, theme.text, width=200).move_to([j * CELL[0], -r * CELL[1], 0])
               for j, b in enumerate(ins)]
        out = d.text(str(q), LABEL_SIZE, _bit_color(d, q), width=200)
        out.move_to([len(ins) * CELL[0], -r * CELL[1], 0]).bits_role = "out"
        cells.append([*row, out])
    span = (len(columns) - 1) * CELL[0]
    rule = Line([-0.4, -CELL[1] / 2, 0], [span + 0.4, -CELL[1] / 2, 0])
    split = Line([span - CELL[0] / 2, 0.3, 0], [span - CELL[0] / 2, -(len(rows) + 0.4) * CELL[1], 0])
    for line in (rule, split):
        line.set_stroke(theme.muted if theme.glow else theme.text, width=2, opacity=0.8)
    marker = RoundedRectangle(corner_radius=0.12, width=span + 0.8, height=CELL[1] * 0.92, stroke_width=0)
    marker.set_fill(theme.primary, opacity=0.16).move_to([span / 2, -CELL[1], 0])
    table = VGroup(rule, split, marker, *header, *(c for row in cells for c in row))

    if _wide(d):
        table.next_to(symbol, RIGHT, buff=1.3)
    else:
        table.next_to(symbol, DOWN, buff=0.8)
    cap = _caption(d, caption)
    if cap:
        cap.next_to(VGroup(symbol, table), DOWN, buff=0.5)
    layout = VGroup(symbol, table, *([cap] if cap else []))
    card = _card(d, layout)

    d.play(*[style.light_trace(p, theme, theme.primary, run_time=d.t(1.2)) for p in outline])
    _show(d, VGroup(*wires, *in_names, out_name), run_time=0.8)
    d.play(*[style.light_trace(line, theme, theme.accent, run_time=d.t(0.6)) for line in (rule, split)])
    _show(d, VGroup(*header), run_time=0.6, seed=5)
    shown_in: list[Mobject | None] = [None] * len(inputs)
    shown_out = shown_mid = None
    for r, ((ins, q), row) in enumerate(zip(rows, cells)):
        target = marker.copy().move_to([marker.get_center()[0], row[0].get_center()[1], 0])
        if r == 0:
            marker.move_to(target)
            _show(d, VGroup(marker, *row[:-1]), run_time=0.6, seed=r)
        else:
            entrance = style.materialize(VGroup(*row[:-1]), run_time=d.t(0.6), seed=r)
            d.scene.add(*row[:-1])
            d.play(marker.animate.move_to(target), entrance)
        pairs = [(shown_in[j], in_badges[j][b].copy()) for j, b in enumerate(ins)]
        _swap(d, pairs, also=[_wire_style(d, w, b) for w, b in zip(inputs, ins)])
        shown_in = [new for _, new in pairs]
        if middle is not None:
            both = gate_output("and", ins)
            new = mid_badges[both].copy()
            _swap(d, [(shown_mid, new)], also=[_wire_style(d, middle, both)])
            shown_mid = new
        new = out_badges[q].copy()
        _swap(d, [(shown_out, new), (None, row[-1])], also=[_wire_style(d, output, q)])
        shown_out = new
        d.scene.wait(d.t(0.7))
    shown: list[Mobject] = [card, *outline, *wires, *in_names, out_name, rule, split, marker,
                            *header, *(c for row in cells for c in row), *shown_in, shown_out]
    if shown_mid is not None:
        shown.append(shown_mid)
    if cap:
        _show(d, cap, run_time=0.7, seed=3)
        shown.append(cap)
    _finish(d, shown, caption)


# -- bits_rsa: key generation, encryption, decryption --------------------------------------
LINE_SCALE = 0.62  # ~37 pt: an equation at scale 1 matches a 59 pt Text
LINE_GAP = 0.3


def _math(d: Any, tex: str, color: str, scale: float = LINE_SCALE) -> Mobject:
    eq, _ = build_equation(tex, color, [], d.theme.accent, scale=scale)
    return eq


def _chip(d: Any, tex: str, color: str) -> VGroup:
    """A value on a translucent rounded chip (the chip's stroke is faint, like a card's)."""
    value = _math(d, tex, color)
    chip = RoundedRectangle(corner_radius=0.15, width=value.width + 0.5, height=value.height + 0.4)
    chip.set_stroke(color, width=2, opacity=0.45).set_fill(color, opacity=0.12).move_to(value)
    return VGroup(chip, value)


def _column(mobs: list[Mobject]) -> VGroup:
    return VGroup(*mobs).arrange(DOWN, buff=LINE_GAP, aligned_edge=LEFT)


@handler("bits_rsa")
def bits_rsa(d: Any, step: str, p: int, q: int, e: int, message: int, names: list[str],
             caption: str | None) -> None:
    d.clear_stage()
    if step == "keys":
        _rsa_keys(d, p, q, e, caption)
    else:
        _rsa_exchange(d, step, p, q, e, message, names, caption)


def _rsa_keys(d: Any, p: int, q: int, e: int, caption: str | None) -> None:
    theme = d.theme
    k = rsa_keys(p, q, e)
    lines = _column([_math(d, tex, theme.text) for tex in rsa_key_lines(p, q, e)])
    chips = []
    for label, tex, color in zip(KEY_LABELS, (f"(e, n) = ({e}, {k['n']})", f"(d, n) = ({k['d']}, {k['n']})"),
                                 (theme.primary, theme.accent)):
        chip = _chip(d, tex, color)
        name = d.text(label, LABEL_SIZE, color, width=200)
        chips.append(VGroup(name, chip).arrange(DOWN, buff=0.2))
    keys = VGroup(*chips).arrange(RIGHT, buff=1.0)
    keys.next_to(lines, DOWN, buff=0.6)
    cap = _caption(d, caption)
    if cap:
        cap.next_to(keys, DOWN, buff=0.45)
    layout = VGroup(lines, keys, *([cap] if cap else []))
    card = _card(d, layout)
    for i, line in enumerate(lines):
        _show(d, line, run_time=0.8, seed=i)
        d.scene.wait(d.t(0.6))
    _pulse(d, lines[-1], theme.accent)
    for i, key in enumerate(chips):
        _show(d, key, run_time=0.7, seed=5 + i)
    shown: list[Mobject] = [card, *lines, *chips]
    if cap:
        _show(d, cap, run_time=0.7, seed=3)
        shown.append(cap)
    _finish(d, shown, caption)


def _rsa_exchange(d: Any, step: str, p: int, q: int, e: int, message: int, names: list[str],
                  caption: str | None) -> None:
    theme = d.theme
    k = rsa_keys(p, q, e)
    ex = rsa_exchange(step, p, q, e, message)
    people = [d.text(n, LABEL_SIZE, theme.text, width=200) for n in names]
    given = _chip(d, ex["given"], theme.secondary)
    result = _chip(d, ex["result"], theme.primary if step == "encrypt" else theme.secondary)
    key_tex = f"(e, n) = ({e}, {k['n']})" if step == "encrypt" else f"(d, n) = ({k['d']}, {k['n']})"
    key = _math(d, key_tex, theme.primary if step == "encrypt" else theme.accent, scale=0.55)
    # one row: sender [chip] --key--> [chip] receiver; the arrow is as long as the key needs
    slot = max(given.width, result.width)
    span = max(3.6, key.width + 0.8)
    at_sender, at_receiver = LEFT * (span / 2 + slot / 2), RIGHT * (span / 2 + slot / 2)
    given.move_to(at_sender)  # encrypt: the message; decrypt: the ciphertext, which travels first
    result.move_to(at_receiver)
    people[0].next_to(at_sender + LEFT * slot / 2, LEFT, buff=0.3)
    people[1].next_to(at_receiver + RIGHT * slot / 2, RIGHT, buff=0.3)
    arrow = Arrow(LEFT * span / 2, RIGHT * span / 2, buff=0.15, stroke_width=4,
                  max_tip_length_to_length_ratio=0.08)
    arrow.set_stroke(theme.muted if theme.glow else theme.text, opacity=0.9)
    arrow.tip.set_fill(theme.muted if theme.glow else theme.text, opacity=0.9)
    key.next_to(arrow, UP, buff=0.2)
    travel = _chip(d, ex["result"], theme.primary).move_to(at_sender) if step == "encrypt" else None
    exchange = VGroup(*people, given, result, arrow, key, *([travel] if travel else []))
    work = _column([_math(d, ex["head"], theme.text), *(_math(d, t, theme.text, scale=0.58) for t in ex["lines"])])
    work.next_to(exchange, DOWN, buff=0.6)
    cap = _caption(d, caption)
    if cap:
        cap.next_to(work, DOWN, buff=0.45)
    layout = VGroup(exchange, work, *([cap] if cap else []))
    card = _card(d, layout)
    landing = result.get_center()

    _show(d, VGroup(*people), run_time=0.7)
    d.play(style.light_trace(arrow, theme, theme.accent, run_time=d.t(0.8)))
    _show(d, VGroup(key, given), run_time=0.7, seed=4)
    shown: list[Mobject] = [card, *people, arrow, key]
    if step == "decrypt":  # the ciphertext travels to the receiver before it is opened
        d.play(given.animate(rate_func=style.glide).move_to(landing), run_time=1.0)
    for i, line in enumerate(work):
        _show(d, line, run_time=0.7, seed=i)
        d.scene.wait(d.t(0.4))
    if step == "encrypt":
        travel.next_to(given, RIGHT, buff=0.15)  # leaves from the sender
        _swap(d, [(None, travel)])
        d.play(travel.animate(rate_func=style.glide).move_to(landing), run_time=1.0)
        shown += [given, travel]
        final = travel
    else:
        result.move_to(landing)
        _swap(d, [(given, result)])
        final = result
        shown.append(result)
    _pulse(d, final, theme.accent)
    shown += list(work)
    if cap:
        _show(d, cap, run_time=0.7, seed=3)
        shown.append(cap)
    _finish(d, shown, caption, base=1.0)
