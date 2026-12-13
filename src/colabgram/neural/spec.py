"""Primitive specs for colabgram.neural (must not import manim).

Also hosts the deterministic, manim-free numbers the renderer draws (pseudo-gradients,
convolution values), so they can be tested without rendering.
"""

from __future__ import annotations

import math
import random
from typing import Any

from ..primitives import Param, Primitive

MAX_LAYERS = 8
MAX_NEURONS = 12
CONV_SIZES = (5, 9)
KERNEL_SIZES = (2, 4)
MAX_SEED = 1_000_000


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _layers(value: Any) -> list[int]:
    if (
        not isinstance(value, (list, tuple))
        or not 1 <= len(value) <= MAX_LAYERS
        or not all(_is_int(n) and 1 <= n <= MAX_NEURONS for n in value)
    ):
        raise ValueError(
            f"must be a list of 1 to {MAX_LAYERS} integers, each between 1 and {MAX_NEURONS}"
        )
    return list(value)


def _int_between(lo: int, hi: int):  # noqa: ANN202
    def check(value: Any) -> int:
        if not _is_int(value) or not lo <= value <= hi:
            raise ValueError(f"must be an integer between {lo} and {hi}")
        return value

    return check


def _labels_match_layers(params: dict[str, Any]) -> None:
    labels, layers = params["labels"], params["layers"]
    if labels and len(labels) != len(layers):
        raise ValueError(
            f"'labels' has {len(labels)} names but 'layers' has {len(layers)} layers"
        )


MAX_TOKENS, MAX_TOKEN_LEN = 5, 8
ATTENTION_DIM = 3  # columns of Q, K and V (d_k)
ATTENTION_FORMULA = (
    "\\mathrm{Attention}(Q,K,V) = "
    "\\mathrm{softmax}\\left(\\frac{QK^{T}}{\\sqrt{d_k}}\\right)V"
)


def _tokens(value: Any) -> list[str]:
    if (
        not isinstance(value, (list, tuple))
        or not 2 <= len(value) <= MAX_TOKENS
        or not all(isinstance(t, str) and t.strip() and len(t) <= MAX_TOKEN_LEN for t in value)
    ):
        raise ValueError(
            f"must be a list of 2 to {MAX_TOKENS} tokens of at most {MAX_TOKEN_LEN} characters"
        )
    return list(value)


_LAYERS_DOC = (
    f"Neurons per layer, e.g. [3, 5, 2] (1-{MAX_LAYERS} layers, 1-{MAX_NEURONS} each; "
    "large layers show an ellipsis)."
)
_LABELS = Param("labels", "str_list", default=[], doc="Optional name under each layer.")
_SEED = Param(
    "seed", "custom", default=0, check=_int_between(0, MAX_SEED), doc="Seed for the pseudo-values."
)

PRIMITIVES: tuple[Primitive, ...] = (
    Primitive(
        "network",
        "layers",
        (
            Param("layers", "custom", required=True, check=_layers, doc=_LAYERS_DOC),
            _LABELS,
            Param("caption", "str", doc="Short line under the network."),
            Param("forward", "bool", default=True, doc="Play a forward pass (signal pulses)."),
        ),
        "Neural network of glowing neurons and light edges; signal pulses run forward.",
        check=_labels_match_layers,
    ),
    Primitive(
        "backprop",
        "layers",
        (
            Param("layers", "custom", required=True, check=_layers, doc=_LAYERS_DOC),
            _LABELS,
            Param("caption", "str", doc="Short line under the network (has a default text)."),
            _SEED,
        ),
        "Gradients flow backwards; edges recolor and thicken by gradient magnitude. "
        "Reuses the network on stage when it has the same shape.",
        check=_labels_match_layers,
    ),
    Primitive(
        "conv",
        "size",
        (
            Param(
                "size", "custom", default=6, check=_int_between(*CONV_SIZES),
                doc="Input grid side (5-9).",
            ),
            Param(
                "kernel", "custom", default=3, check=_int_between(*KERNEL_SIZES),
                doc="Kernel side (2-4).",
            ),
            Param("numbers", "bool", default=False, doc="Show the cell values."),
            Param("caption", "str", doc="Short line under the convolution."),
            _SEED,
        ),
        "A glowing kernel slides over an input grid, producing the feature map cell by cell.",
    ),
    Primitive(
        "attention",
        "tokens",
        (
            Param("tokens", "custom", required=True, check=_tokens,
                  doc=f"2-{MAX_TOKENS} tokens (words) of at most {MAX_TOKEN_LEN} characters."),
            Param("formula", "bool", default=True, doc="End with the full attention formula."),
            Param("caption", "str", doc="Short line under the matrices."),
            _SEED,
        ),
        "Scaled dot-product self-attention: tokens -> Q, K, V -> score heatmap -> softmax -> "
        "weighted sum of V.",
    ),
)


