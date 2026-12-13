"""Primitive specs of the box engine (manim-free).

Particles in a container: the states of matter (a solid vibrating on its lattice, a liquid
flowing at the bottom, a gas flying everywhere) with the heating changes between them, and
entropy (particles released from one half spread through the box; the microstates of each
macrostate and S = k_B ln Ω).

Also hosts the motion the renderer draws: every position is a plain float in design units
inside the container (origin at its bottom-left corner), computed from the time and a seed,
so the same scene always moves the same way and the motion is tested without rendering.
"""

from __future__ import annotations

import math
import random
from typing import Any

from ..fx.spec import integer_between, number_between
from ..motion.spec import fmt
from ..primitives import Param, Primitive

STATES = ("solid", "liquid", "gas")  # colder to hotter
STATE_NAMES = {"solid": "Sólido", "liquid": "Líquido", "gas": "Gas"}
CHANGE_NAMES = {("solid", "liquid"): "Fusión", ("liquid", "gas"): "Vaporización", ("solid", "gas"): "Sublimación"}
TEMPS = {"solid": 0.2, "liquid": 0.5, "gas": 0.85}  # thermometer level of each state (0-1)

BOX = (4.0, 3.0)  # states container: width, height
RADIUS = 0.12  # a particle
SOLID_GAP, SOLID_AMP, SOLID_HZ = 0.34, 0.035, (1.5, 2.5)  # lattice spacing; vibration size and rate
LIQUID_COLS, LIQUID_GAP, LIQUID_ROW = 9, 0.36, 0.3  # particles per row, their spacing, row height
LIQUID_SWAY, LIQUID_HZ = 0.28, (0.3, 0.5)  # each row slides back and forth past the next
LIQUID_JITTER, LIQUID_JITTER_HZ = 0.04, (1.5, 2.5)
GAS_SPEED = 2.6  # design units per second (each particle ±30 %)
HEAT = 2.0  # seconds a heating change lasts
STATE_PARTICLES, STATE_SECONDS = (8, 40), (1, 10)

ENTROPY_BOX = (5.0, 2.5)
ENTROPY_SPEED = 1.6
ENTROPY_PARTICLES, ENTROPY_SECONDS = (4, 30), (2, 20)
SEEDS = (0, 1_000_000)

Point = tuple[float, float]


# -- parameter checks ---------------------------------------------------------------------
def _states(value: Any) -> list[str]:
    if isinstance(value, str):
        value = [value]
    if (
        not isinstance(value, (list, tuple))
        or not 1 <= len(value) <= len(STATES)
        or not all(isinstance(v, str) and v in STATES for v in value)
        or any(STATES.index(a) >= STATES.index(b) for a, b in zip(value, value[1:]))
    ):
        raise ValueError(
            f"must be a list of 1 to {len(STATES)} states from: {', '.join(STATES)}, in heating order "
            "(each hotter than the one before)"
        )
    return list(value)


# -- shared motion ------------------------------------------------------------------------
def _rng(kind: str, seed: int) -> random.Random:
    return random.Random(f"{kind}:{seed}")


def _fold(p: float, lo: float, hi: float) -> float:
    """``p`` bounced between two walls: a free path folded back at ``lo`` and ``hi``."""
    span = hi - lo
    u = (p - lo) % (2 * span)
    return lo + (u if u <= span else 2 * span - u)


def _flight(starts: list[tuple[float, float, float, float]], box: tuple[float, float], t: float) -> list[Point]:
    """Particles ``(x, y, vx, vy)`` flying straight and bouncing off the walls of ``box``."""
    w, h = box
    return [(_fold(x + vx * t, RADIUS, w - RADIUS), _fold(y + vy * t, RADIUS, h - RADIUS))
            for x, y, vx, vy in starts]


def _launch(rng: random.Random, speed: float) -> tuple[float, float]:
    angle, size = rng.uniform(0, math.tau), speed * rng.uniform(0.7, 1.3)
    return size * math.cos(angle), size * math.sin(angle)


def _wave(rng: random.Random, hz: tuple[float, float]) -> tuple[float, float]:
    """(angular rate, phase) of one seeded oscillation."""
    return math.tau * rng.uniform(*hz), rng.uniform(0, math.tau)


