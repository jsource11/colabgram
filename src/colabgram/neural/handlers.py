"""Render handlers for colabgram.neural primitives (see colabgram.handlers).

Native rewrite of the ideas popularized by ManimML (MIT) in colabgram's motion language:
neurons are glowing nodes, edges are thin light, signals are comets.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from manim import (
    DOWN,
    LEFT,
    RIGHT,
    UP,
    Animation,
    AnimationGroup,
    Circle,
    Dot,
    LaggedStart,
    Line,
    Rectangle,
    RoundedRectangle,
    Square,
    UpdateFromAlphaFunc,
    VGroup,
    VMobject,
    ManimColor,
    rate_functions,
)

from .. import style
from ..handlers import handler
from ..mathtext import build_equation
from .spec import (
    ATTENTION_DIM,
    ATTENTION_FORMULA,
    attention_values,
    conv_values,
    fmt_score,
    fmt_weight,
    pseudo_gradients,
)

MAX_VISIBLE = 7  # layers with more neurons show 3 + ellipsis + 3
CAPTION_BAND = 0.75  # height reserved under the network / grids for a one-line caption
NODE_RADIUS = 0.26  # largest neuron radius: a network keeps it clear above the caption band
BACKPROP_CAPTION = "Backward pass: brighter, thicker edges carry larger gradients"


# -- shared pieces -----------------------------------------------------------------
class _Grow(Animation):
    """Edges grow from their source like beams of light (all lines at once)."""

    def __init__(self, lines: VGroup, **kwargs: Any) -> None:
        self.full = [line.copy() for line in lines]
        for line, full in zip(lines, self.full):
            line.pointwise_become_partial(full, 0, 0)
        super().__init__(lines, rate_func=style.glide, **kwargs)

    def interpolate_mobject(self, alpha: float) -> None:
        for line, full in zip(self.mobject, self.full):
            line.pointwise_become_partial(full, 0, max(alpha, 1e-3))


def _caption(director, text: str) -> VMobject:  # noqa: ANN001
    cap = director.text(text, 24, director.theme.muted, width=70)
    if cap.width > director.max_w:
        cap.scale_to_fit_width(director.max_w)
    bottom = director.stage_center[1] - director.max_h / 2
    return cap.move_to([director.stage_center[0], bottom + _band(cap) / 2, 0])


def _band(cap: VMobject | None) -> float:
    """Height kept under a network for ``cap``: the usual band, taller when the caption wraps."""
    return CAPTION_BAND if cap is None else max(CAPTION_BAND, cap.height + 0.2)


def _mix(a: str, b: str, t: float) -> ManimColor:
    return ManimColor(a).interpolate(ManimColor(b), t)


def _remove(director, *mobs) -> None:  # noqa: ANN001, ANN002
    for mob in mobs:
        director.scene.remove(*mob.get_family())


# -- network geometry ----------------------------------------------------------------
class _Network(VGroup):
    """A laid-out network: ``edges[g]`` (gap g, row-major source x target), ``nodes[l]``.

    ``nodes[l]`` holds the visible neurons of layer l; ``slots[l]`` maps each visible
    neuron to its row in the full layer (used to index pseudo-gradients).
    """

    def __init__(self, director, layers: list[int], labels: list[str], band: float = CAPTION_BAND,  # noqa: ANN001
                 caption_below: bool = False) -> None:
        super().__init__()
        theme = director.theme
        self.layers = list(layers)
        self.labels = list(labels)
        self.colors: list[str] = []
        # the caption band below it (a later caption must fit in it); an unlabelled network laid
        # out with no caption below has no room for one, so backprop redraws it
        self.band = band if labels or caption_below else 0.0

        width = director.max_w * (0.82 if len(layers) > 2 else 0.6)
        # lowest neurons and their glow stay above a caption; with none below, the full height
        label_band = 0.75 if labels else (1.7 * NODE_RADIUS + 0.05 if caption_below else 0.0)
        top = director.stage_center[1] + director.max_h / 2 - 0.25
        bottom = director.stage_center[1] - director.max_h / 2 + band + label_band
        height = top - bottom
        cx = director.stage_center[0]
        xs = (
            np.linspace(cx - width / 2, cx + width / 2, len(layers))
            if len(layers) > 1
            else np.array([cx])
        )
        rows = max(min(n, MAX_VISIBLE) for n in layers)
        dy = height / max(rows - 1, 1) if rows > 1 else height
        dx = (xs[1] - xs[0]) if len(xs) > 1 else width
        radius = float(min(NODE_RADIUS, dy * 0.3, dx * 0.12))
        self.radius = radius
        mid_y = (top + bottom) / 2

        self.nodes = VGroup()
        self.ellipses = VGroup()
        self.slots: list[list[int]] = []
        positions: list[list[np.ndarray]] = []
        for li, (n, x) in enumerate(zip(layers, xs)):
            color = theme.primary if li == 0 else theme.accent if li == len(layers) - 1 else theme.secondary
            if len(layers) == 1:
                color = theme.primary
            self.colors.append(color)
            if n > MAX_VISIBLE:
                half = (MAX_VISIBLE - 1) // 2
                slots = [*range(half), *range(n - half, n)]
                visual = [*range(half), *range(half + 1, MAX_VISIBLE)]
                count = MAX_VISIBLE
            else:
                slots = list(range(n))
                visual = list(range(n))
                count = n
            ys = [mid_y + (count - 1) / 2 * dy - v * dy for v in range(count)]
            layer = VGroup()
            pos = []
            for v in visual:
                p = np.array([x, ys[v], 0.0])
                layer.add(_neuron(theme, color, radius).move_to(p))
                pos.append(p)
            if n > MAX_VISIBLE:
                gap_y = ys[(MAX_VISIBLE - 1) // 2]
                dots = VGroup(
                    *[
                        Dot([x, gap_y + k * radius * 0.75, 0], radius=radius * 0.16, color=theme.muted)
                        for k in (-1, 0, 1)
                    ]
                )
                count_label = director.text(str(n), 18, theme.muted).next_to(
                    dots, RIGHT, buff=radius * 0.6
                )
                self.ellipses.add(VGroup(dots, count_label))
            self.nodes.add(layer)
            self.slots.append(slots)
            positions.append(pos)

        self.edges = VGroup()
        glow = theme.glow
        for li in range(len(layers) - 1):
            gap = VGroup()
            for a in positions[li]:
                for b in positions[li + 1]:
                    direction = (b - a) / np.linalg.norm(b - a)
                    line = Line(a + direction * radius, b - direction * radius)
                    line.set_stroke(
                        theme.primary if glow else theme.muted,
                        width=1.3,
                        opacity=0.28 if glow else 0.75,
                    )
                    gap.add(line)
            self.edges.add(gap)

        self.label_group = VGroup()
        for label, x, layer in zip(labels, xs, self.nodes):
            text = director.text(label, 22, theme.muted, width=16)
            if text.width > max(dx * 0.9, 1.2) and len(xs) > 1:
                text.scale_to_fit_width(max(dx * 0.9, 1.2))
            text.move_to([x, bottom - label_band * 0.6, 0])
            self.label_group.add(text)

        self.add(self.edges, self.nodes, self.ellipses, self.label_group)

    def edge(self, gap: int, i: int, j: int) -> Line:
        return self.edges[gap][i * len(self.nodes[gap + 1]) + j]

    def entrance(self, director) -> Animation:  # noqa: ANN001
        """Neurons materialize, then edges grow as light. Add ``self`` after this call."""
        parts = VGroup(self.nodes, self.ellipses, self.label_group)
        nodes_in = style.materialize(parts, run_time=director.t(1.0))
        anims: list[Animation] = [nodes_in]
        if len(self.edges):
            anims.append(_Grow(self.edges, run_time=director.t(0.9)))
        return AnimationGroup(*anims, lag_ratio=0.7, group=self)


def _neuron(theme, color: str, radius: float) -> VGroup:  # noqa: ANN001
    body = Circle(radius=radius).set_stroke(color, width=2.5).set_fill(theme.card, opacity=0.95)
    core = Circle(radius=radius * 0.45, stroke_width=0).set_fill(color, opacity=0.0)
    group = VGroup(body, core)
    if theme.glow:
        group.add_to_back(
            Circle(radius=radius * 1.7, stroke_width=0).set_fill(color, opacity=0.0)
        )
    return group


def _light(theme, neuron: VGroup, color: str, level: float) -> Animation:  # noqa: ANN001
    """Light a neuron (level 0 = dark, 1 = fully lit)."""
    target = neuron.copy()
    if theme.glow:
        target[0].set_fill(color, opacity=0.22 * level)
    target[-1].set_fill(color, opacity=0.95 * level)
    target[-2].set_fill(_mix(theme.card, color, 0.35 * level), opacity=0.95)
    return neuron.animate(rate_func=style.snap).become(target)


def _layer_light(director, net: _Network, li: int, color: str, level: float) -> list[Animation]:  # noqa: ANN001
    return [_light(director.theme, n, color, level) for n in net.nodes[li]]


def _pulses(net: _Network, gap: int, color: str, reverse: bool, limit: int, seed: int) -> list:
    """Pick up to ``limit`` edges of a gap and build comets running along them."""
    rng = np.random.default_rng(seed + gap)
    lines = list(net.edges[gap])
    if len(lines) > limit:
        idx = sorted(rng.choice(len(lines), size=limit, replace=False))
        lines = [lines[i] for i in idx]
    out = []
    for line in lines:
        path = Line(line.get_end(), line.get_start()) if reverse else line.copy()
        dot = style.glow_dot(color, radius=min(0.055, net.radius * 0.3))
        dot.move_to(path.get_start())
        out.append((dot, path))
    return out


def _travel(director, pulses: list, run_time: float) -> tuple[list, Animation]:  # noqa: ANN001
    from manim import MoveAlongPath

    dots = [d for d, _ in pulses]
    anims = [
        MoveAlongPath(d, p, rate_func=rate_functions.ease_in_out_sine) for d, p in pulses
    ]
    return dots, LaggedStart(*anims, lag_ratio=0.04, run_time=run_time)


def _show_network(director, layers: list[int], labels: list[str], caption: str | None,  # noqa: ANN001
                  band: float | None = None) -> _Network:
    """``band``: height of a caption the caller adds below later (backprop)."""
    cap = _caption(director, caption) if caption else None
    net = _Network(director, layers, labels, max(band or CAPTION_BAND, _band(cap)),
                   caption_below=cap is not None or band is not None)
    entrance = net.entrance(director)
    director.scene.add(net)
    director.play(entrance)
    if cap is not None:
        cap_in = style.materialize(cap, run_time=director.t(0.7))
        net.add(cap)
        net.caption = cap
        director.play(cap_in)
    director.stage = net
    return net


# -- primitives ------------------------------------------------------------------------
@handler("network")
def network(director, layers: list[int], labels: list[str], caption: str | None, forward: bool) -> None:  # noqa: ANN001
    director.clear_stage()
    net = _show_network(director, layers, labels, caption)
    if forward:
        _forward(director, net)
    director.scene.wait(director.t(0.6))


def _forward(director, net: _Network) -> None:  # noqa: ANN001
    theme = director.theme
    director.play(AnimationGroup(*_layer_light(director, net, 0, net.colors[0], 1.0), group=net), run_time=0.5)
    for gap in range(len(net.layers) - 1):
        pulses = _pulses(net, gap, theme.accent if theme.glow else net.colors[gap + 1], False, 14, 0)
        dots, travel = _travel(director, pulses, director.t(0.9))
        director.scene.add(*dots)
        director.play(travel)
        _remove(director, *dots)
        level = 1.0
        anims = _layer_light(director, net, gap + 1, net.colors[gap + 1], level)
        anims += _layer_light(director, net, gap, net.colors[gap], 0.35)
        director.play(AnimationGroup(*anims, group=net), run_time=0.45)


@handler("backprop")
def backprop(director, layers: list[int], labels: list[str], caption: str | None, seed: int) -> None:  # noqa: ANN001
    theme = director.theme
    stage = director.stage
    cap = _caption(director, caption or BACKPROP_CAPTION)
    if isinstance(stage, _Network) and stage.layers == layers and (not labels or stage.labels == labels) \
            and stage.band >= _band(cap):  # a network laid out for a shorter caption is redrawn
        net = stage
        old_caption = getattr(net, "caption", None)
        resets = []
        for li in range(len(layers)):
            resets += _layer_light(director, net, li, net.colors[li], 0.0)
        if old_caption is not None:
            resets.append(style.dissolve(old_caption, run_time=director.t(0.6)))
        director.play(AnimationGroup(*resets, group=net), run_time=0.6)
        if old_caption is not None:
            net.remove(old_caption)
            _remove(director, old_caption)
            net.caption = None
    else:
        director.clear_stage()
        net = _show_network(director, layers, labels, None, _band(cap))

    grads = pseudo_gradients(layers, seed)
    grad_color = theme.secondary if theme.glow else theme.accent
    cap_in = style.materialize(cap, run_time=director.t(0.8))
    net.add(cap)
    net.caption = cap
    last = len(layers) - 1
    director.play(
        AnimationGroup(cap_in, *_layer_light(director, net, last, theme.accent, 1.0), group=net),
        run_time=0.8,
    )
    base = theme.primary if theme.glow else theme.muted
    for gap in range(len(layers) - 2, -1, -1):
        pulses = _pulses(net, gap, grad_color, True, 14, seed)
        dots, travel = _travel(director, pulses, director.t(0.9))
        director.scene.add(*dots)
        director.play(travel)
        _remove(director, *dots)
        recolor = []
        mags = grads[gap]
        n_to = layers[gap + 1]
        for vi, i in enumerate(net.slots[gap]):
            for vj, j in enumerate(net.slots[gap + 1]):
                m = mags[i * n_to + j]
                line = net.edge(gap, vi, vj)
                recolor.append(
                    line.animate.set_stroke(
                        _mix(base, grad_color, 0.25 + 0.75 * m),
                        width=0.8 + 5.2 * m,
                        opacity=0.25 + 0.7 * m,
                    )
                )
        recolor += _layer_light(director, net, gap, grad_color, 0.85)
        director.play(AnimationGroup(*recolor, group=net), run_time=0.6)
    director.stage = net
    director.scene.wait(director.t(1.2))


@handler("conv")
def conv(director, size: int, kernel: int, numbers: bool, caption: str | None, seed: int) -> None:  # noqa: ANN001
    director.clear_stage()
    theme = director.theme
    grid_vals, kernel_vals, out_vals = conv_values(size, kernel, seed)
    side = size - kernel + 1

    # Layout first (materialize scatters the parts afterwards).
    cap = _caption(director, caption) if caption else VGroup()
    band = _band(cap if caption else None)  # a wrapped caption keeps its taller band
    label_band = 0.55
    avail_h = director.max_h - band - label_band - 0.2
    gaps = 1.6
    cell = min(0.55, avail_h / size, (director.max_w * 0.92 - 2 * gaps) / (size + kernel + side))
    # center grids + their labels vertically in the area above the caption band
    area_top = director.stage_center[1] + director.max_h / 2
    area_bottom = director.stage_center[1] - director.max_h / 2 + band
    top = (area_top + area_bottom) / 2 + (size * cell + label_band) / 2

    def grid(n: int, color: str, fill: float) -> VGroup:
        g = VGroup()
        for r in range(n):
            for c in range(n):
                sq = Square(side_length=cell)
                sq.set_stroke(color, width=1.4, opacity=0.8).set_fill(color, opacity=fill)
                sq.move_to([c * cell, -r * cell, 0])
                g.add(sq)
        return g

    lo = min(min(row) for row in grid_vals)
    hi = max(max(row) for row in grid_vals) or 1
    inp = grid(size, theme.primary, 0.0)
    for k, sq in enumerate(inp):
        v = grid_vals[k // size][k % size]
        sq.set_fill(theme.primary, opacity=0.08 + 0.42 * (v - lo) / max(hi - lo, 1))
    ker = grid(kernel, theme.accent, 0.0)
    for k, sq in enumerate(ker):
        w = kernel_vals[k // kernel][k % kernel]
        sq.set_fill(theme.accent, opacity={-1: 0.08, 0: 0.25, 1: 0.6}[w])
    out = grid(side, theme.secondary, 0.0)

    total_w = (size + kernel + side) * cell + 2 * gaps
    x0 = director.stage_center[0] - total_w / 2
    inp.move_to([x0 + size * cell / 2, top - size * cell / 2, 0])
    ker.move_to([x0 + size * cell + gaps + kernel * cell / 2, inp.get_center()[1], 0])
    out.move_to([x0 + (size + kernel) * cell + 2 * gaps + side * cell / 2, inp.get_center()[1], 0])
    mid1 = (inp.get_right() + ker.get_left()) / 2
    mid2 = (ker.get_right() + out.get_left()) / 2
    star = director.text("∗", 48, theme.text).move_to(mid1)
    arrow = director.text("→", 40, theme.text).move_to(mid2)

    font = max(10, int(cell * 30))
    inp_nums = VGroup()
    ker_nums = VGroup()
    out_nums = VGroup()
    if numbers:
        for k, sq in enumerate(inp):
            inp_nums.add(director.text(str(grid_vals[k // size][k % size]), font, theme.text).move_to(sq))
        for k, sq in enumerate(ker):
            ker_nums.add(director.text(str(kernel_vals[k // kernel][k % kernel]), font, theme.text).move_to(sq))
        for k, sq in enumerate(out):
            num = director.text(str(out_vals[k // side][k % side]), font, theme.text).move_to(sq)
            if num.width > cell * 0.85:
                num.scale_to_fit_width(cell * 0.85)
            out_nums.add(num)

    labels = VGroup(
        director.text(f"input {size}×{size}", 22, theme.muted).next_to(inp, DOWN, buff=0.25),
        director.text(f"kernel {kernel}×{kernel}", 22, theme.muted).next_to(ker, DOWN, buff=0.25),
        director.text(f"feature map {side}×{side}", 22, theme.muted).next_to(out, DOWN, buff=0.25),
    )

    # Output cells start dark and are revealed as the kernel passes.
    o_lo = min(min(row) for row in out_vals)
    o_hi = max(max(row) for row in out_vals)
    out_levels = [
        0.12 + 0.68 * (out_vals[k // side][k % side] - o_lo) / max(o_hi - o_lo, 1)
        for k in range(side * side)
    ]
    for sq in out:
        sq.set_fill(theme.secondary, opacity=0.0)
    out_nums.set_opacity(0)

    window = RoundedRectangle(corner_radius=min(0.08, cell * 0.2), width=kernel * cell, height=kernel * cell)
    window.set_stroke(theme.accent, width=4).set_fill(theme.accent, opacity=0.14)
    window_group = VGroup(style.halo(window, theme.accent, layers=3), window) if theme.glow else VGroup(window)
    # top-left placement: the window covers the first kernel x kernel input cells
    origin = inp[0].get_center() + (RIGHT + DOWN) * (kernel - 1) * cell / 2
    window_group.move_to(origin)
    # a twin cursor marks the feature-map cell being computed
    cursor = Square(side_length=cell).set_stroke(theme.accent, width=3.5).set_fill(theme.accent, opacity=0.0)
    cursor.move_to(out[0])
    cursor_group = VGroup(style.halo(cursor, theme.accent, layers=3), cursor) if theme.glow else VGroup(cursor)

    # Only ``moving`` is animated while the kernel slides, so Manim can cache the
    # static grids as a background image (keeps large grids with numbers fast).
    static = VGroup(inp, inp_nums, ker, ker_nums, star, arrow, labels, cap)
    moving = VGroup(out, out_nums)
    stage = VGroup(static, moving)
    entrance = AnimationGroup(
        style.materialize(static, run_time=director.t(1.3)),
        style.materialize(out, run_time=director.t(1.3), seed=8),
        group=stage,
    )
    director.scene.add(stage)
    director.play(entrance)

    window_in = AnimationGroup(
        style.materialize(window_group, run_time=director.t(0.6), seed=5),
        style.materialize(cursor_group, run_time=director.t(0.6), seed=6),
        group=moving,
    )
    moving.add(window_group, cursor_group)
    director.play(window_in)

    steps = side * side
    positions = [origin + RIGHT * (k % side) * cell + DOWN * (k // side) * cell for k in range(steps)]

    def slide(mob: VGroup, alpha: float) -> None:
        f = alpha * steps
        k = min(int(f), steps - 1)
        frac = f - k
        # dwell on a cell, then glide to the next one
        move = 0.0 if frac < 0.55 or k == steps - 1 else rate_functions.smooth((frac - 0.55) / 0.45)
        pos = positions[k] + (positions[min(k + 1, steps - 1)] - positions[k]) * move
        window_group.move_to(pos)
        reveal = min(1.0, frac / 0.35) if alpha < 1 else 1.0
        for i in range(steps):
            level = 1.0 if i < k else reveal if i == k else 0.0
            out[i].set_fill(theme.secondary, opacity=out_levels[i] * level)
            if numbers:
                out_nums[i].set_opacity(level)
        cursor_group.move_to(out[k].get_center() + (out[min(k + 1, steps - 1)].get_center() - out[k].get_center()) * move)

    per_step = max(0.12, min(0.5, 7.0 / steps))
    director.play(UpdateFromAlphaFunc(moving, slide, rate_func=rate_functions.linear), run_time=per_step * steps)
    director.play(
        AnimationGroup(
            style.dissolve(window_group, run_time=director.t(0.6)),
            style.dissolve(cursor_group, run_time=director.t(0.6)),
            *[sq.animate(rate_func=rate_functions.there_and_back).set_stroke(theme.secondary, width=3, opacity=1) for sq in out],
            lag_ratio=0.0,
            group=moving,
        ),
        run_time=0.7,
    )
    moving.remove(window_group, cursor_group)
    _remove(director, window_group, cursor_group)
    director.stage = stage
    director.scene.wait(director.t(0.8))


# -- self-attention (v0.5.1) ----------------------------------------------------------------
ATT_CELL = 0.7  # score / weight cell height (unit before the fit)
ATT_WIDE = 0.92  # score / weight cell width: "−3.9" at ATT_NUM fits with room on both sides
ATT_NARROW = 0.34  # width of a Q, K, V or output column
ATT_NUM, ATT_TOKEN, ATT_HEAD, ATT_CAPTION = 26, 28, 30, 28


def _att_block(rows: int, cols: int, width: float, color: str, card: str, levels: list[list[float]]) -> VGroup:
    block = VGroup()
    for r in range(rows):
        for c in range(cols):
            cell = Rectangle(width=width, height=ATT_CELL).set_stroke(color, width=1.5, opacity=0.8)
            cell.set_fill(_mix(card, color, 0.15 + 0.75 * levels[r][c]), opacity=0.92)
            cell.move_to([(c + 0.5) * width, -(r + 0.5) * ATT_CELL, 0])
            cell.name = "attention_cell"
            block.add(cell)
    return block


def _levels(m: list[list[float]], per_row: bool = False) -> list[list[float]]:
    if per_row:
        return [[x / max(max(row), 1e-6) for x in row] for row in m]
    lo, hi = min(min(r) for r in m), max(max(r) for r in m)
    return [[(x - lo) / max(hi - lo, 1e-6) for x in row] for row in m]


def _head(block: VGroup, mob: VMobject) -> VMobject:
    return mob.next_to(block, UP, buff=0.25)


@handler("attention")
def attention(director, tokens: list[str], formula: bool, caption: str | None, seed: int) -> None:  # noqa: ANN001
    director.clear_stage()
    theme = director.theme
    n = len(tokens)
    q, k, v, scores, weights, out = attention_values(n, seed)
    narrow = ATTENTION_DIM * ATT_NARROW

    # Layout first, in unit slots (rows of every matrix line up with the tokens).
    words = VGroup(*[director.text(t, ATT_TOKEN, theme.text, width=200) for t in tokens])
    for i, w in enumerate(words):
        w.move_to([-0.3 - w.width / 2, -(i + 0.5) * ATT_CELL, 0])
    x = 0.0
    blocks, heads = [], []
    for name, m, color in (("Q", q, theme.primary), ("K", k, theme.secondary), ("V", v, theme.accent)):
        b = _att_block(n, ATTENTION_DIM, ATT_NARROW, color, theme.card, _levels(m)).shift(RIGHT * x)
        blocks.append(b)
        heads.append(_head(b, director.text(name, ATT_HEAD, color, width=200)))
        x += narrow + 0.3
    x += 0.3
    grid = _att_block(n, n, ATT_WIDE, theme.accent, theme.card, _levels(scores)).shift(RIGHT * x)
    x += n * ATT_WIDE + 0.6
    output = _att_block(n, ATTENTION_DIM, ATT_NARROW, theme.primary, theme.card, _levels(out)).shift(RIGHT * x)
    score_head, _ = build_equation("QK^{T}/\\sqrt{d_k}", theme.text, [], theme.accent, scale=0.55)
    _head(grid, score_head)
    out_head, _ = build_equation("AV", theme.text, [], theme.accent, scale=0.55)
    _head(output, out_head)
    nums = VGroup(*[
        director.text(fmt_score(scores[i][j]), ATT_NUM, theme.text, width=200).move_to(grid[i * n + j])
        for i in range(n) for j in range(n)
    ])
    probs = VGroup(*[
        director.text(fmt_weight(weights[i][j]), ATT_NUM, theme.text, width=200).move_to(grid[i * n + j])
        for i in range(n) for j in range(n)
    ])
    parts = [words, *blocks, *heads, grid, output, score_head, out_head, nums, probs]
    eq = None
    if formula:
        eq, _ = build_equation(ATTENTION_FORMULA, theme.text, [], theme.accent, scale=0.8)
        eq.name = "attention_formula"
        eq.next_to(VGroup(*parts), UP, buff=0.45)
        parts.append(eq)
    body = VGroup(*parts)
    cap = director.text(caption, ATT_CAPTION, theme.muted, width=56) if caption else None
    for _ in range(12):  # body and caption share the stage; only the body shrinks
        layout = VGroup(body, cap).arrange(DOWN, buff=0.4) if cap is not None else VGroup(body)
        g = min(1.0, director.max_w / layout.width, director.max_h / layout.height)
        if g > 0.995:
            break
        body.scale(g)
    director.fit(layout)
    unit = heads[0].height / director.text("Q", ATT_HEAD, width=200).height  # the fit scale
    softmax_head = director.text("softmax", ATT_HEAD, theme.text, width=200).scale(unit)
    softmax_head.move_to(score_head).align_to(score_head, DOWN)

    stage = VGroup()
    director.scene.add(stage)

    def join(mob: VMobject, run_time: float, seed: int = 7) -> None:
        entrance = style.materialize(mob, run_time=director.t(run_time), seed=seed)
        stage.add(mob)
        director.play(entrance)

    join(words, 0.8)
    join(VGroup(*blocks, *heads), 1.0, seed=3)
    join(score_head, 0.5, seed=4)
    grid_rows = [VGroup(*[grid[i * n + j] for j in range(n)], *[nums[i * n + j] for j in range(n)])
                 for i in range(n)]
    q_rows = [VGroup(*[blocks[0][i * ATTENTION_DIM + c] for c in range(ATTENTION_DIM)]) for i in range(n)]
    for i in range(n):  # one query row against every key: a row of scores
        entrance = style.materialize(grid_rows[i], run_time=director.t(0.5), seed=i)
        stage.add(grid_rows[i])
        flash = q_rows[i].animate(rate_func=rate_functions.there_and_back).set_stroke(theme.accent, width=4)
        director.play(entrance, flash)

    # softmax: the scores leave, the probabilities arrive, the heat follows (row by row)
    weight_levels = _levels(weights, per_row=True)
    recolor = [grid[r * n + c].animate.set_fill(_mix(theme.card, theme.accent, 0.12 + 0.8 * weight_levels[r][c]),
                                                opacity=0.92)
               for r in range(n) for c in range(n)]
    arrive = style.materialize(probs, run_time=director.t(0.9), seed=9)
    head_in = style.materialize(softmax_head, run_time=director.t(0.9), seed=10)
    stage.add(probs, softmax_head)
    director.play(style.dissolve(nums, run_time=director.t(0.7)), style.dissolve(score_head, run_time=director.t(0.7)),
                  arrive, head_in, *recolor, run_time=0.9)
    for row in grid_rows:
        row.remove(*[m for m in row if m in nums])
    stage.remove(score_head)
    _remove(director, nums, score_head)

    # weighted sum: each row of weights mixes the rows of V into one output row
    out_rows = [VGroup(*[output[i * ATTENTION_DIM + c] for c in range(ATTENTION_DIM)]) for i in range(n)]
    join(out_head, 0.5, seed=5)
    cursor = RoundedRectangle(corner_radius=0.06, width=n * ATT_WIDE, height=ATT_CELL)
    cursor.set_stroke(theme.accent, width=4).set_fill(theme.accent, opacity=0.0)
    cursor.match_width(VGroup(*[grid[j] for j in range(n)])).move_to(VGroup(*[grid[j] for j in range(n)]))
    entrance = style.materialize(cursor, run_time=director.t(0.4))
    director.scene.add(cursor)
    director.play(entrance)
    for i in range(n):
        row = VGroup(*[grid[i * n + j] for j in range(n)])
        anims = [style.materialize(out_rows[i], run_time=director.t(0.5), seed=20 + i),
                 blocks[2].animate(rate_func=rate_functions.there_and_back).set_stroke(theme.accent, width=3)]
        if i:
            anims.append(cursor.animate(rate_func=style.snap).move_to(row))
        stage.add(out_rows[i])
        director.play(*anims, run_time=0.6)
    director.play(style.dissolve(cursor, run_time=director.t(0.5)))
    _remove(director, cursor)
    if eq is not None:
        join(eq, 1.0, seed=6)
    if cap is not None:
        join(cap, 0.7, seed=8)
    director.stage = stage
    director.scene.wait(director.t(1.0))
