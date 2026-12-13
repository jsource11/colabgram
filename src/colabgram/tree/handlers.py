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
    LEFT,
    RIGHT,
    UP,
    Arrow,
    Circle,
    Line,
    ManimColor,
    Mobject,
    Rectangle,
    ReplacementTransform,
    Restore,
    RoundedRectangle,
    TransformFromCopy,
    UpdateFromAlphaFunc,
    VGroup,
    rate_functions,
)

from .. import style
from ..director import CARD_MARGIN
from ..handlers import handler
from ..mathtext import build_equation, latex_available
from .spec import (
    avl_steps,
    bst_balances,
    bst_build,
    bst_depths,
    bst_heights,
    bst_inserts,
    bst_search,
    btree_levels,
    btree_scan,
    lsm_read,
    lsm_steps,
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
    d.fit(layout, margin=CARD_MARGIN)  # the card, not just the content, stays in the band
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


# == v0.5.1: binary search trees, AVL, B-trees, LSM-trees ===================================
# Shared rules: the whole layout (in unit slots) and its glass card are computed first; parts
# join one persistent ``tree`` group already on the scene, so a part taken out of it (a
# replaced label, an edge a rotation drops) is never drawn again; labels are swapped between
# plays (the old one dissolves while the new one materializes), never inside a running one.
NODE_R = 0.36  # node circle radius (unit slots)
NODE_FONT = 30
TAG_FONT = 30  # balance factors under the AVL nodes
SAY_FONT = 34  # comparison / status line beside the tree
SLOT, LEVEL = 1.0, 1.25  # horizontal slot per in-order rank, vertical step per depth
CELL_W, CELL_H, CELL_FONT = 0.62, 0.56, 28  # B-tree / LSM key cells


def _named(mob: Mobject, name: str) -> Mobject:
    mob.name = name
    return mob


def _arranged(d: Any, body: Mobject, rest: list[Mobject], caption: str | None,
              beside: bool) -> tuple[VGroup, Mobject | None]:
    """Shrink ``body`` and ``rest`` (never the caption) until the arrangement fits the band."""
    cap = d.text(caption, CAPTION_SIZE, d.theme.muted, width=30 if beside else 56) if caption else None
    tail = [m for m in (*rest, cap) if m is not None]
    room_w, room_h = d.max_w - 2 * CARD_MARGIN, d.max_h - 2 * CARD_MARGIN
    for _ in range(30):
        if beside:
            layout = VGroup(body, VGroup(*tail).arrange(DOWN, buff=0.5)).arrange(RIGHT, buff=SIDE_GAP)
        else:
            layout = VGroup(body, *tail).arrange(DOWN, buff=0.5)
        g = min(1.0, room_w / layout.width, room_h / layout.height)
        if g > 0.9995:
            break
        for part in (body, *rest):
            part.scale(g)
    return layout, cap


def _fit_parts(d: Any, body: Mobject, rest: list[Mobject], caption: str | None) -> tuple[VGroup, Mobject | None]:
    """Arrange ``body`` with ``rest`` and the caption and fit it on a card in the stage band.

    On wide stages ``rest`` and the caption stand beside the body or under it, whichever
    leaves the body larger; elsewhere they stack under it. Only body and rest shrink; the
    caption keeps its readable size. Returns (layout, caption).
    """
    beside = False
    if _wide(d) and (rest or caption):
        width = body.width
        trials = {}
        for option in (True, False):
            copy = body.copy()
            _arranged(d, copy, [m.copy() for m in rest], caption, option)
            trials[option] = copy.width / width
        beside = trials[True] > trials[False]
    layout, cap = _arranged(d, body, rest, caption, beside)
    d.fit(layout, margin=CARD_MARGIN)
    return layout, cap


def _unfold_card(d: Any, layout: Mobject) -> VGroup:
    card = style.glass_card(layout, d.theme, buff=CARD_MARGIN)
    opening = style.unfold(card)
    d.scene.add(card)
    d.play(opening, run_time=0.6)
    return card


def _join(d: Any, group: VGroup, mob: Mobject, run_time: float, seed: int = 7) -> None:
    """Materialize ``mob`` as a member of ``group`` (already on the scene)."""
    entrance = style.materialize(mob, run_time=d.t(run_time), seed=seed)
    group.add(mob)
    d.play(entrance)


def _trace_into(d: Any, group: VGroup, lines: list[Mobject], color: str, run_time: float = 0.7) -> None:
    """The light pen draws ``lines``; afterwards they live in ``group`` (the pen group leaves)."""
    traces = [style.light_trace(line, d.theme, color, run_time=d.t(run_time)) for line in lines]
    d.play(*traces)
    for trace in traces:
        d.scene.remove(trace.mobject)
    group.add(*lines)


class _Label:
    """One line of text in a fixed slot, swapped between plays (old dissolves, new arrives)."""

    def __init__(self, d: Any, slot: Mobject, unit: float, size: int = SAY_FONT) -> None:
        self.d, self.slot, self.unit, self.size = d, slot, unit, size
        self.mob: Mobject | None = None

    def swap(self, value: str, color: str | None = None) -> list:
        """Animations that replace the text; call :meth:`settle` after playing them."""
        d = self.d
        new = d.text(value, self.size, color or d.theme.text, width=200).scale(self.unit)
        new.move_to(self.slot)
        anims = [style.materialize(new, run_time=d.t(0.35), seed=len(value))]
        self.old, self.mob = self.mob, new
        if self.old is not None:
            anims.append(style.dissolve(self.old, run_time=d.t(0.35)))
        d.scene.add(new)
        return anims

    def settle(self) -> None:
        if getattr(self, "old", None) is not None:
            self.d._remove(self.old)
            self.old = None


def _slot_box(d: Any, values: list[str], size: int) -> Rectangle:
    """Invisible slot as large as the widest / tallest of ``values``."""
    texts = [d.text(v, size, width=200) for v in values]
    return Rectangle(width=max(t.width for t in texts), height=max(t.height for t in texts)).set_opacity(0)


def _node_mob(d: Any, value: int, unit: float) -> VGroup:
    theme = d.theme
    ring = Circle(radius=NODE_R, stroke_width=3).set_stroke(theme.primary)
    ring.set_fill(theme.card, opacity=0.95)
    ring.name = "tree_ring"
    label = d.text(str(value), NODE_FONT, theme.text, width=200).move_to(ring)
    return _named(VGroup(ring, label), "tree_node").scale(unit)


def _edge_points(a: Any, b: Any, r: float) -> tuple[Any, Any]:
    import numpy as np

    a, b = np.array(a, dtype=float), np.array(b, dtype=float)
    u = (b - a) / max(float(np.linalg.norm(b - a)), 1e-6)
    return a + u * r, b - u * r


def _edge(d: Any, a: Any, b: Any, r: float) -> Line:
    start, end = _edge_points(a, b, r)
    line = Line(start, end, stroke_width=3).set_stroke(d.theme.muted, opacity=0.8)
    return _named(line, "tree_edge")


class _Placer:
    """Maps (in-order rank, depth) slots to the fitted holder."""

    def __init__(self, holder: Mobject, width0: float, top_pad: float) -> None:
        import numpy as np

        self.unit = holder.width / width0
        corner = holder.get_corner(UP + LEFT)
        self.origin = np.array([corner[0] + NODE_R * self.unit, corner[1] - top_pad * self.unit, 0.0])

    def at(self, rank: float, depth: float) -> Any:
        import numpy as np

        return self.origin + self.unit * np.array([rank * SLOT, -depth * LEVEL, 0.0])


def _tree_holder(count: int, levels: int, extra: float = 0.0) -> tuple[Rectangle, float]:
    width0 = (count - 1) * SLOT + 2 * NODE_R
    holder = Rectangle(width=width0, height=(levels - 1) * LEVEL + 2 * NODE_R + extra).set_opacity(0)
    return holder, width0


def _cursor(d: Any, unit: float) -> VGroup:
    ring = Circle(radius=NODE_R * 1.28, stroke_width=4).set_stroke(d.theme.accent)
    group = VGroup(style.halo(ring, d.theme.accent, layers=3), ring) if d.theme.glow else VGroup(ring)
    return group.scale(unit)


# -- binary search tree -------------------------------------------------------------------------
@handler("tree_bst")
def tree_bst(d: Any, values: list[int], search: int | None, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    inserts = bst_inserts(values)
    root, kids = bst_build(values)
    depths = bst_depths(root, kids)
    rank = {v: i for i, v in enumerate(sorted(values))}
    holder, width0 = _tree_holder(len(values), max(depths.values()) + 1)
    said = [f"{v} {c} {n}" for v, _, path in inserts for n, c in path]
    if search is not None:
        said += [f"{search} {c} {n}" for n, c in bst_search(root, kids, search)] + [f"{search}: null"]
    slot = _slot_box(d, said or ["0"], SAY_FONT)
    layout, cap = _fit_parts(d, holder, [slot], caption)
    place = _Placer(holder, width0, NODE_R)
    unit = place.unit
    card = _unfold_card(d, layout)
    tree = VGroup(VGroup(), VGroup())  # edges, nodes
    d.scene.add(tree)
    edges, nodes = tree
    label = _Label(d, slot, unit)
    cursor = _cursor(d, unit)
    node_of: dict[int, VGroup] = {}

    def pos(v: int) -> Any:
        return place.at(rank[v], depths[v])

    def hop(key: int, node: int, side: str) -> None:
        anims = label.swap(f"{key} {side} {node}")
        if cursor not in d.scene.mobjects:
            cursor.move_to(pos(node))
            anims.append(style.materialize(cursor, run_time=d.t(0.35)))
            d.scene.add(cursor)
        else:
            anims.append(cursor.animate(rate_func=style.snap).move_to(pos(node)))
        d.play(*anims, run_time=0.4)
        label.settle()

    for v, parent, path in inserts:
        for node, side in path:
            hop(v, node, side)
        if parent is not None:
            _trace_into(d, edges, [_edge(d, pos(parent), pos(v), NODE_R * unit)], theme.primary)
        node_of[v] = _node_mob(d, v, unit).move_to(pos(v))
        _join(d, nodes, node_of[v], 0.5, seed=v)
    if search is not None:
        path = bst_search(root, kids, search)
        for node, side in path:
            hop(search, node, side)
        if path[-1][1] == "=":
            d.play(node_of[search][0].animate.set_fill(theme.accent, opacity=0.45), run_time=0.5)
        else:
            d.play(*label.swap(f"{search}: null", theme.muted), run_time=0.5)
            label.settle()
    if cursor in d.scene.mobjects:
        d.play(style.dissolve(cursor, run_time=d.t(0.5)))
        d._remove(cursor)
    _finish(d, [card, tree, *([label.mob] if label.mob is not None else [])], cap)


def _finish(d: Any, parts: list[Mobject], cap: Mobject | None) -> None:
    if cap is not None:
        _show(d, cap, 0.7, seed=3)
        parts.append(cap)
    d.stage = VGroup(*parts)
    d.scene.wait(d.t(1.0))


# -- AVL tree ------------------------------------------------------------------------------------
def _parents(root: int, kids: dict[int, list]) -> dict[int, int | None]:
    out: dict[int, int | None] = {root: None}
    for v, pair in kids.items():
        for c in pair:
            if c is not None:
                out[c] = v
    return out


def _bf(value: int) -> str:
    return f"{value:+d}".replace("-", "−") if value else "0"


@handler("tree_avl")
def tree_avl(d: Any, values: list[int], caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    steps = avl_steps(values)
    snapshots = [s["tree"] for s in steps] + [r[2] for s in steps for r in s["rotations"]]
    deepest = max(max(bst_depths(*snap).values()) for snap in snapshots)
    rank = {v: i for i, v in enumerate(sorted(values))}
    tag_h = d.text("−2", TAG_FONT, width=200).height
    drop = NODE_R + 0.12 + tag_h / 2  # node center to its balance tag center (unit slots)
    holder, width0 = _tree_holder(len(values), deepest + 1, extra=drop + tag_h / 2 - NODE_R)
    heights = {bst_heights(*snap)[snap[0]] for snap in snapshots}
    slot = _slot_box(d, [f"h = {h}" for h in heights], SAY_FONT)
    layout, cap = _fit_parts(d, holder, [slot], caption)
    place = _Placer(holder, width0, NODE_R)
    unit = place.unit
    card = _unfold_card(d, layout)
    tree = VGroup(VGroup(), VGroup(), VGroup())  # edges, nodes, balance tags
    d.scene.add(tree)
    edges, nodes, tags = tree
    status = _Label(d, slot, unit)
    node_of: dict[int, VGroup] = {}
    edge_of: dict[int, Line] = {}
    tag_of: dict[int, Mobject] = {}
    shown: dict[int, str] = {}
    depth: dict[int, int] = {}

    def at(v: int, dep: float) -> Any:
        return place.at(rank[v], dep)

    def tag_at(v: int, dep: float) -> Any:
        return at(v, dep) + DOWN * drop * unit

    def retag(snap: tuple, extra: list | None = None) -> None:
        """Balance factors and height follow the tree; only changed tags are swapped."""
        balance = bst_balances(*snap)
        anims, old = list(extra or []), []
        for v, b in balance.items():
            text = _bf(b)
            color = theme.accent if abs(b) > 1 else theme.muted
            if shown.get(v) == text and abs(b) <= 1:
                continue
            new = d.text(text, TAG_FONT, color, width=200).scale(unit).move_to(tag_at(v, depth[v]))
            anims.append(style.materialize(new, run_time=d.t(0.4), seed=v))
            if v in tag_of:
                anims.append(style.dissolve(tag_of[v], run_time=d.t(0.4)))
                old.append(tag_of[v])
            tag_of[v], shown[v] = new, text
            tags.add(new)
        h = f"h = {bst_heights(*snap)[snap[0]]}"
        if status.mob is None or status.mob.text != h.replace(" ", ""):
            anims += status.swap(h)
        if anims:
            d.play(*anims, run_time=0.5)
        status.settle()
        tags.remove(*old)
        for mob in old:
            d._remove(mob)

    def rotate(before: tuple, after: tuple) -> None:
        old_par, new_par = _parents(*before), _parents(*after)
        d0, d1 = dict(depth), bst_depths(*after)
        gained = {}
        for c, p in new_par.items():
            if p is not None and old_par.get(c) is None:
                line = _edge(d, at(p, d0[p]), at(c, d0[c]), NODE_R * unit).set_stroke(opacity=0)
                gained[c] = line
                edges.add(line)
        lost = [c for c, p in old_par.items() if p is not None and new_par.get(c) is None]
        moving = {**edge_of, **gained}

        def pose(v: int, a: float) -> Any:
            return at(v, d0[v] + (d1[v] - d0[v]) * a)

        def update(_: Mobject, a: float) -> None:
            for v, node in node_of.items():
                node.move_to(pose(v, a))
                tag_of[v].move_to(pose(v, a) + DOWN * drop * unit)
            for c, line in moving.items():
                p0, p1 = old_par.get(c), new_par.get(c)
                if p0 is not None and p1 is not None:
                    start, opacity = pose(p0, a) * (1 - a) + pose(p1, a) * a, 0.8
                elif p0 is not None:
                    start, opacity = pose(p0, a), 0.8 * (1 - a)
                else:
                    start, opacity = pose(p1, a), 0.8 * a
                line.set_points_as_corners(list(_edge_points(start, pose(c, a), NODE_R * unit)))
                line.set_stroke(opacity=opacity)

        d.play(UpdateFromAlphaFunc(tree, update, rate_func=style.glide), run_time=1.3)
        for c in lost:
            edges.remove(edge_of.pop(c))
        edge_of.update(gained)
        depth.update(d1)

    for step in steps:
        v, parent = step["value"], step["parent"]
        depth.update(bst_depths(*step["tree"]))
        if parent is not None:
            edge_of[v] = _edge(d, at(parent, depth[parent]), at(v, depth[v]), NODE_R * unit)
            _trace_into(d, edges, [edge_of[v]], theme.primary, run_time=0.5)
        node_of[v] = _node_mob(d, v, unit).move_to(at(v, depth[v]))
        _join(d, nodes, node_of[v], 0.45, seed=v)
        retag(step["tree"])
        bad = step["unbalanced"]
        if bad is None:
            continue
        ring = node_of[bad][0]
        d.play(ring.animate(rate_func=style.snap).set_stroke(theme.accent, width=6), run_time=0.5)
        d.scene.wait(d.t(0.4))
        snap = step["tree"]
        for _, _, after in step["rotations"]:
            rotate(snap, after)
            snap = after
        retag(snap, [ring.animate.set_stroke(theme.primary, width=3)])
    _finish(d, [card, tree, *([status.mob] if status.mob is not None else [])], cap)


# -- B+-tree with a range scan ------------------------------------------------------------------------
def _key_cells(d: Any, keys: list[int], fill: str | None = None) -> VGroup:
    theme = d.theme
    cells = VGroup()
    for i, key in enumerate(keys):
        box = Rectangle(width=CELL_W, height=CELL_H, stroke_width=2).set_stroke(theme.primary)
        box.set_fill(fill or theme.card, opacity=0.95).move_to(RIGHT * i * CELL_W)
        cells.add(VGroup(box, d.text(str(key), CELL_FONT, theme.text, width=200).move_to(box)))
    return cells


def _frame(d: Any, target: Mobject, color: str, pad: float = 0.08) -> RoundedRectangle:
    box = RoundedRectangle(corner_radius=0.08, width=target.width + 2 * pad, height=target.height + 2 * pad)
    return box.set_stroke(color, width=4).set_fill(color, opacity=0.0).move_to(target)


@handler("tree_btree")
def tree_btree(d: Any, keys: list[int], order: int, scan: list[int] | None, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    levels = btree_levels(keys, order)
    gap, step = 0.5, 1.35
    rows: list[list[VGroup]] = [[] for _ in levels]
    x = 0.0
    for keys_, _ in levels[-1]:
        node = _named(_key_cells(d, keys_), "tree_node")
        node.move_to([x + node.width / 2, 0, 0])
        x += node.width + gap
        rows[-1].append(node)
    for li in range(len(levels) - 2, -1, -1):
        for keys_, children in levels[li]:
            node = _named(_key_cells(d, keys_), "tree_node")
            below = rows[li + 1]
            mid = (below[children[0]].get_left()[0] + below[children[-1]].get_right()[0]) / 2
            node.move_to([mid, (len(levels) - 1 - li) * step, 0])
            rows[li].append(node)
    links = [
        _named(Arrow(a.get_right(), b.get_left(), buff=0.05, stroke_width=3, max_tip_length_to_length_ratio=0.35,
                     tip_length=0.14).set_color(theme.muted), "tree_link")
        for a, b in zip(rows[-1], rows[-1][1:])
    ]
    level_edges: list[list[Line]] = []
    for li in range(len(levels) - 1):
        lines = []
        for ni, (_, children) in enumerate(levels[li]):
            parent = rows[li][ni]
            for j, c in enumerate(children):
                start = [parent.get_left()[0] + j * CELL_W, parent.get_bottom()[1], 0]
                line = Line(start, rows[li + 1][c].get_top(), stroke_width=2.5)
                lines.append(_named(line.set_stroke(theme.muted, opacity=0.8), "tree_edge"))
        level_edges.append(lines)
    body = VGroup(*[n for row in rows for n in row], *links, *[e for lines in level_edges for e in lines])
    label = d.text(f"{scan[0]} ≤ k ≤ {scan[1]}", SAY_FONT, theme.accent, width=200) if scan else None
    layout, cap = _fit_parts(d, body, [label] if label else [], caption)
    card = _unfold_card(d, layout)
    tree = VGroup()
    d.scene.add(tree)
    for li, row in enumerate(rows):
        _join(d, tree, VGroup(*row), 0.7, seed=li)
        if li < len(level_edges):
            _trace_into(d, tree, level_edges[li], theme.primary)
    if links:
        _trace_into(d, tree, links, theme.secondary, run_time=0.6)
    parts: list[Mobject] = [card, tree]
    if scan:
        _show(d, label, 0.6, seed=4)
        parts.append(label)
        path, hits, stop = btree_scan(levels, *scan)
        cursor = _frame(d, rows[0][path[0]], theme.accent)
        entrance = style.materialize(cursor, run_time=d.t(0.4))
        d.scene.add(cursor)
        d.play(entrance)
        for li in range(1, len(path)):
            d.play(cursor.animate(rate_func=style.snap).become(_frame(d, rows[li][path[li]], theme.accent)),
                   run_time=0.5)
        for leaf, pos in hits:
            cell = rows[-1][leaf][pos]
            d.play(cursor.animate(rate_func=style.snap).become(_frame(d, cell, theme.accent, pad=0.04)),
                   cell[0].animate.set_fill(theme.accent, opacity=0.45), run_time=0.4)
        if stop is not None:
            d.play(cursor.animate(rate_func=style.snap).become(
                _frame(d, rows[-1][stop[0]][stop[1]], theme.muted, pad=0.04)), run_time=0.4)
        d.play(style.dissolve(cursor, run_time=d.t(0.5)))
        d._remove(cursor)
    _finish(d, parts, cap)


# -- LSM-tree --------------------------------------------------------------------------------------
@handler("tree_lsm")
def tree_lsm(d: Any, writes: list[int], memtable: int, read: int | None, caption: str | None) -> None:
    import numpy as np

    d.clear_stage()
    theme = d.theme
    events = lsm_steps(writes, memtable)
    names = [d.text(n, CELL_FONT, theme.muted, width=200) for n in ("memtable", "L0", "L1")]
    right = max(n.width for n in names)
    x0, run_w = right + 0.4, memtable * CELL_W + 0.5
    ys = {"in": 1.1, "mem": 0.0, "L0": -1.3, "L1": -2.6}
    for n, row in zip(names, ("mem", "L0", "L1")):
        n.move_to([right - n.width / 2, ys[row], 0])
    longest = max(len(state[2]) for _, _, state in events)
    width0 = x0 + max(longest * CELL_W, 2 * run_w - 0.5) + 0.1
    top, bottom = ys["in"] + CELL_H / 2 + 0.1, ys["L1"] - CELL_H / 2 - 0.1
    holder = Rectangle(width=width0, height=top - bottom).set_opacity(0)
    holder.move_to([width0 / 2, (top + bottom) / 2, 0])
    c0 = holder.get_center().copy()
    mem_frame = _frame(d, Rectangle(width=memtable * CELL_W, height=CELL_H).move_to(
        [x0 + memtable * CELL_W / 2, ys["mem"], 0]), theme.secondary, pad=0.06).set_stroke(width=3)
    body = VGroup(holder, *names, mem_frame)
    layout, cap = _fit_parts(d, body, [], caption)
    card = _unfold_card(d, layout)
    unit = holder.width / width0

    def where(p: Any) -> Any:
        return holder.get_center() + unit * (np.array(p, dtype=float) - c0)

    def slot(row: str, i: int, run: int = 0) -> Any:
        return where([x0 + run * run_w + (i + 0.5) * CELL_W, ys[row], 0])

    def run_box(row: str, count: int, run: int = 0) -> RoundedRectangle:
        inner = Rectangle(width=count * CELL_W * unit, height=CELL_H * unit)
        inner.move_to(where([x0 + run * run_w + count * CELL_W / 2, ys[row], 0]))
        return _frame(d, inner, theme.primary, pad=0.06 * unit).set_stroke(width=3)

    lsm = VGroup()
    d.scene.add(lsm)
    _join(d, lsm, VGroup(*names, mem_frame), 0.7)
    chip_of: dict[int, VGroup] = {}
    l0_frames: list[Mobject] = []
    l1_frame: list[Mobject] = []

    def targets(state: tuple) -> dict[int, Any]:
        mem, l0, l1 = state
        out = {k: slot("mem", i) for i, k in enumerate(mem)}
        for r, run in enumerate(l0):
            out.update({k: slot("L0", i, r) for i, k in enumerate(run)})
        out.update({k: slot("L1", i) for i, k in enumerate(l1)})
        return out

    def settle(state: tuple, extra: list) -> None:
        moves = [chip_of[k].animate(rate_func=style.snap).move_to(p) for k, p in targets(state).items()
                 if np.linalg.norm(chip_of[k].get_center() - p) > 1e-3]
        d.play(*moves, *extra, run_time=0.6)

    for kind, key, state in events:
        if kind == "put":
            chip = _named(_key_cells(d, [key])[0], "tree_node").scale(unit)
            chip.move_to(where([x0 + memtable * CELL_W / 2, ys["in"], 0]))
            chip_of[key] = chip
            _join(d, lsm, chip, 0.35, seed=key)
            settle(state, [])
        elif kind == "flush":
            run = len(state[1]) - 1
            frame = run_box("L0", memtable, run)
            l0_frames.append(frame)
            entrance = style.materialize(frame, run_time=d.t(0.6))
            lsm.add(frame)
            settle(state, [entrance])
        else:  # compact: every L0 run merges into the sorted L1 run
            frame = run_box("L1", len(state[2]))
            extra = [style.dissolve(f, run_time=d.t(0.6)) for f in l0_frames]
            if l1_frame:
                extra.append(l1_frame[0].animate.become(frame))
            else:
                extra.append(style.materialize(frame, run_time=d.t(0.6)))
                l1_frame.append(frame)
                lsm.add(frame)
            settle(state, extra)
            lsm.remove(*l0_frames)
            for f in l0_frames:
                d._remove(f)
            l0_frames.clear()
    parts: list[Mobject] = [card, lsm]
    if read is not None:
        final = events[-1][2]
        query = d.text(f"{read}?", SAY_FONT, theme.accent, width=200).scale(unit)
        query.move_to(where([x0 + memtable * CELL_W / 2, ys["in"], 0]))
        _join(d, lsm, query, 0.4)
        frames = {("mem", 0): mem_frame, **{("L0", r): f for r, f in enumerate(l0_frames)}}
        if l1_frame:
            frames[("L1", 0)] = l1_frame[0]
        cursor = None
        for level, idx, found in lsm_read(final, read):
            target = _frame(d, frames[(level, idx)], theme.accent, pad=0.06 * unit)
            if cursor is None:
                cursor = target
                entrance = style.materialize(cursor, run_time=d.t(0.4))
                d.scene.add(cursor)
                d.play(entrance)
            else:
                d.play(cursor.animate(rate_func=style.snap).become(target), run_time=0.5)
            if found:
                d.play(chip_of[read][0].animate.set_fill(theme.accent, opacity=0.5), run_time=0.5)
        if not any(found for _, _, found in lsm_read(final, read)):
            d.play(cursor.animate.set_stroke(theme.muted), query.animate.set_color(theme.muted), run_time=0.5)
        d.play(style.dissolve(cursor, run_time=d.t(0.5)))
        d._remove(cursor)
    _finish(d, parts, cap)
