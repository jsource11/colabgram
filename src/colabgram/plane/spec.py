"""Primitive specs of the plane engine (manim-free).

A coordinate plane in math units, laid out automatically on the stage: vectors as arrows
(scalar multiplication, tip-to-tail addition), 2x2 matrices transforming the whole grid
with i-hat/j-hat (and eigenvectors that only stretch), and complex multiplication as a
rotation. Also hosts the deterministic math the renderer draws, testable without manim.
"""

from __future__ import annotations

import math
from functools import lru_cache
from typing import Any, Callable

from ..fx.spec import integer_between, number_between
from ..primitives import Param, Primitive

VECTOR_LIMIT = 6
MAX_VECTORS = 4
MATRIX_LIMIT = 4
Z_LIMIT = 4
BY_LIMIT = 2
MODULUS_LIMIT = 10
EPS = 1e-9


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value == value


def _pair(value: Any, limit: float) -> list[float] | None:
    """[x, y] with both numbers within ±limit, or None."""
    if (
        isinstance(value, (list, tuple))
        and len(value) == 2
        and all(_is_number(v) and abs(v) <= limit for v in value)
    ):
        return [float(value[0]), float(value[1])]
    return None


def _vectors(least: int) -> Callable[[Any], list[list[float]]]:
    amount = f"1 to {MAX_VECTORS}" if least else f"up to {MAX_VECTORS}"
    message = (
        f"must be a list of {amount} nonzero vectors [x, y], "
        f"numbers between -{VECTOR_LIMIT} and {VECTOR_LIMIT}"
    )

    def check(value: Any) -> list[list[float]]:
        if not isinstance(value, (list, tuple)) or not least <= len(value) <= MAX_VECTORS:
            raise ValueError(message)
        pairs = [_pair(v, VECTOR_LIMIT) for v in value]
        if any(p is None or p == [0.0, 0.0] for p in pairs):
            raise ValueError(message)
        return pairs

    return check


def _complex(limit: float) -> Callable[[Any], list[float]]:
    message = f"must be a nonzero complex number [re, im], numbers between -{limit} and {limit}"

    def check(value: Any) -> list[float]:
        pair = _pair(value, limit)
        if pair is None or pair == [0.0, 0.0]:
            raise ValueError(message)
        return pair

    return check


def _matrix(value: Any) -> list[list[float]]:
    rows = [_pair(r, MATRIX_LIMIT) for r in value] if isinstance(value, (list, tuple)) else []
    if len(rows) != 2 or any(r is None for r in rows):
        raise ValueError(
            f"must be a 2x2 matrix [[a, b], [c, d]], numbers between -{MATRIX_LIMIT} and {MATRIX_LIMIT}"
        )
    return rows


@lru_cache(maxsize=256)
def _parses(tex: str) -> bool:
    from matplotlib.mathtext import MathTextParser

    try:
        MathTextParser("path").parse(f"${tex}$")
    except ValueError:
        return False
    return True


def _is_math(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip()) and _parses(value)


def _labels(value: Any) -> list[str]:
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, (list, tuple)) or not all(_is_math(v) for v in value):
        raise ValueError("must be a list of math labels that parse without LaTeX, e.g. '\\vec{v}'")
    return list(value)


def _label(value: Any) -> str:
    if not _is_math(value):
        raise ValueError("must be a math label that parses without LaTeX, e.g. 'e^{i\\pi} = -1'")
    return value


# -- cross-parameter checks -----------------------------------------------------------------
def _vectors_consistent(params: dict[str, Any]) -> None:
    labels, vectors, op = params["labels"], params["vectors"], params["op"]
    if labels and len(labels) != len(vectors):
        raise ValueError(f"'labels' has {len(labels)} names but 'vectors' has {len(vectors)} vectors")
    if op == "add" and len(vectors) != 2:
        raise ValueError(f"op 'add' needs exactly 2 vectors, got {len(vectors)}")
    if op == "scale" and len(vectors) != 1:
        raise ValueError(f"op 'scale' needs exactly 1 vector, got {len(vectors)}")


def _eigen_real(params: dict[str, Any]) -> None:
    if params["eigen"] and not eigen_pairs(params["matrix"]):
        raise ValueError("'eigen' needs a matrix with real eigenvalues")


def _complex_bounded(params: dict[str, Any]) -> None:
    steps = complex_steps(params["z"], params["by"], params["times"])
    for k, value in enumerate(steps[1:], start=1):
        if abs(value) > MODULUS_LIMIT + EPS:
            plural = "s" if k > 1 else ""
            raise ValueError(
                f"z grows to {abs(value):.3g} after {k} multiplication{plural}; "
                f"every step must stay within {MODULUS_LIMIT}"
            )


