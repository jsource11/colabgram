"""Primitive specs of the apparatus engine (manim-free).

Lab apparatus drawn as clean diagrams: a light ray reflecting off a flat mirror (equal angles
with the normal) and parallel rays converging on the focus of a curved mirror; a lever, a
pulley system and an inclined plane trading force for distance with the same work; a water
loop (pump, flow, narrow section) and the circuit it stands for (battery, current, resistor).

Also hosts the deterministic values the renderer draws (ray points, label positions, machine
geometry, the loop path, Ohm's law and its mathtext lines), so they can be tested without
rendering. Every coordinate is a plain float in design units.
"""

from __future__ import annotations

import math
from typing import Any

from ..fx.spec import number_between
from ..motion.spec import fmt
from ..primitives import Param, Primitive

# -- optics ---------------------------------------------------------------------------------
ANGLE = (15, 75)  # incidence angle (degrees from the normal)
RAY = 3.2  # length of the drawn incoming and reflected rays
MIRROR_HALF = 3.6  # the flat mirror runs from -MIRROR_HALF to MIRROR_HALF
ARC_R = 0.8  # radius of the angle arcs
LABEL_PAD = 0.08  # extra room between an angle label and the lines around it

FOCAL = 2.5  # focal length of the curved (parabolic) mirror
APERTURE = 2.0  # parallel rays arrive within ±APERTURE of the axis
RAY_FROM = -6.0  # x where the parallel rays start
RAYS = (2, 8)
FOCUS_LABEL_GAP = 0.45  # the F label sits this far left of the focus, on the axis

# -- simple machines ------------------------------------------------------------------------
KINDS = ("lever", "pulley", "incline")
LOAD, ADVANTAGE, LIFT = (1, 10000), (1, 5), (0.1, 10)
MAX_STRANDS = 4
BEAM = 6.0  # lever length
PIVOT_H = 1.6  # height of the fulcrum's tip above the ground
MAX_TILT = 20.0  # degrees
STRAND_GAP = 0.5  # between two rope strands
HAND = 3.5  # height of the rope's free end (the hand) before pulling
ARROW = 0.9  # length of an effort arrow
MAX_RISE, MAX_PULL = 0.8, 2.4  # how far the pulley's load rises and its rope is pulled
RAMP_H, RAMP_L = 3.0, 6.0  # highest ramp, longest slope

# -- circuits -------------------------------------------------------------------------------
LOOP = (5.0, 3.2)  # width and height of the loop's center line
LEVELS = (1, 5)  # pump pressure levels
VOLTS = (0.5, 240)
MAX_STEPS = 4
MAX_NAME = 24
FLOW_MAX = 0.3  # laps per second of the fastest flow

# Math names drawn by the engine (mathtext, no LaTeX needed).
MATH_LABELS = {
    "incidence": "\\theta_i",
    "reflection": "\\theta_r",
    "height": "h",
    "distance": "d",
}

Point = tuple[float, float]


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


# -- parameter checks ---------------------------------------------------------------------
def _rays(value: Any) -> int:
    lo, hi = RAYS
    if not isinstance(value, int) or isinstance(value, bool) or not lo <= value <= hi or value % 2:
        raise ValueError(f"must be an even whole number between {lo} and {hi}")
    return value


def _steps(lo: float, hi: float, what: str):
    """A number in [lo, hi] or a list of 1 to MAX_STEPS of them -> list of floats."""
    message = f"must be {what} between {lo:g} and {hi:g} or a list of 1 to {MAX_STEPS} of them"
    if what == "a level":
        message = f"must be a level from {lo:g} to {hi:g} or a list of 1 to {MAX_STEPS} of them"

    def check(value: Any) -> list[float]:
        values = value if isinstance(value, (list, tuple)) else [value]
        if not 1 <= len(values) <= MAX_STEPS or not all(_is_number(v) and lo <= v <= hi for v in values):
            raise ValueError(message)
        return [float(v) for v in values]

    return check


def _names(value: Any) -> list[str]:
    if (
        not isinstance(value, (list, tuple)) or len(value) != 3
        or not all(isinstance(v, str) and v.strip() and len(v) <= MAX_NAME for v in value)
    ):
        raise ValueError(f"must be 3 names (pump, flow, narrow section) of at most {MAX_NAME} characters")
    return list(value)


def _machine_valid(params: dict[str, Any]) -> None:
    kind, advantage = params["kind"], params["advantage"]
    if kind == "pulley" and (advantage != int(advantage) or advantage > MAX_STRANDS):
        raise ValueError("a pulley system's advantage is the number of rope strands holding the load: "
                         f"a whole number from 1 to {MAX_STRANDS}")
    if kind == "incline" and advantage <= 1:
        raise ValueError("an inclined plane's advantage (its length over its height) must be above 1")


