"""Primitive specs of the axes engine (manim-free).

Function plots on auto-laid-out axes: points with guides, live parameter sweeps,
secant-to-tangent limits, Riemann sums, converging partial sums, probability
distributions and sampling. Every user value is in *math* units; the renderer fits the
axes to the stage in every format.

Also hosts the deterministic numbers the renderer draws (window, Riemann sums,
distributions, sample means) so they can be tested without rendering.
"""

from __future__ import annotations

import ast
import math
import random
import re
from typing import Any, Callable

from ..primitives import Param, Primitive
from ..safe_math import _CONSTS, _FUNCS, ExpressionError, compile_expression, sample_domain

LIMIT = 1e6  # math-unit bound for points, 'at' and 'h'
SWEEP_LIMIT = 1000.0  # bound for swept parameter values
SWEEP_CHECKS = 8  # intermediate frames per sweep step validated before rendering
MAX_CURVES = 8
MAX_POINTS = 8
RESERVED = frozenset({"x", *_CONSTS, *_FUNCS})
DISTRIBUTIONS = ("normal", "binomial", "poisson")
POPULATIONS = ("uniform", "exponential", "bimodal")
RULES = ("left", "right", "midpoint")
MARKERS = ("none", "slope", "vertex")
MAX_AXIS_NAME = 12  # characters of an axis name


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value == value


def fmt(value: float) -> str:
    """Short human number: 3, -2.5, 0.333."""
    text = f"{value:.3g}"
    return "0" if text == "-0" else text


# -- parameter checks -------------------------------------------------------------------
def _number_between(lo: float, hi: float) -> Callable[[Any], float]:
    def check(value: Any) -> float:
        if not _is_number(value) or not lo <= value <= hi:
            raise ValueError(f"must be a number between {lo:g} and {hi:g}")
        return float(value)

    return check


def _int_between(lo: int, hi: int) -> Callable[[Any], int]:
    def check(value: Any) -> int:
        if not isinstance(value, int) or isinstance(value, bool) or not lo <= value <= hi:
            raise ValueError(f"must be an integer between {lo} and {hi}")
        return value

    return check


def _positive(value: Any) -> float:
    if not _is_number(value) or not 0 < value <= 1000:
        raise ValueError("must be a number greater than 0 and at most 1000")
    return float(value)


def _nonzero(value: Any) -> float:
    if not _is_number(value) or value == 0 or abs(value) > LIMIT:
        raise ValueError(f"must be a non-zero number between {-LIMIT:g} and {LIMIT:g}")
    return float(value)


def _nonempty(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("must be a non-empty string")
    return value


def _axis_name(value: Any) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > MAX_AXIS_NAME:
        raise ValueError(f"must be a non-empty text of at most {MAX_AXIS_NAME} characters")
    from matplotlib.mathtext import MathTextParser

    try:
        MathTextParser("path").parse(f"${value}$")
    except ValueError:
        raise ValueError("must be valid mathtext, e.g. 'v/c' or '\\gamma'") from None
    return value


def _expressions(lo: int) -> Callable[[Any], list[str]]:
    def check(value: Any) -> list[str]:
        if isinstance(value, str):
            value = [value]
        if not isinstance(value, (list, tuple)) or not lo <= len(value) <= MAX_CURVES or not all(
            isinstance(v, str) and v.strip() for v in value
        ):
            raise ValueError(f"must be a list of {lo} to {MAX_CURVES} expressions in x")
        for i, item in enumerate(value, 1):
            try:
                compile_expression(item)
            except ExpressionError as exc:
                raise ValueError(f"item {i}: {exc}") from None
        return list(value)

    return check


def _points(value: Any) -> list[list[float]]:
    if (
        not isinstance(value, (list, tuple))
        or len(value) > MAX_POINTS
        or not all(
            isinstance(p, (list, tuple)) and len(p) == 2
            and all(_is_number(v) and abs(v) <= LIMIT for v in p)
            for p in value
        )
    ):
        raise ValueError(f"must be a list of up to {MAX_POINTS} [x, y] number pairs")
    return [[float(x), float(y)] for x, y in value]


_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,7}$")


