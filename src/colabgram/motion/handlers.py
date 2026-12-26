"""Render handlers of the motion engine (see colabgram.handlers).

Every primitive follows the same recipe, which later motion primitives (synced displays such
as energy bars, x(t) plots or clocks) reuse as is:

1. *World*: the spec's state function gives positions, velocities and forces in SI units at
   any time; the handler maps them to design units (a fixed size per primitive).
2. *Layout*: static parts, the moving parts at t = 0, labels and an invisible box around
   everything a moving part reaches are laid out in design units and fitted as a whole
   (``_card``: a glass card inside the stage band, in landscape, vertical and square).
   ``_card`` returns the design -> screen map used for every later frame.
3. *Clock*: ``_run_clock`` plays the physical time (slow motion or fast forward to
   ``spec.play_seconds``) and calls ``step(t)``; each step moves bodies, re-aims vectors
   (``_Vector``), lights strobe marks and rewrites live texts (``_Live``). A synced display
   is one more thing updated in the same ``step``.

Everything drawn ends in ``director.stage``; parts taken off (a broken string) are removed
from the scene. Colors come from the theme: velocity ``primary``, forces ``accent``,
friction and components ``secondary``.
"""

from __future__ import annotations

import math
from typing import Any, Callable

import numpy as np
from manim import (
    DOWN,
    LEFT,
    RIGHT,
    UL,
    UP,
    Arrow,
    Circle,
    DashedLine,
    Dot,
    Line,
    Mobject,
    Polygon,
    Rectangle,
    RoundedRectangle,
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
    COLLIDE_SECONDS,
    VECTOR_LABELS,
    body_radius,
    collide,
    collision_contact,
    collision_positions,
    DIAL,
    drop_height,
    energy_lines,
    fall_time,
    fmt,
    joules,
    lane_readout,
    lane_state,
    momentum_lines,
    orbit,
    orbit_lines,
    orbit_point,
    path_lines,
    path_point,
    path_tangent,
    play_seconds,
    projectile,
    projectile_lines,
    projectile_point,
    projectile_velocity,
    ramp,
    ramp_state,
    relativity,
    relativity_lines,
    release_point,
    rider_lean,
    spring,
    spring_lines,
    spring_state,
    strobe_times,
    track_extent,
)

LABEL_SIZE = 30  # names, live values
CAPTION_SIZE = 34
VECTOR_SCALE = 0.5  # vector names (≈ 28 pt)
LINE_SCALE = 0.48  # readout lines
ARROW_WIDTH = 5
MIN_ARROW = 0.06  # shorter vectors hide with their name
GHOST = 0.45  # opacity of a strobe mark once its instant has passed


# -- shared pieces ------------------------------------------------------------------------
def _wide(d: Any) -> bool:
    return d.max_w > 1.3 * d.max_h


def _mark(mob: Mobject, role: str | None = None, label: bool = False) -> Mobject:
    if role:
        mob.motion_role = role
    if label:
        mob.motion_label = True
    return mob


def _text(d: Any, value: str, color: str, size: int = LABEL_SIZE) -> Mobject:
    return _mark(d.text(value, size, color, width=200), label=True)


def _math(d: Any, tex: str, color: str, scale: float = LINE_SCALE) -> Mobject:
    eq, _ = build_equation(tex, color, [], d.theme.accent, scale=scale)
    return _mark(eq, label=True)


def _caption(d: Any, caption: str | None) -> Mobject | None:
    if not caption:
        return None
    return _mark(d.text(caption, CAPTION_SIZE, d.theme.muted if d.theme.glow else d.theme.text, width=48),
                 label=True)


def _lines(d: Any, texes: list[str], color: str) -> VGroup:
    return VGroup(*(_math(d, t, color) for t in texes)).arrange(DOWN, buff=0.22, aligned_edge=LEFT)


def _bounds(points: list) -> VMobject:
    """Invisible box around ``points`` (design units): the room moving parts need, so the
    fit keeps them inside the card."""
    pts = np.array([[p[0], p[1]] for p in points], dtype=float)
    (x0, y0), (x1, y1) = pts.min(axis=0), pts.max(axis=0)
    box = VMobject().set_points_as_corners([[x0, y0, 0], [x1, y0, 0], [x1, y1, 0], [x0, y1, 0], [x0, y0, 0]])
    return box.set_stroke(width=0, opacity=0).set_fill(opacity=0)


def _card(d: Any, layout: Mobject) -> tuple[VGroup, Callable[[Any], np.ndarray], float]:
    """Fit ``layout`` (card margin included), open the glass card; return the card, the
    design -> screen map and the scale."""
    before = layout.get_center().copy()
    size = max(layout.width, layout.height, 1e-6)
    d.fit(layout, card=True, margin=CARD_MARGIN)
    scale = max(layout.width, layout.height) / size
    after = layout.get_center().copy()

    def to(p: Any) -> np.ndarray:
        return after + (np.array([p[0], p[1], 0.0]) - before) * scale

    card = style.glass_card(layout, d.theme, buff=CARD_MARGIN)
    opening = style.unfold(card)
    d.scene.add(card)
    d.play(opening, run_time=0.6)
    return card, to, scale


def _show(d: Any, *mobs: Mobject, run_time: float = 0.8, seed: int = 7) -> None:
    group = VGroup(*mobs)
    entrance = style.materialize(group, run_time=d.t(run_time), seed=seed)
    d.scene.add(group)
    d.play(entrance)


def _trace(d: Any, *paths: VMobject, color: str | None = None, run_time: float = 0.9) -> None:
    color = color or d.theme.text
    d.play(*[style.light_trace(p, d.theme, color, run_time=d.t(run_time)) for p in paths])


def _pulse(d: Any, at: np.ndarray, color: str, radius: float = 0.3) -> None:
    ring = Circle(radius=radius, stroke_width=4).set_stroke(color, opacity=0.9).move_to(at)
    d.scene.add(ring)
    d.play(ring.animate(rate_func=rate_functions.ease_out_cubic).scale(2.2).set_stroke(opacity=0), run_time=0.5)
    d.scene.remove(*ring.get_family())


def _finish(d: Any, shown: list[Mobject], caption: str | None, cap: Mobject | None, base: float = 0.8) -> None:
    if cap is not None:
        _show(d, cap, run_time=0.7, seed=3)
        shown.append(cap)
    d.stage = VGroup(*shown)
    d.scene.wait(d.t(base + (reading_time(caption) if caption else 0.0)))


def _run_clock(d: Any, moving: Mobject, physical: float, step: Callable[[float], None],
               start: float = 0.0, seconds: float | None = None) -> None:
    """Play physical time ``start`` -> ``start + physical``; ``step(t)`` updates the frame."""
    step(start)

    def update(_: Mobject, alpha: float) -> None:
        step(start + physical * alpha)

    d.play(UpdateFromAlphaFunc(moving, update, rate_func=rate_functions.linear),
           run_time=seconds if seconds is not None else play_seconds(physical))


def _arrow(start: np.ndarray, end: np.ndarray, color: str) -> Arrow:
    """A vector arrow; shorter than ``MIN_ARROW`` it stays in place, invisible."""
    length = float(np.linalg.norm(end - start))
    if length < MIN_ARROW:
        end = start + RIGHT * MIN_ARROW
    arrow = Arrow(start, end, buff=0, stroke_width=ARROW_WIDTH, max_tip_length_to_length_ratio=0.35,
                  max_stroke_width_to_length_ratio=20)
    arrow.set_color(color)
    if length < MIN_ARROW:
        arrow.set_stroke(opacity=0).set_fill(opacity=0)
    return arrow


class _Vector:
    """An arrow with its math name past the tip; ``put`` re-aims it (screen points)."""

    def __init__(self, d: Any, role: str, color: str, scale: float, tex: str | None = None) -> None:
        self.color = color
        self.arrow = _mark(_arrow(np.zeros(3), RIGHT, color), role=role)
        self.label = _math(d, tex or VECTOR_LABELS[role], color, scale=VECTOR_SCALE * scale)
        self.gap = 0.1 * scale
        self.group = VGroup(self.arrow, self.label)

    def put(self, start: np.ndarray, end: np.ndarray, nudge: np.ndarray | None = None) -> None:
        self.arrow.become(_arrow(start, end, self.color))
        direction = end - start
        length = float(np.linalg.norm(direction))
        self.label.set_opacity(1.0 if length >= MIN_ARROW else 0.0)
        unit = direction / length if length > 1e-9 else RIGHT
        reach = (self.label.width * abs(unit[0]) + self.label.height * abs(unit[1])) / 2
        where = end + unit * (self.gap + reach)
        self.label.move_to(where + (nudge if nudge is not None else 0))