# -- optics: values the renderer draws ------------------------------------------------------
def reflect(angle: float) -> dict[str, Any]:
    """A ray hitting a flat mirror (the x axis) at the origin, ``angle`` degrees from the
    normal (the y axis): it arrives from the upper left and leaves to the upper right at the
    same angle."""
    a = math.radians(angle)
    sx, sy = RAY * math.sin(a), RAY * math.cos(a)
    return {"start": (-sx, sy), "hit": (0.0, 0.0), "end": (sx, sy),
            "incidence": float(angle), "reflection": float(angle)}


def label_points(angle: float, half: float) -> tuple[Point, Point]:
    """Centers of the θi (left) and θr (right) labels: on each arc's bisector, beyond the arc
    and far enough out that a label within ``half`` of its center clears the ray and the
    normal on both sides."""
    a = math.radians(angle) / 2
    r = max(ARC_R + half + LABEL_PAD, (half + LABEL_PAD) / math.sin(a))
    x, y = r * math.sin(a), r * math.cos(a)
    return (-x, y), (x, y)


def reflect_line(angle: float) -> str:
    return f"\\theta_i = \\theta_r = {fmt(angle)}^\\circ"


def mirror_x(y: float) -> float:
    """The curved mirror x = -y²/(4F): a parabola opening to the left, its focus at (-F, 0)."""
    return -y * y / (4 * FOCAL)


def focus_rays(rays: int) -> list[dict[str, Point]]:
    """Parallel rays (none on the axis), top to bottom: start, hit on the mirror, focus."""
    out = []
    for k in range(rays):
        y = APERTURE * (rays - 1 - 2 * k) / rays
        out.append({"start": (RAY_FROM, y), "hit": (mirror_x(y), y), "focus": (-FOCAL, 0.0)})
    return out


def focus_label_point() -> Point:
    """Where the F label sits: left of the focus, on the axis between the innermost rays."""
    return (-FOCAL - FOCUS_LABEL_GAP, 0.0)


# -- simple machines ------------------------------------------------------------------------
def machine(load: float, advantage: float, lift: float) -> dict[str, float]:
    """Effort and the distance it travels: the load over the advantage, the lift times it;
    the work is the same either way."""
    return {"effort": load / advantage, "distance": lift * advantage, "work": load * lift}


def machine_lines(load: float, advantage: float, lift: float) -> list[str]:
    """The work on the load (P·h) and by the effort (F·d), with their numbers."""
    m = machine(load, advantage, lift)
    unit = "\\ \\mathrm{{{}}}".format
    work = f"{fmt(m['work'])}{unit('J')}"
    return [
        f"P \\cdot h = {fmt(load)}{unit('N')} \\times {fmt(lift)}{unit('m')} = {work}",
        f"F \\cdot d = {fmt(m['effort'])}{unit('N')} \\times {fmt(m['distance'])}{unit('m')} = {work}",
    ]


def lever(advantage: float) -> dict[str, float]:
    """A beam of length BEAM on a fulcrum PIVOT_H high: the effort arm is ``advantage`` times
    the load arm. It tilts by ``tilt`` degrees: the load end rises ``rise``, the effort end
    drops ``drop`` (``advantage`` times as far), never down to the ground."""
    load_arm = BEAM / (1 + advantage)
    effort_arm = BEAM - load_arm
    sin = min((PIVOT_H - 0.15) / effort_arm, math.sin(math.radians(MAX_TILT)))
    return {"load_arm": load_arm, "effort_arm": effort_arm, "tilt": math.degrees(math.asin(sin)),
            "rise": load_arm * sin, "drop": effort_arm * sin}


def pulley(strands: float) -> dict[str, Any]:
    """``strands`` rope strands hold the load; the free end (the hand) is pulled ``strands``
    times as far as the load rises. x of each strand and of the free end, centered on 0."""
    n = int(strands)
    rise = min(MAX_RISE, MAX_PULL / n)
    xs = [(k - n / 2) * STRAND_GAP for k in range(n + 1)]
    return {"strands": xs[:-1], "free": xs[-1], "rise": rise, "pull": n * rise, "hand": HAND, "arrow": ARROW}


def incline(advantage: float) -> dict[str, float]:
    """A ramp whose slope is ``advantage`` times its height (at most RAMP_H high, RAMP_L long)."""
    length = min(RAMP_L, RAMP_H * advantage)
    height = length / advantage
    return {"length": length, "height": height, "base": math.sqrt(length * length - height * height),
            "angle": math.degrees(math.asin(1 / advantage))}


