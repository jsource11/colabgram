"""Primitive specs for colabgram.neural (must not import manim).

Also hosts the deterministic, manim-free numbers the renderer draws (pseudo-gradients,
convolution values), so they can be tested without rendering.
"""

from __future__ import annotations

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
