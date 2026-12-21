"""Built-in line icons drawn with Manim primitives (stroke only, rounded caps and joints).

``icon(name, color, size)`` returns a :class:`~manim.VGroup` centered at ORIGIN whose larger
side is exactly ``size`` (it fits a ``size`` x ``size`` box). Shapes are designed in a unit box
and scaled; the stroke width follows ``size``.
"""

from __future__ import annotations

from typing import Callable

import numpy as np
from manim import (
    DOWN,
    ORIGIN,
    PI,
    TAU,
    Arc,
    Circle,
    Difference,
    Ellipse,
    Line,
    Polygon,
    RoundedRectangle,
    Square,
    Union,
    VGroup,
    VMobject,
)
from manim.constants import CapStyleType, LineJointType

STROKE_PER_UNIT = 5.0  # stroke width for a size-1 icon (0.55 -> ~2.75, as in the samples)


def _poly(*points: tuple[float, float]) -> VMobject:
    """Open polyline through ``points``."""
    return VMobject().set_points_as_corners([[x, y, 0] for x, y in points])


def _line(a: tuple[float, float], b: tuple[float, float]) -> Line:
    return Line([a[0], a[1], 0], [b[0], b[1], 0])


def _cpu() -> VGroup:
    s = 0.7
    body = RoundedRectangle(width=s, height=s, corner_radius=0.08)
    core = Square(s * 0.4)
    pins = VGroup()
    for k in (-1, 0, 1):
        o = k * s * 0.25
        h, e = s / 2, s / 2 + 0.15
        pins.add(_line((o, h), (o, e)), _line((o, -h), (o, -e)),
                 _line((h, o), (e, o)), _line((-h, o), (-e, o)))
    return VGroup(body, core, pins)


def _database() -> VGroup:
    w = 0.8
    top = Ellipse(width=w, height=w * 0.3)
    mid = Arc(radius=1, start_angle=PI, angle=PI).stretch_to_fit_width(w)
    mid.stretch_to_fit_height(w * 0.15).shift(DOWN * w * 0.35)
    bot = mid.copy().shift(DOWN * w * 0.35)
    sides = VGroup(_line((-w / 2, 0), (-w / 2, -w * 0.7)), _line((w / 2, 0), (w / 2, -w * 0.7)))
    return VGroup(top, mid, bot, sides)


def _bolt() -> VGroup:
    pts = [(0.1, 0.5), (-0.25, -0.05), (0.02, -0.05), (-0.1, -0.5), (0.25, 0.08), (-0.02, 0.08)]
    return VGroup(Polygon(*[[x, y, 0] for x, y in pts]))


def _mail() -> VGroup:
    body = RoundedRectangle(width=1.0, height=0.7, corner_radius=0.08)
    flap = _poly((-0.46, 0.3), (0, -0.05), (0.46, 0.3))
    return VGroup(body, flap)


def _inbox() -> VGroup:
    body = RoundedRectangle(width=1.0, height=0.8, corner_radius=0.08)
    tray = _poly((-0.5, -0.05), (-0.18, -0.05), (-0.1, -0.18), (0.1, -0.18), (0.18, -0.05),
                 (0.5, -0.05))
    return VGroup(body, tray)


def _send() -> VGroup:
    plane = Polygon([-0.5, 0.05, 0], [0.5, 0.45, 0], [0.1, -0.5, 0], [-0.05, -0.08, 0])
    fold = _line((-0.05, -0.08), (0.5, 0.45))
    return VGroup(plane, fold)


def _pencil() -> VGroup:
    body = Polygon([-0.08, -0.08, 0], [0.32, 0.32, 0], [0.5, 0.14, 0], [0.1, -0.26, 0])
    tip = Polygon([-0.08, -0.08, 0], [0.1, -0.26, 0], [-0.2, -0.38, 0])
    band = _line((0.22, 0.22), (0.4, 0.04))
    return VGroup(body, tip, band)


def _check() -> VGroup:
    return VGroup(_poly((-0.5, 0.0), (-0.15, -0.35), (0.5, 0.3)))


def _user() -> VGroup:
    head = Circle(radius=0.22).shift([0, 0.24, 0])
    shoulders = Arc(radius=0.4, start_angle=0, angle=PI).stretch_to_fit_height(0.35)
    shoulders.move_to([0, -0.3, 0])
    return VGroup(head, shoulders)


def _shield() -> VGroup:
    outline = Polygon([0, 0.5, 0], [0.4, 0.35, 0], [0.38, -0.05, 0], [0, -0.5, 0],
                      [-0.38, -0.05, 0], [-0.4, 0.35, 0])
    return VGroup(outline)