# -- circuits -------------------------------------------------------------------------------
def loop_point(s: float) -> Point:
    """Point at fraction ``s`` of the loop (a LOOP rectangle around the origin), clockwise from
    the middle of its left side (the pump / battery): up, right along the top, down the right
    side (the narrow section / resistor at s = 0.5), back along the bottom."""
    w, h = LOOP
    legs = [((-w / 2, 0.0), (-w / 2, h / 2)), ((-w / 2, h / 2), (w / 2, h / 2)), ((w / 2, h / 2), (w / 2, -h / 2)),
            ((w / 2, -h / 2), (-w / 2, -h / 2)), ((-w / 2, -h / 2), (-w / 2, 0.0))]
    run = (s % 1.0) * (2 * (w + h))
    for (ax, ay), (bx, by) in legs:
        length = math.hypot(bx - ax, by - ay)
        if run <= length:
            t = run / length
            return (ax + t * (bx - ax), ay + t * (by - ay))
        run -= length
    return (-w / 2, 0.0)


def current(voltage: float, resistance: float) -> float:
    return voltage / resistance


def ohm_line(voltage: float, resistance: float) -> str:
    return (f"I = \\frac{{V}}{{R}} = \\frac{{{fmt(voltage)}\\ \\mathrm{{V}}}}{{{fmt(resistance)}\\ \\Omega}}"
            f" = {fmt(current(voltage, resistance))}\\ \\mathrm{{A}}")


def circuit_labels(voltage: float, resistance: float) -> dict[str, str]:
    """Battery, resistor and current labels."""
    return {"battery": f"V = {fmt(voltage)}\\ \\mathrm{{V}}", "resistor": f"R = {fmt(resistance)}\\ \\Omega",
            "current": f"I = {fmt(current(voltage, resistance))}\\ \\mathrm{{A}}"}


def flow_speeds(values: list[float]) -> list[float]:
    """Laps per second of the flow at each step: proportional to the current (or pressure),
    FLOW_MAX for the largest."""
    top = max(values)
    return [FLOW_MAX * v / top for v in values]


_CAPTION = Param("caption", "str", doc="Short line under the diagram.")

PRIMITIVES: list[Primitive] = [
    Primitive(
        "apparatus_reflect",
        "angle",
        (
            Param("angle", "custom", default=40.0, check=number_between(*ANGLE),
                  doc=f"Angle of incidence in degrees from the normal ({ANGLE[0]}-{ANGLE[1]})."),
            Param("arcs", "bool", default=True, doc="Angle arcs θi and θr with the law θi = θr."),
            Param("normal", "str", default="normal", doc="Name written at the top of the normal line."),
            _CAPTION,
        ),
        "A light ray hits a flat mirror and reflects at an equal angle with the normal.",
    ),
    Primitive(
        "apparatus_focus",
        "rays",
        (
            Param("rays", "custom", default=6, check=_rays,
                  doc=f"Parallel rays (an even number, {RAYS[0]}-{RAYS[1]})."),
            _CAPTION,
        ),
        "Parallel rays reflect off a curved mirror and converge on its focal point F.",
    ),
    Primitive(
        "apparatus_machine",
        "kind",
        (
            Param("kind", "choice", required=True, choices=KINDS,
                  doc="lever (with fulcrum), pulley (system), incline (inclined plane)."),
            Param("load", "custom", default=300.0, check=number_between(*LOAD),
                  doc=f"Weight of the load in N ({LOAD[0]}-{LOAD[1]})."),
            Param("advantage", "custom", default=3.0, check=number_between(*ADVANTAGE),
                  doc="Mechanical advantage: lever arms ratio, rope strands (whole, 1-4), slope over height (>1)."),
            Param("lift", "custom", default=0.5, check=number_between(*LIFT),
                  doc=f"How high the load is lifted, in m ({LIFT[0]}-{LIFT[1]})."),
            _CAPTION,
        ),
        "A simple machine lifts a load with a smaller force over a longer distance: the same work.",
        check=_machine_valid,
    ),
    Primitive(
        "apparatus_pipe",
        "pressure",
        (
            Param("pressure", "custom", default=[1.0, 2.0, 3.0], check=_steps(*LEVELS, "a level"),
                  doc=f"Pump pressure level ({LEVELS[0]}-{LEVELS[1]}) or up to {MAX_STEPS} levels in turn."),
            Param("labels", "custom", default=["V", "I", "R"], check=_names,
                  doc="Names of the pump, the flow and the narrow section."),
            _CAPTION,
        ),
        "Water analogy: a pump pushes water round a loop through a narrow section; more pressure, more flow.",
    ),
    Primitive(
        "apparatus_circuit",
        "voltage",
        (
            Param("voltage", "custom", required=True, check=_steps(*VOLTS, "a voltage"),
                  doc=f"Battery voltage in V ({VOLTS[0]}-{VOLTS[1]}) or up to {MAX_STEPS} in turn."),
            Param("resistance", "custom", default=4.0, check=number_between(0.5, 1000),
                  doc="Resistance in Ω (0.5-1000)."),
            _CAPTION,
        ),
        "A battery drives a current through a resistor: I = V/R, more voltage drives more current.",
    ),
]