# -- deterministic values drawn by the renderer ------------------------------------------
def pseudo_gradients(layers: list[int], seed: int = 0) -> list[list[float]]:
    """Per gap, one magnitude in [0, 1] per edge (row-major: source x target).

    Magnitudes are skewed (squared uniform) so a few edges stand out, and each gap is
    normalized so its strongest edge is 1.
    """
    rng = random.Random(seed)
    gaps = []
    for a, b in zip(layers, layers[1:]):
        raw = [rng.random() ** 2 for _ in range(a * b)]
        top = max(raw) or 1.0
        gaps.append([round(m / top, 6) for m in raw])
    return gaps


def conv_values(
    size: int, kernel: int, seed: int = 0
) -> tuple[list[list[int]], list[list[int]], list[list[int]]]:
    """Input grid (0..9), kernel (-1..1) and their valid cross-correlation (feature map)."""
    rng = random.Random(seed)
    grid = [[rng.randint(0, 9) for _ in range(size)] for _ in range(size)]
    weights = [[rng.choice((-1, 0, 1)) for _ in range(kernel)] for _ in range(kernel)]
    if not any(any(row) for row in weights):
        weights[0][0] = 1
    side = size - kernel + 1
    out = [
        [
            sum(grid[r + i][c + j] * weights[i][j] for i in range(kernel) for j in range(kernel))
            for c in range(side)
        ]
        for r in range(side)
    ]
    return grid, weights, out


def attention_values(n: int, seed: int = 0) -> tuple[list[list[float]], ...]:
    """(Q, K, V, scores, weights, output) for ``n`` tokens as plain floats.

    Q, K, V hold one decimal; scores = Q K^T / sqrt(d) (one decimal); weights are the row-wise
    softmax of the shown scores (two decimals); output = weights V (two decimals).
    """
    rng = random.Random(seed)

    def matrix() -> list[list[float]]:
        return [[round(rng.uniform(-1.5, 1.5), 1) for _ in range(ATTENTION_DIM)] for _ in range(n)]

    q, k, v = matrix(), matrix(), matrix()
    root = ATTENTION_DIM ** 0.5
    scores = [[round(sum(a * b for a, b in zip(qi, kj)) / root, 1) + 0.0 for kj in k] for qi in q]
    weights = []
    for row in scores:
        top = max(row)
        exps = [math.exp(x - top) for x in row]
        total = sum(exps)
        weights.append([round(e / total, 2) for e in exps])
    out = [
        [round(sum(w[j] * v[j][c] for j in range(n)), 2) + 0.0 for c in range(ATTENTION_DIM)]
        for w in weights
    ]
    return q, k, v, scores, weights, out


def fmt_score(x: float) -> str:
    return f"{x + 0.0:.1f}".replace("-", "\u2212")


def fmt_weight(x: float) -> str:
    return "1.0" if x >= 0.995 else f"{x:.2f}".lstrip("0")