def _cloud() -> VGroup:
    puffs = Union(
        Circle(radius=0.22).move_to([-0.25, -0.05, 0]),
        Circle(radius=0.3).move_to([0.02, 0.08, 0]),
        Circle(radius=0.2).move_to([0.3, -0.07, 0]),
        RoundedRectangle(width=0.9, height=0.3, corner_radius=0.15).move_to([0.02, -0.12, 0]),
    )
    return VGroup(puffs)


def _sun() -> VGroup:
    disc = Circle(radius=0.2)
    rays = VGroup(*[
        _line((0.3 * np.cos(a), 0.3 * np.sin(a)), (0.45 * np.cos(a), 0.45 * np.sin(a)))
        for a in np.arange(8) * TAU / 8
    ])
    return VGroup(disc, rays)


def _moon() -> VGroup:
    crescent = Difference(Circle(radius=0.45), Circle(radius=0.38).move_to([0.25, 0.18, 0]))
    return VGroup(crescent)


def _mic() -> VGroup:
    capsule = RoundedRectangle(width=0.36, height=0.6, corner_radius=0.18).shift([0, 0.2, 0])
    cradle = Arc(radius=0.3, start_angle=PI, angle=PI).shift([0, 0.08, 0])
    stand = _line((0, -0.22), (0, -0.42))
    base = _line((-0.18, -0.42), (0.18, -0.42))
    return VGroup(capsule, cradle, stand, base)


def _laptop() -> VGroup:
    screen = RoundedRectangle(width=0.8, height=0.5, corner_radius=0.06).shift([0, 0.1, 0])
    base = _poly((-0.4, -0.15), (-0.5, -0.3), (0.5, -0.3), (0.4, -0.15))
    return VGroup(screen, base)


def _layers() -> VGroup:
    top = Polygon([0, 0.45, 0], [0.5, 0.2, 0], [0, -0.05, 0], [-0.5, 0.2, 0])
    mid = _poly((-0.5, 0.0), (0, -0.25), (0.5, 0.0))
    low = _poly((-0.5, -0.2), (0, -0.45), (0.5, -0.2))
    return VGroup(top, mid, low)


def _calendar() -> VGroup:
    body = RoundedRectangle(width=0.9, height=0.8, corner_radius=0.08).shift([0, -0.08, 0])
    header = _line((-0.45, 0.14), (0.45, 0.14))
    rings = VGroup(_line((-0.22, 0.24), (-0.22, 0.42)), _line((0.22, 0.24), (0.22, 0.42)))
    days = VGroup(*[
        _line((x - 0.06, y), (x + 0.06, y)) for y in (-0.08, -0.28) for x in (-0.24, 0.0, 0.24)
    ])
    return VGroup(body, header, rings, days)


def _server() -> VGroup:
    units = VGroup()
    for y in (0.22, -0.22):
        units.add(RoundedRectangle(width=0.9, height=0.38, corner_radius=0.07).shift([0, y, 0]))
        units.add(_line((-0.3, y), (-0.22, y)), _line((0.12, y), (0.3, y)))
    return units


_BUILDERS: dict[str, Callable[[], VGroup]] = {
    "cpu": _cpu,
    "database": _database,
    "bolt": _bolt,
    "mail": _mail,
    "inbox": _inbox,
    "send": _send,
    "pencil": _pencil,
    "check": _check,
    "user": _user,
    "shield": _shield,
    "cloud": _cloud,
    "sun": _sun,
    "moon": _moon,
    "mic": _mic,
    "laptop": _laptop,
    "layers": _layers,
    "calendar": _calendar,
    "server": _server,
}

ICONS: tuple[str, ...] = tuple(_BUILDERS)


def icon(name: str, color: str, size: float = 1.0) -> VGroup:
    """Line icon ``name`` in ``color``, centered at ORIGIN, larger side equal to ``size``."""
    if name not in _BUILDERS:
        raise ValueError(f"unknown icon '{name}'; valid: {', '.join(ICONS)}")
    mob = _BUILDERS[name]()
    mob.scale(size / max(mob.width, mob.height)).move_to(ORIGIN)
    for part in mob.family_members_with_points():
        part.set_fill(opacity=0)
        part.set_stroke(color, width=STROKE_PER_UNIT * size, opacity=1)
        part.set_cap_style(CapStyleType.ROUND)
        part.joint_type = LineJointType.ROUND
    return mob
