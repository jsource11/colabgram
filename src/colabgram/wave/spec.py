"""Primitive specs of the wave engine (manim-free).

A transverse wave on a rope, sound as compressions and rarefactions of the air, two point
sources interfering and Young's double slit. Also hosts the deterministic values the renderer
draws (crest and trough positions, air layers, bright and dark lines, the orders on the
screen and their intensity), so they can be tested without rendering. Lengths are in scene
design units; the rope is labelled in metres.
"""

from __future__ import annotations

import math
from typing import Any, Callable

from ..primitives import Param, Primitive

ROPE_LENGTH = 8.0  # metres of rope drawn
SOUND_DISTANCE = 7.0  # speaker to ear
LAYERS_PER_WAVE = 8  # air layers (arcs) per wavelength at rest
SQUEEZE = 0.6  # peak displacement gradient s0·k of the air (< 1: layers never cross)
LABEL_WINDOW = (2.5, 5.5)  # where the compression and rarefaction labels may sit
FIELD = (5.0, 2.5)  # interference field: x from 0 to FIELD[0], |y| up to FIELD[1]
SLIT_SCREEN = 4.0  # barrier to screen
MAX_SOURCE_RATIO = 5  # separation / wavelength for two sources
MAX_SLIT_RATIO = 6  # separation / wavelength for the double slit (bands stay apart)
MAX_ORDERS = 3


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _between(lo: float, hi: float) -> Callable[[Any], float]:
    def check(value: Any) -> float:
        if not _is_number(value) or not lo <= value <= hi:
            raise ValueError(f"must be a number between {lo:g} and {hi:g}")
        return float(value)

    return check


