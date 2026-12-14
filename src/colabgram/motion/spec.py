"""Primitive specs of the motion engine (manim-free).

Bodies moving over time with the vectors attached to them: free fall, bodies pushed or slowed
along a track (Newton's laws), runners on a lap or a straight line (speed vs velocity),
collisions, projectiles and circular motion with a tangential release.

Also hosts the physics the renderer draws: every primitive has a pure "state at time t"
function in SI units (metres, seconds, newtons) plus the mathtext lines it writes, so the
motion can be tested without rendering. A handler only maps these values to the screen.
New motion primitives (synced displays such as energy bars or x(t) plots) add their own
state function here and reuse the handler's clock (see ``colabgram.motion.handlers``).
"""

from __future__ import annotations

import math
from typing import Any

from ..fx.spec import number_between
from ..primitives import Param, Primitive

G = 9.8  # m/s², default gravity
PLAY = (2.5, 6.0)  # screen seconds a motion lasts: slow motion below, fast forward above
STROBES = 8  # equal-time marks along a trace

MAX_MASSES, MASS = 4, (0.1, 1000)
MAX_DROP_LABEL = 16
MAX_LANES, MAX_LANE_LABEL = 3, 20
BODIES = ("ball", "block", "car")
LANE_LIMITS = {"mass": (0.1, 1000), "v0": (0, 50), "force": (0, 1000), "friction": (0, 1)}
LANE_DEFAULTS: dict[str, Any] = {"mass": 1.0, "v0": 0.0, "force": 0.0, "friction": 0.0,
                                 "body": "block", "label": None}
LEAN_MAX, LEAN_IN, LEAN_OUT = 25.0, 0.25, 0.5  # car rider: degrees, seconds to lean, to settle
MAX_PATHS, SHAPES = 2, ("circle", "line")
PATH_DEFAULTS: dict[str, Any] = {"shape": "line", "distance": 400.0, "label": None}
DISTANCE = (1, 10000)
KINDS = ("elastic", "inelastic")
COLLIDE_MASS, COLLIDE_SPEED = (0.1, 100), (-20, 20)
COLLIDE_SECONDS = (1.6, 2.2)  # screen seconds before and after the contact
COLLIDE_TRAVEL = 3.0  # design units the fastest ball covers before the contact
RADIUS = (0.22, 0.5)  # design units: lightest and heaviest body

# Math name of every vector the engine draws (mathtext, no LaTeX needed).
VECTOR_LABELS = {
    "velocity": "\\vec{v}",
    "force": "\\vec{F}",
    "friction": "\\vec{f}",
    "momentum": "\\vec{p}",
    "total": "\\vec{p}_{total}",
    "centripetal": "\\vec{F}_c",
    "vx": "v_x",
    "vy": "v_y",
    "displacement": "\\Delta\\vec{x}",
}


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _text(limit: int):
    def check(value: Any) -> str:
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            raise ValueError(f"must be a non-empty text of at most {limit} characters")
        return value

    return check


# -- formatting ---------------------------------------------------------------------------
def fmt(value: float) -> str:
    """At most two decimals, no trailing zeros, never '-0': 1.9600001 -> '1.96'."""
    v = round(float(value), 2)
    if v == 0:
        v = 0.0
    return f"{v:.2f}".rstrip("0").rstrip(".")


def _term(value: float) -> str:
    """A factor in a product: negatives in parentheses."""
    s = fmt(value)
    return f"({s})" if s.startswith("-") else s


UNIT_ACCEL = "\\ \\mathrm{m/s^2}"
UNIT_SPEED = "\\ \\mathrm{m/s}"
UNIT_P = "\\ \\mathrm{kg\\,m/s}"


# -- time -----------------------------------------------------------------------------------
def play_seconds(physical: float) -> float:
    """Screen seconds a motion of ``physical`` seconds lasts (real time when it fits)."""
    return min(max(float(physical), PLAY[0]), PLAY[1])


def strobe_times(total: float, count: int = STROBES) -> list[float]:
    """``count`` equal-time instants from 0 to ``total``: where a strobe photo marks the body."""
    return [total * i / (count - 1) for i in range(count)]


