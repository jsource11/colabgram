"""Render handlers of the graph engine (see colabgram.handlers).

Same conventions as the other engines: clear the stage, build the whole layout (every
part that will ever show, plus invisible slots for the parts that move) and fit it with
its glass card *before* anything materializes; edges are drawn by the light pen, values
change by dissolving the old text while the new one materializes (nothing replaced stays
drawn), and ``director.stage`` ends pointing at everything still on stage. Layout is in
abstract units scaled to the Director band, so it fits landscape, vertical and square
frames; every color comes from the theme.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from manim import (
    DOWN,
    LEFT,
    RIGHT,
    UP,
    Arc,
    ArcBetweenPoints,
    Circle,
    DashedLine,
    Line,
    ManimColor,
    Mobject,
    Polygon,
    Rectangle,
    Restore,
    RoundedRectangle,
    Square,
    VGroup,
    VMobject,
    there_and_back,
)

from .. import style
from ..director import CARD_MARGIN
from ..handlers import handler
from ..mathtext import build_equation
from .spec import (
    _goal,
    astar,
    bfs_explored,
    bfs_steps,
    dfs_steps,
    dijkstra_steps,
    git_history,
    graph_layers,
    graph_nodes,
    parse_edge,
    parse_position,
    ring_after,
    ring_assign,
    ring_loads,
)

NODE_SIZE = 30  # node names
LABEL_SIZE = 26  # weights, chips, panel headings, values
CAPTION_SIZE = 30
LAYER_GAP, SLOT_GAP = 2.1, 1.35  # graph layout: between layers / inside a layer
CHIP_GAP = 0.12
CLEAR = 0.12  # room kept between a label and what it must not touch


# -- shared helpers ------------------------------------------------------------------------
def _wide(d: Any) -> bool:
    """Landscape stage: panels stand beside the drawing (else below it)."""
    return d.max_w > 1.5 * d.max_h


def _palette(theme: Any, count: int) -> list[str]:
    def mix(a: str, b: str) -> str:
        return ManimColor(a).interpolate(ManimColor(b), 0.5).to_hex()

    colors = [
        theme.primary, theme.secondary, theme.accent,
        mix(theme.primary, theme.accent), mix(theme.secondary, theme.accent),
    ]
    return [colors[i % len(colors)] for i in range(count)]


def _text(d: Any, value: str, size: int = LABEL_SIZE, color: str | None = None) -> Mobject:
    return d.text(value, size, color or d.theme.text, width=200)


def _chip(d: Any, value: str, color: str, min_w: float = 0.6) -> VGroup:
    """A rounded tag with a label; the box is named ``graph_chip`` (layout tests)."""
    label = _text(d, value)
    box = RoundedRectangle(corner_radius=0.1, width=max(min_w, label.width + 0.3),
                           height=label.height + 0.22)
    box.set_stroke(color, width=2, opacity=0.9).set_fill(color, opacity=0.18)
    box.name = "graph_chip"
    return VGroup(box, label.move_to(box))


def _slot(width: float, height: float) -> Rectangle:
    """Invisible place holder: reserves room in the layout and marks a position."""
    return Rectangle(width=width, height=height).set_stroke(opacity=0).set_fill(opacity=0)


def _caption(d: Any, caption: str | None, beside: bool = False) -> Mobject | None:
    if not caption:
        return None
    return d.text(caption, CAPTION_SIZE, d.theme.muted, width=30 if beside else 56)


def _arrange(d: Any, main: Mobject, side: list[Mobject], cap: Mobject | None) -> VGroup:
    """Main drawing with its panels beside (wide stages) or below; the caption under all."""
    parts: list[Mobject] = [main]
    if side:
        column = VGroup(*side).arrange(DOWN, buff=0.45, aligned_edge=LEFT)
        parts = [VGroup(main, column).arrange(RIGHT if _wide(d) else DOWN, buff=0.8)]
    if cap is not None:
        parts.append(cap)
    return VGroup(*parts).arrange(DOWN, buff=0.5)


def _open(d: Any, layout: Mobject) -> VGroup:
    d.fit(layout, card=True, margin=CARD_MARGIN)  # the card, not just the content, stays in the band
    card = style.glass_card(layout, d.theme, buff=CARD_MARGIN)
    opening = style.unfold(card)
    d.scene.add(card)
    d.play(opening, run_time=0.6)
    return card


def _show(d: Any, *mobs: Mobject, run_time: float = 0.8, seed: int = 7) -> list:
    """Materialize animations (the parts are added to the scene)."""
    anims = []
    for i, mob in enumerate(mobs):
        anims.append(style.materialize(mob, run_time=d.t(run_time), seed=seed + i))
        d.scene.add(mob)
    return anims


def _gone(d: Any, *mobs: Mobject) -> None:
    for mob in mobs:
        d.scene.remove(*mob.get_family())


def _pop(mob: Mobject) -> Restore:
    """Entrance for a marker: it shrinks onto its place from a faded, larger ghost."""
    mob.save_state()
    mob.scale(1.6).set_opacity(0)
    return Restore(mob, rate_func=style.snap)


def _panel(d: Any, heading: str, slots: list[Mobject], cols: int | None = None) -> VGroup:
    """A muted heading over a row (``cols``), grid or column (cols=1) of slots."""
    head = _text(d, heading, LABEL_SIZE, d.theme.muted)
    group = VGroup(*slots)
    if cols == 1:
        group.arrange(DOWN, buff=CHIP_GAP)
    else:
        group.arrange_in_grid(cols=cols or len(slots), buff=CHIP_GAP)
    return VGroup(head, group).arrange(DOWN, buff=0.22, aligned_edge=LEFT)


def _box(m: Mobject, pad: float = 0.0) -> tuple[float, float, float, float]:
    return (m.get_left()[0] - pad, m.get_bottom()[1] - pad,
            m.get_right()[0] + pad, m.get_top()[1] + pad)


def _hit(a: tuple, b: tuple) -> bool:
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


def _samples(path: VMobject, n: int = 60) -> np.ndarray:
    return np.array([path.point_from_proportion(a) for a in np.linspace(0, 1, n)])


def _seg_dist(c: np.ndarray, a: np.ndarray, b: np.ndarray) -> float:
    ab = b - a
    t = float(np.clip(np.dot(c - a, ab) / max(np.dot(ab, ab), 1e-9), 0.0, 1.0))
    return float(np.linalg.norm(c - (a + t * ab)))


def _trim(full: VMobject, r0: float, r1: float) -> VMobject:
    """``full`` without its first ``r0`` and last ``r1`` units (the node circles)."""
    length = max(full.get_arc_length(), 1e-6)
    path = VMobject()
    path.pointwise_become_partial(full, min(r0 / length, 0.45), max(1 - r1 / length, 0.55))
    return path


def _tip(path: VMobject, color: str) -> Polygon:
    end = path.get_end()
    back = path.point_from_proportion(0.97)
    u = (end - back) / max(np.linalg.norm(end - back), 1e-6)
    w = np.array([-u[1], u[0], 0.0])
    tip = Polygon(end + u * 0.18, end - u * 0.06 + w * 0.12, end - u * 0.06 - w * 0.12)
    return tip.set_stroke(width=0).set_fill(color, opacity=0.95)


# -- node/edge drawing ----------------------------------------------------------------------------
class _Drawing:
    """Nodes, edges, arrow tips and weight labels of a laid-out graph (pre-fit units)."""

    def __init__(self, d: Any, nodes: list[str], edges: list[str], directed: bool,
                 start: str | None) -> None:
        theme = d.theme
        layers = graph_layers(nodes, edges, start)
        labels = {n: _text(d, n, NODE_SIZE) for n in nodes}
        self.r = r = max(0.36, max(m.width for m in labels.values()) / 2 + 0.16)
        wide = _wide(d)
        centers: dict[str, np.ndarray] = {}
        weighted = any(parse_edge(e)[2] is not None for e in edges)
        gap = max(SLOT_GAP, 2 * r + 0.65) if not wide or weighted else max(1.2, 2 * r + 0.48)
        for li, layer in enumerate(layers):
            for k, n in enumerate(layer):
                off = (k - (len(layer) - 1) / 2) * gap
                centers[n] = np.array([li * LAYER_GAP, -off, 0.0] if wide else [off, -li * 1.75, 0.0])
        self.nodes: dict[str, VGroup] = {}
        self.circles: dict[str, Circle] = {}
        for n in nodes:
            circle = Circle(radius=r, stroke_width=3).set_stroke(theme.muted, opacity=1)
            circle.set_fill(theme.card, opacity=0.9).move_to(centers[n])
            circle.name = "graph_node"
            self.circles[n] = circle
            self.nodes[n] = VGroup(circle, labels[n].move_to(centers[n]))
        self.paths: dict[tuple[str, str], VMobject] = {}
        self.tips: dict[tuple[str, str], Polygon] = {}
        self.weights: dict[tuple[str, str], Mobject] = {}
        self.directed = directed
        parsed = [parse_edge(e) for e in edges]
        for u, v, _ in parsed:
            path = self._route(centers, u, v, directed)
            path.set_stroke(theme.muted, width=3, opacity=0.9)
            path.name = "graph_edge"
            self.paths[(u, v)] = path
            if directed:
                self.tips[(u, v)] = _tip(path, theme.muted)
        self._place_weights(d, parsed)
        self.group = VGroup(*self.paths.values(), *self.tips.values(), *self.nodes.values(),
                            *self.weights.values())

    def _route(self, centers: dict, u: str, v: str, directed: bool) -> VMobject:
        p, q, r = centers[u], centers[v], self.r
        others = [c for n, c in centers.items() if n not in (u, v)]

        def clear(points: np.ndarray) -> bool:
            return all(min(np.linalg.norm(points - c, axis=1)) > r + 0.18 for c in others)

        full: VMobject = Line(p, q)
        if not all(_seg_dist(c, p, q) > r + 0.18 for c in others):
            for angle in (0.7, -0.7, 1.2, -1.2):
                arc = ArcBetweenPoints(p, q, angle=angle)
                if clear(_samples(arc, 40)):
                    full = arc
                    break
        return _trim(full, r, r + (0.14 if directed else 0.0))

    def edge(self, u: str, v: str) -> tuple[VMobject, Polygon | None]:
        key = (u, v) if (u, v) in self.paths else (v, u)
        return self.paths[key], self.tips.get(key)

    def _place_weights(self, d: Any, parsed: list) -> None:
        circles = [_box(c, CLEAR) for c in self.circles.values()]
        samples = [_samples(p) for p in self.paths.values()]
        placed: list[tuple] = []
        for u, v, w in parsed:
            if w is None:
                continue
            label = _text(d, str(w))
            path = self.paths[(u, v)]
            best = None
            for t in (0.5, 0.4, 0.6, 0.3, 0.7):
                a, b = path.point_from_proportion(max(t - 0.02, 0)), path.point_from_proportion(t + 0.02)
                tangent = (b - a) / max(np.linalg.norm(b - a), 1e-6)
                normal = np.array([-tangent[1], tangent[0], 0.0])
                off = CLEAR + 0.04 + (label.width * abs(normal[0]) + label.height * abs(normal[1])) / 2
                for sign in (1, -1):
                    label.move_to(path.point_from_proportion(t) + sign * normal * off)
                    box = _box(label, 0.04)
                    if any(_hit(box, c) for c in circles) or any(_hit(box, o) for o in placed):
                        continue
                    if any(((s[:, 0] > box[0]) & (s[:, 0] < box[2]) & (s[:, 1] > box[1])
                            & (s[:, 1] < box[3])).any() for s in samples):
                        continue
                    best = label.get_center().copy()
                    break
                if best is not None:
                    break
            if best is None:  # crowded: the plain spot above the middle
                best = path.point_from_proportion(0.5) + UP * 0.3
            label.move_to(best)
            placed.append(_box(label, 0.04))
            self.weights[(u, v)] = label

    def reveal(self, d: Any) -> list[Mobject]:
        """Nodes materialize, the light pen draws the edges, tips and weights appear."""
        d.play(*_show(d, VGroup(*self.nodes.values()), run_time=0.9))
        paths = list(self.paths.values())
        if paths:
            d.play(*[style.light_trace(p, d.theme, d.theme.primary, run_time=d.t(1.0)) for p in paths])
        extras = [*self.tips.values(), *self.weights.values()]
        if extras:
            d.play(*_show(d, VGroup(*extras), run_time=0.6, seed=3))
        return [*paths, *extras, *self.nodes.values()]

    def color_edge(self, u: str, v: str, color: str, width: float = 5) -> list:
        path, tip = self.edge(u, v)
        anims = [path.animate.set_stroke(color, width=width, opacity=1)]
        if tip is not None:
            anims.append(tip.animate.set_fill(color, opacity=1))
        return anims


def _marker(d: Any, r: float) -> VGroup:
    ring = Circle(radius=r + 0.1, stroke_width=4).set_stroke(d.theme.accent).set_fill(opacity=0)
    return VGroup(style.halo(ring, d.theme.accent, layers=3), ring) if d.theme.glow else VGroup(ring)


def _finish(d: Any, card: Mobject, live: list[Mobject], cap: Mobject | None) -> None:
    if cap is not None:
        d.play(*_show(d, cap, run_time=0.7, seed=3))
        live.append(cap)
    d.stage = VGroup(card, *live)
    d.scene.wait(d.t(1.2))


# -- graph ------------------------------------------------------------------------------------------
@handler("graph")
def graph(d: Any, edges: list[str], nodes: list[str] | None, directed: bool,
          caption: str | None) -> None:
    d.clear_stage()
    drawing = _Drawing(d, graph_nodes(nodes, edges), edges, directed, None)
    cap = _caption(d, caption)
    card = _open(d, _arrange(d, drawing.group, [], cap))
    live = drawing.reveal(d)
    _finish(d, card, live, cap)


# -- BFS / DFS ----------------------------------------------------------------------------------
@handler("graph_traversal")
def graph_traversal(d: Any, edges: list[str], nodes: list[str] | None, start: str | None,
                    mode: str, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    names = graph_nodes(nodes, edges)
    start = start or names[0]
    drawing = _Drawing(d, names, edges, False, start)
    bfs = mode == "bfs"
    steps = bfs_steps(names, edges, start) if bfs else dfs_steps(names, edges, start)
    order = [s["visit"] for s in steps] if bfs else [s["node"] for s in steps if s["kind"] == "visit"]
    chips = {n: _chip(d, n, theme.primary) for n in order}
    size = max(1, max(len(s["queue"] if bfs else s["stack"]) for s in steps), 1 if bfs else 0)
    slot_w = max(c.width for c in chips.values())
    slot_h = max(c.height for c in chips.values())
    held = [_slot(slot_w, slot_h) for _ in range(size)]
    held_panel = _panel(d, "cola" if bfs else "pila", held, cols=min(size, 5) if bfs else 1)
    done = [_slot(slot_w, slot_h) for _ in order]
    marks = {n: _chip(d, n, theme.secondary) for n in order}
    order_panel = _panel(d, "orden", done, cols=min(len(order), 5 if bfs else 4))
    for k, n in enumerate(order):
        marks[n].move_to(done[k])
        chips[n].move_to(held[0])
    cap = _caption(d, caption)
    held_side = VGroup(held_panel, *chips.values())
    order_side = VGroup(order_panel, *marks.values())
    if not bfs and _wide(d):  # the tall stack stands beside the visit order
        side = [VGroup(held_side, order_side).arrange(RIGHT, buff=0.6, aligned_edge=UP)]
    else:
        side = [held_side, order_side]
    card = _open(d, _arrange(d, drawing.group, side, cap))
    live = drawing.reveal(d)
    d.play(*_show(d, held_panel[0], order_panel[0], run_time=0.6))
    live += [held_panel[0], order_panel[0]]
    marker = _marker(d, drawing.r)
    shown: list[str] = []  # nodes with a chip in the queue / stack, in order

    def slot_of(i: int) -> Mobject:  # stack: bottom slot holds the first push
        return held[i] if bfs else held[size - 1 - i]

    def visit(n: str) -> list:
        anims = [drawing.circles[n].animate.set_fill(theme.primary, opacity=0.4)]
        marks[n].move_to(done[order.index(n)])
        anims += _show(d, marks[n], run_time=0.6, seed=order.index(n))
        live.append(marks[n])
        if marker in d.scene.mobjects:
            anims.append(marker.animate.move_to(drawing.circles[n]))
        else:
            marker.move_to(drawing.circles[n])
            anims.append(_pop(marker))
            d.scene.add(marker)
        return anims

    def push(n: str) -> list:
        shown.append(n)
        chips[n].move_to(slot_of(len(shown) - 1))
        live.append(chips[n])
        return _show(d, chips[n], run_time=0.6, seed=len(shown))

    def leave(n: str) -> list:
        shown.remove(n)
        live.remove(chips[n])
        anims = [style.dissolve(chips[n], run_time=d.t(0.6))]
        anims += [chips[m].animate.move_to(slot_of(i)) for i, m in enumerate(shown)]
        return anims

    d.begin_steps()
    if bfs:
        d.play(drawing.circles[start].animate.set_stroke(theme.primary), *push(start), run_time=0.6)
        for step in steps:
            u = step["visit"]
            d.play(*leave(u), *visit(u), run_time=0.7)
            _gone(d, chips[u])
            if step["added"]:
                anims = []
                for v in step["added"]:
                    anims += drawing.color_edge(u, v, theme.primary)
                    anims.append(drawing.circles[v].animate.set_stroke(theme.primary))
                    anims += push(v)
                d.play(*anims, run_time=0.7)
            d.step_pause(0.2)
    else:
        for step in steps:
            n = step["node"]
            if step["kind"] == "visit":
                anims = visit(n) + push(n)
                if step["parent"]:
                    anims += drawing.color_edge(step["parent"], n, theme.primary)
                anims.append(drawing.circles[n].animate.set_stroke(theme.primary))
                d.play(*anims, run_time=0.7)
            else:
                anims = leave(n) + [drawing.circles[n].animate.set_stroke(theme.secondary)]
                if step["stack"]:
                    anims.append(marker.animate.move_to(drawing.circles[step["stack"][-1]]))
                d.play(*anims, run_time=0.6)
                _gone(d, chips[n])
            d.step_pause(0.15)
    d.play(style.dissolve(marker), run_time=0.5)
    _gone(d, marker)
    _finish(d, card, live, cap)


# -- Dijkstra -------------------------------------------------------------------------------------
@handler("graph_dijkstra")
def graph_dijkstra(d: Any, edges: list[str], nodes: list[str] | None, start: str | None,
                   directed: bool, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    names = graph_nodes(nodes, edges)
    start = start or names[0]
    drawing = _Drawing(d, names, edges, directed, start)
    steps, parent = dijkstra_steps(names, edges, start, directed)

    # distance table: one row per node, its values (∞, then every improvement) share a slot
    values: dict[str, list[Mobject]] = {n: [_text(d, "0" if n == start else "∞")] for n in names}
    for step in steps:
        for v, _, cand, better in step["relax"]:
            if better:
                values[v].append(_text(d, str(cand), color=theme.accent))
    val_w = max(m.width for vs in values.values() for m in vs) + 0.1
    rows, cells = [], {}
    for n in names:
        cells[n] = _slot(val_w, 0.36)
        rows.append(VGroup(_text(d, n, color=theme.muted), cells[n]).arrange(RIGHT, buff=0.3))
    table = VGroup(_text(d, "distancia", color=theme.muted),
                   VGroup(*rows).arrange(DOWN, buff=0.1, aligned_edge=LEFT))
    table.arrange(DOWN, buff=0.22, aligned_edge=LEFT)
    for n in names:
        for m in values[n]:
            m.move_to(cells[n]).align_to(cells[n], LEFT)

    # min-heap: one chip per (node, distance) entry, slots with the minimum on top
    entries = {(start, 0): None}
    for step in steps:
        for dist, n in step["heap"]:
            entries[(n, dist)] = None
    hchips = {e: _chip(d, f"{e[0]} {e[1]}", theme.secondary) for e in entries}
    size = max(len(s["heap"]) for s in steps) or 1
    hslots = [_slot(max(c.width for c in hchips.values()), max(c.height for c in hchips.values()))
              for _ in range(size)]
    heap = _panel(d, "min-heap", hslots, cols=1)
    for c in hchips.values():
        c.move_to(hslots[0])
    cap = _caption(d, caption)
    every = [m for vs in values.values() for m in vs]
    side = VGroup(VGroup(table, *every), VGroup(heap, *hchips.values()))
    side.arrange(RIGHT, buff=0.6, aligned_edge=UP)
    card = _open(d, _arrange(d, drawing.group, [side], cap))
    live = drawing.reveal(d)
    first = [values[n][0] for n in names]
    d.play(*_show(d, table[0], heap[0], VGroup(*[row[0] for row in rows]), *first,
                  run_time=0.8))
    live += [table[0], heap[0], *[row[0] for row in rows], *first]
    current = {n: values[n][0] for n in names}
    shown = {n: 0 for n in names}
    heaped: list[tuple[str, int]] = [(start, 0)]
    d.play(*_show(d, hchips[(start, 0)]), run_time=0.6)
    live.append(hchips[(start, 0)])
    marker = _marker(d, drawing.r)

    d.begin_steps()
    for k, step in enumerate(steps):
        u = step["pop"]
        top = (u, step["dist"])
        heaped.remove(top)
        live.remove(hchips[top])
        anims = [style.dissolve(hchips[top], run_time=d.t(0.6)),
                 drawing.circles[u].animate.set_fill(theme.secondary, opacity=0.45).set_stroke(theme.secondary)]
        if k == 0:
            marker.move_to(drawing.circles[u])
            anims.append(_pop(marker))
            d.scene.add(marker)
        else:
            anims.append(marker.animate.move_to(drawing.circles[u]))
        d.play(*anims, run_time=0.7)
        _gone(d, hchips[top])
        flashes, anims, old = [], [], []
        for v, _, cand, better in step["relax"]:
            path, _ = drawing.edge(u, v)
            flash = path.copy().set_stroke(theme.accent, width=6, opacity=1)
            flashes.append(flash)
            anims.append(style.light_trace(flash, theme, theme.accent, run_time=d.t(0.8)))
            if better:
                shown[v] += 1
                new = values[v][shown[v]]
                old.append(current[v])
                live.remove(current[v])
                anims.append(style.dissolve(current[v], run_time=d.t(0.6)))
                anims += _show(d, new, run_time=0.6, seed=shown[v])
                current[v] = new
                live.append(new)
        if anims:
            d.play(*anims, run_time=0.9)
            _gone(d, *flashes, *old)
        # the heap after the step: stale entries leave, the rest settle in order
        after = [(n, dist) for dist, n in step["heap"]]
        anims = []
        for e in [e for e in heaped if e not in after]:
            heaped.remove(e)
            live.remove(hchips[e])
            anims.append(style.dissolve(hchips[e], run_time=d.t(0.5)))
            old.append(hchips[e])
        for i, e in enumerate(after):
            if e in heaped:
                anims.append(hchips[e].animate.move_to(hslots[i]))
            else:
                hchips[e].move_to(hslots[i])
                anims += _show(d, hchips[e], run_time=0.6, seed=i)
                live.append(hchips[e])
        heaped = list(after)
        if anims:
            d.play(*anims, run_time=0.7)
        for e in entries:
            if e not in heaped and hchips[e] in d.scene.mobjects:
                _gone(d, hchips[e])
        d.step_pause(0.2)

    anims = [style.dissolve(marker, run_time=d.t(0.5))]
    for v, u in parent.items():
        anims += drawing.color_edge(u, v, theme.accent, width=6)
    d.play(*anims, run_time=1.0)
    _gone(d, marker)
    _finish(d, card, live, cap)


# -- A* -----------------------------------------------------------------------------------------
def astar_texts(params: dict[str, Any]) -> list[str]:
    """The mathtext the A* panel shows: the header and each expansion's f = g + h."""
    steps, _ = astar(params["rows"], params["cols"], params["walls"], params["start"], _goal(params))
    return ["f = g + h"] + [f"{s['g'] + s['h']} = {s['g']} + {s['h']}" for s in steps]


