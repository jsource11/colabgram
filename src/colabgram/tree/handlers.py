"""Render handlers of the tree engine (see colabgram.handlers).

Same conventions as the core and fx primitives: clear the stage, compute the whole layout
and its glass card *before* ``materialize`` scatters the parts, grow every branch with the
light pen, and leave ``director.stage`` pointing at everything still on stage. Layout is
in abstract slots scaled to the stage, so it fits landscape, vertical and square frames;
every color comes from the theme.
"""

from __future__ import annotations

from typing import Any

from manim import (
    DOWN,
    RIGHT,
    Circle,
    Line,
    ManimColor,
    Mobject,
    Rectangle,
    ReplacementTransform,
    Restore,
    TransformFromCopy,
    VGroup,
    rate_functions,
)

from .. import style
from ..director import CARD_MARGIN
from ..handlers import handler
from ..mathtext import build_equation, latex_available
from .spec import (
    choice_equations,
    choice_groups,
    choice_outcomes,
    choice_tree,
    factor_tree,
    prime_powers,
    product_terms,
    tree_x,
)


def _palette(theme: Any, count: int) -> list[str]:
    """``count`` distinct colors from the theme roles (mixes once the roles run out)."""

    def mix(a: str, b: str) -> str:
        return ManimColor(a).interpolate(ManimColor(b), 0.5).to_hex()

    colors = [
        theme.accent, theme.primary, theme.secondary,
        mix(theme.primary, theme.accent), mix(theme.secondary, theme.accent),
        mix(theme.primary, theme.secondary),
    ]
    return [colors[i % len(colors)] for i in range(count)]


def _pop(mob: Mobject) -> Restore:
    """Entrance for a marker: it shrinks onto its place from a faded, larger ghost.

    Add ``mob`` to the scene after this call.
    """
    mob.save_state()
    mob.scale(1.6).set_opacity(0)
    return Restore(mob, rate_func=style.snap)


def _branch(start: Any, end: Any, color: str, buff: float) -> Line:
    return Line(start, end, buff=buff, stroke_width=3).set_stroke(color, opacity=0.8)


def _grow(d: Any, branches: list[Line], color: str) -> None:
    """The light pen draws every branch of one level at once."""
    d.play(*[style.light_trace(b, d.theme, color, run_time=d.t(0.8)) for b in branches])


def _show(d: Any, mob: Mobject, run_time: float, seed: int = 7) -> None:
    entrance = style.materialize(mob, run_time=d.t(run_time), seed=seed)
    d.scene.add(mob)
    d.play(entrance)


CAPTION_SIZE = 28
SIDE_GAP = 1.0  # wide stages: between the tree and the column beside it


def _wide(d: Any) -> bool:
    """Landscape stage: room for a column beside the tree (a square one stacks better)."""
    return d.max_w > 1.5 * d.max_h


def _fit_card(d: Any, layout: Mobject) -> None:
    """Fit ``layout`` so its glass card, not just the content, stays in the stage band.

    ``d.fit`` would let the card's margin reach over the title's subtitle.
    """
    room_w, room_h = d.max_w - 2 * CARD_MARGIN, d.max_h - 2 * CARD_MARGIN
    layout.scale(min(1.0, room_w / max(layout.width, 1e-6), room_h / max(layout.height, 1e-6)))
    layout.move_to(d.stage_center)


def _arrange(d: Any, tree: Mobject, rest: list[Mobject], buff: float) -> VGroup:
    """Tree on top of the rest; on wide stages the rest stands in a column beside it."""
    if rest and _wide(d):
        column = VGroup(*rest).arrange(DOWN, buff=buff)
        return VGroup(tree, column).arrange(RIGHT, buff=SIDE_GAP)
    return VGroup(tree, *rest).arrange(DOWN, buff=buff)


def _caption(d: Any, caption: str | None) -> Mobject | None:
    if not caption:
        return None
    return d.text(caption, CAPTION_SIZE, d.theme.muted, width=30 if _wide(d) else 56)


def product_equation(number: int, color: str, accent: str) -> tuple[VGroup, list[Mobject]]:
    """``n = p^k x q x ...`` with each prime power isolated (in reveal order).

    Without LaTeX each piece is set on its own and mathtext drops the space after '=',
    so the pieces after it move right to match the gaps around the times signs.
    """
    terms = product_terms(number)
    tex = f"{number} = " + " \\times ".join(terms)
    eq, found = build_equation(tex, color, terms, accent, scale=1.4)
    if not latex_available() and len(eq) > 2:
        gap = (eq[2].get_left()[0] - eq[1].get_right()[0]) - (eq[1].get_left()[0] - eq[0].get_right()[0])
        if gap > 0:
            VGroup(*eq[1:]).shift(RIGHT * gap)
    return eq, found