def body_radius(mass: float, masses: list[float]) -> float:
    """Design radius of a body: heavier is bigger (log scale between the extremes)."""
    lo, hi = min(masses), max(masses)
    if hi / lo < 1 + 1e-9:
        return (RADIUS[0] + RADIUS[1]) / 2
    return RADIUS[0] + (RADIUS[1] - RADIUS[0]) * math.log(mass / lo) / math.log(hi / lo)


# -- motion_drop: free fall ------------------------------------------------------------------
def fall_time(height: float, g: float) -> float:
    return math.sqrt(2 * height / g)


def drop_height(height: float, g: float, t: float) -> float:
    """Height above the ground at time ``t`` (whatever the mass)."""
    return max(0.0, height - 0.5 * g * t * t)


def _masses(value: Any) -> list[float]:
    if _is_number(value):
        value = [value]
    lo, hi = MASS
    if (
        not isinstance(value, (list, tuple))
        or not 1 <= len(value) <= MAX_MASSES
        or not all(_is_number(v) and lo <= v <= hi for v in value)
    ):
        raise ValueError(f"must be a number or a list of 1 to {MAX_MASSES} numbers, each between {lo:g} and {hi:g}")
    return [float(v) for v in value]


def _drop_labels(value: Any) -> list[str]:
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, (list, tuple)) or not all(
        isinstance(v, str) and v.strip() and len(v) <= MAX_DROP_LABEL for v in value
    ):
        raise ValueError(f"must be a list of non-empty texts of at most {MAX_DROP_LABEL} characters")
    return list(value)


def _drop_valid(params: dict[str, Any]) -> None:
    labels, masses = params["labels"], params["masses"]
    if labels and len(labels) != len(masses):
        raise ValueError(f"'labels' needs one text per mass: {len(masses)} masses, {len(labels)} labels")


# -- motion_track: Newton's first and second laws ----------------------------------------------
def _lane(index: int, value: Any) -> dict[str, Any]:
    where = f"lane {index + 1}"
    lane = dict(LANE_DEFAULTS)
    for key, raw in value.items():
        if key not in LANE_DEFAULTS:
            raise ValueError(f"{where}: unknown key '{key}'; valid: {', '.join(LANE_DEFAULTS)}")
        if raw is None:
            continue
        try:
            if key == "body":
                if raw not in BODIES:
                    raise ValueError(f"must be one of: {', '.join(BODIES)}")
                lane[key] = raw
            elif key == "label":
                lane[key] = _text(MAX_LANE_LABEL)(raw)
            else:
                lane[key] = number_between(*LANE_LIMITS[key])(raw)
        except ValueError as exc:
            raise ValueError(f"{where}: '{key}' {exc}") from None
    return lane


def _lanes(value: Any) -> list[dict[str, Any]]:
    if (
        not isinstance(value, (list, tuple))
        or not 1 <= len(value) <= MAX_LANES
        or not all(isinstance(v, dict) for v in value)
    ):
        raise ValueError(
            f"must be a list of 1 to {MAX_LANES} lanes; each lane is a mapping with keys: "
            f"{', '.join(LANE_DEFAULTS)}"
        )
    return [_lane(i, v) for i, v in enumerate(value)]


def _kinematics(lane: dict[str, Any], g: float) -> tuple[float, float | None]:
    """(acceleration while moving, time it stops or None); a lane that never moves -> (0, 0)."""
    m, v0, force, mu = lane["mass"], lane["v0"], lane["force"], lane["friction"]
    kinetic = mu * m * g
    if v0 <= 0 and force <= kinetic:
        return 0.0, 0.0
    a = (force - kinetic) / m
    return a, (v0 / -a if a < 0 else None)


def lane_moves(lane: dict[str, Any], g: float) -> bool:
    return _kinematics(lane, g)[1] != 0.0


def lane_state(lane: dict[str, Any], g: float, t: float) -> dict[str, float]:
    """Position, velocity, acceleration, applied force and friction (signed, N) at ``t``."""
    m, v0, force, mu = lane["mass"], lane["v0"], lane["force"], lane["friction"]
    a, stop = _kinematics(lane, g)
    if stop is not None and t >= stop:  # at rest: static friction balances the push
        x = v0 * stop + 0.5 * a * stop * stop
        return {"x": float(x), "v": 0.0, "a": 0.0, "force": float(force), "friction": float(-force if force else 0.0)}
    kinetic = mu * m * g
    return {"x": float(v0 * t + 0.5 * a * t * t), "v": float(v0 + a * t), "a": float(a), "force": float(force),
            "friction": float(-kinetic if kinetic else 0.0)}