def _orders(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= MAX_ORDERS:
        raise ValueError(f"must be an integer between 1 and {MAX_ORDERS}")
    return int(value)


def fmt(x: float) -> str:
    """A number as a person writes it: 2.0 -> '2', 1.5 -> '1.5', 1/3 -> '0.33'."""
    return f"{round(x, 2):g}"


# -- rope: transverse wave ------------------------------------------------------------------
def wave_speed(frequency: float, wavelength: float) -> float:
    return frequency * wavelength


def speed_tex(frequency: float, wavelength: float) -> str:
    v = wave_speed(frequency, wavelength)
    return (f"v = f \\cdot \\lambda = {fmt(frequency)}\\ \\mathrm{{Hz}} \\cdot {fmt(wavelength)}\\ "
            f"\\mathrm{{m}} = {fmt(v)}\\ \\mathrm{{m/s}}")


def lambda_tex(wavelength: float) -> str:
    return f"\\lambda = {fmt(wavelength)}\\ \\mathrm{{m}}"


def amplitude_tex(amplitude: float) -> str:
    return f"A = {fmt(amplitude)}\\ \\mathrm{{m}}"


def rope_y(x: float, wavelength: float, amplitude: float, phase: float) -> float:
    """Height of the rope at ``x``; the wave travels right as ``phase`` grows."""
    return amplitude * math.sin(2 * math.pi * x / wavelength - phase)


def _every(start: float, step: float, end: float) -> list[float]:
    out, n = [], 0
    while start + n * step <= end + 1e-9:
        out.append(round(start + n * step, 9))
        n += 1
    return out


def crests(wavelength: float, length: float = ROPE_LENGTH) -> list[float]:
    """Crest positions at phase 0 (and every whole period)."""
    return _every(wavelength / 4, wavelength, length)


def troughs(wavelength: float, length: float = ROPE_LENGTH) -> list[float]:
    return _every(3 * wavelength / 4, wavelength, length)


def rope_marks(wavelength: float) -> dict[str, Any]:
    """Where the labels go: λ spans the first two crests, 'cresta' tops the last crest,
    'valle' the first trough; the tracked particle sits on the second crest."""
    c, t = crests(wavelength), troughs(wavelength)
    return {"span": (c[0], c[1]), "crest": c[-1], "trough": t[0], "particle": c[1]}


# -- sound: compressions and rarefactions ------------------------------------------------------
def _sound(wavelength: float) -> tuple[float, float, float]:
    """(wave number k, layer gap at rest, peak displacement s0)."""
    k = 2 * math.pi / wavelength
    return k, wavelength / LAYERS_PER_WAVE, SQUEEZE / k


def sound_phases(wavelength: float) -> tuple[float, float]:
    """(phase when the front reaches the ear, phase two periods later)."""
    arrive = 2 * math.pi * SOUND_DISTANCE / wavelength
    return arrive, arrive + 4 * math.pi


def _rest(wavelength: float) -> list[float]:
    _, gap, s0 = _sound(wavelength)
    count = int((SOUND_DISTANCE - s0) / gap + 1e-9)
    return [i * gap for i in range(1, count + 1)]


def air_layers(wavelength: float, phase: float) -> list[float]:
    """Positions of the air layers: each one oscillates about its rest place once the front
    (at x = phase / k) has passed it; ahead of the front the air is still."""
    k, _, s0 = _sound(wavelength)
    front = phase / k
    return [x0 + (s0 * math.sin(k * x0 - phase) if x0 <= front else 0.0) for x0 in _rest(wavelength)]


def layer_density(layers: list[float], wavelength: float) -> list[float]:
    """Density of each layer relative to still air: rest gap / gap to its neighbours."""
    _, gap, _ = _sound(wavelength)
    out = []
    for i, x in enumerate(layers):
        lo = layers[i - 1] if i > 0 else x - (layers[i + 1] - x)
        hi = layers[i + 1] if i + 1 < len(layers) else x + (x - layers[i - 1])
        out.append(float(2 * gap / (hi - lo)))
    return out


def diaphragm(wavelength: float, phase: float) -> float:
    """Displacement of the speaker cone, the layer at x = 0."""
    _, _, s0 = _sound(wavelength)
    return s0 * math.sin(-phase)


def sound_zones(wavelength: float, phase: float) -> dict[str, list[float]]:
    """Centres of the compressions (densest air) and rarefactions behind the front."""
    k, _, _ = _sound(wavelength)
    end = min(phase / k, SOUND_DISTANCE)

    def at(offset: float) -> list[float]:  # k·x - phase = offset (mod 2π)
        first = ((phase + offset) / k) % wavelength
        return [x for x in _every(first, wavelength, end) if x > 0]

    return {"compressions": at(math.pi), "rarefactions": at(0.0)}


def zone_marks(wavelength: float, phase: float) -> tuple[float, float]:
    """The labelled compression and rarefaction: inside LABEL_WINDOW, nearest its middle."""
    lo, hi = LABEL_WINDOW
    mid = (lo + hi) / 2
    zones = sound_zones(wavelength, phase)
    pick = [min((x for x in zones[key] if lo <= x <= hi), key=lambda x: abs(x - mid))
            for key in ("compressions", "rarefactions")]
    return pick[0], pick[1]


# -- interference: two sources and the double slit ---------------------------------------------
def path_difference(x: float, y: float, separation: float) -> float:
    """r2 - r1: distance to the lower source minus distance to the upper one."""
    half = separation / 2
    return math.hypot(x, y + half) - math.hypot(x, y - half)


def source_intensity(x: float, y: float, separation: float, wavelength: float) -> float:
    """Time-averaged brightness of two in-phase sources, 1 bright, 0 dark."""
    return math.cos(math.pi * path_difference(x, y, separation) / wavelength) ** 2


def antinodal(separation: float, wavelength: float) -> list[int]:
    """Orders m of the bright (constructive) lines: path difference mλ < d."""
    top = math.ceil(separation / wavelength - 1e-9) - 1
    return list(range(-top, top + 1))


def nodal(separation: float, wavelength: float) -> list[float]:
    """Orders m + 1/2 of the dark (destructive) lines: path difference (m + 1/2)λ < d."""
    top = math.ceil(separation / wavelength - 0.5 - 1e-9) - 1
    halves = [m + 0.5 for m in range(0, top + 1)]
    return [-h for h in reversed(halves)] + halves


def hyperbola(delta: float, separation: float, x_max: float = FIELD[0], y_max: float = FIELD[1],
              samples: int = 60) -> list[tuple[float, float]]:
    """Points of the line where r2 - r1 = ``delta`` (|delta| < separation), from the sources'
    axis (x = 0) out to the field edge."""
    if abs(delta) < 1e-12:
        return [(0.0, 0.0), (x_max, 0.0)]
    a, c = delta / 2, separation / 2
    b = math.sqrt(c * c - a * a)
    end = math.asinh(x_max / b)
    if abs(a) * math.cosh(end) > y_max:
        end = math.acosh(y_max / abs(a))
    return [(b * math.sinh(t), a * math.cosh(t))
            for t in (end * i / (samples - 1) for i in range(samples))]


def crest_radii(phase: float, wavelength: float, r_max: float) -> list[float]:
    """Radii of the crests out of a source that started at phase 0, largest first."""
    front = wavelength * phase / (2 * math.pi)
    out, n = [], 0
    while front - n * wavelength > 1e-9:
        r = front - n * wavelength
        if r <= r_max:
            out.append(r)
        n += 1
    return out


def arc_segments(cx: float, cy: float, r: float, x_max: float = FIELD[0], y_max: float = FIELD[1],
                 samples: int = 48) -> list[list[tuple[float, float]]]:
    """The right half of the circle (cx, cy, r) clipped to the field (x <= x_max,
    |y| <= y_max), as 0, 1 or 2 pieces of points on the circle."""
    lo_s, hi_s = (-y_max - cy) / r, (y_max - cy) / r
    if lo_s > 1 or hi_s < -1:
        return []
    lo, hi = math.asin(max(-1.0, lo_s)), math.asin(min(1.0, hi_s))
    spans = [(lo, hi)]
    if r > x_max - cx:  # the middle of the arc is past the right edge
        cut = math.acos((x_max - cx) / r)
        spans = [(lo, min(hi, -cut)), (max(lo, cut), hi)]
    out = []
    for a, b in spans:
        if b - a > 1e-9:
            out.append([(cx + r * math.cos(a + (b - a) * i / (samples - 1)),
                         cy + r * math.sin(a + (b - a) * i / (samples - 1))) for i in range(samples)])
    return out


def plane_crests(phase: float, wavelength: float, width: float) -> list[float]:
    """Crests of the plane wave reaching the barrier at x = 0, from x = -width; a crest is at
    the barrier whenever phase is a whole number of periods."""
    lead = (phase / (2 * math.pi)) % 1.0 * wavelength
    out, j = [], 0
    while lead - j * wavelength >= -width - 1e-9:
        x = lead - j * wavelength
        if x <= 1e-9:
            out.append(x)
        j += 1
    return out


def slit_orders(separation: float, wavelength: float, orders: int,
                screen: float = SLIT_SCREEN) -> list[tuple[int, float]]:
    """(m, y on the screen) of the maxima d·sinθ = mλ, m from -orders to orders."""
    return [(m, screen * math.tan(math.asin(m * wavelength / separation)))
            for m in range(-orders, orders + 1)]


def slit_intensity(y: float, separation: float, wavelength: float, screen: float = SLIT_SCREEN) -> float:
    """Brightness on the screen: two-slit fringes cos²(π d sinθ / λ) under the single-slit
    envelope of slits a = d/4 wide (bright bands fade going out)."""
    sin = y / math.hypot(y, screen)
    beta = math.pi * separation * sin / wavelength
    alpha = math.pi * separation / 4 * sin / wavelength
    envelope = 1.0 if abs(alpha) < 1e-12 else (math.sin(alpha) / alpha) ** 2
    return math.cos(beta) ** 2 * envelope


def slit_lines(separation: float, wavelength: float) -> list[str]:
    """The maximum condition, then the first order worked out (one short line each)."""
    return ["d \\cdot \\sin\\theta = m\\lambda",
            "m = 1:\\ \\sin\\theta_1 = \\lambda / d",
            f"\\sin\\theta_1 = {fmt(wavelength)} / {fmt(separation)} = {fmt(wavelength / separation)}"]


def order_tex(m: int) -> str:
    return f"m = {m}"


# -- cross-parameter checks -----------------------------------------------------------------
def _sources_fit(params: dict[str, Any]) -> None:
    d, lam = params["separation"], params["wavelength"]
    ratio = d / lam
    if not 1 - 1e-9 <= ratio <= MAX_SOURCE_RATIO + 1e-9:
        raise ValueError(f"'separation' must be 1 to {MAX_SOURCE_RATIO} times 'wavelength' "
                         f"(got {d:g} / {lam:g} = {ratio:.3g})")


def _slits_fit(params: dict[str, Any]) -> None:
    d, lam, orders = params["separation"], params["wavelength"], params["orders"]
    for m in range(1, orders + 1):
        if m * lam >= d - 1e-9:
            raise ValueError(f"order {m} needs m·λ < d: {m} · {lam:g} = {m * lam:g} is not smaller "
                             f"than d = {d:g}")
    ratio = d / lam
    if ratio > MAX_SLIT_RATIO + 1e-9:
        raise ValueError(f"'separation' must be at most {MAX_SLIT_RATIO} times 'wavelength' so the "
                         f"bright bands stay apart (got {d:g} / {lam:g} = {ratio:.3g})")
    m, y = slit_orders(d, lam, orders)[-1]
    if y > FIELD[1] + 1e-9:
        raise ValueError(f"order {m} lands at y = {y:.2f}, off the screen (|y| <= {FIELD[1]:g}); use "
                         "fewer orders, a smaller wavelength or a wider separation")


_CAPTION = Param("caption", "str", doc="Short line under the stage.")

PRIMITIVES: list[Primitive] = [
    Primitive(
        "wave",
        "wavelength",
        (
            Param("wavelength", "custom", default=2.0, check=_between(1, 3),
                  doc="Wavelength λ in metres (1-3) on an 8 m rope."),
            Param("amplitude", "custom", default=1.0, check=_between(0.3, 1.5),
                  doc="Amplitude A in metres (0.3-1.5)."),
            Param("frequency", "custom", default=2.0, check=_between(0.5, 10),
                  doc="Frequency f in hertz (0.5-10), for v = f·λ."),
            _CAPTION,
        ),
        "A transverse wave travels along a rope; wavelength, amplitude, crest and trough are "
        "labelled and v = f·λ is worked out.",
    ),
    Primitive(
        "wave_sound",
        "wavelength",
        (
            Param("wavelength", "custom", default=1.5, check=_between(0.8, 2.5),
                  doc="Distance between compressions (0.8-2.5); speaker to ear is 7."),
            _CAPTION,
        ),
        "A vibrating speaker sends compressions and rarefactions through the air to an ear.",
    ),
    Primitive(
        "wave_sources",
        "separation",
        (
            Param("separation", "custom", default=2.0, check=_between(1, 4),
                  doc="Distance d between the two sources (1-4)."),
            Param("wavelength", "custom", default=0.8, check=_between(0.4, 1.5),
                  doc="Wavelength λ (0.4-1.5); d must be 1 to 5 times λ."),
            _CAPTION,
        ),
        "Two in-phase sources send circular waves; bright (constructive) and dark (destructive) "
        "lines and bands appear.",
        check=_sources_fit,
    ),
    Primitive(
        "wave_slits",
        "separation",
        (
            Param("separation", "custom", default=2.0, check=_between(1, 4),
                  doc="Distance d between the slits (1-4)."),
            Param("wavelength", "custom", default=0.5, check=_between(0.4, 1.5),
                  doc="Wavelength λ (0.4-1.5); d at most 6 times λ."),
            Param("orders", "custom", default=2, check=_orders,
                  doc=f"Maxima labelled on each side of the centre (1-{MAX_ORDERS})."),
            _CAPTION,
        ),
        "Young's double slit: a plane wave, two slits, the bright and dark bands on the screen "
        "and d·sinθ = mλ.",
        check=_slits_fit,
    ),
]