# -- deterministic math drawn by the renderer ---------------------------------------------------
def eigen_pairs(matrix: list[list[float]]) -> list[tuple[float, tuple[float, float]]]:
    """Real eigenvalues (largest first) with a unit eigenvector each; [] when complex.

    A multiple of the identity returns both axes; a defective matrix (shear) one direction.
    """
    (a, b), (c, d) = matrix
    half_trace = (a + d) / 2
    disc = half_trace**2 - (a * d - b * c)
    if disc < -EPS:
        return []
    root = math.sqrt(max(disc, 0.0))
    values = [half_trace + root] if root < 1e-12 else [half_trace + root, half_trace - root]
    pairs: list[tuple[float, tuple[float, float]]] = []
    for lam in values:
        rows = ((a - lam, b), (c, d - lam))
        p, q = max(rows, key=lambda r: math.hypot(*r))
        if math.hypot(p, q) < 1e-12:  # A = λI: every direction is an eigenvector
            return [(lam, (1.0, 0.0)), (lam, (0.0, 1.0))]
        x, y = -q, p  # null vector of the row (p, q)
        if x < -EPS or (abs(x) <= EPS and y < 0):
            x, y = -x, -y
        n = math.hypot(x, y)
        pairs.append((lam, (x / n, y / n)))
    return pairs


def complex_steps(z: list[float], by: list[float], times: int) -> list[complex]:
    """z, z·by, z·by², ... (``times`` multiplications), rounded to drop float noise."""
    value, factor = complex(*z), complex(*by)
    steps = [value]
    for _ in range(times):
        value *= factor
        steps.append(complex(round(value.real, 12), round(value.imag, 12)))
    return [complex(v.real + 0.0, v.imag + 0.0) for v in steps]


PRIMITIVES: tuple[Primitive, ...] = (
    Primitive(
        "plane_vectors",
        "vectors",
        (
            Param("vectors", "custom", required=True, check=_vectors(1),
                  doc=f"1-{MAX_VECTORS} arrows [x, y] in plane units (±{VECTOR_LIMIT})."),
            Param("labels", "custom", default=[], check=_labels,
                  doc="Math label per vector (default \\vec{v}, \\vec{w}, ...)."),
            Param("op", "choice", default="show", choices=("show", "scale", "add"),
                  doc="show the arrows; scale 1 vector by 'factor'; add 2 vectors tip-to-tail."),
            Param("factor", "custom", default=2.0, check=number_between(-3, 3, exclude=0),
                  doc="Scalar for op 'scale'."),
            Param("components", "bool", default=False,
                  doc="Dashed x/y components and the magnitude formula."),
            Param("caption", "str", doc="Short line under the plane."),
        ),
        "A number plane where vectors are light arrows: show, scale or add them tip-to-tail.",
        check=_vectors_consistent,
    ),
    Primitive(
        "plane_matrix",
        "matrix",
        (
            Param("matrix", "custom", required=True, check=_matrix,
                  doc=f"2x2 matrix [[a, b], [c, d]] (±{MATRIX_LIMIT}); its columns are A·i-hat, A·j-hat."),
            Param("vectors", "custom", default=[], check=_vectors(0),
                  doc="Extra arrows carried by the transformation."),
            Param("eigen", "bool", default=False,
                  doc="Mark the eigenvector spans: those arrows only stretch."),
            Param("caption", "str", doc="Short line under the plane."),
        ),
        "The whole grid transforms under a 2x2 matrix; i-hat and j-hat land on its columns.",
        check=_eigen_real,
    ),
    Primitive(
        "plane_complex",
        "z",
        (
            Param("z", "custom", required=True, check=_complex(Z_LIMIT),
                  doc=f"Starting complex number [re, im] (±{Z_LIMIT})."),
            Param("by", "custom", default=[0.0, 1.0], check=_complex(BY_LIMIT),
                  doc="Multiplier [re, im]; default i (a quarter turn)."),
            Param("times", "custom", default=1, check=integer_between(1, 4),
                  doc="How many times z is multiplied."),
            Param("circle", "bool", default=False, doc="Draw the unit circle."),
            Param("label", "custom", check=_label, doc="Math shown at the end, e.g. e^{i\\pi} = -1."),
            Param("caption", "str", doc="Short line under the plane."),
        ),
        "Complex plane: multiplying z turns (and scales) its arrow along a glowing arc.",
        check=_complex_bounded,
    ),
)