def lane_readout(lane: dict[str, Any], g: float) -> str:
    """The lane's law, with its numbers, as one mathtext line."""
    m, v0, force, mu = lane["mass"], lane["v0"], lane["force"], lane["friction"]
    kinetic = mu * m * g
    if not lane_moves(lane, g):
        if force > 0:
            return (f"F = {fmt(force)}\\ \\mathrm{{N}} \\leq \\mu m g = {fmt(kinetic)}\\ \\mathrm{{N}}"
                    " \\Rightarrow a = 0")
        return "F_{neta} = 0 \\Rightarrow v = 0"
    if force > 0 and mu == 0:
        return f"a = \\frac{{F}}{{m}} = \\frac{{{fmt(force)}}}{{{fmt(m)}}} = {fmt(force / m)}{UNIT_ACCEL}"
    if force > 0:
        return (f"a = \\frac{{F - \\mu m g}}{{m}} = \\frac{{{fmt(force)} - {fmt(kinetic)}}}{{{fmt(m)}}}"
                f" = {fmt((force - kinetic) / m)}{UNIT_ACCEL}")
    if mu > 0:
        return f"a = -\\mu g = -{fmt(mu)} \\cdot {fmt(g)} = {fmt(-mu * g)}{UNIT_ACCEL}"
    return f"F_{{neta}} = 0 \\Rightarrow v = {fmt(v0)}{UNIT_SPEED}"


def track_extent(lanes: list[dict[str, Any]], g: float, seconds: float) -> dict[str, float]:
    """Longest run (m), top speed (m/s) and largest force (N) over every lane and instant."""
    ends = [lane_state(lane, g, seconds) for lane in lanes]
    starts = [lane_state(lane, g, 0.0) for lane in lanes]
    return {
        "length": max(e["x"] for e in ends),
        "speed": max(max(lane["v0"], e["v"]) for lane, e in zip(lanes, ends)),
        "force": max(max(s["force"], abs(s["friction"]), abs(e["friction"])) for s, e in zip(starts, ends)),
    }


def rider_lean(lane: dict[str, Any], g: float, t: float) -> float:
    """Degrees a car's passenger leans forward: inertia keeps the body moving while the car
    brakes; after the stop the passenger settles back."""
    a, stop = _kinematics(lane, g)
    if a >= 0 or stop is None:
        return 0.0
    if t < stop:
        return LEAN_MAX * min(1.0, t / LEAN_IN)
    return LEAN_MAX * min(1.0, stop / LEAN_IN) * max(0.0, 1 - (t - stop) / LEAN_OUT)


def _track_valid(params: dict[str, Any]) -> None:
    if not any(lane_moves(lane, params["g"]) for lane in params["lanes"]):
        raise ValueError("no lane moves: give a lane 'v0' or a 'force' larger than its friction μ·m·g")


# -- motion_path: speed vs velocity -------------------------------------------------------------
def _path(index: int, value: Any) -> dict[str, Any]:
    where = f"path {index + 1}"
    path = dict(PATH_DEFAULTS)
    for key, raw in value.items():
        if key not in PATH_DEFAULTS:
            raise ValueError(f"{where}: unknown key '{key}'; valid: {', '.join(PATH_DEFAULTS)}")
        if raw is None:
            continue
        try:
            if key == "shape":
                if raw not in SHAPES:
                    raise ValueError(f"must be one of: {', '.join(SHAPES)}")
                path[key] = raw
            elif key == "label":
                path[key] = _text(MAX_LANE_LABEL)(raw)
            else:
                path[key] = number_between(*DISTANCE)(raw)
        except ValueError as exc:
            raise ValueError(f"{where}: '{key}' {exc}") from None
    return path


def _paths(value: Any) -> list[dict[str, Any]]:
    if (
        not isinstance(value, (list, tuple))
        or not 1 <= len(value) <= MAX_PATHS
        or not all(isinstance(v, dict) for v in value)
    ):
        raise ValueError(
            f"must be a list of 1 to {MAX_PATHS} paths; each path is a mapping with keys: "
            f"{', '.join(PATH_DEFAULTS)}"
        )
    return [_path(i, v) for i, v in enumerate(value)]


