"""Manim handlers of the wave engine (see colabgram.handlers).

Layout is built in design units (the values of ``wave.spec``) and fitted to the stage as a
whole (``Director.fit`` with a glass card margin), so it works in landscape, vertical and
square frames. A reference unit segment is fitted with it; moving parts (rope, air layers,
wave crests) are redrawn every frame through that mapping by ``UpdateFromAlphaFunc``. While
a wave runs it is drawn bright; before the labels arrive it dims to a faint background so
words never sit on a bright stroke. Colors come from the theme.
"""

from __future__ import annotations

import math
from typing import Any, Callable

import numpy as np
from manim import (
    DOWN,
    LEFT,
    ORIGIN,
    RIGHT,
    UP,
    Arc,
    Circle,
    DashedLine,
    DashedVMobject,
    Dot,
    DoubleArrow,
    Line,
    Mobject,
    Polygon,
    Rectangle,
    UpdateFromAlphaFunc,
    VGroup,
    VMobject,
    rate_functions,
)

from .. import style
from ..director import CARD_MARGIN, reading_time
from ..handlers import handler
from ..mathtext import build_equation
from .spec import (
    FIELD,
    ROPE_LENGTH,
    SLIT_SCREEN,
    SOUND_DISTANCE,
    air_layers,
    amplitude_tex,
    antinodal,
    arc_segments,
    crest_radii,
    diaphragm,
    hyperbola,
    lambda_tex,
    layer_density,
    nodal,
    order_tex,
    plane_crests,
    rope_marks,
    rope_y,
    slit_intensity,
    slit_lines,
    slit_orders,
    sound_phases,
    source_intensity,
    speed_tex,
    zone_marks,
)

LABEL_SIZE = 32
CAPTION_SIZE = 34
FORMULA_SCALE = 0.62  # ~37 pt, as the bits engine's equation lines
SYMBOL_SCALE = 0.55  # λ, A, d, θ, m = 1 next to the drawing
FAINT = 0.22  # opacity of a dimmed wave field
BANDS = 50  # rectangles in a screen strip

Point = Callable[[float, float], np.ndarray]


# -- shared pieces ------------------------------------------------------------------------
def _show(d: Any, mob: Mobject, run_time: float = 0.7, seed: int = 7) -> None:
    entrance = style.materialize(mob, run_time=d.t(run_time), seed=seed)
    d.scene.add(mob)
    d.play(entrance)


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


def _label(d: Any, text: str, color: str | None = None, size: int = LABEL_SIZE, width: int = 200) -> Mobject:
    label = d.text(text, size, color or d.theme.text, width=width)
    label.wave_role, label.wave_text = "label", text
    return label


def _formula(d: Any, tex: str, color: str, scale: float = FORMULA_SCALE) -> Mobject:
    eq, _ = build_equation(tex, color, [], d.theme.accent, scale=scale)
    eq.wave_role, eq.wave_text, eq.wave_scale, eq.wave_height = "formula", tex, scale, eq.height
    return eq


def _caption(d: Any, caption: str | None, width: int = 48) -> Mobject | None:
    if not caption:
        return None
    return _label(d, caption, d.theme.muted if d.theme.glow else d.theme.text, CAPTION_SIZE, width=width)


def _wide(d: Any) -> bool:
    return d.max_w > 1.3 * d.max_h


def _mapping(ref: Line) -> Point:
    """Design point -> scene point, from the fitted unit segment ``ref`` (0,0)-(1,0)."""
    origin, unit = ref.get_start(), ref.get_length()

    def point(x: float, y: float) -> np.ndarray:
        return origin + unit * np.array([x, y, 0.0])

    return point


def _identity(x: float, y: float) -> np.ndarray:
    return np.array([x, y, 0.0])


def _set_path(mob: VMobject, pieces: list[list[tuple[float, float]]], at: Point) -> None:
    """Redraw ``mob`` as the given pieces (each a polyline); no pieces: nothing drawn."""
    mob.clear_points()
    for piece in pieces:
        pts = [at(x, y) for x, y in piece]
        mob.start_new_path(pts[0])
        mob.add_points_as_corners(pts[1:])


def _finish(d: Any, shown: list[Mobject], caption: Mobject | None, text: str | None) -> None:
    if caption is not None:
        _show(d, caption, run_time=0.7, seed=3)
        shown.append(caption)
    d.stage = VGroup(*shown)
    d.scene.wait(d.t(0.8 + (reading_time(text) if text else 0.0)))