def _open_card(d: Any, layout: Mobject) -> VGroup:
    _fit_card(d, layout)
    card = style.glass_card(layout, d.theme, buff=CARD_MARGIN)
    opening = style.unfold(card)
    d.scene.add(card)
    d.play(opening, run_time=0.6)
    return card


def _children(nodes: list[tuple[Any, Any, int]]) -> dict[int, list[int]]:
    kids: dict[int, list[int]] = {}
    for i, (_, parent, _) in enumerate(nodes):
        if parent is not None:
            kids.setdefault(parent, []).append(i)
    return kids


# -- factor tree -------------------------------------------------------------------------
@handler("tree_factor")
def tree_factor(d: Any, number: int, split: str, product: bool, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    nodes = factor_tree(number, split)
    kids = _children(nodes)
    xs = tree_x(nodes)
    powers = prime_powers(number)
    color_of = dict(zip([p for p, _ in powers], _palette(theme, len(powers))))

    labels = [
        d.text(str(value), 40, theme.text if i in kids else color_of[value], width=200)
        for i, (value, _, _) in enumerate(nodes)
    ]
    gap_x = max(1.1, max(lab.width for lab in labels) + 0.45)
    for lab, (_, _, depth), x in zip(labels, nodes, xs):
        lab.move_to([x * gap_x, -depth * 1.25, 0])
    branches = {
        i: _branch(labels[parent].get_center(), labels[i].get_center(), theme.muted, buff=0.4)
        for i, (_, parent, _) in enumerate(nodes)
        if parent is not None
    }
    rings = {}
    for i, (value, _, _) in enumerate(nodes):
        if i not in kids:
            lab = labels[i]
            ring = Circle(radius=max(lab.width, lab.height) / 2 + 0.2, stroke_width=3)
            ring.set_stroke(color_of[value]).set_fill(color_of[value], opacity=0.14).move_to(lab)
            glow = style.halo(ring, color_of[value], layers=3) if theme.glow else VGroup()
            rings[i] = VGroup(glow, ring)
    tree = VGroup(*branches.values(), *rings.values(), *labels)

    parts: list[Mobject] = [tree]
    eq, found = None, []
    if product:
        eq, found = product_equation(number, theme.text, theme.accent)
        if len(found) == len(powers):  # each prime power in its own color
            for part, (p, _) in zip(found, powers):
                part.set_color(color_of[p])
        parts.append(eq)
    cap = _caption(d, caption)
    if cap:
        parts.append(cap)
    layout = _arrange(d, tree, parts[1:], buff=0.6)
    card = _open_card(d, layout)

    _show(d, labels[0], 0.9)
    for i in range(len(nodes)):
        if i not in kids:
            continue
        pair = kids[i]
        _grow(d, [branches[k] for k in pair], theme.primary)
        _show(d, VGroup(*[labels[k] for k in pair]), 0.7, seed=i)
        primes = [rings[k] for k in pair if k in rings]
        if primes:
            pops = [_pop(r) for r in primes]
            d.scene.add(*primes)
            d.play(*pops, run_time=0.5)
        d.scene.wait(d.t(0.3))
    if eq is not None:
        _show(d, eq, 1.1)
        if found:
            d.play(*[part.animate(rate_func=rate_functions.there_and_back).scale(1.18)
                     for part in found], run_time=0.7)
    if cap:
        _show(d, cap, 0.7, seed=3)
    d.stage = VGroup(card, layout)
    d.scene.wait(d.t(1.2))


# -- choice tree -------------------------------------------------------------------------
@handler("tree_choice")
def tree_choice(d: Any, items: list[str], pick: int, combine: bool, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    nodes = choice_tree(items, pick)
    kids = _children(nodes)
    xs = tree_x(nodes)
    outcomes = choice_outcomes(items, pick)
    joiner = "" if all(len(item) == 1 for item in items) else ","
    # leaves along the long side of the stage: root on top (wide), on the left (tall)
    sideways = d.max_h > d.max_w

    root = style.glow_dot(theme.accent, radius=0.08)
    labels = [root] + [d.text(label, 36, theme.text, width=200) for label, _, _ in nodes[1:]]
    ends = [d.text(joiner.join(o), 34, theme.text, width=200) for o in outcomes]
    if sideways:
        slot = max(m.height for m in labels[1:] + ends) + 0.3
        step = max(m.width for m in labels[1:]) + 1.1
    else:
        slot = max(m.width for m in labels[1:] + ends) + 0.35
        step = 1.3
    for lab, (_, _, depth), x in zip(labels, nodes, xs):
        lab.move_to([depth * step, -x * slot, 0] if sideways else [x * slot, -depth * step, 0])
    leaves = [i for i in range(len(nodes)) if i not in kids]
    for end, leaf in zip(ends, leaves):
        end.next_to(labels[leaf], RIGHT if sideways else DOWN, buff=0.45 if sideways else 0.3)
    branches = {
        i: _branch(labels[parent].get_center(), labels[i].get_center(), theme.muted,
                   buff=0.12 if parent == 0 else 0.3)
        for i, (_, parent, _) in enumerate(nodes)
        if parent is not None
    }
    tree = VGroup(*branches.values(), *labels, *ends)

    perm_tex, comb_tex = choice_equations(len(items), pick)
    perm_eq, _ = build_equation(perm_tex, theme.text, [], theme.accent, scale=1.3)
    parts: list[Mobject] = [tree]
    chips, comb_eq, colors, groups, firsts = VGroup(), None, [], [], []
    if combine:
        groups = choice_groups(items, pick)
        colors = _palette(theme, max(groups) + 1)
        firsts = [groups.index(g) for g in range(max(groups) + 1)]
        chips = VGroup(*[
            d.text(joiner.join(sorted(outcomes[i], key=items.index)), 34, colors[g], width=200)
            for g, i in enumerate(firsts)
        ])
        chips.arrange_in_grid(cols=min(len(chips), 4), buff=(0.6, 0.3))
        parts.append(chips)
        comb_eq, _ = build_equation(comb_tex, theme.text, [], theme.accent, scale=1.3)
        holder = Rectangle(width=max(perm_eq.width, comb_eq.width),
                           height=max(perm_eq.height, comb_eq.height))
    else:
        holder = Rectangle(width=perm_eq.width, height=perm_eq.height)
    parts.append(holder)
    cap = _caption(d, caption)
    if cap:
        parts.append(cap)
    layout = _arrange(d, tree, parts[1:], buff=0.55)
    width = holder.width
    card = _open_card(d, layout)
    k = holder.width / width  # the fit scale: equations share the holder's slot
    for eq in (perm_eq, comb_eq):
        if eq is not None:
            eq.scale(k).move_to(holder)

    _show(d, root, 0.6)
    for depth in range(1, pick + 1):
        level = [i for i, (_, _, dep) in enumerate(nodes) if dep == depth]
        _grow(d, [branches[i] for i in level], theme.primary)
        _show(d, VGroup(*[labels[i] for i in level]), 0.8, seed=depth)
    _show(d, VGroup(*ends), 0.9, seed=11)
    _show(d, perm_eq, 0.9, seed=5)
    shown: list[Mobject] = [card, tree, perm_eq]
    d.scene.wait(d.t(0.8))

    if combine:
        d.play(*[end.animate.set_color(colors[g]) for end, g in zip(ends, groups)], run_time=0.7)
        flights, ghosts = [], []
        for i, g in enumerate(groups):
            if firsts[g] == i:
                flights.append(TransformFromCopy(ends[i], chips[g]))
            else:
                ghost = ends[i].copy()
                ghosts.append(ghost)
                d.scene.add(ghost)
                flights.append(ghost.animate(rate_func=style.snap).move_to(chips[g]).set_opacity(0))
        dim = [ends[i].animate.set_opacity(0.35) for i, g in enumerate(groups) if firsts[g] != i]
        d.play(*flights, *dim, run_time=1.2)
        for ghost in ghosts:
            d.scene.remove(*ghost.get_family())
        d.play(ReplacementTransform(perm_eq, comb_eq, rate_func=style.snap), run_time=1.0)
        shown = [card, tree, chips, comb_eq]
    if cap:
        _show(d, cap, 0.7, seed=3)
        shown.append(cap)
    d.stage = VGroup(*shown)
    d.scene.wait(d.t(1.2))