def path_point(shape: str, distance: float, s: float) -> tuple[float, float]:
    """Where a runner is after ``s`` metres: a circle (one lap of ``distance``) starting at the
    bottom and turning counter-clockwise, or a straight line to the right."""
    if shape == "line":
        return float(s), 0.0
    r = distance / (2 * math.pi)
    theta = s / r
    return r * math.sin(theta), r - r * math.cos(theta)


def path_tangent(shape: str, distance: float, s: float) -> tuple[float, float]:
    """Unit direction of motion (the velocity's direction) after ``s`` metres."""
    if shape == "line":
        return 1.0, 0.0
    theta = s / (distance / (2 * math.pi))
    return math.cos(theta), math.sin(theta)


def path_lines(shape: str, distance: float, seconds: float) -> list[str]:
    """Speed (distance / time) and average velocity (displacement / time)."""
    x, y = path_point(shape, distance, distance)
    shift = math.hypot(x, y)
    return [
        f"\\mathrm{{rapidez}} = \\frac{{{fmt(distance)}\\ \\mathrm{{m}}}}{{{fmt(seconds)}\\ \\mathrm{{s}}}}"
        f" = {fmt(distance / seconds)}{UNIT_SPEED}",
        f"|\\vec{{v}}_{{media}}| = \\frac{{{fmt(shift)}\\ \\mathrm{{m}}}}{{{fmt(seconds)}\\ \\mathrm{{s}}}}"
        f" = {fmt(shift / seconds)}{UNIT_SPEED}",
    ]


# -- motion_collide: momentum ---------------------------------------------------------------------
def _pair(name: str, lo: float, hi: float):
    def check(value: Any) -> list[float]:
        if (
            not isinstance(value, (list, tuple))
            or len(value) != 2
            or not all(_is_number(v) and lo <= v <= hi for v in value)
        ):
            raise ValueError(f"must be two numbers [{name}1, {name}2], each between {lo:g} and {hi:g}")
        return [float(v) for v in value]

    return check


def collide(kind: str, masses: list[float], velocities: list[float]) -> tuple[float, float]:
    """Velocities after a head-on collision: elastic (momentum and energy kept) or perfectly
    inelastic (the balls stick together)."""
    (m1, m2), (v1, v2) = masses, velocities
    if kind == "inelastic":
        u = (m1 * v1 + m2 * v2) / (m1 + m2)
        return u, u
    total = m1 + m2
    return ((m1 - m2) * v1 + 2 * m2 * v2) / total, ((m2 - m1) * v2 + 2 * m1 * v1) / total


def momentum_lines(kind: str, masses: list[float], velocities: list[float]) -> list[str]:
    """Total momentum before and after (the same number)."""
    (m1, m2), (v1, v2) = masses, velocities
    u1, u2 = collide(kind, masses, velocities)
    before = (f"p = m_1 v_1 + m_2 v_2 = {fmt(m1)} \\cdot {_term(v1)} + {fmt(m2)} \\cdot {_term(v2)}"
              f" = {fmt(m1 * v1 + m2 * v2)}{UNIT_P}")
    if kind == "inelastic":
        after = f"p' = (m_1 + m_2)\\,v' = {fmt(m1 + m2)} \\cdot {_term(u1)} = {fmt((m1 + m2) * u1)}{UNIT_P}"
    else:
        after = (f"p' = m_1 v_1' + m_2 v_2' = {fmt(m1)} \\cdot {_term(u1)} + {fmt(m2)} \\cdot {_term(u2)}"
                 f" = {fmt(m1 * u1 + m2 * u2)}{UNIT_P}")
    return [before, after]


def collision_scale(kind: str, masses: list[float], velocities: list[float]) -> float:
    """Design units per (m/s · screen second): the fastest ball, before or after the contact,
    covers ``COLLIDE_TRAVEL`` units in ``COLLIDE_SECONDS[0]``."""
    fastest = max(abs(v) for v in (*velocities, *collide(kind, masses, velocities)))
    return COLLIDE_TRAVEL / (fastest * COLLIDE_SECONDS[0])