# -- states of matter ------------------------------------------------------------------------
def lattice(n: int) -> list[Point]:
    """The solid's sites: rows of a square lattice resting on the floor, centred; the top row
    (if not full) sits on the middle columns."""
    cols = math.ceil(math.sqrt(n * BOX[0] / BOX[1]))
    x0 = BOX[0] / 2 - (cols - 1) * SOLID_GAP / 2
    y0 = RADIUS + SOLID_AMP
    sites = []
    for row in range(math.ceil(n / cols)):
        m = min(cols, n - row * cols)
        first = (cols - m) // 2
        sites += [(x0 + (first + c) * SOLID_GAP, y0 + row * SOLID_GAP) for c in range(m)]
    return sites


def _liquid_slots(n: int) -> list[tuple[int, float, float]]:
    """(row, x, y) of each particle at rest: rows of ``LIQUID_COLS`` from the floor up, every
    other row offset half a gap."""
    width = (LIQUID_COLS - 1) * LIQUID_GAP + LIQUID_GAP / 2
    x0 = BOX[0] / 2 - width / 2
    slots = []
    for row in range(math.ceil(n / LIQUID_COLS)):
        m = min(LIQUID_COLS, n - row * LIQUID_COLS)
        first = (LIQUID_COLS - m) // 2 + (0.5 if row % 2 else 0.0)
        y = RADIUS + LIQUID_JITTER + row * LIQUID_ROW
        slots += [(row, x0 + (first + c) * LIQUID_GAP, y) for c in range(m)]
    return slots


def state_positions(state: str, n: int, seed: int, t: float) -> list[Point]:
    """Where the ``n`` particles of ``state`` are ``t`` seconds into its motion.

    solid: each vibrates around its lattice site (at most ``SOLID_AMP`` along each axis);
    liquid: rows slide back and forth past each other at the bottom while every particle
    jiggles; gas: particles fly straight at about ``GAS_SPEED`` and bounce off the walls."""
    rng = _rng(state, seed)
    if state == "solid":
        out = []
        for sx, sy in lattice(n):
            (wx, px), (wy, py) = _wave(rng, SOLID_HZ), _wave(rng, SOLID_HZ)
            out.append((sx + SOLID_AMP * math.sin(wx * t + px), sy + SOLID_AMP * math.sin(wy * t + py)))
        return out
    if state == "liquid":
        slots = _liquid_slots(n)
        rows = [_wave(rng, LIQUID_HZ) for _ in range(slots[-1][0] + 1)]
        out = []
        for row, x, y in slots:
            w, p = rows[row]
            (wx, px), (wy, py) = _wave(rng, LIQUID_JITTER_HZ), _wave(rng, LIQUID_JITTER_HZ)
            out.append((x + LIQUID_SWAY * math.sin(w * t + p) + LIQUID_JITTER * math.sin(wx * t + px),
                        y + LIQUID_JITTER * math.sin(wy * t + py)))
        return out
    w, h = BOX
    starts = [(rng.uniform(RADIUS, w - RADIUS), rng.uniform(RADIUS, h - RADIUS), *_launch(rng, GAS_SPEED))
              for _ in range(n)]
    return _flight(starts, BOX, t)


def states_duration(states: list[str], seconds: float) -> float:
    """Seconds the whole scene moves: each state for ``seconds``, a ``HEAT`` change between."""
    return len(states) * seconds + (len(states) - 1) * HEAT