def _assignment(value: Any, what: str) -> dict[str, float]:
    if (
        not isinstance(value, dict)
        or not 1 <= len(value) <= 4
        or not all(isinstance(k, str) and _NAME.match(k) for k in value)
        or not all(_is_number(v) and abs(v) <= SWEEP_LIMIT for v in value.values())
    ):
        raise ValueError(
            f"must be {what} of 1 to 4 parameter names to numbers between "
            f"{-SWEEP_LIMIT:g} and {SWEEP_LIMIT:g}"
        )
    for name in value:
        if name in RESERVED:
            raise ValueError(f"cannot use the reserved name '{name}'")
    return {k: float(v) for k, v in value.items()}


def _start(value: Any) -> dict[str, float]:
    return _assignment(value, "a mapping")


def _steps(value: Any) -> list[dict[str, float]]:
    if not isinstance(value, (list, tuple)) or not 1 <= len(value) <= 8:
        raise ValueError("must be a list of 1 to 8 mappings, e.g. [{m: -2}, {m: 2}]")
    try:
        return [_assignment(step, "a list of mappings") for step in value]
    except ValueError:
        raise ValueError("must be a list of 1 to 8 mappings, e.g. [{m: -2}, {m: 2}]") from None


def _counts(value: Any) -> list[int]:
    if (
        not isinstance(value, (list, tuple))
        or not 1 <= len(value) <= 6
        or not all(isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= 64 for n in value)
        or any(b <= a for a, b in zip(value, value[1:]))
    ):
        raise ValueError("must be a list of 1 to 6 increasing integers between 1 and 64")
    return list(value)


def _shade(value: Any) -> list[float]:
    if (
        not isinstance(value, (list, tuple))
        or len(value) > 3
        or not all(_is_number(k) and 0.1 <= k <= 4 for k in value)
    ):
        raise ValueError("must be a list of up to 3 numbers between 0.1 and 4 (standard deviations)")
    return [float(k) for k in value]


# -- cross-parameter checks ---------------------------------------------------------------
def _domain(name: str, fn: str, lo: float, hi: float) -> tuple[list[float], list[float]]:
    try:
        return sample_domain(fn, lo, hi)
    except ExpressionError as exc:
        raise ValueError(f"parameter '{name}' {exc}") from None


def _span(r: list[float]) -> str:
    return f"[{r[0]:g}, {r[1]:g}]"


def _count_matches(labels: list[str], items: list[str], what: str) -> None:
    if labels and len(labels) != len(items):
        raise ValueError(
            f"'labels' has {len(labels)} labels but '{what}' has {len(items)} {what}"
        )


def _check_axes(params: dict[str, Any]) -> None:
    curves = params["curves"]
    _count_matches(params["labels"], curves, "curves")
    if params["mirror"] and not curves:
        raise ValueError("'mirror' needs at least one curve to reflect")
    if params["inverse_label"] and not params["mirror"]:
        raise ValueError("'inverse_label' needs 'mirror: true'")
    for fn in curves:
        _domain("curves", fn, *params["x_range"])
    xr, yr = axes_window(params)
    for x, y in params["points"]:
        if not xr[0] <= x <= xr[1]:
            raise ValueError(f"point ({fmt(x)}, {fmt(y)}) is outside the x window {_span(xr)}")
        if not yr[0] <= y <= yr[1]:
            raise ValueError(f"point ({fmt(x)}, {fmt(y)}) is outside the y window {_span(yr)}")


def bind(fn: str, values: dict[str, float]) -> str:
    """``fn`` with each parameter name replaced by its value (still a safe expression)."""
    tree = ast.parse(fn, mode="eval")

    class _Bind(ast.NodeTransformer):
        def visit_Name(self, node: ast.Name) -> ast.AST:  # noqa: N802
            if node.id in values:
                return ast.copy_location(ast.Constant(values[node.id]), node)
            return node

    return ast.unparse(_Bind().visit(tree))