def collision_contact(kind: str, masses: list[float], velocities: list[float]) -> tuple[list[float], list[float]]:
    """Design radii of the balls and their start centres (ball 2 at 0): they touch after
    ``COLLIDE_SECONDS[0]``."""
    radii = [body_radius(m, masses) for m in masses]
    gap = (velocities[0] - velocities[1]) * collision_scale(kind, masses, velocities) * COLLIDE_SECONDS[0]
    return radii, [-(radii[0] + radii[1] + gap), 0.0]


def collision_positions(kind: str, masses: list[float], velocities: list[float], t: float) -> tuple[float, float]:
    """Design x of both centres ``t`` screen seconds after the start."""
    _, (x1, x2) = collision_contact(kind, masses, velocities)
    k = collision_scale(kind, masses, velocities)
    contact = COLLIDE_SECONDS[0]
    v1, v2 = velocities
    if t <= contact:
        return x1 + k * v1 * t, x2 + k * v2 * t
    u1, u2 = collide(kind, masses, velocities)
    x1, x2 = x1 + k * v1 * contact, x2 + k * v2 * contact
    return x1 + k * u1 * (t - contact), x2 + k * u2 * (t - contact)


def _collide_valid(params: dict[str, Any]) -> None:
    v1, v2 = params["velocities"]
    if v1 <= v2:
        raise ValueError("ball 1 must move faster than ball 2 to reach it: 'velocities' needs v1 > v2")


# -- motion_projectile ------------------------------------------------------------------------------
def projectile(speed: float, angle: float, g: float) -> dict[str, float]:
    """Launch components, flight time, range and maximum height."""
    theta = math.radians(angle)
    vx, vy = speed * math.cos(theta), speed * math.sin(theta)
    time = 2 * vy / g
    return {"vx": vx, "vy": vy, "time": time, "range": vx * time, "height": vy * vy / (2 * g)}


def projectile_point(speed: float, angle: float, g: float, t: float) -> tuple[float, float]:
    p = projectile(speed, angle, g)
    return p["vx"] * t, p["vy"] * t - 0.5 * g * t * t


def projectile_velocity(speed: float, angle: float, g: float, t: float) -> tuple[float, float]:
    p = projectile(speed, angle, g)
    return p["vx"], p["vy"] - g * t


def projectile_lines(speed: float, angle: float, g: float) -> list[str]:
    """Parametric equations with the numbers, then the range."""
    p = projectile(speed, angle, g)
    return [
        f"x(t) = v_0 \\cos\\theta\\ t = {fmt(p['vx'])}\\,t",
        f"y(t) = v_0 \\sin\\theta\\ t - \\frac{{1}}{{2}} g t^2 = {fmt(p['vy'])}\\,t - {fmt(g / 2)}\\,t^2",
        f"R = \\frac{{v_0^2 \\sin 2\\theta}}{{g}} = {fmt(p['range'])}\\ \\mathrm{{m}}",
    ]


# -- motion_orbit: circular motion --------------------------------------------------------------------
def orbit(mass: float, speed: float, radius: float) -> dict[str, float]:
    accel = speed * speed / radius
    return {"accel": accel, "force": mass * accel, "period": 2 * math.pi * radius / speed}


def orbit_point(radius: float, speed: float, t: float) -> tuple[float, float]:
    """Counter-clockwise from (r, 0)."""
    theta = speed * t / radius
    return radius * math.cos(theta), radius * math.sin(theta)


def release_point(radius: float, speed: float, turns: float, after: float) -> tuple[float, float]:
    """Where the ball is ``after`` seconds once the string breaks at the end of ``turns``: it
    keeps its velocity, along the tangent."""
    theta = 2 * math.pi * turns
    return (radius * math.cos(theta) - speed * after * math.sin(theta),
            radius * math.sin(theta) + speed * after * math.cos(theta))


def orbit_lines(mass: float, speed: float, radius: float) -> list[str]:
    o = orbit(mass, speed, radius)
    return [
        f"a_c = \\frac{{v^2}}{{r}} = \\frac{{{fmt(speed)}^2}}{{{fmt(radius)}}} = {fmt(o['accel'])}{UNIT_ACCEL}",
        f"F_c = m\\,a_c = {fmt(mass)} \\cdot {fmt(o['accel'])} = {fmt(o['force'])}\\ \\mathrm{{N}}",
    ]