def _strip(d: Any, x0: float, x1: float, brightness: Callable[[float], float]) -> VGroup:
    """A screen strip of BANDS rectangles over |y| <= FIELD[1], lit by ``brightness(y)``."""
    half = FIELD[1]
    step = 2 * half / BANDS
    bands = VGroup()
    for i in range(BANDS):
        y = -half + (i + 0.5) * step
        band = Rectangle(width=x1 - x0, height=step * 1.02, stroke_width=0)
        band.set_fill(d.theme.accent, opacity=0.9 * brightness(y)).move_to([(x0 + x1) / 2, y, 0])
        band.wave_role = "band"
        bands.add(band)
    return bands


def _dim(*groups: VGroup) -> list:
    return [g.animate.set_stroke(opacity=FAINT) for g in groups]


# -- wave: transverse wave on a rope ----------------------------------------------------------
@handler("wave")
def wave(d: Any, wavelength: float, amplitude: float, frequency: float, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    length, amp = ROPE_LENGTH, amplitude
    marks = rope_marks(wavelength)
    end_x = length + 0.6
    xs = np.linspace(0, length, 241)
    ref = Line(ORIGIN, RIGHT)

    def rope_at(phase: float, at: Point) -> list[np.ndarray]:
        return [at(x, rope_y(x, wavelength, amp, phase)) for x in xs]

    base = DashedLine([0, 0, 0], [end_x, 0, 0], dash_length=0.12).set_stroke(theme.muted, width=2, opacity=0.8)
    rope = VMobject().set_stroke(theme.primary, width=5)
    rope.set_points_as_corners(rope_at(0.0, _identity))
    rope.wave_role = "rope"
    px = marks["particle"]
    track = Line([px, -amp, 0], [px, amp, 0]).set_stroke(theme.muted, width=2, opacity=0.4)
    particle = style.glow_dot(theme.accent, radius=0.09).move_to([px, amp, 0])

    c1, c2 = marks["span"]
    top = amp + 0.45
    guides = VGroup(*(DashedLine([c, amp + 0.1, 0], [c, top + 0.05, 0], dash_length=0.06) for c in (c1, c2)))
    guides.set_stroke(theme.muted, width=2, opacity=0.8)
    span = DoubleArrow([c1, top, 0], [c2, top, 0], buff=0, stroke_width=3, tip_length=0.15,
                       max_tip_length_to_length_ratio=0.3).set_color(theme.accent)
    lam = _formula(d, lambda_tex(wavelength), theme.accent, SYMBOL_SCALE).next_to(span, UP, buff=0.12)
    cx, tx = marks["crest"], marks["trough"]
    crest_dot = Dot([cx, amp, 0], radius=0.07, color=theme.accent)
    trough_dot = Dot([tx, -amp, 0], radius=0.07, color=theme.accent)
    crest = _label(d, "cresta").next_to(crest_dot, UP, buff=0.18)
    trough = _label(d, "valle").next_to(trough_dot, DOWN, buff=0.18)
    level = DashedLine([cx, amp, 0], [end_x, amp, 0], dash_length=0.08).set_stroke(theme.muted, width=2, opacity=0.8)
    height = DoubleArrow([length + 0.4, 0, 0], [length + 0.4, amp, 0], buff=0, stroke_width=3, tip_length=0.15,
                         max_tip_length_to_length_ratio=0.4).set_color(theme.secondary)
    amp_label = _formula(d, amplitude_tex(amp), theme.secondary, SYMBOL_SCALE)
    amp_label.next_to(height, RIGHT, buff=0.25)
    speed = _formula(d, speed_tex(frequency, wavelength), theme.math)
    drawing = VGroup(base, rope, track, guides, span, lam, crest, trough, level, height, amp_label,
                     crest_dot, trough_dot)
    speed.next_to(drawing, DOWN, buff=0.5)
    cap = _caption(d, caption)
    if cap:
        cap.next_to(speed, DOWN, buff=0.45)
    layout = VGroup(ref, drawing, particle, speed, *([cap] if cap else []))
    card = _card(d, layout)
    at = _mapping(ref)

    _show(d, base, run_time=0.6)
    d.play(style.light_trace(rope, theme, theme.primary, run_time=d.t(1.2)))
    _show(d, VGroup(track, particle), run_time=0.5, seed=2)
    periods = 2

    def travel(mob: VGroup, alpha: float) -> None:  # noqa: ARG001
        phase = 2 * math.pi * periods * alpha
        rope.set_points_as_corners(rope_at(phase, at))
        particle.move_to(at(px, rope_y(px, wavelength, amp, phase)))

    d.play(UpdateFromAlphaFunc(VGroup(rope, particle), travel, rate_func=rate_functions.linear),
           run_time=2.2 * periods)
    _show(d, VGroup(guides, span, lam), run_time=0.7, seed=4)
    d.scene.wait(d.t(0.4))
    _show(d, VGroup(crest_dot, crest), run_time=0.6, seed=5)
    _show(d, VGroup(trough_dot, trough), run_time=0.6, seed=6)
    _show(d, VGroup(level, height, amp_label), run_time=0.7, seed=8)
    d.scene.wait(d.t(0.4))
    _show(d, speed, run_time=0.8, seed=9)
    _pulse(d, speed, theme.accent)
    shown = [card, base, rope, track, particle, guides, span, lam, crest_dot, crest, trough_dot, trough,
             level, height, amp_label, speed]
    _finish(d, shown, cap, caption)


# -- wave_sound: speaker, compressions and rarefactions, ear ----------------------------------
ARC_HALF = 1.2  # half height of the air-layer arcs


def _speaker(d: Any) -> tuple[VGroup, Line]:
    theme = d.theme
    box = Rectangle(width=0.5, height=0.9).move_to([-0.8, 0, 0])
    cone = Polygon([-0.55, 0.28, 0], [-0.55, -0.28, 0], [-0.05, -0.75, 0], [-0.05, 0.75, 0])
    body = VGroup(box, cone).set_stroke(theme.text, width=3).set_fill(theme.card, opacity=0.6)
    cone_edge = Line([-0.05, -0.75, 0], [-0.05, 0.75, 0]).set_stroke(theme.accent, width=5)
    return body, cone_edge


def _ear(d: Any) -> VGroup:
    x = SOUND_DISTANCE + 0.95
    outer = Arc(radius=0.5, start_angle=0.95 * math.pi, angle=-1.45 * math.pi, arc_center=[x, 0.15, 0])
    inner = Arc(radius=0.22, start_angle=0.9 * math.pi, angle=-1.2 * math.pi, arc_center=[x, 0.15, 0])
    lobe = Line([x, -0.35, 0], [x - 0.2, -0.5, 0])
    ear = VGroup(outer, inner, lobe).set_stroke(d.theme.muted if d.theme.glow else d.theme.text, width=4)
    ear.wave_role = "ear"
    return ear


def _arc_style(arc: VMobject, density: float, color: str) -> None:
    lit = min(1.0, max(0.0, (density - 0.6) / 1.6))
    arc.set_stroke(color, width=1.5 + 3.0 * lit, opacity=0.25 + 0.75 * lit)


@handler("wave_sound")
def wave_sound(d: Any, wavelength: float, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    arrive, end = sound_phases(wavelength)
    ref = Line(ORIGIN, RIGHT)
    speaker, cone_edge = _speaker(d)
    ear = _ear(d)

    def arc_piece(r: float) -> list[list[tuple[float, float]]]:
        half = math.asin(min(1.0, ARC_HALF / r))
        return [[(r * math.cos(a), r * math.sin(a)) for a in np.linspace(-half, half, 25)]]

    count = len(air_layers(wavelength, 0.0))
    air = VGroup(*(VMobject() for _ in range(count)))
    for arc in air:
        arc.wave_role = "air"

    def draw_air(phase: float, at: Point) -> None:
        layers = air_layers(wavelength, phase)
        for arc, r, rho in zip(air, layers, layer_density(layers, wavelength)):
            _set_path(arc, arc_piece(r), at)
            _arc_style(arc, rho, theme.secondary)
        shift = diaphragm(wavelength, phase)
        cone_edge.put_start_and_end_on(at(-0.05 + shift, -0.75), at(-0.05 + shift, 0.75))

    draw_air(end, _identity)
    cx, rx = zone_marks(wavelength, end)
    band_w = wavelength / 4
    zones = VGroup(
        Rectangle(width=band_w, height=2 * ARC_HALF + 0.2, stroke_width=0).set_fill(theme.accent, opacity=0.14)
        .move_to([cx, 0, 0]),
        Rectangle(width=band_w, height=2 * ARC_HALF + 0.2, stroke_width=0).set_fill(theme.muted, opacity=0.18)
        .move_to([rx, 0, 0]),
    )
    dense = _label(d, "compresión\naire denso", theme.accent).next_to([cx, ARC_HALF + 0.1, 0], UP, buff=0.2)
    sparse = _label(d, "rarefacción\naire disperso").next_to([rx, -ARC_HALF - 0.1, 0], DOWN, buff=0.2)
    speaker_name = _label(d, "altavoz").next_to([-0.55, -ARC_HALF - 0.1, 0], DOWN, buff=0.2)
    ear_name = _label(d, "oído").next_to(ear, DOWN, buff=0.2)
    drawing = VGroup(ref, speaker, cone_edge, air, ear, zones, dense, sparse, speaker_name, ear_name)
    cap = _caption(d, caption)
    if cap:
        cap.next_to(drawing, DOWN, buff=0.45)
    card = _card(d, VGroup(drawing, *([cap] if cap else [])))
    at = _mapping(ref)
    draw_air(0.0, at)

    _show(d, VGroup(speaker, cone_edge, speaker_name), run_time=0.7)
    _show(d, VGroup(ear, ear_name), run_time=0.6, seed=4)
    _show(d, air, run_time=0.7, seed=5)

    def run(start: float, stop: float) -> Callable[[VGroup, float], None]:
        def update(mob: VGroup, alpha: float) -> None:  # noqa: ARG001
            draw_air(start + (stop - start) * alpha, at)

        return update

    moving = VGroup(air, cone_edge)
    d.play(UpdateFromAlphaFunc(moving, run(0.0, arrive), rate_func=rate_functions.linear), run_time=3.6)
    d.play(ear.animate.set_stroke(theme.accent), run_time=0.3)
    _pulse(d, ear, theme.accent)
    d.play(UpdateFromAlphaFunc(moving, run(arrive, end), rate_func=rate_functions.linear), run_time=2.4)
    _show(d, VGroup(zones[0], dense), run_time=0.7, seed=6)
    d.scene.wait(d.t(0.4))
    _show(d, VGroup(zones[1], sparse), run_time=0.7, seed=8)
    shown = [card, speaker, cone_edge, speaker_name, ear, ear_name, air, zones, dense, sparse]
    _finish(d, shown, cap, caption)


# -- wave_sources: two in-phase point sources ----------------------------------------------------
def _ripples(centers: list[tuple[float, float]], colors: list[str], wavelength: float,
             r_max: float, x_max: float) -> tuple[VGroup, Callable[[float, Point], None]]:
    """Crests (bright) and troughs (faint) spreading from each center, clipped to the field;
    returns them and ``draw(phase, at)``."""
    count = int(r_max / wavelength) + 2
    sets = []
    for (cx, cy), color in zip(centers, colors):
        crests = VGroup(*(VMobject().set_stroke(color, width=2.5, opacity=0.85) for _ in range(count)))
        troughs = VGroup(*(VMobject().set_stroke(color, width=1.5, opacity=0.3) for _ in range(count)))
        sets.append((cx, cy, crests, troughs))

    def draw(phase: float, at: Point) -> None:
        for cx, cy, crests, troughs in sets:
            for group, shift in ((crests, 0.0), (troughs, math.pi)):
                radii = crest_radii(phase - shift, wavelength, r_max)
                for i, mob in enumerate(group):
                    pieces = arc_segments(cx, cy, radii[i], x_max) if i < len(radii) else []
                    _set_path(mob, pieces, at)

    return VGroup(*(VGroup(c, t) for _, _, c, t in sets)), draw


def _legend_entry(d: Any, sample: VMobject, text: str) -> VGroup:
    label = _label(d, text)
    return VGroup(sample, label.next_to(sample, RIGHT, buff=0.25))


@handler("wave_sources")
def wave_sources(d: Any, separation: float, wavelength: float, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    x_max, y_max = FIELD
    half = separation / 2
    r_max = math.hypot(x_max, y_max + half)
    end = 2 * math.pi * (r_max / wavelength + 1)
    ref = Line(ORIGIN, RIGHT)
    centers = [(0.0, half), (0.0, -half)]
    ripples, draw = _ripples(centers, [theme.primary, theme.secondary], wavelength, r_max, x_max)
    draw(end, _identity)
    dots = VGroup(*(Dot([x, y, 0], radius=0.1, color=c) for (x, y), c in zip(centers, (theme.primary, theme.secondary))))
    names = VGroup(*(_formula(d, f"S_{i + 1}", theme.math, SYMBOL_SCALE).next_to(dot, LEFT, buff=0.2)
                     for i, dot in enumerate(dots)))
    bright = VGroup()
    for m in antinodal(separation, wavelength):
        line = VMobject().set_points_as_corners([_identity(*p) for p in hyperbola(m * wavelength, separation)])
        line.set_stroke(theme.accent, width=4)
        line.wave_role = "bright"
        bright.add(line)
    dark = VGroup()
    for m in nodal(separation, wavelength):
        path = VMobject().set_points_as_corners([_identity(*p) for p in hyperbola(m * wavelength, separation)])
        line = DashedVMobject(path, num_dashes=28).set_stroke(theme.muted, width=3, opacity=0.9)
        line.wave_role = "dark"
        dark.add(line)
    strip = _strip(d, x_max + 0.15, x_max + 0.5, lambda y: source_intensity(x_max, y, separation, wavelength))
    field = VGroup(ref, ripples, dots, names, bright, dark, strip)
    legend = VGroup(
        _legend_entry(d, Line(ORIGIN, RIGHT * 0.6).set_stroke(theme.accent, width=4), "constructiva (brillante)"),
        _legend_entry(d, DashedLine(ORIGIN, RIGHT * 0.6, dash_length=0.1).set_stroke(theme.muted, width=3,
                                                                                      opacity=0.9),
                      "destructiva (oscura)"),
    )
    legend.arrange(DOWN, buff=0.35, aligned_edge=LEFT)
    if _wide(d):
        legend.next_to(field, RIGHT, buff=0.7)
    else:
        legend.next_to(field, DOWN, buff=0.5)
    cap = _caption(d, caption)
    if cap:
        cap.next_to(VGroup(field, legend), DOWN, buff=0.45)
    card = _card(d, VGroup(field, legend, *([cap] if cap else [])))
    at = _mapping(ref)
    draw(0.0, at)

    _show(d, VGroup(dots, names), run_time=0.6)
    d.scene.add(ripples)
    d.play(UpdateFromAlphaFunc(ripples, lambda m, a: draw(end * a, at), rate_func=rate_functions.linear),
           run_time=5.0)
    d.play(*_dim(ripples), run_time=0.6)
    d.play(*[style.light_trace(line, theme, theme.accent, run_time=d.t(1.0)) for line in bright])
    _show(d, legend[0], run_time=0.6, seed=4)
    _show(d, dark, run_time=0.7, seed=5)
    _show(d, legend[1], run_time=0.6, seed=6)
    _show(d, strip, run_time=0.8, seed=8)
    shown = [card, ripples, dots, names, bright, dark, legend, strip]
    _finish(d, shown, cap, caption)


# -- wave_slits: Young's double slit -------------------------------------------------------------
INCOMING = 1.0  # plane wave drawn from x = -INCOMING to the barrier
SLIT_GAP = 0.24
PATTERN = (0.6, 0.9)  # intensity curve: offset from the screen, width at full brightness


@handler("wave_slits")
def wave_slits(d: Any, separation: float, wavelength: float, orders: int, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    screen_x, y_max = SLIT_SCREEN, FIELD[1]
    half = separation / 2
    r_max = math.hypot(screen_x, y_max + half)
    end = 2 * math.pi * (r_max / wavelength + 1)
    ref = Line(ORIGIN, RIGHT)

    count = int(INCOMING / wavelength) + 2
    plane = VGroup(*(VMobject().set_stroke(theme.primary, width=2.5, opacity=0.85) for _ in range(count)))

    def draw_plane(phase: float, at: Point) -> None:
        xs = plane_crests(phase, wavelength, INCOMING)
        for i, mob in enumerate(plane):
            _set_path(mob, [[(xs[i], -y_max), (xs[i], y_max)]] if i < len(xs) else [], at)

    ripples, draw_ripples = _ripples([(0.0, half), (0.0, -half)], [theme.primary, theme.secondary],
                                     wavelength, r_max, screen_x)

    def draw(phase: float, at: Point) -> None:
        draw_plane(phase, at)
        draw_ripples(phase, at)

    draw(end, _identity)
    g = SLIT_GAP / 2
    barrier = VGroup(
        Line([0, -y_max, 0], [0, -half - g, 0]),
        Line([0, -half + g, 0], [0, half - g, 0]),
        Line([0, half + g, 0], [0, y_max, 0]),
    ).set_stroke(theme.text, width=5)
    screen = Line([screen_x, -y_max, 0], [screen_x, y_max, 0]).set_stroke(theme.text, width=4)
    slits_name = _label(d, "rendijas").next_to([0, -y_max, 0], DOWN, buff=0.25)
    screen_name = _label(d, "pantalla").next_to([screen_x, -y_max, 0], DOWN, buff=0.25)
    strip = _strip(d, screen_x + 0.12, screen_x + 0.5, lambda y: slit_intensity(y, separation, wavelength))
    ys = np.linspace(-y_max, y_max, 241)
    pattern = VMobject().set_points_as_corners(
        [[screen_x + PATTERN[0] + PATTERN[1] * slit_intensity(y, separation, wavelength), y, 0] for y in ys])
    pattern.set_stroke(theme.accent, width=3)
    pattern.wave_role = "pattern"
    label_x = screen_x + PATTERN[0] + PATTERN[1] + 0.2
    marks = VGroup(*(_formula(d, order_tex(m), theme.accent if m == 0 else theme.math, SYMBOL_SCALE)
                     .next_to([label_x, y, 0], RIGHT, buff=0) for m, y in slit_orders(separation, wavelength, orders)))

    y1 = dict(slit_orders(separation, wavelength, orders))[1]
    theta = math.atan2(y1, screen_x)
    axis = DashedLine([0, 0, 0], [screen_x, 0, 0], dash_length=0.12).set_stroke(theme.muted, width=2, opacity=0.8)
    ray = Line([0, 0, 0], [screen_x, y1, 0]).set_stroke(theme.accent, width=3)
    r_label = min(screen_x - 0.5, max(1.5, 0.55 / math.tan(theta)))
    angle = Arc(radius=r_label - 0.45, start_angle=0, angle=theta).set_stroke(theme.accent, width=3)
    theta_name = _formula(d, "\\theta", theme.accent, SYMBOL_SCALE)
    theta_name.move_to([r_label * math.cos(theta / 2), r_label * math.sin(theta / 2), 0])
    gap_arrow = DoubleArrow([-0.3, -half, 0], [-0.3, half, 0], buff=0, stroke_width=3, tip_length=0.15,
                            max_tip_length_to_length_ratio=0.25).set_color(theme.secondary)
    d_name = _formula(d, "d", theme.secondary, SYMBOL_SCALE).next_to(gap_arrow, LEFT, buff=0.2)
    diagram = VGroup(ref, plane, ripples, barrier, screen, slits_name, screen_name, strip, pattern, marks,
                     axis, ray, angle, theta_name, gap_arrow, d_name)
    lines = VGroup(*(_formula(d, tex, theme.math) for tex in slit_lines(separation, wavelength)))
    lines.arrange(DOWN, buff=0.3, aligned_edge=LEFT)
    wide = _wide(d)
    cap = _caption(d, caption, width=24 if wide else 48)
    if wide:  # the formulas and the caption share a column beside the diagram
        column = VGroup(lines, *([cap] if cap else [])).arrange(DOWN, buff=0.45, aligned_edge=LEFT)
        column.next_to(diagram, RIGHT, buff=0.7)
    else:
        lines.next_to(diagram, DOWN, buff=0.5)
        if cap:
            cap.next_to(lines, DOWN, buff=0.45)
    card = _card(d, VGroup(diagram, lines, *([cap] if cap else [])))
    at = _mapping(ref)
    draw(0.0, at)

    _show(d, VGroup(barrier, slits_name), run_time=0.6)
    _show(d, VGroup(screen, screen_name), run_time=0.6, seed=4)
    waves = VGroup(plane, ripples)
    d.scene.add(waves)
    d.play(UpdateFromAlphaFunc(waves, lambda m, a: draw(end * a, at), rate_func=rate_functions.linear),
           run_time=5.0)
    d.play(*_dim(plane, ripples), run_time=0.6)
    _show(d, strip, run_time=0.8, seed=5)
    d.play(style.light_trace(pattern, theme, theme.accent, run_time=d.t(1.0)))
    _show(d, marks, run_time=0.7, seed=6)
    _show(d, VGroup(gap_arrow, d_name), run_time=0.6, seed=8)
    _show(d, axis, run_time=0.5, seed=9)
    d.play(style.light_trace(ray, theme, theme.accent, run_time=d.t(0.8)))
    _show(d, VGroup(angle, theta_name), run_time=0.6, seed=10)
    for i, line in enumerate(lines):
        _show(d, line, run_time=0.7, seed=11 + i)
    _pulse(d, lines[0], theme.accent)
    shown = [card, plane, ripples, barrier, screen, slits_name, screen_name, strip, pattern, marks, gap_arrow,
             d_name, axis, ray, angle, theta_name, lines]
    _finish(d, shown, cap, caption)