def sweep_frames(start: dict[str, float], steps: list[dict[str, float]]) -> list[dict[str, float]]:
    """Keyframes of a sweep: the start values, then each step applied on top."""
    frames = [dict(start)]
    for step in steps:
        frames.append({**frames[-1], **step})
    return frames


def blend(a: dict[str, float], b: dict[str, float], t: float) -> dict[str, float]:
    # plain floats: manim rate functions return numpy scalars, whose repr ('np.float64(..)')
    # would make ``bind`` produce an expression that no longer compiles
    return {k: float(a[k] + (b[k] - a[k]) * t) for k in a}


_TERM = r"[A-Za-z](?:\^(?:\{[^}]*\}|\w))?"  # a variable with an optional power: x, x^2, x^{10}


def live_tex(tex: str, values: dict[str, float]) -> str:
    """Formula with ``{name}`` placeholders filled by the current values, written as a
    person would: signs tidied, 1x -> x, -1x -> -x, zero terms dropped (y = 0x + 3 -> y = 3)."""
    for name, value in values.items():
        tex = tex.replace("{" + name + "}", fmt(round(value, 2)))
    tex = tex.replace("+ -", "- ").replace("- -", "+ ").replace("+-", "-").replace("--", "+")
    zero = rf"0(?:{_TERM})?(?![\w.])"
    tex = re.sub(rf"\s*[+-]\s*{zero}", "", tex)  # ... + 0, ... - 0x
    tex = re.sub(rf"(=\s*){zero}\s*\+\s*", r"\1", tex)  # = 0x + 3 -> = 3
    tex = re.sub(rf"(=\s*){zero}\s*-\s*", r"\1-", tex)  # = 0x^2 - 1 -> = -1
    tex = re.sub(rf"(=\s*){zero}\s*$", r"\g<1>0", tex)  # = 0x -> = 0
    return re.sub(r"(?<![\w.])1(?=[A-Za-z])", "", tex)  # 1x -> x, -1x -> -x


def _check_sweep(params: dict[str, Any]) -> None:
    start, fn = params["start"], params["fn"]
    for i, step in enumerate(params["steps"], 1):
        for name in step:
            if name not in start:
                raise ValueError(f"step {i} sets '{name}', which is not in 'start'")
    try:
        source = bind(fn, start)
    except SyntaxError:
        source = fn  # compile_expression reports the syntax error
    try:
        compile_expression(source)
    except ExpressionError as exc:
        raise ValueError(f"parameter 'fn' {exc}") from None
    xr = params["x_range"]
    frames = sweep_frames(start, params["steps"])
    for a, b in zip(frames, frames[1:]):
        for k in range(SWEEP_CHECKS + 1):
            values = blend(a, b, k / SWEEP_CHECKS)
            try:
                sample_domain(bind(fn, values), *xr)
            except ExpressionError:
                where = ", ".join(f"{n}={fmt(v)}" for n, v in values.items())
                raise ValueError(
                    f"parameter 'fn' is undefined or too large inside x_range {_span(xr)} "
                    f"when {where}"
                ) from None


def _check_tangent(params: dict[str, Any]) -> None:
    xr, at, h = params["x_range"], params["at"], params["h"]
    if not xr[0] <= at <= xr[1]:
        raise ValueError(f"'at' must lie inside x_range {_span(xr)}")
    if not xr[0] <= at + h <= xr[1]:
        raise ValueError(f"'at' + 'h' must lie inside x_range {_span(xr)}")
    _domain("fn", params["fn"], *xr)


def area_window(params: dict[str, Any]) -> list[float]:
    a, b = params["interval"]
    if params["x_range"]:
        return params["x_range"]
    pad = (b - a) * 0.15
    return [a - pad, b + pad]