class _Live:
    """A text that changes while time runs (one new Text per distinct value)."""

    def __init__(self, d: Any, value: str, color: str, scale: float = 1.0) -> None:
        self.d, self.color, self.scale = d, color, scale
        self.mob = _text(d, value, color)
        self.value = value

    def set(self, value: str) -> None:
        if value == self.value:
            return
        new = self.d.text(value, LABEL_SIZE, self.color, width=200).scale(self.scale)
        new.move_to(self.mob.get_left(), aligned_edge=LEFT)
        self.mob.become(new)
        self.mob.text, self.mob.original_text = new.text, new.original_text
        self.value = value


def _strobe(points: list[np.ndarray], color: str, radius: float = 0.05) -> VGroup:
    """Equal-time marks, dark until their instant passes (``_light``)."""
    return VGroup(*(Dot(p, radius=radius, stroke_width=0).set_fill(color, opacity=0) for p in points))


def _light(marks: VGroup, times: list[float], t: float) -> None:
    for mark, when in zip(marks, times):
        mark.set_fill(opacity=GHOST if t >= when - 1e-9 else 0.0)


def _seconds(t: float) -> str:
    return f"t = {t:.2f} s"


# -- motion_drop: bodies of any mass land together ---------------------------------------
DROP_H = 3.4  # design height of the drop


