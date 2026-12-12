"""Render handlers for colabgram.fx primitives (see colabgram.handlers).

Every handler receives the Director and the normalized params of its scene. Conventions
(shared with the core primitives):

* clear the stage first (the previous content leaves through the light sweep);
* compute layout/cards *before* ``materialize`` scatters the parts;
* animate the mobject that is on stage (``group=`` for LaggedStart) and remove finished
  mobjects with ``scene.remove(*mob.get_family())``;
* leave ``director.stage`` pointing at everything still on stage.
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
    Animation,
    Circle,
    Dot,
    Line,
    Rectangle,
    ReplacementTransform,
    Restore,
    StreamLines,
    TransformMatchingShapes,
    UpdateFromAlphaFunc,
    VGroup,
    VMobject,
    rate_functions,
)

from .. import style
from ..handlers import handler
from ..mathtext import build_equation
from .spec import word_key


def _reading_time(text: str) -> float:
    return max(1.2, 0.8 + len(text.split()) * 0.3)


def _remove(d: Any, mob: Any) -> None:
    d.scene.remove(*mob.get_family())


def _band(d: Any, x0: float, x1: float, y: float, height: float, run_time: float) -> Animation:
    """Just the light band of the sweep, crossing [x0, x1] at height y."""
    probe = Rectangle(width=max(x1 - x0, 0.1), height=height).move_to([(x0 + x1) / 2, y, 0])
    _, band = style.light_sweep(probe, d.theme, run_time=run_time)
    return band


# -- morph ------------------------------------------------------------------------------
@handler("morph")
def morph(d: Any, steps: list[str], mode: str, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme

    def build(source: str) -> VMobject:
        if mode == "math":
            eq, _ = build_equation(source, theme.text, [], theme.accent)  # sized like `equation`
            return eq
        return d.text(source, 64, width=26)

    shapes = [build(s) for s in steps]
    box_w = max(m.width for m in shapes)
    box_h = max(m.height for m in shapes)
    cap = d.text(caption, 26, theme.muted, width=56) if caption else None
    cap_h = cap.height + 0.45 if cap else 0.0
    k = min(1.0, (d.max_w - 1.0) / box_w, (d.max_h - 1.0 - cap_h) / box_h)
    slot = Rectangle(width=box_w * k, height=box_h * k)
    layout = VGroup(slot, *([cap] if cap else [])).arrange(DOWN, buff=0.45).move_to(d.stage_center)
    for shape in shapes:
        shape.scale(k).move_to(slot)
    card = style.glass_card(layout, theme)

    opening = style.unfold(card)
    d.scene.add(card)
    d.play(opening, run_time=0.6)
    current = shapes[0]
    entrance = style.materialize(current, run_time=d.t(1.1))
    d.scene.add(current)
    d.play(entrance)
    if cap:
        entrance = style.materialize(cap, run_time=d.t(0.7), seed=3)
        d.scene.add(cap)
        d.play(entrance)
    d.scene.wait(d.t(0.9))

    for nxt in shapes[1:]:
        many = len(style.leaves(current)) > 1 and len(style.leaves(nxt)) > 1
        change = (
            TransformMatchingShapes(current, nxt, path_arc=0.9, rate_func=style.snap)
            if many
            else ReplacementTransform(current, nxt, path_arc=0.6, rate_func=style.snap)
        )
        sweep = _band(d, card.get_left()[0], card.get_right()[0], card.get_center()[1],
                      card.height, run_time=d.t(1.2))
        d.play(change, sweep, run_time=1.2)
        current = nxt
        d.scene.wait(d.t(1.0))

    d.stage = VGroup(card, current, *([cap] if cap else []))
    d.scene.wait(d.t(0.4 + (_reading_time(caption) if caption else 0.0)))


# -- counter -------------------------------------------------------------------------------
@handler("counter")
def counter(
    d: Any,
    to: float,
    decimals: int,
    prefix: str | None,
    suffix: str | None,
    label: str | None,
    seconds: float,
    **params: Any,
) -> None:
    start = params["from"]
    d.clear_stage()
    theme = d.theme

    def fmt(value: float) -> str:
        return f"{prefix or ''}{value:,.{decimals}f}{suffix or ''}"

    def number(value: float) -> VMobject:
        return d.text(fmt(value), 150, theme.text, width=200)

    widest = max((number(start), number(to)), key=lambda m: m.width)
    bar_w = max(widest.width, 4.5)
    track = Line(LEFT * bar_w / 2, RIGHT * bar_w / 2, stroke_width=6)
    track.set_stroke(theme.muted, opacity=0.55)
    parts = [widest.copy(), track]
    cap = d.text(label, 28, theme.muted, width=48) if label else None
    if cap:
        parts.append(cap)
    layout = VGroup(*parts).arrange(DOWN, buff=0.5)
    d.fit(layout, card=True)
    k = layout[0].width / widest.width
    slot_center = layout[0].get_center()
    card = style.glass_card(layout, theme)

    shown = number(start).scale(k).move_to(slot_center)
    fill = Line(track.get_left(), track.get_left() + RIGHT * 1e-3, stroke_width=6)
    fill.set_stroke(theme.primary)
    tip = style.glow_dot(theme.accent, radius=0.07).move_to(track.get_left())

    opening = style.unfold(card)
    d.scene.add(card)
    d.play(opening, run_time=0.6)
    entrance = style.materialize(shown, run_time=d.t(0.8))
    d.scene.add(shown)
    d.play(entrance, style.light_trace(track, theme, theme.primary, run_time=d.t(0.8)))
    if cap:
        entrance = style.materialize(cap, run_time=d.t(0.6), seed=5)
        d.scene.add(cap)
        d.play(entrance)

    left, span = track.get_left(), track.get_right() - track.get_left()

    def update(_: VMobject, alpha: float) -> None:
        e = style.glide(alpha) if alpha < 1 else 1.0
        value = to if alpha >= 1 else start + (to - start) * e
        shown.become(number(value).scale(k).move_to(slot_center))
        end = left + span * max(e, 1e-3)
        fill.put_start_and_end_on(left, end)
        fill.set_stroke(_mix(theme.primary, theme.accent, e), width=6)
        tip.move_to(end)

    d.scene.add(fill, tip)
    d.play(UpdateFromAlphaFunc(shown, update, rate_func=rate_functions.linear), run_time=seconds)
    pulse = Circle(radius=0.2, stroke_width=4).set_stroke(theme.accent, opacity=0.9).move_to(tip)
    pulse.save_state()
    d.scene.add(pulse)
    d.play(
        pulse.animate(rate_func=rate_functions.ease_out_cubic).scale(5).set_stroke(opacity=0),
        shown.animate(rate_func=rate_functions.there_and_back).scale(1.08).set_color(theme.accent),
        run_time=0.6,
    )
    _remove(d, pulse)
    shown.set_color(theme.text)
    glow = style.halo(fill, theme.accent, layers=3) if theme.glow else VGroup()
    d.scene.add(glow)
    d.stage = VGroup(card, track, glow, fill, tip, shown, *([cap] if cap else []))
    d.scene.wait(d.t(1.0 + (_reading_time(label) if label else 0.0)))


def _mix(a: str, b: str, t: float) -> str:
    ca = np.array([int(a[i : i + 2], 16) for i in (1, 3, 5)], dtype=float)
    cb = np.array([int(b[i : i + 2], 16) for i in (1, 3, 5)], dtype=float)
    c = np.clip(ca + (cb - ca) * min(max(t, 0.0), 1.0), 0, 255).round().astype(int)
    return "#" + "".join(f"{v:02x}" for v in c)


# -- particles -------------------------------------------------------------------------------
class _Swarm(Animation):
    """Dots spiral from scattered starts into their targets (staggered, eased)."""

    def __init__(self, dots: VGroup, starts, targets, center, swirl: float, **kwargs) -> None:  # noqa: ANN001, ANN003
        self.starts, self.targets, self.center, self.swirl = starts, targets, center, swirl
        rng = np.random.default_rng(13)
        self.delays = rng.uniform(0, 0.35, len(dots))
        self.opacity = [dot.get_fill_opacity() for dot in dots]
        super().__init__(dots, **kwargs)

    def interpolate_mobject(self, alpha: float) -> None:
        for i, dot in enumerate(self.mobject):
            local = min(1.0, max(0.0, (alpha - self.delays[i]) / 0.65))
            e = rate_functions.ease_in_out_cubic(local)
            vec = self.starts[i] + (self.targets[i] - self.starts[i]) * e - self.center
            angle = self.swirl * (1 - e)
            c, s = math.cos(angle), math.sin(angle)
            dot.move_to(self.center + np.array([c * vec[0] - s * vec[1], s * vec[0] + c * vec[1], 0]))
            dot.set_fill(opacity=self.opacity[i] * min(1.0, 0.15 + local * 1.5))


def _outline_points(word: VMobject, count: int, rng: np.random.Generator) -> np.ndarray:
    glyphs = style.leaves(word)
    lengths = np.array([max(sum(np.linalg.norm(np.diff(g.points, axis=0), axis=1)), 1e-3)
                        for g in glyphs])
    picks = rng.choice(len(glyphs), size=count, p=lengths / lengths.sum())
    points = np.array([glyphs[g].point_from_proportion(rng.uniform(0, 0.999)) for g in picks])
    points[:, :2] += rng.normal(0, 0.02, (count, 2))
    return points


@handler("particles")
def particles(d: Any, word: str, count: int, burst: bool, color: str) -> None:
    d.clear_stage()
    theme = d.theme
    rng = np.random.default_rng(len(word) * 7 + count)
    tint = d.role(color)
    text = d.text(word, 120, tint, width=200)
    k = min(1.0, (d.max_w - 0.6) / text.width, (d.max_h * 0.75) / text.height)
    text.scale(k).move_to(d.stage_center)
    center = text.get_center()

    targets = _outline_points(text, count, rng)
    radius = rng.uniform(4.0, 8.0, count)
    theta = rng.uniform(0, 2 * math.pi, count)
    starts = np.stack([center[0] + radius * np.cos(theta),
                       center[1] + radius * 0.6 * np.sin(theta), np.zeros(count)], axis=1)
    palette = [tint, tint, tint, theme.accent if color != "accent" else theme.secondary, theme.text]
    dots = VGroup(*[
        Dot(starts[i], radius=rng.uniform(0.018, 0.045), color=palette[i % len(palette)])
        .set_fill(opacity=rng.uniform(0.55, 1.0))
        for i in range(count)
    ])
    d.scene.add(dots)
    d.play(_Swarm(dots, starts, targets, center, swirl=2.6, rate_func=rate_functions.linear),
           run_time=2.4)

    # the word lights up inside its particle outline
    glow = style.halo(text, tint, layers=4, width=2.0) if theme.glow else VGroup()
    shine = VGroup(glow, text)
    shine.save_state()
    shine.scale(1.12).set_opacity(0)
    d.scene.add(shine)
    d.play(
        Restore(shine, rate_func=style.snap),
        dots.animate(rate_func=rate_functions.smooth).set_fill(opacity=0.45),
        run_time=0.8,
    )
    d.scene.wait(d.t(1.2))

    if not burst:
        d.stage = VGroup(dots, shine)
        return
    ring = Circle(radius=0.3, stroke_width=5).set_stroke(theme.accent, opacity=0.9)
    ring.move_to(center)
    directions = targets - center
    norms = np.linalg.norm(directions, axis=1, keepdims=True) + 1e-6
    flight = directions / norms * rng.uniform(2.5, 6.0, (count, 1))
    dots.save_state()
    origin = [dot.get_center() for dot in dots]
    opacities = [dot.get_fill_opacity() for dot in dots]

    def explode(group: VGroup, alpha: float) -> None:
        e = rate_functions.ease_out_cubic(alpha)
        for i, dot in enumerate(group):
            dot.move_to(origin[i] + flight[i] * e + DOWN * 0.8 * alpha**2)
            dot.set_fill(opacity=opacities[i] * (1 - alpha) ** 1.5)

    d.scene.add(ring)
    d.play(
        UpdateFromAlphaFunc(dots, explode),
        ring.animate(rate_func=rate_functions.ease_out_cubic).scale(18).set_stroke(opacity=0, width=1),
        shine.animate(rate_func=rate_functions.ease_in_cubic).scale(1.35).set_opacity(0),
        run_time=1.1,
    )
    for mob in (dots, ring, shine):
        _remove(d, mob)
    d.stage = None
    d.scene.wait(d.t(0.3))


# -- kinetic typography -------------------------------------------------------------------------
@handler("kinetic")
def kinetic(d: Any, text: str, emphasis: list[str], color: str) -> None:
    d.clear_stage()
    theme = d.theme
    stressed = {word_key(w) for w in emphasis}
    tint = d.role(color)
    words = VGroup()
    flags = []
    for raw in text.split():
        hot = word_key(raw) in stressed
        flags.append(hot)
        words.add(d.text(raw, 92 if hot else 66, tint if hot else theme.text, width=200))

    # greedy line wrap, then center
    limit, space = d.max_w * 0.9, 0.24
    lines, line, width = VGroup(), VGroup(), 0.0
    for word in words:
        if len(line) and width + space + word.width > limit:
            lines.add(line)
            line, width = VGroup(), 0.0
        width += (space if len(line) else 0.0) + word.width
        line.add(word)
    lines.add(line)
    for row in lines:
        row.arrange(RIGHT, buff=space)
    lines.arrange(DOWN, buff=0.35)
    d.fit(lines)

    marks = VGroup()
    for i, word in enumerate(words):
        hot = flags[i]
        word.save_state()
        if hot:
            word.scale(3.2).set_opacity(0)
        else:
            side = (LEFT, DOWN, RIGHT, UP)[i % 4]
            word.shift(side * 0.9).scale(1.6).rotate(0.25 * (1 if i % 2 else -1)).set_opacity(0)
        d.scene.add(word)
        d.play(Restore(word, rate_func=style.snap), run_time=0.5 if hot else 0.34)
        if hot:
            bar = Line(word.get_corner(DOWN + LEFT), word.get_corner(DOWN + RIGHT), stroke_width=5)
            bar.shift(DOWN * 0.12).set_stroke(tint)
            row = next(r for r in lines if word in r)
            d.play(
                style.light_trace(bar, theme, tint, run_time=d.t(0.35)),
                row.animate(rate_func=rate_functions.there_and_back).shift(UP * 0.06),
            )
            glow = style.halo(bar, tint, layers=3) if theme.glow else VGroup()
            d.scene.add(glow)
            marks.add(glow, bar)
    d.stage = VGroup(lines, marks)
    d.scene.wait(d.t(_reading_time(text)))


# -- vector field ---------------------------------------------------------------------------
def _field_function(kind: str, center: np.ndarray):  # noqa: ANN202
    def dipole(p: np.ndarray) -> np.ndarray:
        out = np.zeros(3)
        for charge, x in ((1.0, -1.6), (-1.0, 1.6)):
            r = p - np.array([x, 0.0, 0.0])
            dist = max(np.linalg.norm(r), 0.35)
            out += charge * r / dist**3
        n = np.linalg.norm(out)
        return out / n * float(np.clip(n * 3.0, 0.5, 1.6)) if n > 1e-9 else out

    shapes = {
        "vortex": lambda p: np.array([-p[1], p[0], 0.0]) * 0.45,
        "source": lambda p: np.array([p[0], p[1], 0.0]) * 0.4,
        "sink": lambda p: np.array([-p[0], -p[1], 0.0]) * 0.4,
        "saddle": lambda p: np.array([p[0], -p[1], 0.0]) * 0.45,
        "wave": lambda p: np.array([1.0, math.sin(p[0] * 1.3) * 1.2, 0.0]) * 0.8,
        "dipole": dipole,
    }
    fn = shapes[kind]
    return lambda point: fn(point - center)


@handler("field")
def field(d: Any, kind: str, label: str | None, seconds: float) -> None:
    d.clear_stage()
    theme = d.theme
    c = d.stage_center
    cap = d.text(label, 28, theme.text, width=56) if label else None
    w, h = d.max_w, d.max_h - (cap.height + 0.4 if cap else 0.0)
    top = c[1] + d.max_h / 2
    mid = np.array([c[0], top - h / 2, 0.0])
    lines = StreamLines(
        _field_function(kind, mid),
        x_range=[mid[0] - w / 2, mid[0] + w / 2, 0.45],
        y_range=[mid[1] - h / 2, mid[1] + h / 2, 0.45],
        colors=[theme.secondary, theme.primary, theme.accent],
        min_color_scheme_value=0.1,
        max_color_scheme_value=1.6,
        stroke_width=2.6 if theme.glow else 2.0,
        virtual_time=2.5,
        max_anchors_per_line=40,
        padding=0.05,
        noise_factor=0.2,
    )
    poles = VGroup()
    if kind in ("vortex", "source", "sink", "saddle"):
        poles.add(style.glow_dot(theme.accent, radius=0.08).move_to(mid))
    elif kind == "dipole":
        poles.add(style.glow_dot(theme.accent, radius=0.09).move_to(mid + LEFT * 1.6),
                  style.glow_dot(theme.secondary, radius=0.09).move_to(mid + RIGHT * 1.6))

    lines.start_animation(warm_up=True, flow_speed=1.4, time_width=0.45)
    d.scene.add(lines)
    if len(poles):
        entrance = style.materialize(poles, run_time=d.t(0.8))
        d.scene.add(poles)
        d.play(entrance)
    if cap:
        cap.next_to(mid + DOWN * h / 2, DOWN, buff=0.25)
        card = style.glass_card(cap, theme, buff=0.2)
        opening = style.unfold(card)
        d.scene.add(card)
        d.play(opening, run_time=0.5)
        entrance = style.materialize(cap, run_time=d.t(0.6))
        d.scene.add(cap)
        d.play(entrance)
        poles.add(card, cap)
    d.scene.wait(d.t(seconds))
    # settle: the flow fades while a calm ghost of the full field stays on stage
    lines.remove_updater(lines.flow_animation)
    ghost = VGroup(*[line.anim.starting_mobject.copy() for line in lines.stream_lines])
    ghost.set_stroke(opacity=0.4)
    ghost.save_state()
    ghost.set_stroke(opacity=0)
    d.scene.add(ghost)
    d.scene.bring_to_front(poles)
    fade = UpdateFromAlphaFunc(lines, lambda m, a: m.set_stroke(opacity=1 - a))
    d.play(Restore(ghost), fade, run_time=0.8)
    _remove(d, lines)
    d.stage = VGroup(ghost, poles)
    d.scene.wait(d.t(0.3))


# -- zoom -----------------------------------------------------------------------------------
def _brackets(width: float, height: float, color: str, glow: bool) -> VGroup:
    arm = min(width, height) * 0.12
    group = VGroup()
    for sx, sy in ((-1, 1), (1, 1), (1, -1), (-1, -1)):
        corner = np.array([sx * width / 2, sy * height / 2, 0.0])
        mark = VMobject().set_points_as_corners(
            [corner + np.array([0, -sy * arm, 0]), corner, corner + np.array([-sx * arm, 0, 0])]
        )
        mark.set_stroke(color, width=4)
        group.add(VGroup(style.halo(mark, color, layers=3), mark) if glow else mark)
    return group


@handler("zoom")
def zoom(d: Any, factor: float, hold: float, focus: str) -> None:
    target = d.stage if d.stage is not None else getattr(d, "title", None)
    if target is None:
        d.scene.wait(d.t(max(hold, 0.5)))
        return
    theme = d.theme
    c = target.get_center()
    offsets = {"center": 0 * UP, "left": LEFT * target.width / 4, "right": RIGHT * target.width / 4,
               "top": UP * target.height / 4, "bottom": DOWN * target.height / 4}
    point = c + offsets[focus]
    anchor = d.stage_center if target is d.stage else c

    box_w, box_h = d.max_w + 0.8, d.max_h + 0.4
    frame = _brackets(box_w, box_h, theme.accent, theme.glow).move_to(d.stage_center)
    start = 1.25 if factor > 1 else 0.7
    frame.save_state()
    frame.scale(start).set_opacity(0)

    title = getattr(d, "title", None)
    dim = factor > 1 and title is not None and target is not title
    target.save_state()
    anims = [
        target.animate(rate_func=style.glide).scale(factor, about_point=point).shift(anchor - point),
        Restore(frame, rate_func=style.snap),
    ]
    if dim:
        title.save_state()
        anims.append(title.animate.set_opacity(0.12))
    d.scene.add(frame)
    d.play(*anims, run_time=1.2)
    d.scene.wait(d.t(hold))
    back = [Restore(target, rate_func=rate_functions.ease_in_out_cubic),
            frame.animate(rate_func=rate_functions.ease_in_cubic).scale(start).set_opacity(0)]
    if dim:
        back.append(Restore(title))
    d.play(*back, run_time=1.0)
    _remove(d, frame)