# -- motion_ramp: work and energy ----------------------------------------------------------------------
def ramp(height: float, angle: float, g: float) -> dict[str, float]:
    """Slope length, acceleration along it, time to the bottom and the speed there (no
    friction: all the potential energy becomes kinetic, whatever the slope)."""
    sin = math.sin(math.radians(angle))
    length, accel = height / sin, g * sin
    return {"length": length, "accel": accel, "time": math.sqrt(2 * length / accel),
            "speed": math.sqrt(2 * g * height)}


def ramp_state(mass: float, height: float, angle: float, g: float, t: float) -> dict[str, float]:
    """Distance run along the slope, height, speed and the energies (J) at ``t``; the ball
    stays at the bottom after it arrives."""
    r = ramp(height, angle, g)
    t = min(max(float(t), 0.0), r["time"])
    s = 0.5 * r["accel"] * t * t
    y = max(0.0, height - s * math.sin(math.radians(angle)))
    v = r["accel"] * t
    return {"s": float(s), "y": float(y), "v": float(v), "pe": float(mass * g * y),
            "ke": float(0.5 * mass * v * v), "total": float(mass * g * height)}


def joules(value: float) -> str:
    """An energy for a live label: whole joules from 100 J up, else at most two decimals."""
    return f"{fmt(value) if abs(value) < 100 else round(value)} J"


def energy_lines(mass: float, height: float, g: float) -> list[str]:
    """Potential energy at the top, kinetic energy at the bottom (the same) and the speed."""
    total = mass * g * height
    return [
        f"E_p = m g h = {fmt(mass)} \\cdot {fmt(g)} \\cdot {fmt(height)} = {fmt(total)}\\ \\mathrm{{J}}",
        f"E_c = \\frac{{1}}{{2}} m v^2 = {fmt(total)}\\ \\mathrm{{J}}",
        f"v = \\sqrt{{2 g h}} = \\sqrt{{2 \\cdot {fmt(g)} \\cdot {fmt(height)}}} = "
        f"{fmt(math.sqrt(2 * g * height))}{UNIT_SPEED}",
    ]


# -- motion_spring: simple harmonic oscillator ----------------------------------------------------------
def spring(mass: float, k: float, amplitude: float) -> dict[str, float]:
    omega = math.sqrt(k / mass)
    return {"omega": omega, "period": 2 * math.pi / omega, "vmax": amplitude * omega}


def spring_state(mass: float, k: float, amplitude: float, t: float) -> dict[str, float]:
    """Released from x = A at rest: x = A cos ωt, v = -Aω sin ωt, a = -ω² x."""
    omega = math.sqrt(k / mass)
    x = amplitude * math.cos(omega * t)
    return {"x": float(x), "v": float(-amplitude * omega * math.sin(omega * t)), "a": float(-omega * omega * x)}


def spring_lines(mass: float, k: float) -> list[str]:
    sp = spring(mass, k, 1.0)
    return [
        f"\\omega = \\sqrt{{\\frac{{k}}{{m}}}} = \\sqrt{{\\frac{{{fmt(k)}}}{{{fmt(mass)}}}}}"
        f" = {fmt(sp['omega'])}\\ \\mathrm{{rad/s}}",
        f"T = \\frac{{2\\pi}}{{\\omega}} = {fmt(sp['period'])}\\ \\mathrm{{s}}",
    ]


# -- motion_relativity: time dilation and length contraction ---------------------------------------------
EFFECTS = ("time", "length", "both")
DIAL = 12  # seconds for one turn of a clock hand


def lorentz(speed: float) -> float:
    """γ = 1/√(1 − v²/c²), ``speed`` as a fraction of c."""
    return 1 / math.sqrt(1 - speed * speed)


def relativity(speed: float, seconds: float) -> dict[str, float]:
    """γ, the time the moving clock shows while the one at rest shows ``seconds``, and the
    length of a 1 m ruler in motion."""
    gamma = lorentz(speed)
    return {"gamma": gamma, "moving": seconds / gamma, "length": 1 / gamma}