def _check_area(params: dict[str, Any]) -> None:
    xr, (a, b) = params["x_range"], params["interval"]
    if xr and not (xr[0] <= a and b <= xr[1]):
        raise ValueError(f"'interval' must lie inside x_range {_span(xr)}")
    _domain("fn", params["fn"], *area_window(params))


def _check_series(params: dict[str, Any]) -> None:
    terms = params["terms"]
    _count_matches(params["labels"], terms, "terms")
    xr = params["x_range"]
    for i, term in enumerate(terms, 1):
        try:
            sample_domain(term, *xr)
        except ExpressionError as exc:
            raise ValueError(f"parameter 'terms' item {i}: {exc}") from None
    if params["target"]:
        _domain("target", params["target"], *xr)


def _check_dist(params: dict[str, Any]) -> None:
    if params["shade"] and params["kind"] != "normal":
        raise ValueError("'shade' only applies to kind 'normal'")


# -- numbers the renderer draws --------------------------------------------------------------
def _bounds(ys: list[float], pad: float) -> list[float]:
    lo, hi = min(ys), max(ys)
    if hi - lo < 1e-6 * max(abs(lo), abs(hi), 1.0):
        return [lo - 1.0, hi + 1.0]
    margin = (hi - lo) * pad
    return [lo - margin, hi + margin]


def axes_window(params: dict[str, Any]) -> tuple[list[float], list[float]]:
    """(x window, y window) of an ``axes`` scene, in math units."""
    xr = list(params["x_range"])
    if params["y_range"]:
        yr = list(params["y_range"])
    elif params["curves"]:
        ys = [y for fn in params["curves"] for y in sample_domain(fn, *xr)[1]]
        ys += [p[1] for p in params["points"]] + [0.0]
        yr = _bounds(ys, 0.1)
    else:  # a bare coordinate plane: square grid, grown to hold every point
        ys = [p[1] for p in params["points"]]
        yr = [min([xr[0], *ys]), max([xr[1], *ys])]
    if params["mirror"]:  # reflection across y = x needs one square window
        lo, hi = min(xr[0], yr[0]), max(xr[1], yr[1])
        xr, yr = [lo, hi], [lo, hi]
    return xr, yr


def slope(fn: str, at: float, h: float) -> float:
    f = compile_expression(fn)
    return (f(at + h) - f(at)) / h


def derivative(fn: str, at: float) -> float:
    f = compile_expression(fn)
    eps = 1e-5 * max(1.0, abs(at))
    return (f(at + eps) - f(at - eps)) / (2 * eps)


def riemann(fn: str, a: float, b: float, n: int, rule: str) -> tuple[list[tuple[float, float, float]], float]:
    """Rectangles ``(x_left, width, height)`` of an n-term Riemann sum, and the sum."""
    f = compile_expression(fn)
    w = (b - a) / n
    shift = {"left": 0.0, "right": 1.0, "midpoint": 0.5}[rule]
    rects = [(a + i * w, w, f(a + (i + shift) * w)) for i in range(n)]
    return rects, sum(h * w for _, _, h in rects)


def integral(fn: str, a: float, b: float, intervals: int = 600) -> float:
    """Simpson's rule."""
    f = compile_expression(fn)
    h = (b - a) / intervals
    total = f(a) + f(b)
    total += sum((4 if i % 2 else 2) * f(a + i * h) for i in range(1, intervals))
    return total * h / 3


def within(k: float) -> float:
    """Probability that a normal value lies within k standard deviations of the mean."""
    return math.erf(k / math.sqrt(2))


def normal_pdf(x: float, mean: float, sd: float) -> float:
    return math.exp(-0.5 * ((x - mean) / sd) ** 2) / (sd * math.sqrt(2 * math.pi))


def pmf(kind: str, n: int, p: float, rate: float) -> list[tuple[int, float]]:
    """(k, P(X = k)) for a discrete distribution, over the values worth drawing."""
    if kind == "binomial":
        return [(k, math.comb(n, k) * p**k * (1 - p) ** (n - k)) for k in range(n + 1)]
    top = max(8, math.ceil(rate + 4 * math.sqrt(rate)))
    return [(k, math.exp(-rate) * rate**k / math.factorial(k)) for k in range(top + 1)]


