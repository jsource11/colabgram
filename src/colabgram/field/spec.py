"""Primitive specs of the field engine (manim-free).

Field lines of point charges (one charge, a dipole, any mix of up to 4) with a test charge
and the force on it, and bar magnets whose N and S poles attract or repel. Also hosts the
deterministic values the renderer draws (field vectors, traced lines, boxes, magnet
positions), so they can be tested without rendering. Every coordinate is a plain float in
design units.

``trace`` follows any field function, not only point sources: a straight current's circling
B field or closed B loops (Maxwell, 0.8.0) are traced the same way with another field and
``end`` rule.
"""

from __future__ import annotations

import math
from typing import Any, Callable

from ..primitives import Param, Primitive

MAX_CHARGES = 4
COORD = 4  # charges and the test charge sit within ±COORD
MAX_Q = 3  # |q| of a charge
MIN_GAP = 1.5  # between two charges
TEST_GAP = 1  # from the test charge to every charge
LINES = (4, 16)  # field lines per unit charge (or per magnet pole)
MARGIN = 2.5  # room around the charges inside the drawn box
STEP = 0.05  # field line integration step
MAX_STEPS = 600
NULL = 1e-6  # a field weaker than this counts as zero
MIN_LINE = 0.5  # a drawn line shorter than this is a fragment, not a field line

FACINGS = ("single", "ns", "nn", "ss")
BAR = (2.0, 0.7)  # bar magnet length and thickness
POLE = 0.7  # each pole sits this far from the bar's center, inside the bar
POLE_R = 0.12  # field lines leave / reach a pole this far from it
GAPS = {"start": 1.2, "attract": 0.2, "repel": 2.4}  # free space between two facing bars
MAGNET_MARGIN = 1.5