@handler("motion_drop")
def motion_drop(d: Any, masses: list[float], labels: list[str], height: float, g: float, trace: bool,
                timer: bool, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    colors = [theme.primary, theme.secondary, theme.accent, theme.text]
    names = [_text(d, n, theme.text) for n in (labels or [f"{fmt(m)} kg" for m in masses])]
    radii = [body_radius(m, masses) for m in masses]
    col = max(1.5, max(n.width for n in names) + 0.45)
    xs = [i * col for i in range(len(masses))]
    u = DROP_H / height
    total = fall_time(height, g)
    times = strobe_times(total, 6)
    bodies, ghosts = [], []
    for x, r, c in zip(xs, radii, colors):
        bodies.append(Circle(radius=r, stroke_width=3).set_stroke(c, opacity=1).set_fill(c, opacity=0.4)
                      .move_to([x, DROP_H + r, 0]))
        ghosts.append(VGroup(*(Circle(radius=r, stroke_width=2).set_stroke(c, opacity=0).set_fill(opacity=0)
                               .move_to([x, r + drop_height(height, g, t) * u, 0]) for t in times)))
    top = DROP_H + 2 * max(radii)
    for x, name in zip(xs, names):
        name.move_to([x, top + 0.2 + name.height / 2, 0])
    left = xs[0] - col / 2
    ground = Line([left - 0.6, 0, 0], [xs[-1] + col / 2, 0, 0]).set_stroke(theme.text, width=3)
    ruler = VGroup(Line([left - 0.3, 0, 0], [left - 0.3, DROP_H, 0]),
                   Line([left - 0.42, DROP_H, 0], [left - 0.18, DROP_H, 0]))
    ruler.set_stroke(theme.muted, width=2)
    mark = _text(d, f"{fmt(height)} m", theme.muted)
    mark.next_to(ruler[0], LEFT, buff=0.2)
    figure = VGroup(ground, ruler, mark, *names, *bodies, *ghosts)
    panel = VGroup()
    clock = _Live(d, _seconds(0.0), theme.text)
    if timer:
        gravity = _text(d, f"g = {fmt(g)} m/s²", theme.muted)
        panel = VGroup(clock.mob, gravity).arrange(DOWN, buff=0.25, aligned_edge=LEFT)
        if _wide(d):
            panel.next_to(figure, RIGHT, buff=0.6).align_to(figure, UP)
        else:
            panel.next_to(figure, UP, buff=0.4)
    cap = _caption(d, caption)
    if cap:
        cap.next_to(VGroup(figure, panel), DOWN, buff=0.45)
    layout = VGroup(figure, panel, *([cap] if cap else []))
    card, to, scale = _card(d, layout)
    clock.scale = scale

    _trace(d, ground)
    _show(d, ruler, mark, *names, *(panel if timer else []), run_time=0.8)
    _show(d, *bodies, run_time=0.7, seed=4)
    d.scene.add(*ghosts)
    moving = VGroup(*bodies, *ghosts, *([clock.mob] if timer else []))

    def step(t: float) -> None:
        for x, r, body in zip(xs, radii, bodies):
            body.move_to(to((x, r + drop_height(height, g, t) * u)))
        for group in ghosts:
            for ghost, when in zip(group, times):
                ghost.set_stroke(opacity=GHOST if trace and t >= when - 1e-9 else 0.0)
        if timer:
            clock.set(_seconds(t))

    _run_clock(d, moving, total, step)
    _pulse(d, to(((xs[0] + xs[-1]) / 2, 0)), theme.accent, radius=0.4 * scale)
    shown = [card, ground, ruler, mark, *names, *ghosts, *bodies, *(panel if timer else [])]
    _finish(d, shown, caption, cap)


# -- motion_track: Newton's first and second laws ----------------------------------------
TRACK = 5.2  # design length a body's centre may run
V_LEN, F_LEN = 1.2, 1.2  # longest velocity and force arrows
REACH_L, REACH_R = 1.3, 1.75  # room left of the start (friction) and right of the end (vectors)
V_LIFT = 0.22  # velocity arrow above the body
CAR = 2.2  # a car is drawn this many times its sketch size, so the passenger's lurch reads


def _body(d: Any, kind: str) -> tuple[VGroup, float, float, dict[str, Any]]:
    """A body standing on y = 0 with its back at x = 0: (mob, width, height, parts)."""
    theme = d.theme
    stroke, fill = theme.text, theme.muted
    if kind == "ball":
        r = 0.25
        disc = Circle(radius=r, stroke_width=3).set_stroke(stroke).set_fill(fill, opacity=0.55).move_to([r, r, 0])
        stripe = Line([0.05, r, 0], [2 * r - 0.05, r, 0]).set_stroke(stroke, width=3)
        return VGroup(disc, stripe), 2 * r, 2 * r, {"stripe": stripe, "radius": r}
    if kind == "block":
        box = RoundedRectangle(corner_radius=0.06, width=0.6, height=0.5, stroke_width=3)
        box.set_stroke(stroke).set_fill(fill, opacity=0.55).move_to([0.3, 0.25, 0])
        return VGroup(box), 0.6, 0.5, {}
    wheels = VGroup(*(Circle(radius=0.12, stroke_width=3).set_stroke(stroke).set_fill(fill, opacity=0.9)
                      .move_to([x, 0.12, 0]) for x in (0.3, 1.0)))
    hull = RoundedRectangle(corner_radius=0.08, width=1.3, height=0.36, stroke_width=3)
    hull.set_stroke(stroke).set_fill(fill, opacity=0.55).move_to([0.65, 0.42, 0])
    cabin = Polygon([0.25, 0.6, 0], [0.42, 0.9, 0], [0.88, 0.9, 0], [1.05, 0.6, 0], stroke_width=3)
    cabin.set_stroke(stroke).set_fill(fill, opacity=0.2)
    pivot = np.array([0.55, 0.52, 0])  # the seat, inside the hull: torso and head fill the cabin
    rider = _mark(VGroup(Line(pivot, pivot + UP * 0.2).set_stroke(theme.accent, width=5),
                         Circle(radius=0.08, stroke_width=0).set_fill(theme.accent, opacity=1)
                         .move_to(pivot + UP * 0.28)), role="rider")
    car = VGroup(wheels, hull, cabin, rider).scale(CAR, about_point=np.zeros(3))
    return car, 1.3 * CAR, 0.9 * CAR, {"rider": rider, "pivot": pivot * CAR}


@handler("motion_track")
def motion_track(d: Any, lanes: list[dict[str, Any]], seconds: float, g: float, vectors: bool, trace: bool,
                 readout: bool, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    wide = _wide(d)
    ext = track_extent(lanes, g, seconds)
    per_m = TRACK / max(ext["length"], 1e-9)
    vmax, fmax = max(ext["speed"], 1e-9), max(ext["force"], 1e-9)
    times = strobe_times(seconds)
    rows, y = [], 0.0
    for i, lane in enumerate(lanes):
        body, w, h, parts = _body(d, lane["body"])
        above = h + V_LIFT + 0.25
        below = 0.15 if wide else 0.75
        if i:
            y -= rows[-1]["below"] + 0.3 + above
        body.shift(UP * y)
        end = w + TRACK + REACH_R
        track = _mark(Line([-REACH_L, y, 0], [end, y, 0]).set_stroke(theme.text, width=3, opacity=0.8), role="track")
        xs = [w / 2 + lane_state(lane, g, t)["x"] * per_m for t in times]
        name = _text(d, lane["label"], theme.text) if lane["label"] else None
        if name is not None:
            if wide:
                name.next_to([-REACH_L - 0.3, y + h / 2, 0], LEFT, buff=0)
            else:
                name.next_to([-REACH_L, y - 0.2, 0], DOWN, buff=0, aligned_edge=LEFT)
        rows.append({"lane": lane, "body": body, "w": w, "h": h, "y": y, "parts": parts, "track": track,
                     "marks": _strobe([[x, y, 0] for x in xs], theme.accent), "name": name, "below": below,
                     "top": y + above})
    lows = [-REACH_L, rows[-1]["y"] - rows[-1]["below"]]
    highs = [max(r["w"] for r in rows) + TRACK + REACH_R, rows[0]["top"]]
    figure = VGroup(*(r["track"] for r in rows), *(r["body"] for r in rows), *(r["marks"] for r in rows),
                    *(r["name"] for r in rows if r["name"] is not None), _bounds([lows, highs]))
    clock = _Live(d, _seconds(0.0), theme.text)
    if wide:
        clock.mob.next_to([-REACH_L - 0.3, rows[0]["top"] - 0.1, 0], LEFT, buff=0)
    else:
        clock.mob.next_to([highs[0], rows[0]["top"] + 0.15, 0], UP, buff=0).align_to([highs[0], 0, 0], RIGHT)
    readouts = _lines(d, [lane_readout(r["lane"], g) for r in rows], theme.math) if readout else None
    stack = [VGroup(figure, clock.mob)]
    if readouts is not None:
        readouts.next_to(stack[0], DOWN, buff=0.4).align_to([-REACH_L, 0, 0], LEFT)
        stack.append(readouts)
    cap = _caption(d, caption)
    if cap:
        cap.next_to(VGroup(*stack), DOWN, buff=0.45)
    layout = VGroup(*stack, *([cap] if cap else []))
    card, to, scale = _card(d, layout)
    clock.scale = scale

    _trace(d, *(r["track"] for r in rows))
    statics = [r["name"] for r in rows if r["name"] is not None]
    _show(d, *statics, clock.mob, run_time=0.7)
    _show(d, *(r["body"] for r in rows), run_time=0.7, seed=4)
    moving = VGroup(clock.mob)
    for r in rows:
        r["start"] = r["body"].get_center().copy()
        r["body"].motion_start = r["start"]
        _mark(r["body"], role="body")
        r["vectors"] = {}
        if vectors:
            r["vectors"] = {"velocity": _Vector(d, "velocity", theme.primary, scale),
                            "force": _Vector(d, "force", theme.accent, scale),
                            "friction": _Vector(d, "friction", theme.secondary, scale)}
        r["shift"], r["lean"] = 0.0, 0.0
        moving.add(r["body"], r["marks"], *(v.group for v in r["vectors"].values()))

    def step(t: float) -> None:
        for r in rows:
            lane, w, h, y = r["lane"], r["w"], r["h"], r["y"]
            s = lane_state(lane, g, t)
            cx = w / 2 + s["x"] * per_m
            shift = s["x"] * per_m
            delta = to((shift, 0)) - to((r["shift"], 0))
            r["body"].shift(delta)
            parts = r["parts"]
            if "stripe" in parts:
                parts["stripe"].rotate(-(shift - r["shift"]) / parts["radius"],
                                       about_point=to((cx, y + parts["radius"])))
            if "rider" in parts:
                lean = rider_lean(lane, g, t)
                pivot = parts["pivot"] + np.array([shift, y, 0])
                parts["rider"].rotate(-math.radians(lean - r["lean"]), about_point=to(pivot))
                r["lean"] = lean
            r["shift"] = shift
            if trace:
                _light(r["marks"], times, t)
            vec = r["vectors"]
            if vec:
                top, mid = y + h + V_LIFT, y + min(h, 0.5) / 2
                vec["velocity"].put(to((cx, top)), to((cx + V_LEN * s["v"] / vmax, top)))
                front, back = w / 2, -w / 2
                vec["force"].put(to((cx + front, mid)), to((cx + front + F_LEN * s["force"] / fmax, mid)))
                low = y + 0.12
                vec["friction"].put(to((cx + back, low)), to((cx + back + F_LEN * s["friction"] / fmax, low)),
                                    nudge=UP * 0.2 * scale)
        clock.set(_seconds(t))

    step(0.0)
    if vectors:
        _show(d, *(v.group for r in rows for v in r["vectors"].values()), run_time=0.6, seed=5)
    d.scene.add(*(r["marks"] for r in rows))
    _run_clock(d, moving, seconds, step)
    shown = [card, *(r["track"] for r in rows), *(r["marks"] for r in rows), *statics, clock.mob,
             *(r["body"] for r in rows), *(v.group for r in rows for v in r["vectors"].values())]
    if readouts is not None:
        for i, line in enumerate(readouts):
            _show(d, line, run_time=0.7, seed=i)
        shown.append(readouts)
    _finish(d, shown, caption, cap)


# -- motion_path: distance vs displacement -----------------------------------------------
LOOP_R, LINE_LEN, PATH_V = 1.1, 4.4, 0.8  # design: circle radius, line length, velocity arrow
SAMPLES = 64


def _runner_path(shape: str, distance: float) -> tuple[Callable[[float], np.ndarray], Callable[[float], np.ndarray]]:
    """Design position and unit tangent after ``s`` metres."""
    size = LOOP_R / (distance / (2 * math.pi)) if shape == "circle" else LINE_LEN / distance

    def at(s: float) -> np.ndarray:
        x, y = path_point(shape, distance, s)
        return np.array([x * size, y * size, 0.0])

    def tangent(s: float) -> np.ndarray:
        x, y = path_tangent(shape, distance, s)
        return np.array([x, y, 0.0])

    return at, tangent


def _meters(value: float, total: float) -> str:
    return f"{round(value):d}" if total >= 20 else fmt(value)


@handler("motion_path")
def motion_path(d: Any, paths: list[dict[str, Any]], seconds: float, vectors: bool, readout: bool,
                caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    wide = _wide(d)
    colors = [theme.primary, theme.accent]
    rows = []
    for i, p in enumerate(paths):
        at, tangent = _runner_path(p["shape"], p["distance"])
        ss = np.linspace(0, p["distance"], SAMPLES + 1)
        route = VMobject().set_points_as_corners([at(s) for s in ss]).set_stroke(theme.muted, width=3, opacity=0.8)
        start = Dot(at(0), radius=0.07, stroke_width=0).set_fill(theme.text, opacity=1)
        reach = [at(s) + tangent(s) * (PATH_V + 0.45) for s in ss] + [at(s) for s in ss]
        if p["shape"] == "line":
            reach += [at(0) + DOWN * 0.75]
        box = _bounds(reach)
        live = [_Live(d, f"distancia = {_meters(0, p['distance'])} m", theme.text),
                _Live(d, f"desplazamiento = {_meters(0, p['distance'])} m", theme.text)]
        column = [*([_text(d, p["label"], colors[i])] if p["label"] else []), *(lv.mob for lv in live)]
        column = VGroup(*column).arrange(DOWN, buff=0.22, aligned_edge=LEFT)
        final = _lines(d, path_lines(p["shape"], p["distance"], seconds), theme.math) if readout else None
        figure = VGroup(route, start, box)
        if final is not None:
            final.move_to(VGroup(*(lv.mob for lv in live)), aligned_edge=UL)
            column_room = VGroup(column, final)
        else:
            column_room = column
        if wide:
            column_room.next_to(figure, RIGHT, buff=0.6)
        else:
            column_room.next_to(figure, DOWN, buff=0.4)
        rows.append({"p": p, "at": at, "tangent": tangent, "route": route, "start": start,
                     "box": box, "live": live, "column": column, "final": final, "panel": VGroup(figure, column_room)})
    panels = VGroup(*(r["panel"] for r in rows)).arrange(DOWN, buff=0.35, aligned_edge=LEFT)
    cap = _caption(d, caption)
    if cap:
        cap.next_to(panels, DOWN, buff=0.45)
    layout = VGroup(panels, *([cap] if cap else []))
    for r in rows:
        r["origin"] = r["start"].get_center().copy()  # the design map of this panel
    card, to, scale = _card(d, layout)
    for r in rows:
        r["origin_screen"] = r["start"].get_center().copy()
        for lv in r["live"]:
            lv.scale = scale

    def screen(r: dict[str, Any], p: np.ndarray) -> np.ndarray:
        return r["origin_screen"] + (p - r["at"](0)) * scale

    _trace(d, *(r["route"] for r in rows), color=theme.muted)
    _show(d, *(r["start"] for r in rows), *(r["column"] for r in rows), run_time=0.8)
    moving = VGroup()
    for i, r in enumerate(rows):
        r["full"] = r["route"].copy().set_stroke(colors[i], width=5, opacity=1)
        r["trail"] = r["full"].copy()
        r["trail"].pointwise_become_partial(r["full"], 0, 0)
        r["runner"] = style.glow_dot(colors[i], radius=0.09).move_to(r["origin_screen"])
        r["vectors"] = {}
        if vectors:
            r["vectors"] = {"velocity": _Vector(d, "velocity", theme.primary, scale),
                            "displacement": _Vector(d, "displacement", theme.secondary, scale)}
        moving.add(r["trail"], r["runner"], *(lv.mob for lv in r["live"]), *(v.group for v in r["vectors"].values()))
    d.scene.add(*(r["trail"] for r in rows))
    _show(d, *(r["runner"] for r in rows), run_time=0.5, seed=2)

    def step(t: float) -> None:
        for r in rows:
            p = r["p"]
            s = p["distance"] * t / seconds
            here = screen(r, r["at"](s))
            r["runner"].move_to(here)
            r["trail"].pointwise_become_partial(r["full"], 0, max(t / seconds, 1e-4))
            x, y = path_point(p["shape"], p["distance"], s)
            r["live"][0].set(f"distancia = {_meters(s, p['distance'])} m")
            r["live"][1].set(f"desplazamiento = {_meters(math.hypot(x, y), p['distance'])} m")
            vec = r["vectors"]
            if vec:
                vec["velocity"].put(here, here + r["tangent"](s) * PATH_V * scale)
                origin = r["origin_screen"]
                if p["shape"] == "line":
                    low = DOWN * 0.4 * scale
                    vec["displacement"].put(origin + low, here + low)
                else:
                    vec["displacement"].put(origin, here)

    step(0.0)
    if vectors:
        _show(d, *(v.group for r in rows for v in r["vectors"].values()), run_time=0.5, seed=5)
    _run_clock(d, moving, seconds, step)
    shown = [card, *(r["route"] for r in rows), *(r["trail"] for r in rows), *(r["start"] for r in rows),
             *(r["runner"] for r in rows), *(v.group for r in rows for v in r["vectors"].values())]
    for r in rows:
        if r["final"] is None:
            shown.append(r["column"])
            continue
        old = [lv.mob for lv in r["live"]]
        anims = [style.dissolve(VGroup(*old), run_time=d.t(0.6))]
        anims.append(style.materialize(r["final"], run_time=d.t(0.8)))
        d.scene.add(r["final"])
        d.play(*anims)
        d.scene.remove(*VGroup(*old).get_family())
        shown += [m for m in r["column"] if m not in old] + [r["final"]]
    _finish(d, shown, caption, cap)


# -- motion_collide: momentum before and after --------------------------------------------
P_LEN = 1.4  # longest momentum arrow
P_LIFT = 0.3  # ball 1's arrow above the balls; ball 2's goes one row higher
P_ROW = 0.55


@handler("motion_collide")
def motion_collide(d: Any, kind: str, masses: list[float], velocities: list[float], vectors: bool, readout: bool,
                   caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    colors = [theme.primary, theme.secondary]
    radii, _ = collision_contact(kind, masses, velocities)
    after = collide(kind, masses, velocities)
    total_t = sum(COLLIDE_SECONDS)
    spots = [collision_positions(kind, masses, velocities, t) for t in (0, COLLIDE_SECONDS[0], total_t)]
    lo = min(min(x1 - radii[0], x2 - radii[1]) for x1, x2 in spots) - 0.4
    hi = max(max(x1 + radii[0], x2 + radii[1]) for x1, x2 in spots) + 0.4
    ptot = masses[0] * velocities[0] + masses[1] * velocities[1]
    pmax = max(abs(ptot), *(abs(m * v) for m, v in zip(masses, (*velocities, *after)))) or 1.0
    top = 2 * max(radii)
    rows_y = [top + P_LIFT, top + P_LIFT + P_ROW]
    total_y = rows_y[1] + P_ROW + 0.1
    track = Line([lo - P_LEN, 0, 0], [hi + P_LEN, 0, 0]).set_stroke(theme.text, width=3, opacity=0.8)
    balls = []
    for i, (x, r) in enumerate(zip(spots[0], radii)):
        disc = Circle(radius=r, stroke_width=3).set_stroke(colors[i]).set_fill(colors[i], opacity=0.35)
        number = _text(d, str(i + 1), theme.text)
        balls.append(VGroup(disc, number).move_to([x, r, 0]))
    legend = VGroup(*(_text(d, f"m{'₁₂'[i]} = {fmt(m)} kg   v{'₁₂'[i]} = {fmt(v)} m/s", colors[i])
                      for i, (m, v) in enumerate(zip(masses, velocities))))
    legend.arrange(DOWN, buff=0.18, aligned_edge=LEFT)
    reach = [[lo - P_LEN - 0.5, 0], [hi + P_LEN + 0.5, total_y + 0.3]]
    figure = VGroup(track, *balls, _bounds(reach))
    legend.next_to(figure, UP, buff=0.35)
    lines = _lines(d, momentum_lines(kind, masses, velocities), theme.math) if readout else None
    stack = [legend, figure]
    if lines is not None:
        lines.next_to(figure, DOWN, buff=0.4)
        stack.append(lines)
    cap = _caption(d, caption)
    if cap:
        cap.next_to(VGroup(*stack), DOWN, buff=0.45)
    layout = VGroup(*stack, *([cap] if cap else []))
    card, to, scale = _card(d, layout)

    _trace(d, track)
    _show(d, legend, *balls, run_time=0.8)
    shown = [card, track, legend, *balls]
    if lines is not None:
        _show(d, lines[0], run_time=0.7, seed=5)
        shown.append(lines[0])
    arrows = {}
    if vectors:
        arrows = {i: _Vector(d, "momentum", colors[i], scale, tex=f"\\vec{{p}}_{i + 1}") for i in range(2)}
        arrows["total"] = _Vector(d, "total", theme.accent, scale)
    moving = VGroup(*balls, *(v.group for v in arrows.values()))
    center = (lo + hi) / 2

    def step(t: float) -> None:
        xs = collision_positions(kind, masses, velocities, t)
        vs = velocities if t <= COLLIDE_SECONDS[0] else after
        for i, (ball, x, r) in enumerate(zip(balls, xs, radii)):
            ball.move_to(to((x, r)))
            if arrows:
                p = masses[i] * vs[i]
                arrows[i].put(to((x, rows_y[i])), to((x + P_LEN * p / pmax, rows_y[i])))
        if arrows:
            a = center - P_LEN * ptot / pmax / 2
            arrows["total"].put(to((a, total_y)), to((a + P_LEN * ptot / pmax, total_y)))

    step(0.0)
    if arrows:
        _show(d, *(v.group for v in arrows.values()), run_time=0.6, seed=6)
    _run_clock(d, moving, COLLIDE_SECONDS[0], step, seconds=COLLIDE_SECONDS[0])
    contact = collision_positions(kind, masses, velocities, COLLIDE_SECONDS[0])
    _pulse(d, to((contact[0] + radii[0], radii[0])), theme.accent, radius=0.25 * scale)
    _run_clock(d, moving, COLLIDE_SECONDS[1], step, start=COLLIDE_SECONDS[0], seconds=COLLIDE_SECONDS[1])
    shown += [v.group for v in arrows.values()]
    if lines is not None:
        _show(d, lines[1], run_time=0.7, seed=8)
        shown.append(lines[1])
    _finish(d, shown, caption, cap)


# -- motion_projectile: two motions at once ------------------------------------------------
FLIGHT_W, FLIGHT_H = 5.0, 3.4  # largest design range and height
PV_LEN = 1.2  # launch velocity arrow


@handler("motion_projectile")
def motion_projectile(d: Any, angle: float, speed: float, g: float, components: bool, trace: bool,
                      equations: bool, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    p = projectile(speed, angle, g)
    u = min(FLIGHT_W / p["range"], FLIGHT_H / p["height"])
    k = PV_LEN / speed  # design units per m/s

    def at(t: float) -> np.ndarray:
        x, y = projectile_point(speed, angle, g, t)
        return np.array([x * u, y * u, 0.0])

    def vel(t: float) -> np.ndarray:
        vx, vy = projectile_velocity(speed, angle, g, t)
        return np.array([vx * k, vy * k, 0.0])

    ts = np.linspace(0, p["time"], SAMPLES + 1)
    width, height = p["range"] * u, p["height"] * u
    ground = Line([-0.3, 0, 0], [width + 0.6, 0, 0]).set_stroke(theme.text, width=3, opacity=0.8)
    wall = Line([0, -0.3, 0], [0, height + 0.5, 0]).set_stroke(theme.text, width=3, opacity=0.8)
    names = [_text(d, "x", theme.muted).next_to(ground, RIGHT, buff=0.15),
             _text(d, "y", theme.muted).next_to(wall, UP, buff=0.12)]
    full = VMobject().set_points_smoothly([at(t) for t in ts]).set_stroke(theme.primary, width=4)
    times = strobe_times(p["time"])
    ghosts = [_strobe([at(t) for t in times], theme.primary, radius=0.06),
              _strobe([at(t) * np.array([1, 0, 0]) for t in times], theme.secondary),
              _strobe([at(t) * np.array([0, 1, 0]) for t in times], theme.accent)]
    reach = [at(t) + vel(t) + vel(t) / max(np.linalg.norm(vel(t)), 1e-9) * 0.5 for t in ts] + [at(t) for t in ts]
    reach += [[at(t)[0] + vel(t)[0] + 0.5, at(t)[1]] for t in ts] + [[at(t)[0], at(t)[1] + vel(t)[1] - 0.5] for t in ts]
    figure = VGroup(ground, wall, *names, _bounds(reach + [[-0.3, -0.3], [width + 0.6, height + 0.5]]))
    lines = _lines(d, projectile_lines(speed, angle, g), theme.math) if equations else None
    launch = _text(d, f"v₀ = {fmt(speed)} m/s   θ = {fmt(angle)}°", theme.text)
    side = VGroup(launch, *([lines] if lines is not None else [])).arrange(DOWN, buff=0.35, aligned_edge=LEFT)
    side.next_to(figure, RIGHT if _wide(d) else DOWN, buff=0.6)
    cap = _caption(d, caption)
    if cap:
        cap.next_to(VGroup(figure, side), DOWN, buff=0.45)
    layout = VGroup(figure, side, *([cap] if cap else []), full, *ghosts)
    card, to, scale = _card(d, layout)
    layout.remove(full, *ghosts)

    _trace(d, ground, wall)
    _show(d, *names, launch, run_time=0.7)
    trail = full.copy()
    trail.pointwise_become_partial(full, 0, 0)
    dot = style.glow_dot(theme.accent, radius=0.09).move_to(to(at(0)))
    shadows = [Dot(to((0, 0)), radius=0.07, stroke_width=0).set_fill(c, opacity=0.9)
               for c in (theme.secondary, theme.accent)]
    vec = {"velocity": _Vector(d, "velocity", theme.primary, scale)}
    if components:
        vec["vx"] = _Vector(d, "vx", theme.secondary, scale)
        vec["vy"] = _Vector(d, "vy", theme.accent, scale)
    parts = [trail, *ghosts, dot, *(shadows if components else []), *(v.group for v in vec.values())]
    moving = VGroup(*parts)

    def step(t: float) -> None:
        here, v = at(t), vel(t)
        dot.move_to(to(here))
        trail.pointwise_become_partial(full, 0, max(t / p["time"], 1e-4))
        if trace:
            for ghost in ghosts:
                _light(ghost, times, t)
        vec["velocity"].put(to(here), to(here + v))
        if components:
            vec["vx"].put(to(here), to(here + v * np.array([1, 0, 0])), nudge=DOWN * 0.22 * scale)
            vec["vy"].put(to(here), to(here + v * np.array([0, 1, 0])), nudge=LEFT * 0.25 * scale)
            shadows[0].move_to(to((here[0], 0)))
            shadows[1].move_to(to((0, here[1])))

    step(0.0)
    d.scene.add(trail, *ghosts)
    _show(d, dot, *(shadows if components else []), *(v.group for v in vec.values()), run_time=0.6, seed=4)
    _run_clock(d, moving, p["time"], step)
    shown = [card, ground, wall, *names, launch, *parts]
    if lines is not None:
        for i, line in enumerate(lines):
            _show(d, line, run_time=0.7, seed=i)
        shown.append(lines)
    _finish(d, shown, caption, cap)


# -- motion_orbit: centripetal force and tangential release ---------------------------------
ORBIT_R = 1.6  # design radius
OV_LEN, OF_LEN = 1.1, 0.95  # velocity and force arrows
RELEASE = 1.7  # design distance flown after the string breaks


@handler("motion_orbit")
def motion_orbit(d: Any, radius: float, speed: float, mass: float, turns: float, release: bool, vectors: bool,
                 readout: bool, caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    o = orbit(mass, speed, radius)
    u = ORBIT_R / radius
    spin = turns * o["period"]
    flight = RELEASE / u / speed  # physical seconds after the break

    def at(t: float) -> np.ndarray:
        if t <= spin:
            x, y = orbit_point(radius, speed, t)
        else:
            x, y = release_point(radius, speed, turns, t - spin)
        return np.array([x * u, y * u, 0.0])

    def tangent(t: float) -> np.ndarray:
        theta = speed * min(t, spin) / radius
        return np.array([-math.sin(theta), math.cos(theta), 0.0])

    loop = Circle(radius=ORBIT_R, stroke_width=2).set_stroke(theme.muted, opacity=0.7)
    hub = Dot(radius=0.07, stroke_width=0).set_fill(theme.text, opacity=1)
    ts = np.linspace(0, spin + (flight if release else 0), SAMPLES + 1)
    reach = [at(t) + tangent(t) * (OV_LEN + 0.5) for t in ts] + [at(t) for t in ts]
    reach += [[ORBIT_R + 0.4, ORBIT_R + 0.4], [-ORBIT_R - 0.4, -ORBIT_R - 0.4]]
    figure = VGroup(loop, hub, _bounds(reach))
    lines = _lines(d, orbit_lines(mass, speed, radius), theme.math) if readout else None
    side = VGroup()
    if lines is not None:
        side = lines.next_to(figure, RIGHT if _wide(d) else DOWN, buff=0.6)
    cap = _caption(d, caption)
    if cap:
        cap.next_to(VGroup(figure, side), DOWN, buff=0.45)
    layout = VGroup(figure, side, *([cap] if cap else []))
    card, to, scale = _card(d, layout)

    _trace(d, loop, color=theme.muted)
    _show(d, hub, run_time=0.4)
    ball = Circle(radius=0.17 * scale, stroke_width=3).set_stroke(theme.text).set_fill(theme.text, opacity=0.6)
    _mark(ball, role="ball")
    string = _mark(Line(to(at(0)) + LEFT * 0.01, to(at(0))).set_stroke(theme.text, width=2.5), role="string")
    vec = {}
    if vectors:
        vec = {"velocity": _Vector(d, "velocity", theme.primary, scale),
               "force": _Vector(d, "centripetal", theme.accent, scale)}
        _mark(vec["force"].arrow, role="force")
    center = to((0, 0))

    def step(t: float) -> None:
        here = to(at(t))
        ball.move_to(here)
        if t <= spin:
            string.put_start_and_end_on(center, here)
        if vec:
            vec["velocity"].put(here, here + tangent(t) * OV_LEN * scale)
            if t <= spin:
                inward = (center - here) / max(np.linalg.norm(center - here), 1e-9)
                vec["force"].put(here, here + inward * OF_LEN * scale)

    step(0.0)
    _show(d, string, ball, *(v.group for v in vec.values()), run_time=0.7, seed=4)
    moving = VGroup(string, ball, *(v.group for v in vec.values()))
    _run_clock(d, moving, spin, step)
    shown = [card, loop, hub, ball]
    if release:
        broken = [string, *([vec["force"].group] if vec else [])]
        d.play(*[style.dissolve(m, run_time=d.t(0.5)) for m in broken])
        d.scene.remove(*VGroup(*broken).get_family())
        path = DashedLine(to(at(spin)), to(at(spin + flight)), dash_length=0.12)
        path.set_stroke(theme.primary, width=3, opacity=0.8)
        flying = VGroup(ball, *([vec["velocity"].group] if vec else []))
        _run_clock(d, flying, flight, step, start=spin, seconds=1.6)
        _show(d, path, run_time=0.6, seed=9)
        shown += [path, *([vec["velocity"].group] if vec else [])]
    else:
        shown += [string, *(v.group for v in vec.values())]
    if lines is not None:
        for i, line in enumerate(lines):
            _show(d, line, run_time=0.7, seed=i)
        shown.append(lines)
    _finish(d, shown, caption, cap)



# -- synced displays: one clock moves the body and its panels --------------------------------
def _corners(to: Callable[[Any], np.ndarray], points: list) -> list[np.ndarray]:
    return [to(p) for p in points]


def _bar(x: float, base: float, height: float, width: float) -> list[tuple[float, float]]:
    """Corners of a bar standing on ``base`` (design units); zero height is a flat line."""
    left, right = x - width / 2, x + width / 2
    return [(left, base), (right, base), (right, base + height), (left, base + height), (left, base)]


# -- motion_ramp: potential energy becomes kinetic energy ------------------------------------
RAMP_W, RAMP_H = 4.0, 2.6  # largest design run and height of the ramp
BALL_R = 0.25
BAR_W, BAR_H = 0.7, 2.6  # energy bars: width, height of the total


@handler("motion_ramp")
def motion_ramp(d: Any, height: float, angle: float, mass: float, g: float, readout: bool,
                caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    wide = _wide(d)
    r = ramp(height, angle, g)
    theta = math.radians(angle)
    sin, cos = math.sin(theta), math.cos(theta)
    u = min(RAMP_W * math.tan(theta) / height, RAMP_H / height)
    top, run = height * u, height / math.tan(theta) * u
    slope = Polygon([0, 0, 0], [run, 0, 0], [0, top, 0], stroke_width=3)
    _mark(slope.set_stroke(theme.text, opacity=0.9).set_fill(theme.muted, opacity=0.2), role="ramp")
    ground = Line([-0.7, 0, 0], [run + 0.8, 0, 0]).set_stroke(theme.text, width=3, opacity=0.8)
    ruler = VGroup(Line([-0.35, 0, 0], [-0.35, top, 0]), Line([-0.47, top, 0], [-0.23, top, 0]))
    ruler.set_stroke(theme.muted, width=2)
    mark = _text(d, f"h = {fmt(height)} m", theme.muted).next_to(ruler[0], LEFT, buff=0.2)
    start = np.array([0.0, top, 0.0]) + np.array([sin, cos, 0.0]) * BALL_R
    along = np.array([cos, -sin, 0.0]) * (top + BALL_R * cos - BALL_R) / sin  # centre run to the corner

    def centre(s: float) -> np.ndarray:
        return start + along * s / r["length"]

    disc = Circle(radius=BALL_R, stroke_width=3).set_stroke(theme.text).set_fill(theme.muted, opacity=0.55)
    stripe = Line(LEFT * (BALL_R - 0.05), RIGHT * (BALL_R - 0.05)).set_stroke(theme.text, width=3)
    ball = _mark(VGroup(disc, stripe).move_to(centre(0.0)), role="body")
    figure = VGroup(slope, ground, ruler, mark, ball)

    total = mass * g * height
    colors = [theme.secondary, theme.primary, theme.accent]
    names = [_text(d, n, c) for n, c in zip(("potencial", "cinética", "total"), colors)]
    probe = d.text(joules(total) if total >= 100 else f"{int(total)}.88 J", LABEL_SIZE)
    col = max(max(n.width for n in names), probe.width) + 0.4
    lines = _lines(d, energy_lines(mass, height, g), theme.math) if readout else None
    if lines is not None:
        lines.next_to(figure, DOWN, buff=0.45).align_to(figure, LEFT)
    if wide:  # bars right of the ramp and of the readout under it
        left = VGroup(figure, *([lines] if lines is not None else []))
        base, first = 0.0, max(run + 0.8, left.get_right()[0]) + 0.8 + col / 2
    else:
        base, first = -0.6 - BAR_H, run / 2 - col
    xs = [first + i * col for i in range(3)]
    baseline = Line([xs[0] - col / 2, base, 0], [xs[-1] + col / 2, base, 0]).set_stroke(theme.text, width=3)
    bars = []
    for x, c, role, value in zip(xs, colors, ("bar_pe", "bar_ke", "bar_total"), (total, 0.0, total)):
        bar = VMobject().set_points_as_corners([[*p, 0] for p in _bar(x, base, BAR_H * value / total, BAR_W)])
        bars.append(_mark(bar.set_stroke(c, width=2).set_fill(c, opacity=0.75), role=role))
    live = [_Live(d, joules(v), theme.text) for v in (total, 0.0, total)]
    for x, name, lv in zip(xs, names, live):
        name.move_to([x, base - 0.15 - name.height / 2, 0])
        lv.mob.move_to([x - probe.width / 2, name.get_bottom()[1] - 0.12, 0], aligned_edge=UL)
    panel = VGroup(baseline, *bars, *names, *(lv.mob for lv in live))
    stack = [figure, panel]
    if lines is not None:
        if not wide:
            lines.next_to(VGroup(figure, panel), DOWN, buff=0.45).align_to(figure, LEFT)
        stack.append(lines)
    cap = _caption(d, caption)
    if cap:
        cap.next_to(VGroup(*stack), DOWN, buff=0.45)
    layout = VGroup(*stack, *([cap] if cap else []))
    card, to, scale = _card(d, layout)
    for lv in live:
        lv.scale = scale

    _trace(d, ground, slope)
    _show(d, ruler, mark, run_time=0.6)
    _show(d, ball, baseline, *bars, *names, *(lv.mob for lv in live), run_time=0.8, seed=4)
    shown = [card, slope, ground, ruler, mark, baseline, *bars, *names, *(lv.mob for lv in live), ball]
    if lines is not None:
        _show(d, lines[0], run_time=0.7, seed=5)
        shown.append(lines[0])
    moving = VGroup(ball, *bars, *(lv.mob for lv in live))
    rolled = [0.0]

    def step(t: float) -> None:
        s = ramp_state(mass, height, angle, g, t)
        ball.shift(to(centre(s["s"])) - disc.get_center())
        run_d = s["s"] / r["length"] * float(np.linalg.norm(along))
        stripe.rotate(-(run_d - rolled[0]) / BALL_R, about_point=disc.get_center())
        rolled[0] = run_d
        for x, bar, lv, value in zip(xs, bars, live, (s["pe"], s["ke"], s["total"])):
            bar.set_points_as_corners(_corners(to, _bar(x, base, BAR_H * value / total, BAR_W)))
            lv.set(joules(value))

    _run_clock(d, moving, r["time"], step)
    if lines is not None:
        for i, line in enumerate(lines[1:], start=1):
            _show(d, line, run_time=0.7, seed=i)
        shown.extend(lines[1:])
    _finish(d, shown, caption, cap)


# -- motion_spring: x(t), v(t) and the phase ellipse on one clock ------------------------------
SPRING_EQ, SPRING_AMP, BLOCK = 2.2, 1.0, 0.7  # design: block's left edge at rest, amplitude, side
COILS, COIL_H, LEAD = 9, 0.16, 0.15
PANEL_W, PANEL_H = 3.0, 1.6  # x(t) and v(t) panels
PHASE_X, PHASE_V = 1.1, 0.7  # half extents of the phase ellipse
CURVE = 0.9  # fraction of a panel's half height the curves reach
PER_PERIOD = 64  # curve samples per period


def _coil(right: float, y: float) -> list[tuple[float, float]]:
    """A zigzag spring from the wall (x = 0) to ``right`` (design units)."""
    xs = np.linspace(LEAD, right - LEAD, 2 * COILS + 1)
    zig = [(float(x), y + (COIL_H if i % 2 else -COIL_H)) for i, x in enumerate(xs[1:-1], start=1)]
    return [(0.0, y), (LEAD, y), *zig, (right - LEAD, y), (right, y)]


def _time_panel(d: Any, title: str, color: str, values: list[float], role: str) -> tuple[VGroup, list, VMobject]:
    """Axes, title and the full curve of a panel whose local origin is the left end of its t axis."""
    theme = d.theme
    axis = _mark(Line([0, 0, 0], [PANEL_W, 0, 0]).set_stroke(theme.muted, width=2), role=f"{role}_axis")
    yaxis = Line([0, -PANEL_H / 2, 0], [0, PANEL_H / 2, 0]).set_stroke(theme.muted, width=2)
    name = _text(d, "t", theme.muted).next_to(axis, RIGHT, buff=0.12)
    head = _text(d, title, color).move_to([0, PANEL_H / 2 + 0.15, 0], aligned_edge=DOWN + LEFT)
    n = len(values) - 1
    full = VMobject().set_points_as_corners(
        [[PANEL_W * i / n, CURVE * PANEL_H / 2 * v, 0] for i, v in enumerate(values)])
    full.set_stroke(color, width=4)
    return VGroup(axis, yaxis, name, head, full), [axis, yaxis, name, head], full


@handler("motion_spring")
def motion_spring(d: Any, mass: float, k: float, amplitude: float, periods: float, readout: bool,
                  caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    wide = _wide(d)
    sp = spring(mass, k, amplitude)
    total = periods * sp["period"]
    ts = np.linspace(0, total, max(32, round(PER_PERIOD * periods)) + 1)
    states = [spring_state(mass, k, amplitude, float(t)) for t in ts]
    xn = [s["x"] / amplitude for s in states]
    vn = [s["v"] / sp["vmax"] for s in states]

    y = BLOCK / 2
    wall = Line([0, 0, 0], [0, 1.0, 0]).set_stroke(theme.text, width=4)
    floor = Line([0, 0, 0], [SPRING_EQ + SPRING_AMP + BLOCK + 0.3, 0, 0]).set_stroke(theme.text, width=3,
                                                                                       opacity=0.8)
    rest = SPRING_EQ + BLOCK / 2
    tick = _mark(Line([rest, -0.08, 0], [rest, -0.3, 0]).set_stroke(theme.muted, width=3), role="equilibrium")
    zero = _text(d, "x = 0", theme.muted).next_to(tick, DOWN, buff=0.1)
    block = RoundedRectangle(corner_radius=0.06, width=BLOCK, height=BLOCK, stroke_width=3)
    block = _mark(block.set_stroke(theme.text).set_fill(theme.muted, opacity=0.55).move_to(
        [SPRING_EQ + SPRING_AMP * xn[0] + BLOCK / 2, y, 0]), role="body")
    coil = VMobject().set_points_as_corners([[*p, 0] for p in _coil(SPRING_EQ + SPRING_AMP * xn[0], y)])
    coil.set_stroke(theme.text, width=3)
    reach = _bounds([[0, -0.3], [SPRING_EQ + SPRING_AMP + BLOCK + 0.3, 1.0]])
    figure = VGroup(wall, floor, tick, zero, block, coil, reach)

    clock = _Live(d, _seconds(0.0), theme.text)
    lines = _lines(d, spring_lines(mass, k), theme.math) if readout else None
    side = VGroup(clock.mob, *([lines] if lines is not None else [])).arrange(DOWN, buff=0.3, aligned_edge=LEFT)
    xp, x_parts, x_full = _time_panel(d, "posición x(t)", theme.secondary, xn, "x")
    vp, v_parts, v_full = _time_panel(d, "velocidad v(t)", theme.primary, vn, "v")
    hx = Line([-PHASE_X - 0.25, 0, 0], [PHASE_X + 0.25, 0, 0]).set_stroke(theme.muted, width=2)
    vy = Line([0, -PHASE_V - 0.2, 0], [0, PHASE_V + 0.2, 0]).set_stroke(theme.muted, width=2)
    x_name = _text(d, "x", theme.muted).next_to(hx, RIGHT, buff=0.12)
    v_name = _text(d, "v", theme.muted).next_to(vy, UP, buff=0.1)
    p_head = _text(d, "espacio de fases", theme.accent).move_to(
        [-PHASE_X - 0.25, v_name.get_top()[1] + 0.15, 0], aligned_edge=DOWN + LEFT)
    p_full = VMobject().set_points_as_corners([[PHASE_X * a, PHASE_V * b, 0] for a, b in zip(xn, vn)])
    p_full.set_stroke(theme.accent, width=4)
    pp = VGroup(hx, vy, x_name, v_name, p_head, p_full)
    p_parts = [hx, vy, x_name, v_name, p_head]
    if wide:
        side.next_to(figure, RIGHT, buff=0.9)
        panels = VGroup(xp, vp, pp).arrange(RIGHT, buff=0.8, aligned_edge=DOWN)
        panels.next_to(VGroup(figure, side), DOWN, buff=0.5)
    else:
        side.next_to(figure, DOWN, buff=0.45).align_to(figure, LEFT)
        panels = VGroup(VGroup(xp, vp).arrange(DOWN, buff=0.5, aligned_edge=LEFT), pp)
        panels.arrange(RIGHT, buff=0.6).next_to(VGroup(figure, side), DOWN, buff=0.5)
    cap = _caption(d, caption)
    stack = [figure, side, panels]
    if cap:
        cap.next_to(VGroup(*stack), DOWN, buff=0.45)
    layout = VGroup(*stack, *([cap] if cap else []))
    card, to, scale = _card(d, layout)
    clock.scale = scale
    origins = {"x": x_parts[0].get_start().copy(), "v": v_parts[0].get_start().copy(),
               "phase": (hx.get_start() + hx.get_end()) / 2}

    _trace(d, wall, floor)
    _show(d, tick, zero, block, coil, clock.mob, run_time=0.7)
    _show(d, *x_parts, *v_parts, *p_parts, run_time=0.8, seed=4)
    trails, dots = {}, {}
    for key, full, color in (("x", x_full, theme.secondary), ("v", v_full, theme.primary),
                             ("phase", p_full, theme.accent)):
        trail = full.copy()
        trail.pointwise_become_partial(full, 0, 0)
        trails[key] = _mark(trail, role=f"{key}_curve")
        dots[key] = _mark(Dot(radius=0.07 * scale, stroke_width=0).set_fill(color, opacity=1), role=f"{key}_dot")
    d.scene.add(*trails.values())
    shift = [xn[0] * SPRING_AMP]

    def step(t: float) -> None:
        s = spring_state(mass, k, amplitude, t)
        xa, va = s["x"] / amplitude, s["v"] / sp["vmax"]
        block.shift(to((xa * SPRING_AMP, 0)) - to((shift[0], 0)))
        shift[0] = xa * SPRING_AMP
        coil.set_points_as_corners(_corners(to, _coil(SPRING_EQ + shift[0], y)))
        for key, full in (("x", x_full), ("v", v_full), ("phase", p_full)):
            trails[key].pointwise_become_partial(full, 0, max(t / total, 1e-4))
        along = PANEL_W * t / total
        dots["x"].move_to(origins["x"] + np.array([along, CURVE * PANEL_H / 2 * xa, 0]) * scale)
        dots["v"].move_to(origins["v"] + np.array([along, CURVE * PANEL_H / 2 * va, 0]) * scale)
        dots["phase"].move_to(origins["phase"] + np.array([PHASE_X * xa, PHASE_V * va, 0]) * scale)
        clock.set(_seconds(t))

    step(0.0)
    _show(d, *dots.values(), run_time=0.5, seed=2)
    moving = VGroup(block, coil, *trails.values(), *dots.values(), clock.mob)
    _run_clock(d, moving, total, step)
    shown = [card, wall, floor, tick, zero, coil, block, clock.mob, *x_parts, *v_parts, *p_parts,
             *trails.values(), *dots.values()]
    if lines is not None:
        for i, line in enumerate(lines):
            _show(d, line, run_time=0.7, seed=i)
        shown.append(lines)
    _finish(d, shown, caption, cap)


# -- motion_relativity: a moving clock runs slow, a moving ruler is shorter -------------------
CLOCK_R = 0.55
RULER_L, RULER_H = 2.4, 0.3  # design length of 1 m at rest
RULER_GAP = 0.25  # from a ruler's end to its length label
TRAVEL = 2.6  # design run of the moving row
ROW_GAP = 0.55


def _hand(center: np.ndarray, seconds: float, length: float) -> np.ndarray:
    angle = math.pi / 2 - 2 * math.pi * seconds / DIAL
    return center + np.array([math.cos(angle), math.sin(angle), 0.0]) * length


@handler("motion_relativity")
def motion_relativity(d: Any, speed: float, effect: str, seconds: float, readout: bool,
                      caption: str | None) -> None:
    d.clear_stage()
    theme = d.theme
    wide = _wide(d)
    rel = relativity(speed, seconds)
    clocks, rulers = effect != "length", effect != "time"
    probe = d.text(f"t' = {seconds:.2f} s", LABEL_SIZE)
    width = 2 * CLOCK_R + 0.25 + probe.width if clocks else 0.0  # clock, then its digital time
    ruler_x = width + 0.7 if clocks else 0.0
    up = down = max(CLOCK_R if clocks else RULER_H / 2, probe.height / 2)
    titles = ["en reposo", f"a {fmt(speed)}c"]
    names = [_text(d, n, c) for n, c in zip(titles, (theme.secondary, theme.primary))]
    rows, y = [], 0.0
    for i, (name, role, color) in enumerate(zip(names, ("rest", "moving"), (theme.secondary, theme.primary))):
        if i:
            y -= rows[-1]["down"] + ROW_GAP + up + (0 if wide else name.height + 0.15)
        if wide:
            name.next_to([-0.4, y, 0], LEFT, buff=0)
        else:
            name.move_to([0, y + up + 0.15, 0], aligned_edge=DOWN + LEFT)
        parts: dict[str, Any] = {"y": y, "down": down, "name": name, "role": role}
        body = VGroup()
        if clocks:
            center = np.array([CLOCK_R, y, 0.0])
            face = Circle(radius=CLOCK_R, stroke_width=4).set_stroke(color).set_fill(color, opacity=0.08)
            face.move_to(center)
            ticks = VGroup(*(_mark(Line(_hand(center, s, CLOCK_R * 0.8), _hand(center, s, CLOCK_R * 0.95)),
                                   role="tick") for s in range(DIAL)))
            ticks.set_stroke(theme.text, width=2)
            hand = _mark(Line(center, _hand(center, 0.0, CLOCK_R * 0.75)).set_stroke(theme.accent, width=5),
                         role=f"hand_{role}")
            hub = Dot(center, radius=0.06, stroke_width=0).set_fill(theme.accent, opacity=1)
            digital = _Live(d, _seconds(0.0) if role == "rest" else "t' = 0.00 s", theme.text)
            digital.mob.move_to([2 * CLOCK_R + 0.25, y, 0], aligned_edge=LEFT)
            parts.update(center=center, hand=hand, digital=digital)
            body.add(face, ticks, hub, digital.mob)
        if rulers:
            bar = Rectangle(width=RULER_L, height=RULER_H, stroke_width=3).set_stroke(theme.text)
            bar.set_fill(color, opacity=0.35).move_to([ruler_x + RULER_L / 2, y, 0])
            marks = VGroup(*(_mark(Line([ruler_x + RULER_L * j / 10, y + RULER_H / 2, 0],
                                        [ruler_x + RULER_L * j / 10, y + RULER_H / 2 - (0.14 if j % 5 else 0.22), 0]),
                                   role="tick") for j in range(11)))
            marks.set_stroke(theme.text, width=2)
            ruler = VGroup(_mark(bar, role=f"ruler_{role}"), marks)
            label = (_text(d, "L₀ = 1 m", theme.text) if role == "rest" else _Live(d, "L = 1 m", theme.text))
            mob = label if role == "rest" else label.mob
            mob.move_to([ruler_x + RULER_L + RULER_GAP, y, 0], aligned_edge=LEFT)
            parts.update(ruler=ruler, length=label)
            body.add(ruler, mob)
        parts["body"] = body
        rows.append(parts)
    right = (ruler_x + RULER_L + RULER_GAP + probe.width) if rulers else width
    reach = _bounds([[0, rows[1]["y"] - down], [right + TRAVEL, rows[0]["y"] + up]])
    figure = VGroup(*names, *(r["body"] for r in rows), *(r["hand"] for r in rows if "hand" in r), reach)
    lines = _lines(d, relativity_lines(speed, seconds, effect), theme.math) if readout else None
    stack = [figure]
    if lines is not None:
        lines.next_to(figure, DOWN, buff=0.45).align_to(figure, LEFT)
        stack.append(lines)
    cap = _caption(d, caption)
    if cap:
        cap.next_to(VGroup(*stack), DOWN, buff=0.45)
    layout = VGroup(*stack, *([cap] if cap else []))
    card, to, scale = _card(d, layout)
    for r in rows:
        for key in ("digital", "length"):
            if isinstance(r.get(key), _Live):
                r[key].scale = scale

    hands = [r["hand"] for r in rows if "hand" in r]
    _show(d, *names, *(r["body"] for r in rows), *hands, run_time=0.9)
    shown = [card, *names, *(r["body"] for r in rows), *hands]
    rest_row, moving_row = rows
    if rulers:
        d.play(moving_row["ruler"].animate.stretch(rel["length"], 0, about_edge=LEFT), run_time=1.0)
        moving_row["length"].set(f"L = {fmt(rel['length'])} m")
        end = moving_row["ruler"][0].get_right()[0] + RULER_GAP * scale  # follow the contracted end
        moving_row["length"].mob.shift(RIGHT * (end - moving_row["length"].mob.get_left()[0]))
    moved = [0.0]

    def step(t: float) -> None:
        run = TRAVEL * t / seconds
        moving_row["body"].shift(to((run, 0)) - to((moved[0], 0)))
        moved[0] = run
        if clocks:
            for r, shown_t in ((rest_row, t), (moving_row, t / rel["gamma"])):
                center = to(r["center"] + RIGHT * (run if r is moving_row else 0.0))
                r["hand"].put_start_and_end_on(center, _hand(center, shown_t, CLOCK_R * 0.75 * scale))
            rest_row["digital"].set(_seconds(t))
            moving_row["digital"].set(f"t' = {t / rel['gamma']:.2f} s")

    moving = VGroup(moving_row["body"], *hands)
    _run_clock(d, moving, seconds, step)
    if lines is not None:
        for i, line in enumerate(lines):
            _show(d, line, run_time=0.7, seed=i)
        shown.append(lines)
    _finish(d, shown, caption, cap)