POPULATION_STATS = {  # (mean, standard deviation, support)
    "uniform": (0.5, math.sqrt(1 / 12), (0.0, 1.0)),
    "exponential": (1.0, 1.0, (0.0, 5.0)),
    "bimodal": (0.5, math.sqrt(0.08**2 + 0.25**2), (0.0, 1.0)),
}


def draw(population: str, rng: random.Random) -> float:
    if population == "uniform":
        return rng.random()
    if population == "exponential":
        return min(rng.expovariate(1.0), 5.0)
    center = 0.25 if rng.random() < 0.5 else 0.75
    return min(max(rng.gauss(center, 0.08), 0.0), 1.0)


def draw_samples(population: str, n: int, samples: int, seed: int = 0) -> list[list[float]]:
    """``samples`` independent samples of size ``n`` (deterministic per seed)."""
    rng = random.Random(seed)
    return [[draw(population, rng) for _ in range(n)] for _ in range(samples)]


def sample_means(population: str, n: int, samples: int, seed: int = 0) -> list[float]:
    """Means of ``samples`` independent samples of size ``n`` (deterministic per seed)."""
    return [sum(s) / n for s in draw_samples(population, n, samples, seed)]


def histogram(values: list[float], bins: int, lo: float, hi: float) -> list[int]:
    counts = [0] * bins
    width = (hi - lo) / bins
    for v in values:
        counts[min(bins - 1, max(0, int((v - lo) / width)))] += 1
    return counts


# -- primitives ----------------------------------------------------------------------------
_CAPTION = Param("caption", "str", doc="Short line under the axes.")
_Y_RANGE = Param("y_range", "range", doc="[y_min, y_max]; automatic when omitted.")