CELL = 0.66


@handler("graph_astar")
def graph_astar(d: Any, rows: int, cols: int, walls: list[list[int]], start: list[int],
                goal: list[int] | None, compare: bool, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    goal = goal or [rows - 1, cols - 1]
    params = {"rows": rows, "cols": cols, "walls": walls, "start": start, "goal": goal}
    steps, path = astar(rows, cols, walls, start, goal)
    s, t = tuple(start), tuple(goal)
    blocked = {tuple(w) for w in walls}
    cells = {}
    for r in range(rows):
        for c in range(cols):
            sq = Square(side_length=CELL).set_stroke(theme.muted, width=1.5, opacity=0.8)
            sq.set_fill(theme.muted if (r, c) in blocked else theme.card,
                        opacity=0.9 if (r, c) in blocked else 0.5)
            cells[(r, c)] = sq.move_to([c * CELL, -r * CELL, 0])
    ends = [_text(d, "S", 28).move_to(cells[s]), _text(d, "G", 28).move_to(cells[t])]
    grid = VGroup(*cells.values(), *ends)
    fvals: list[tuple[tuple, Mobject]] = []  # (cell, its f text) per opening, in order
    for step in steps:
        for cell, g, h in step["opened"]:
            if cell != t:
                fvals.append((cell, _text(d, str(g + h)).move_to(cells[cell])))
    texts = astar_texts(params)
    eqs = [build_equation(tex, theme.text, [], theme.accent, scale=0.75)[0] for tex in texts]
    holder = _slot(max(e.width for e in eqs[1:]), max(e.height for e in eqs[1:]))
    legend = VGroup(*[_chip(d, label, color) for label, color in
                      (("frontera", theme.primary), ("visitada", theme.secondary),
                       ("camino", theme.accent))]).arrange(RIGHT, buff=CHIP_GAP)
    side = [VGroup(eqs[0], holder).arrange(DOWN, buff=0.3, aligned_edge=LEFT), legend]
    result = None
    if compare:
        result = VGroup(_text(d, f"A*: {len(steps)} celdas", color=theme.accent),
                        _text(d, f"BFS: {bfs_explored(rows, cols, walls, start, goal)} celdas",
                              color=theme.muted)).arrange(DOWN, buff=0.15, aligned_edge=LEFT)
        side.append(result)
    for e in eqs[1:]:
        e.move_to(holder).align_to(holder, LEFT)
    side[0].add(*eqs[1:])
    cap = _caption(d, caption)
    card = _open(d, _arrange(d, VGroup(grid, *[m for _, m in fvals]), side, cap))
    d.play(*_show(d, grid, run_time=1.0))
    d.play(*_show(d, eqs[0], legend, run_time=0.7))
    live: list[Mobject] = [grid, eqs[0], legend]
    marker = Square(side_length=cells[s].width * 1.04).set_stroke(theme.accent, width=4).set_fill(opacity=0)
    marker.move_to(cells[s])
    d.play(_pop(marker), run_time=0.5)
    d.scene.add(marker)
    shown: dict[tuple, Mobject] = {}
    readout, k = None, 0
    for i, step in enumerate(steps):
        cell = step["cell"]
        anims = [cells[cell].animate.set_fill(theme.secondary, opacity=0.45),
                 marker.animate.move_to(cells[cell])]
        old = []
        if readout is not None:
            anims.append(style.dissolve(readout, run_time=d.t(0.4)))
            live.remove(readout)
            old.append(readout)
        readout = eqs[i + 1]
        anims += _show(d, readout, run_time=0.4, seed=i)
        live.append(readout)
        for nb, _, _ in step["opened"]:
            anims.append(cells[nb].animate.set_fill(theme.primary, opacity=0.3))
            if nb == t:
                continue
            _, ftext = fvals[k]
            k += 1
            if nb in shown:
                anims.append(style.dissolve(shown[nb], run_time=d.t(0.4)))
                live.remove(shown[nb])
                old.append(shown[nb])
            shown[nb] = ftext
            anims += _show(d, ftext, run_time=0.4, seed=k)
            live.append(ftext)
        d.play(*anims, run_time=0.55)
        _gone(d, *old)
    trail = VMobject().set_points_as_corners([cells[c].get_center() for c in path])
    trail.set_stroke(theme.accent, width=5)
    d.play(style.dissolve(marker, run_time=d.t(0.4)),
           *[cells[c].animate.set_fill(theme.accent, opacity=0.4) for c in path],
           style.light_trace(trail, theme, theme.accent, run_time=d.t(1.4)))
    _gone(d, marker)
    live.append(trail)
    if result is not None:
        d.play(*_show(d, result, run_time=0.8))
        live.append(result)
    _finish(d, card, live, cap)


# -- git DAG --------------------------------------------------------------------------------------
LANE_GAP = 1.45


@handler("graph_git")
def graph_git(d: Any, steps: list[str], caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    commits, frames = git_history(steps)
    hashes = [_text(d, c["hash"]) for c in commits]
    r = max(0.42, max(h.width for h in hashes) / 2 + 0.12)
    branch_chips = {b: _chip(d, b, theme.primary if lane == 0 else theme.secondary)
                    for b, lane in frames[-1]["lanes"].items()}
    head = _chip(d, "HEAD", theme.accent)
    dx = max(1.7, 2 * r + 0.5, max(c.width for c in branch_chips.values()) + 0.3, head.width + 0.3)
    centers = [np.array([i * dx, -c["lane"] * LANE_GAP, 0.0]) for i, c in enumerate(commits)]
    nodes = []
    for i, h in enumerate(hashes):
        circle = Circle(radius=r, stroke_width=3)
        color = theme.primary if commits[i]["lane"] == 0 else theme.secondary
        circle.set_stroke(color).set_fill(theme.card, opacity=0.9).move_to(centers[i])
        circle.name = "graph_node"
        nodes.append(VGroup(circle, h.move_to(centers[i])))
    lane_of = {i: c["lane"] for i, c in enumerate(commits)}
    edges: dict[tuple[int, int], VMobject] = {}
    for i, c in enumerate(commits):
        for p in c["parents"]:
            edges[(p, i)] = _git_edge(centers, lane_of, p, i, r, dx).set_stroke(theme.muted, width=3)
            edges[(p, i)].name = "graph_edge"

    # every label position in every frame: the labels of a commit form one row ([HEAD]
    # [branch] ...) outside its lane (lane 0 above, lane 1 below); a row that would touch
    # another row on the same side moves one row further out
    def positions(frame: dict) -> dict[str, np.ndarray]:
        out: dict[str, np.ndarray] = {}
        rows: list[tuple[int, tuple]] = []  # (side, box)
        for i in range(len(commits)):
            here = [b for b in frame["lanes"] if frame["tips"][b] == i]
            if not here:
                continue
            labels = [("HEAD", head)] if frame["head"] in here else []
            labels += [(b, branch_chips[b]) for b in here]
            sign = 1 if lane_of[i] == 0 else -1
            width = sum(c.width for _, c in labels) + 0.12 * (len(labels) - 1)
            height = max(c.height for _, c in labels)
            reach = r + 0.14
            while True:
                y = centers[i][1] + sign * (reach + height / 2)
                box = (centers[i][0] - width / 2 - 0.06, y - height / 2 - 0.05,
                       centers[i][0] + width / 2 + 0.06, y + height / 2 + 0.05)
                if not any(s == sign and _hit(box, b) for s, b in rows):
                    break
                reach += height + 0.1
            rows.append((sign, box))
            # rows at the ends lean inward instead of overhanging the history
            low, high = centers[0][0] - r + width / 2, centers[-1][0] + r - width / 2
            x = (min(max(centers[i][0], low), high) if low <= high else centers[i][0]) - width / 2
            for name, chip in labels:
                out[name] = np.array([x + chip.width / 2, y, 0.0])
                x += chip.width + 0.12
        return out

    placeholders = []
    marks: list[dict[str, Mobject]] = []
    for frame in frames:
        spots = {}
        for name, point in positions(frame).items():
            chip = head if name == "HEAD" else branch_chips[name]
            spots[name] = _slot(chip.width, chip.height).move_to(point)
            placeholders.append(spots[name])
        marks.append(spots)
    cmds = [_text(d, f"git {s}", color=theme.accent) for s in steps]
    cmd_slot = _slot(max(c.width for c in cmds), max(c.height for c in cmds))
    drawing = VGroup(*edges.values(), *nodes, *placeholders)
    top = VGroup(cmd_slot, drawing).arrange(DOWN, buff=0.4)
    for c in cmds:
        c.move_to(cmd_slot)
    cap = _caption(d, caption)
    card = _open(d, _arrange(d, VGroup(top, *cmds), [], cap))

    def chip_moves(k: int) -> list:
        anims = []
        for name, spot in marks[k].items():
            chip = head if name == "HEAD" else branch_chips[name]
            if chip in d.scene.mobjects:
                anims.append(chip.animate.move_to(spot))
            else:
                chip.move_to(spot)
                anims.append(_pop(chip))
                d.scene.add(chip)
                live.append(chip)
        return anims

    live: list[Mobject] = [nodes[0]]
    d.play(*_show(d, nodes[0], run_time=0.8))
    d.play(*chip_moves(0), run_time=0.6)
    cmd = None
    for k, step in enumerate(steps, 1):
        if cmd is not None:  # the previous command leaves before the next one shows
            d.play(style.dissolve(cmd, run_time=d.t(0.3)), run_time=0.3)
            live.remove(cmd)
            _gone(d, cmd)
        cmd = cmds[k - 1]
        d.play(*_show(d, cmd, run_time=0.4), run_time=0.4)
        live.append(cmd)
        frame = frames[k]
        new = frame["new"]
        if new:
            anims = []
            for i in new:
                old = commits[i]["replays"]
                if old is not None:  # a rebase copy materializes in its place, its original flashes
                    flash = nodes[old][0].animate(rate_func=there_and_back).set_stroke(theme.accent, width=6)
                    anims.append(flash)
                anims += _show(d, nodes[i], run_time=0.7, seed=i)
                live.append(nodes[i])
            d.play(*anims, run_time=0.8)
            traces = [edges[(p, i)] for i in new for p in commits[i]["parents"]]
            d.play(*[style.light_trace(e, theme, theme.primary, run_time=d.t(0.7)) for e in traces])
            live += traces
        dropped = frame["dropped"] - frames[k - 1]["dropped"]
        anims = chip_moves(k)
        for i in dropped:
            anims.append(nodes[i].animate.set_opacity(0.3))
            anims += [e.animate.set_stroke(opacity=0.25) for (p, c), e in edges.items() if c == i]
        if anims:
            d.play(*anims, run_time=0.7)
        d.scene.wait(d.t(0.4))
    _finish(d, card, live, cap)


def _git_edge(centers: list, lane_of: dict, p: int, c: int, r: float, dx: float) -> VMobject:
    """Parent → child: straight on one lane; across lanes, change lane next to the end whose
    lane is free between them (every column holds one commit)."""
    a, b = centers[p], centers[c]
    if lane_of[p] == lane_of[c]:
        points = [a + RIGHT * r, b + LEFT * r]
    else:
        between = range(p + 1, c)
        if all(lane_of[i] != lane_of[c] for i in between):  # drop early, run on the child's lane
            bend = np.array([a[0] + dx * 0.55, b[1], 0.0])
            points = [a, bend, b]
        elif all(lane_of[i] != lane_of[p] for i in between):  # run on the parent's lane, drop late
            bend = np.array([b[0] - dx * 0.55, a[1], 0.0])
            points = [a, bend, b]
        else:
            points = [a, b]
        first = points[1] - points[0]
        last = points[-1] - points[-2]
        points[0] = points[0] + first / np.linalg.norm(first) * r
        points[-1] = points[-1] - last / np.linalg.norm(last) * r
    path = VMobject()
    path.set_points_as_corners(points)
    return path


# -- CAP theorem ----------------------------------------------------------------------------------
def _dashed(a: np.ndarray, b: np.ndarray) -> VMobject:
    dashes = DashedLine(a, b, dash_length=0.18)
    out = VMobject()
    for dash in dashes.family_members_with_points():
        out.append_points(dash.points)
    return out


@handler("graph_cap")
def graph_cap(d: Any, choice: str, nodes: list[str], caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    spots = [np.array([-2.3, 1.0, 0.0]), np.array([2.3, 1.0, 0.0]), np.array([0.0, -1.7, 0.0])]
    r = 0.48
    circles, group = [], []
    for name, spot in zip(nodes, spots):
        circle = Circle(radius=r, stroke_width=3).set_stroke(theme.primary)
        circle.set_fill(theme.card, opacity=0.9).move_to(spot)
        circle.name = "graph_node"
        circles.append(circle)
        group.append(VGroup(circle, _text(d, name, 28).move_to(spot)))
    links = {}
    for i, j in ((0, 1), (0, 2), (1, 2)):
        u = (spots[j] - spots[i]) / np.linalg.norm(spots[j] - spots[i])
        links[(i, j)] = Line(spots[i] + u * r, spots[j] - u * r).set_stroke(theme.muted, width=3)
        links[(i, j)].name = "graph_edge"
    sides = [LEFT, RIGHT, RIGHT]

    def value(i: int, text: str, color: str) -> VGroup:
        return _chip(d, text, color).next_to(circles[i], sides[i], buff=0.2)

    v1 = [value(i, "x = 1", theme.primary) for i in range(3)]
    v2 = [value(i, "x = 2", theme.primary) for i in range(3)]
    v3 = [value(i, "x = 3", theme.primary) for i in range(2)]
    cut_y = (spots[0][1] + spots[2][1]) / 2 - 0.1
    cut = _dashed(np.array([-3.4, cut_y, 0]), np.array([3.4, cut_y, 0])).set_stroke(theme.accent, width=4)
    cut_label = _text(d, "partición", color=theme.accent).next_to(cut, DOWN, buff=0.15).align_to(cut, RIGHT)
    if choice == "cp":
        verdict = value(2, "sin servicio", theme.accent)
        banner = _text(d, "CP: consistente, no disponible", 28, theme.accent)
    else:
        verdict = value(2, "x = 2 (desfasado)", theme.accent)
        banner = _text(d, "AP: disponible, puede divergir", 28, theme.accent)
    draw = VGroup(*links.values(), *group, *v1, *v2, *v3, verdict, cut, cut_label)
    main = VGroup(draw, banner).arrange(DOWN, buff=0.45)
    cap = _caption(d, caption)
    card = _open(d, _arrange(d, main, [], cap))

    d.play(*_show(d, VGroup(*group), run_time=0.9))
    d.play(*[style.light_trace(link, theme, theme.primary, run_time=d.t(0.8)) for link in links.values()])
    d.play(*_show(d, *v1, run_time=0.7))
    live: list[Mobject] = [*links.values(), *group]
    values = list(v1)

    def change(i: int, new: VGroup) -> list:
        old = values[i]
        values[i] = new
        return [style.dissolve(old, run_time=d.t(0.5)), *_show(d, new, run_time=0.6, seed=i)]

    def pulses(targets: list[tuple[int, float]]) -> tuple[list, list]:
        dots, anims = [], []
        for j, reach in targets:
            line = links[(0, j)]
            path = VMobject()
            path.pointwise_become_partial(line, 0, reach)
            dot, run = style.comet(path, theme.accent, run_time=d.t(0.9))
            d.scene.add(dot)
            dots.append(dot)
            anims.append(run)
        return dots, anims

    # a write reaches N1 and replicates to both others
    old = values[0]
    d.play(*change(0, v2[0]), run_time=0.6)
    _gone(d, old)
    dots, anims = pulses([(1, 1.0), (2, 1.0)])
    d.play(*anims)
    olds = values[1:]
    d.play(*[style.dissolve(dot, run_time=d.t(0.3)) for dot in dots], *change(1, v2[1]),
           *change(2, v2[2]), run_time=0.6)
    _gone(d, *dots, *olds)
    # the partition cuts N3 off
    d.play(style.light_trace(cut, theme, theme.accent, run_time=d.t(1.0)),
           links[(0, 2)].animate.set_stroke(opacity=0.25), links[(1, 2)].animate.set_stroke(opacity=0.25))
    d.play(*_show(d, cut_label, run_time=0.6))
    live += [cut, cut_label]
    # a second write: N2 gets it, the pulse to N3 dies at the cut
    old = values[0]
    d.play(*change(0, v3[0]), run_time=0.6)
    _gone(d, old)
    line = links[(0, 2)]
    reach = (line.get_start()[1] - cut_y) / max(line.get_start()[1] - line.get_end()[1], 1e-6)
    dots, anims = pulses([(1, 1.0), (2, float(np.clip(reach, 0.1, 0.95)))])
    d.play(*anims)
    old = values[1]
    d.play(*[style.dissolve(dot, run_time=d.t(0.3)) for dot in dots], *change(1, v3[1]), run_time=0.6)
    _gone(d, *dots, old)
    # the trade-off at the cut-off node
    old = values[2]
    anims = change(2, verdict)
    if choice == "cp":
        anims.append(group[2].animate.set_opacity(0.35))
    d.play(*anims, run_time=0.8)
    _gone(d, old)
    d.play(*_show(d, banner, run_time=0.8))
    live += [*values, banner]
    _finish(d, card, live, cap)


# -- consistent hashing --------------------------------------------------------------------------
RING_R = 1.85


def _on_ring(center: np.ndarray, radius: float, deg: float) -> np.ndarray:
    a = math.radians(deg)
    return center + radius * np.array([math.sin(a), math.cos(a), 0.0])


@handler("graph_ring")
def graph_ring(d: Any, servers: list[str], keys: list[str], add: str | None, remove: str | None,
               caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    after = ring_after(servers, add, remove)
    names = list(dict.fromkeys(parse_position(s)[0] for s in servers + ([add] if add else [])))
    color = dict(zip(names, _palette(theme, len(names))))
    origin = np.zeros(3)
    ring = Circle(radius=RING_R, stroke_width=4).set_stroke(theme.muted, opacity=0.9)
    ring.name = "graph_edge"

    def server(text: str) -> VGroup:
        name, deg = parse_position(text)
        mark = Square(side_length=0.3).rotate(math.radians(45)).set_stroke(width=0)
        mark.set_fill(color[name], opacity=1).move_to(_on_ring(origin, RING_R, deg))
        label = _text(d, name, 28, color[name]).move_to(_on_ring(origin, RING_R + 0.5, deg))
        return VGroup(mark, label)

    marks = {s: server(s) for s in servers}
    added = server(add) if add else None
    dots, key_labels = {}, {}
    for text in keys:
        name, deg = parse_position(text)
        dots[name] = Circle(radius=0.09, stroke_width=0).set_fill(theme.text, opacity=0.9)
        dots[name].move_to(_on_ring(origin, RING_R, deg))
        key_labels[name] = _text(d, name, LABEL_SIZE).move_to(_on_ring(origin, RING_R - 0.48, deg))
    before, later = ring_loads(servers, keys), ring_loads(after, keys)
    slots = {n: _slot(1.3, 0.5) for n in names}
    legend_rows = VGroup(*slots.values()).arrange(DOWN, buff=CHIP_GAP)
    legend = VGroup(_text(d, "claves", color=theme.muted), legend_rows).arrange(DOWN, buff=0.22,
                                                                                 aligned_edge=LEFT)
    first = {n: _chip(d, f"{n}: {before[n]}", color[n], 1.3).move_to(slots[n]) for n in before}
    second = {n: _chip(d, f"{n}: {later[n]}", color[n], 1.3).move_to(slots[n]) for n in later
              if before.get(n) != later[n]}
    owners, moved_to = ring_assign(servers, keys), ring_assign(after, keys)
    moved = [k for k in owners if owners[k] != moved_to[k]]
    summary = None
    side = [VGroup(legend, *first.values(), *second.values())]
    if add or remove:
        summary = _text(d, f"se mueven {len(moved)} de {len(keys)} claves", color=theme.accent)
        side.append(summary)
    draw = VGroup(ring, *marks.values(), *([added] if added else []), *dots.values(),
                  *key_labels.values())
    cap = _caption(d, caption)
    card = _open(d, _arrange(d, draw, side, cap))
    center, radius = ring.get_center(), ring.width / 2
    degs = {parse_position(k)[0]: parse_position(k)[1] for k in keys}
    spots = {s: parse_position(s)[1] for s in servers + ([add] if add else [])}

    def travel(key: str, owner: str, among: list[str]) -> tuple[Any, Mobject] | None:
        deg = degs[key]
        target = min((spots[s] for s in among if parse_position(s)[0] == owner),
                     key=lambda a: (a - deg) % 360)
        delta = (target - deg) % 360
        if delta == 0:
            return None
        arc = Arc(radius=radius, start_angle=math.radians(90 - deg), angle=-math.radians(delta),
                  arc_center=center)
        dot, run = style.comet(arc, color[owner], run_time=d.t(1.2))
        d.scene.add(dot)
        return run, dot

    d.play(style.light_trace(ring, theme, theme.primary, run_time=d.t(1.2)))
    d.play(*_show(d, *marks.values(), run_time=0.8))
    live: list[Mobject] = [ring, *marks.values()]
    if keys:
        d.play(*_show(d, VGroup(*dots.values(), *key_labels.values()), run_time=0.8, seed=5))
        live += [*dots.values(), *key_labels.values()]

    def assign(which: list[str], owner_of: dict, among: list[str], extra: list) -> None:
        trips = [travel(k, owner_of[k], among) for k in which]
        runs = [t[0] for t in trips if t]
        comets = [t[1] for t in trips if t]
        d.play(*runs, *extra, *[dots[k].animate.set_fill(color[owner_of[k]], opacity=1) for k in which])
        if comets:
            d.play(*[style.dissolve(c, run_time=d.t(0.3)) for c in comets], run_time=0.3)
            _gone(d, *comets)

    assign(list(owners), owners, servers, _show(d, legend[0], *first.values(), run_time=0.8))
    live += [legend[0], *first.values()]
    if add or remove:
        d.scene.wait(d.t(0.4))
        old = []
        if added is not None:
            d.play(*_show(d, added, run_time=0.8))
            live.append(added)
        else:
            leaving = [m for s, m in marks.items() if parse_position(s)[0] == remove]
            d.play(*[style.dissolve(m, run_time=d.t(0.7)) for m in leaving])
            _gone(d, *leaving)
            for m in leaving:
                live.remove(m)
        changes = []
        for n, chip in second.items():
            if n in first:
                changes.append(style.dissolve(first[n], run_time=d.t(0.6)))
                live.remove(first[n])
                old.append(first[n])
            changes += _show(d, chip, run_time=0.6, seed=len(changes))
            live.append(chip)
        if remove in first:
            changes.append(style.dissolve(first[remove], run_time=d.t(0.6)))
            live.remove(first[remove])
            old.append(first[remove])
        assign(moved, moved_to, after, changes)
        _gone(d, *old)
        d.play(*_show(d, summary, run_time=0.8))
        live.append(summary)
    _finish(d, card, live, cap)