Point = tuple[float, float]
Field = Callable[[float, float], tuple[float, float]]


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_num(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _fmt(value: float) -> str:
    return f"{round(value, 2):g}"


# -- parameter checks ---------------------------------------------------------------------
def _charge_ok(c: Any) -> bool:
    return (
        isinstance(c, (list, tuple)) and len(c) == 3
        and _is_num(c[0]) and _is_num(c[1]) and abs(c[0]) <= COORD and abs(c[1]) <= COORD
        and _is_int(c[2]) and 1 <= abs(c[2]) <= MAX_Q
    )


def _charges(value: Any) -> list[list]:
    if isinstance(value, (list, tuple)) and len(value) == 3 and not any(isinstance(v, (list, tuple)) for v in value):
        value = [value]  # one charge written without the outer list
    if (
        not isinstance(value, (list, tuple))
        or not 1 <= len(value) <= MAX_CHARGES
        or not all(_charge_ok(c) for c in value)
    ):
        raise ValueError(
            f"must be a list of 1 to {MAX_CHARGES} charges [x, y, q]: x and y between -{COORD} and {COORD}, "
            f"q a whole number from -{MAX_Q} to {MAX_Q} other than 0"
        )
    return [[float(x), float(y), int(q)] for x, y, q in value]


def _lines(value: Any) -> int:
    lo, hi = LINES
    if not _is_int(value) or not lo <= value <= hi:
        raise ValueError(f"must be a whole number between {lo} and {hi}")
    return int(value)


def _point(value: Any) -> list[float]:
    if (
        not isinstance(value, (list, tuple)) or len(value) != 2
        or not all(_is_num(v) and abs(v) <= COORD for v in value)
    ):
        raise ValueError(f"must be a point [x, y] with x and y between -{COORD} and {COORD}")
    return [float(value[0]), float(value[1])]


# -- values the renderer draws ------------------------------------------------------------
def charge_radius(q: int) -> float:
    """Radius of a drawn charge: a bigger |q| is a bigger disc."""
    return 0.26 + 0.06 * abs(q)


def field_at(sources: list, x: float, y: float) -> tuple[float, float]:
    """Field of point sources ``[x, y, q]`` at (x, y): sum of q·r̂/r² (k = 1)."""
    ex = ey = 0.0
    for sx, sy, q in sources:
        dx, dy = x - sx, y - sy
        r2 = dx * dx + dy * dy
        if r2 < 1e-12:
            continue
        k = q / (r2 * math.sqrt(r2))
        ex += k * dx
        ey += k * dy
    return ex, ey


def force_direction(sources: list, point: Point) -> tuple[float, float]:
    """Unit direction of the force on a positive test charge at ``point`` (the field's)."""
    ex, ey = field_at(sources, float(point[0]), float(point[1]))
    norm = math.hypot(ex, ey)
    return ex / norm, ey / norm


def _unit(v: tuple[float, float], sign: float) -> tuple[float, float] | None:
    norm = math.hypot(v[0], v[1])
    if norm < NULL:
        return None
    return sign * v[0] / norm, sign * v[1] / norm


def trace(field: Field, start: Point, *, step: float = STEP, max_steps: int = MAX_STEPS,
          end: Callable[[float, float], Point | None] | None = None, sign: float = 1.0) -> list[Point]:
    """Follow ``field`` (``sign`` -1: against it) from ``start`` in steps of ``step`` (midpoint
    rule on the unit direction). ``end(x, y)`` is asked about every new point: a returned
    point is the line's last one. The line also stops where the field vanishes or turns back
    (a balance point), or after ``max_steps``."""
    x, y = float(start[0]), float(start[1])
    points = [(x, y)]
    prev = None
    for _ in range(max_steps):
        d1 = _unit(field(x, y), sign)
        if d1 is None:
            break
        d2 = _unit(field(x + d1[0] * step / 2, y + d1[1] * step / 2), sign)
        if d2 is None or (prev is not None and d2[0] * prev[0] + d2[1] * prev[1] < -0.5):
            break
        x, y = x + d2[0] * step, y + d2[1] * step
        prev = d2
        last = end(x, y) if end is not None else None
        if last is not None:
            points.append((float(last[0]), float(last[1])))
            break
        points.append((x, y))
    return points


def _ender(sources: list, box: tuple, start: Point, radius: float | None, origin: int | None,
           hit: list[int]) -> Callable[[float, float], Point | None]:
    """``end`` rule for point sources: on reaching another source (snapped to its rim; its
    index goes to ``hit``) or the box edge (clipped onto it)."""
    x0, x1, y0, y1 = box
    prev = [start]

    def end(x: float, y: float) -> Point | None:
        for j, (sx, sy, q) in enumerate(sources):
            r = radius if radius is not None else charge_radius(q)
            dist = math.hypot(x - sx, y - sy)
            if j != origin and dist < r:
                hit.append(j)
                return sx + r * (x - sx) / dist, sy + r * (y - sy) / dist
        if not (x0 <= x <= x1 and y0 <= y <= y1):
            px, py = prev[0]
            t = 1.0
            for p, q, lo, hi in ((px, x, x0, x1), (py, y, y0, y1)):
                if q < lo:
                    t = min(t, (lo - p) / (q - p))
                elif q > hi:
                    t = min(t, (hi - p) / (q - p))
            return px + t * (x - px), py + t * (y - py)
        prev[0] = (x, y)
        return None

    return end


def field_lines(sources: list, lines: int, box: tuple, radius: float | None = None,
                inflow: bool = True) -> list[list[Point]]:
    """Field lines of point sources inside ``box``, each running in the field's direction.

    ``lines`` per unit of |q| leave every positive source, evenly spread from angle 0. With
    ``inflow``, negative sources also get their share: lines that arrive from the box edge
    (lines from a positive source are not drawn twice). ``radius``: rim where lines start and
    end (default: the drawn charge's)."""

    def field(x: float, y: float) -> tuple[float, float]:
        return field_at(sources, x, y)

    out = []
    for i, (sx, sy, q) in enumerate(sources):
        if q < 0 and not inflow:
            continue
        r = radius if radius is not None else charge_radius(q)
        n = lines * abs(q)
        for k in range(n):
            angle = 2 * math.pi * k / n
            start = (sx + r * math.cos(angle), sy + r * math.sin(angle))
            hit: list[int] = []
            points = trace(field, start, sign=1.0 if q > 0 else -1.0,
                           end=_ender(sources, box, start, radius, i, hit))
            if q < 0:
                if hit and sources[hit[0]][2] > 0:
                    continue  # already drawn from the positive source
                points.reverse()
            if _length(points) >= MIN_LINE:  # no fragments (e.g. a seed on a balance point)
                out.append(points)
    return out


def _length(points: list[Point]) -> float:
    return sum(math.dist(a, b) for a, b in zip(points, points[1:]))


def line_through(sources: list, point: Point, box: tuple, radius: float | None = None) -> list[Point]:
    """The field line through ``point``, in the field's direction (back to its source, on
    to where it ends)."""
    start = (float(point[0]), float(point[1]))

    def field(x: float, y: float) -> tuple[float, float]:
        return field_at(sources, x, y)

    ahead = trace(field, start, end=_ender(sources, box, start, radius, None, []))
    behind = trace(field, start, sign=-1.0, end=_ender(sources, box, start, radius, None, []))
    return behind[::-1] + ahead[1:]


def field_box(points: list, aspect: float, margin: float = MARGIN) -> tuple[float, float, float, float]:
    """(x0, x1, y0, y1): the points' bounds plus ``margin``, widened or heightened (never cut)
    to the stage's width/height ``aspect``."""
    xs, ys = [float(p[0]) for p in points], [float(p[1]) for p in points]
    x0, x1, y0, y1 = min(xs) - margin, max(xs) + margin, min(ys) - margin, max(ys) + margin
    w, h = x1 - x0, y1 - y0
    if w / h < aspect:
        grow = (h * aspect - w) / 2
        x0, x1 = x0 - grow, x1 + grow
    else:
        grow = (w / aspect - h) / 2
        y0, y1 = y0 - grow, y1 + grow
    return x0, x1, y0, y1


# -- bar magnets --------------------------------------------------------------------------
def magnet_force(facing: str) -> str | None:
    """Opposite poles facing attract, like poles repel; one magnet alone feels nothing."""
    return None if facing == "single" else ("attract" if facing == "ns" else "repel")


def magnets(facing: str, moved: bool = False, vertical: bool = False) -> list[tuple[float, float, float, float]]:
    """Bars as (cx, cy, nx, ny): center and the unit direction to the N pole.

    Pairs sit side by side with the poles of ``facing`` toward each other: ``ns`` the left
    N faces the right S. ``moved``: where the force took them (closer or farther apart).
    ``vertical``: stacked instead (the first on top), for tall stages."""
    if facing == "single":
        bars = [(0.0, 0.0, 1.0, 0.0)]
    else:
        gap = GAPS[magnet_force(facing)] if moved else GAPS["start"]
        c = gap / 2 + BAR[0] / 2
        left = 1.0 if facing in ("ns", "nn") else -1.0
        right = -1.0 if facing == "nn" else 1.0
        bars = [(-c, 0.0, left, 0.0), (c, 0.0, right, 0.0)]
    if vertical:  # turn a quarter clockwise: left goes on top
        bars = [(y, -x, ny, -nx) for x, y, nx, ny in bars]
    return bars


def magnet_poles(bars: list) -> list[list]:
    """Each bar as two point poles: N (+1) and S (-1)."""
    poles = []
    for cx, cy, nx, ny in bars:
        poles.append([cx + POLE * nx, cy + POLE * ny, 1])
        poles.append([cx - POLE * nx, cy - POLE * ny, -1])
    return poles


def _in_bar(x: float, y: float, bars: list) -> bool:
    for cx, cy, nx, _ in bars:
        half_w, half_h = (BAR[0] / 2, BAR[1] / 2) if nx else (BAR[1] / 2, BAR[0] / 2)
        if abs(x - cx) <= half_w and abs(y - cy) <= half_h:
            return True
    return False


def magnet_lines(bars: list, lines: int, box: tuple) -> list[list[Point]]:
    """The visible field lines of the bars, from N to S: ``lines`` leave every N pole toward
    an S pole or the box edge, and every S pole also gets lines arriving from the box edge,
    so a lone bar's field is the same on both sides. Each line is cut to the part outside
    the bars (it starts and ends at a bar's edge, within one step); what is left shorter than
    ``MIN_LINE`` (e.g. in the gap of touching bars) is dropped."""
    visible = []
    for line in field_lines(magnet_poles(bars), lines, box, radius=POLE_R):
        start, end = 0, len(line)
        while start < end and _in_bar(*line[start], bars):
            start += 1
        while end > start and _in_bar(*line[end - 1], bars):
            end -= 1
        if _length(line[start:end]) >= MIN_LINE:
            visible.append(line[start:end])
    return visible


def magnet_box(states: list, aspect: float) -> tuple[float, float, float, float]:
    """One box for every position the bars take (``states``: lists of bars)."""
    corners = []
    for bars in states:
        for cx, cy, nx, _ in bars:
            half_w, half_h = (BAR[0] / 2, BAR[1] / 2) if nx else (BAR[1] / 2, BAR[0] / 2)
            corners += [(cx - half_w, cy - half_h), (cx + half_w, cy + half_h)]
    return field_box(corners, aspect, margin=MAGNET_MARGIN)


# -- cross-parameter checks ---------------------------------------------------------------
def _charges_valid(params: dict[str, Any]) -> None:
    charges = params["charges"]
    for i, a in enumerate(charges):
        for j in range(i + 1, len(charges)):
            dist = math.hypot(a[0] - charges[j][0], a[1] - charges[j][1])
            if dist < MIN_GAP:
                raise ValueError(f"charges {i + 1} and {j + 1} are {_fmt(dist)} apart; "
                                 f"keep charges at least {MIN_GAP:g} apart")
    test = params["test"]
    if test is None:
        return
    for i, (x, y, _) in enumerate(charges):
        dist = math.hypot(test[0] - x, test[1] - y)
        if dist < TEST_GAP:
            raise ValueError(f"the test charge must be at least {TEST_GAP} away from every charge "
                             f"(charge {i + 1} is {_fmt(dist)} away)")
    if math.hypot(*field_at(charges, *test)) < NULL:
        raise ValueError(f"the field is zero at the test charge [{_fmt(test[0])}, {_fmt(test[1])}]; "
                         "move it off the balance point")


_CAPTION = Param("caption", "str", doc="Short line under the field.")

PRIMITIVES: list[Primitive] = [
    Primitive(
        "field_charges",
        "charges",
        (
            Param("charges", "custom", required=True, check=_charges,
                  doc=f"1 to {MAX_CHARGES} charges [x, y, q], x and y in ±{COORD}, q = ±1..±{MAX_Q}; "
                      "e.g. [[-2, 0, 1], [2, 0, -1]] is a dipole."),
            Param("lines", "custom", default=8, check=_lines,
                  doc=f"Field lines per unit charge ({LINES[0]}-{LINES[1]})."),
            Param("test", "custom", check=_point,
                  doc="A positive test charge at [x, y] and the force on it, along its field line."),
            _CAPTION,
        ),
        "Field lines leave positive charges and end on negative ones; a test charge feels a force along them.",
        check=_charges_valid,
    ),
    Primitive(
        "field_magnets",
        "facing",
        (
            Param("facing", "choice", required=True, choices=FACINGS,
                  doc="single: one bar magnet; ns: N faces S (attract); nn, ss: like poles face (repel)."),
            Param("lines", "custom", default=12, check=_lines,
                  doc=f"Field lines leaving each N pole ({LINES[0]}-{LINES[1]})."),
            Param("move", "bool", default=True, doc="The pair slides together (attract) or apart (repel)."),
            _CAPTION,
        ),
        "Bar magnets with N and S poles and curved field lines from N to S; opposite poles attract, like poles repel.",
    ),
]