PRIMITIVES: list[Primitive] = [
    Primitive(
        "axes",
        "curves",
        (
            Param("curves", "custom", default=[], check=_expressions(0),
                  doc="Up to 8 expressions in x, each traced by the light pen."),
            Param("labels", "str_list", default=[], doc="Formula label per curve."),
            Param("points", "custom", default=[], check=_points,
                  doc="Up to 8 [x, y] points, labelled with their coordinates."),
            Param("guides", "bool", default=True, doc="Dashed guide lines from each point to the axes."),
            Param("grid", "bool", default=True),
            Param("quadrants", "bool", default=False, doc="Name the quadrants I-IV."),
            Param("mirror", "bool", default=False,
                  doc="Draw y = x and reflect the first curve across it (its inverse)."),
            Param("inverse_label", "str", doc="Formula label of the reflected curve."),
            Param("x_range", "range", default=[-5.0, 5.0], doc="[x_min, x_max]."),
            _Y_RANGE,
            Param("x_label", "custom", check=_axis_name,
                  doc=f"Name of the x axis (mathtext, at most {MAX_AXIS_NAME} characters); default 'x'."),
            Param("y_label", "custom", check=_axis_name,
                  doc=f"Name of the y axis (mathtext, at most {MAX_AXIS_NAME} characters); default 'y'."),
            _CAPTION,
        ),
        "Axes with grid; curves traced by light, points with dashed guides, reflection on y = x.",
        check=_check_axes,
    ),
    Primitive(
        "axes_sweep",
        "fn",
        (
            Param("fn", "custom", required=True, check=_nonempty,
                  doc="Expression in x and the swept parameters, e.g. 'm*x + b'."),
            Param("start", "custom", required=True, check=_start,
                  doc="Initial parameter values, e.g. {m: 1, b: 0}."),
            Param("steps", "custom", required=True, check=_steps,
                  doc="Successive targets, e.g. [{m: -2}, {m: 2}, {b: 3}]; the graph follows live."),
            Param("tex", "str", doc="Live formula; {m} shows the current value of m."),
            Param("marker", "choice", default="none", choices=MARKERS,
                  doc="slope: rise/run triangle; vertex: the turning point leaves a trail."),
            Param("x_range", "range", default=[-5.0, 5.0]),
            Param("y_range", "range", doc="Defaults to x_range (equal scale)."),
            _CAPTION,
        ),
        "Live parameter sweep: coefficients glide and the graph and formula follow.",
        check=_check_sweep,
    ),
    Primitive(
        "axes_tangent",
        "fn",
        (
            Param("fn", "expression", required=True),
            Param("at", "custom", required=True, check=_number_between(-LIMIT, LIMIT),
                  doc="x of the tangent point."),
            Param("h", "custom", default=1.5, check=_nonzero, doc="Initial secant width."),
            Param("x_range", "range", default=[-3.0, 3.0]),
            _Y_RANGE,
            _CAPTION,
        ),
        "A secant through x and x + h turns into the tangent as h shrinks to 0.",
        check=_check_tangent,
    ),
    Primitive(
        "axes_area",
        "fn",
        (
            Param("fn", "expression", required=True),
            Param("interval", "range", default=[0.0, 1.0], doc="[a, b] to integrate over."),
            Param("n", "custom", default=[4, 8, 16, 32], check=_counts,
                  doc="Rectangle counts shown in turn (increasing, 1-64)."),
            Param("rule", "choice", default="right", choices=RULES),
            Param("x_range", "range", doc="Defaults to the interval plus a margin."),
            _Y_RANGE,
            _CAPTION,
        ),
        "Riemann rectangles refine and their sum converges to the exact area.",
        check=_check_area,
    ),
    Primitive(
        "axes_series",
        "terms",
        (
            Param("terms", "custom", required=True, check=_expressions(1),
                  doc="1-8 terms in x; the partial sums are drawn one after another."),
            Param("labels", "str_list", default=[], doc="Formula per term, shown in its color."),
            Param("target", "expression", doc="The function the sums approach (dashed)."),
            Param("show_terms", "bool", default=True, doc="Flash each term's own curve first."),
            Param("x_range", "range", default=[-6.0, 6.0]),
            Param("y_range", "range", doc="Defaults to the target's range plus a margin."),
            _CAPTION,
        ),
        "Partial sums converge to a target, each new term in its own color (Taylor, Fourier).",
        check=_check_series,
    ),
    Primitive(
        "axes_dist",
        "kind",
        (
            Param("kind", "choice", required=True, choices=DISTRIBUTIONS),
            Param("mean", "custom", default=0.0, check=_number_between(-1000, 1000),
                  doc="normal: the mean."),
            Param("sd", "custom", default=1.0, check=_positive, doc="normal: standard deviation."),
            Param("n", "custom", default=10, check=_int_between(1, 40), doc="binomial: trials."),
            Param("p", "custom", default=0.5, check=_number_between(0, 1),
                  doc="binomial: success probability."),
            Param("rate", "custom", default=3.0, check=_number_between(0.1, 30),
                  doc="poisson: mean count λ."),
            Param("shade", "custom", default=[], check=_shade,
                  doc="normal: shade mean ± k·sd for each k, e.g. [1, 2, 3] (68-95-99.7)."),
            Param("formula", "bool", default=True, doc="Show the density/mass formula."),
            _CAPTION,
        ),
        "A probability distribution: bell curve with shaded regions, or probability bars.",
        check=_check_dist,
    ),
    Primitive(
        "axes_sampling",
        "population",
        (
            Param("population", "choice", default="uniform", choices=POPULATIONS),
            Param("n", "custom", default=30, check=_int_between(2, 100), doc="Sample size."),
            Param("samples", "custom", default=200, check=_int_between(20, 500),
                  doc="How many sample means fill the histogram."),
            Param("bins", "custom", default=15, check=_int_between(6, 30)),
            Param("seed", "custom", default=0, check=_int_between(0, 1_000_000)),
            _CAPTION,
        ),
        "Sample means drop into a histogram that grows into a bell curve (central limit).",
    ),
]