def relativity_lines(speed: float, seconds: float, effect: str) -> list[str]:
    r = relativity(speed, seconds)
    gamma = fmt(r["gamma"])
    lines = [f"\\gamma = \\frac{{1}}{{\\sqrt{{1 - v^2/c^2}}}} = \\frac{{1}}{{\\sqrt{{1 - {fmt(speed)}^2}}}}"
             f" = {gamma}"]
    if effect != "length":
        lines.append(f"\\Delta t' = \\frac{{\\Delta t}}{{\\gamma}} = "
                     f"\\frac{{{fmt(seconds)}\\ \\mathrm{{s}}}}{{{gamma}}} = {fmt(r['moving'])}\\ \\mathrm{{s}}")
    if effect != "time":
        lines.append(f"L = \\frac{{L_0}}{{\\gamma}} = \\frac{{1\\ \\mathrm{{m}}}}{{{gamma}}}"
                     f" = {fmt(r['length'])}\\ \\mathrm{{m}}")
    return lines


# -- registry -----------------------------------------------------------------------------------------
_CAPTION = Param("caption", "str", doc="Short line under the stage.")
_G = Param("g", "custom", default=G, check=number_between(1, 30), doc="Gravity in m/s² (Moon: 1.6).")

PRIMITIVES: tuple[Primitive, ...] = (
    Primitive(
        "motion_drop",
        "masses",
        (
            Param("masses", "custom", required=True, check=_masses,
                  doc=f"1-{MAX_MASSES} masses in kg ({MASS[0]:g}-{MASS[1]:g}), dropped side by side."),
            Param("labels", "custom", default=[], check=_drop_labels,
                  doc=f"One name per mass (at most {MAX_DROP_LABEL} characters); default '<m> kg'."),
            Param("height", "custom", default=5.0, check=number_between(1, 100), doc="Drop height in m."),
            _G,
            Param("trace", "bool", default=True,
                  doc="Strobe ghosts at equal time steps: the gaps grow as the fall speeds up."),
            Param("timer", "bool", default=True, doc="Running clock and the value of g."),
            _CAPTION,
        ),
        "Bodies of different mass fall from the same height and land together.",
        check=_drop_valid,
    ),
    Primitive(
        "motion_track",
        "lanes",
        (
            Param("lanes", "custom", required=True, check=_lanes,
                  doc=f"1-{MAX_LANES} lanes: mass (kg), v0 (m/s), force (N, pushes forward), "
                      "friction (μ, 0-1), body (ball, block, car), label."),
            Param("seconds", "custom", default=4.0, check=number_between(0.5, 20),
                  doc="Time simulated, in s."),
            _G,
            Param("vectors", "bool", default=True,
                  doc="Velocity, applied force and friction arrows on each body."),
            Param("trace", "bool", default=True, doc="Strobe marks on the track at equal time steps."),
            Param("readout", "bool", default=True, doc="Each lane's law with its numbers (a = F/m ...)."),
            _CAPTION,
        ),
        "Bodies on parallel tracks pushed or slowed by friction; a braking car's rider lurches forward.",
        check=_track_valid,
    ),
    Primitive(
        "motion_path",
        "paths",
        (
            Param("paths", "custom", required=True, check=_paths,
                  doc=f"1-{MAX_PATHS} runners: shape (circle: one lap, line), distance (m), label."),
            Param("seconds", "custom", default=60.0, check=number_between(1, 3600),
                  doc="Time each runner takes, in s."),
            Param("vectors", "bool", default=True,
                  doc="Velocity arrow (tangent) and displacement arrow from the start."),
            Param("readout", "bool", default=True, doc="Speed and average velocity at the end."),
            _CAPTION,
        ),
        "Runners on a lap and a straight line: distance and displacement, speed and velocity.",
    ),
    Primitive(
        "motion_collide",
        "kind",
        (
            Param("kind", "choice", required=True, choices=KINDS,
                  doc="elastic: they bounce off; inelastic: they stick together."),
            Param("masses", "custom", default=[1.0, 1.0], check=_pair("m", *COLLIDE_MASS),
                  doc="[m1, m2] in kg."),
            Param("velocities", "custom", default=[2.0, 0.0], check=_pair("v", *COLLIDE_SPEED),
                  doc="[v1, v2] in m/s (right is positive); v1 > v2."),
            Param("vectors", "bool", default=True, doc="Momentum arrows p = m·v and the total."),
            Param("readout", "bool", default=True, doc="Total momentum before and after."),
            _CAPTION,
        ),
        "Two balls collide on a frictionless track; the total momentum stays the same.",
        check=_collide_valid,
    ),
    Primitive(
        "motion_projectile",
        "angle",
        (
            Param("angle", "custom", default=45.0, check=number_between(5, 85), doc="Launch angle in degrees."),
            Param("speed", "custom", default=20.0, check=number_between(1, 50), doc="Launch speed in m/s."),
            _G,
            Param("components", "bool", default=True,
                  doc="v_x (constant) and v_y (shrinks, flips) arrows and their shadows on the axes."),
            Param("trace", "bool", default=True, doc="Strobe marks at equal time steps."),
            Param("equations", "bool", default=True, doc="x(t), y(t) and the range beside the flight."),
            _CAPTION,
        ),
        "A projectile's parabola: constant horizontal velocity, uniformly accelerated vertical one.",
    ),
    Primitive(
        "motion_orbit",
        "radius",
        (
            Param("radius", "custom", default=1.0, check=number_between(0.2, 10), doc="String length in m."),
            Param("speed", "custom", default=3.0, check=number_between(0.1, 30), doc="Speed in m/s."),
            Param("mass", "custom", default=0.5, check=number_between(0.1, 100), doc="Ball mass in kg."),
            Param("turns", "custom", default=1.5, check=number_between(0.25, 3), doc="Turns before the end."),
            Param("release", "bool", default=False,
                  doc="The string breaks after the turns: the ball flies off along the tangent."),
            Param("vectors", "bool", default=True,
                  doc="Velocity (tangent) and centripetal force (towards the centre) arrows."),
            Param("readout", "bool", default=True, doc="a_c = v²/r and F_c = m·a_c with the numbers."),
            _CAPTION,
        ),
        "A ball on a string turns in a circle: v is tangent, the force points to the centre.",
    ),
    Primitive(
        "motion_ramp",
        "height",
        (
            Param("height", "custom", default=5.0, check=number_between(0.5, 50), doc="Ramp height in m."),
            Param("angle", "custom", default=30.0, check=number_between(10, 60), doc="Slope in degrees."),
            Param("mass", "custom", default=2.0, check=number_between(0.1, 100), doc="Ball mass in kg."),
            _G,
            Param("readout", "bool", default=True, doc="E_p = mgh, E_c = ½mv² and the bottom speed."),
            _CAPTION,
        ),
        "A ball rolls down a ramp; synced bars: potential falls, kinetic grows, the total stays.",
    ),
    Primitive(
        "motion_spring",
        "mass",
        (
            Param("mass", "custom", default=1.0, check=number_between(0.1, 10), doc="Mass in kg."),
            Param("k", "custom", default=4.0, check=number_between(0.1, 100), doc="Spring constant in N/m."),
            Param("amplitude", "custom", default=0.5, check=number_between(0.05, 2),
                  doc="Starting stretch in m (released at rest)."),
            Param("periods", "custom", default=2.0, check=number_between(0.5, 4), doc="Periods shown."),
            Param("readout", "bool", default=True, doc="ω = √(k/m) and T = 2π/ω with the numbers."),
            _CAPTION,
        ),
        "A mass on a spring with synced x(t), v(t) and phase-space (v vs x: an ellipse) panels.",
    ),
    Primitive(
        "motion_relativity",
        "speed",
        (
            Param("speed", "custom", default=0.8, check=number_between(0.1, 0.99),
                  doc="Speed of the moving frame, as a fraction of c."),
            Param("effect", "choice", default="both", choices=EFFECTS,
                  doc="time: two clocks; length: two 1 m rulers; both."),
            Param("seconds", "custom", default=12.0, check=number_between(1, 60),
                  doc="Time the clock at rest runs, in s (one turn = 12 s)."),
            Param("readout", "bool", default=True, doc="γ and the dilated time / contracted length."),
            _CAPTION,
        ),
        "A clock and a ruler at rest next to moving ones: the moving clock ticks slower, its ruler is shorter.",
    ),
)