def box_state_at(states: list[str], n: int, seed: int, seconds: float, t: float) -> dict[str, Any]:
    """The container ``t`` seconds in: ``positions``, ``heat`` (thermometer, 0-1), ``label``
    (the state's name, or the change's while heating) and ``phase`` (index of the state shown;
    fractional while changing from one to the next).

    A state's own clock starts when the heat that makes it begins, so it is already moving as
    it blends in (smoothly, from the old state's positions), and keeps moving after."""
    t = min(max(float(t), 0.0), states_duration(states, seconds))
    cycle = seconds + HEAT
    i = min(int(t // cycle), len(states) - 1)
    into = t - i * cycle

    def clock(j: int) -> float:
        return t - (j * cycle - HEAT) if j else t

    if into <= seconds or i == len(states) - 1:
        state = states[i]
        return {"positions": state_positions(state, n, seed, clock(i)), "heat": TEMPS[state],
                "label": STATE_NAMES[state], "phase": float(i)}
    a, b = states[i], states[i + 1]
    u = (into - seconds) / HEAT
    s = u * u * (3 - 2 * u)
    old, new = state_positions(a, n, seed, clock(i)), state_positions(b, n, seed, clock(i + 1))
    return {"positions": [(p[0] + (q[0] - p[0]) * s, p[1] + (q[1] - p[1]) * s) for p, q in zip(old, new)],
            "heat": TEMPS[a] + (TEMPS[b] - TEMPS[a]) * s, "label": CHANGE_NAMES[(a, b)], "phase": i + s}


# -- entropy ----------------------------------------------------------------------------------
def entropy_positions(n: int, seed: int, t: float) -> list[Point]:
    """The ``n`` particles ``t`` seconds after the partition lifts: all start in the left half,
    then fly at about ``ENTROPY_SPEED`` and bounce off the walls of the whole box."""
    rng = _rng("entropy", seed)
    w, h = ENTROPY_BOX
    starts = [(rng.uniform(RADIUS, w / 2 - RADIUS), rng.uniform(RADIUS, h - RADIUS), *_launch(rng, ENTROPY_SPEED))
              for _ in range(n)]
    return _flight(starts, ENTROPY_BOX, t)


def left_count(points: list[Point]) -> int:
    """The macrostate: how many particles are in the left half."""
    return sum(x < ENTROPY_BOX[0] / 2 for x, _ in points)


def microstates(n: int, k: int) -> int:
    """Ω: the ways to choose which ``k`` of the ``n`` particles are on the left."""
    return math.comb(n, k)


def entropy_kb(n: int, k: int) -> float:
    """S / k_B = ln Ω."""
    return math.log(microstates(n, k))


def _grouped(value: int) -> str:
    return f"{value:,}".replace(",", "\\,")


def entropy_lines(n: int, k: int) -> list[str]:
    """Ω of the macrostate and its entropy, as mathtext lines."""
    omega = microstates(n, k)
    s = "0" if omega == 1 else f"{fmt(entropy_kb(n, k))}\\,k_B"
    return [f"\\Omega = \\binom{{{n}}}{{{k}}} = {_grouped(omega)}", f"S = k_B \\ln \\Omega = {s}"]


def side_counts(n: int, k: int) -> tuple[str, str]:
    return f"izquierda: {k}", f"derecha: {n - k}"


# -- registry -----------------------------------------------------------------------------------
_CAPTION = Param("caption", "str", doc="Short line under the container.")
_SEED = Param("seed", "custom", default=0, check=integer_between(*SEEDS),
              doc="Another number gives another (repeatable) random motion.")

PRIMITIVES: tuple[Primitive, ...] = (
    Primitive(
        "box_states",
        "states",
        (
            Param("states", "custom", required=True, check=_states,
                  doc="1-3 of solid, liquid, gas in heating order; a heating change plays between each."),
            Param("particles", "custom", default=24, check=integer_between(*STATE_PARTICLES),
                  doc=f"How many particles ({STATE_PARTICLES[0]}-{STATE_PARTICLES[1]})."),
            Param("seconds", "custom", default=3.0, check=number_between(*STATE_SECONDS),
                  doc="Seconds each state moves."),
            _SEED,
            Param("thermometer", "bool", default=True, doc="A thermometer that rises with the heat."),
            _CAPTION,
        ),
        "Particles in a container: a solid vibrates, a liquid flows, a gas flies; heating changes one into the next.",
    ),
    Primitive(
        "box_entropy",
        "particles",
        (
            Param("particles", "custom", default=12, check=integer_between(*ENTROPY_PARTICLES),
                  doc=f"How many particles ({ENTROPY_PARTICLES[0]}-{ENTROPY_PARTICLES[1]})."),
            Param("seconds", "custom", default=8.0, check=number_between(*ENTROPY_SECONDS),
                  doc="Seconds they spread."),
            _SEED,
            Param("chart", "bool", default=True,
                  doc="Bars of Ω for every macrostate, the current one lit."),
            Param("formula", "bool", default=True, doc="Live Ω = C(N, n) and S = k_B ln Ω."),
            _CAPTION,
        ),
        "Particles start in one half and spread through the box; Ω and S = k_B ln Ω follow the macrostate.",
    ),
)
