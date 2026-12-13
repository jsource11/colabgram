"""Primitive specs of the stack engine (must not import manim).

Also hosts the deterministic, manim-free structures the renderer draws (call-stack frames,
Fibonacci call trees with repeated subproblems and cache hits, the bottom-up DP table), so
they can be tested without rendering.
"""

from __future__ import annotations

from math import factorial
from typing import Any

from ..primitives import Param, Primitive

MAX_FRAMES = 6  # factorial(6): six frames on the stack
MAX_TREE = 5  # fib(5): 15 calls, 8 leaves
MAX_TABLE = 12  # F(0)..F(12): 13 cells

# Complexity badges (mathtext) of the three Fibonacci approaches.
NAIVE_COST, LINEAR_COST = "O(2^{n})", "O(n)"

FibNode = tuple[int, "int | None", int, str]  # (argument, parent index, depth, kind)
NEW, REPEAT, HIT = "new", "repeat", "hit"


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _bounded(low: int, high: int):  # noqa: ANN202
    def check(value: Any) -> int:
        if not _is_int(value) or not low <= value <= high:
            raise ValueError(f"must be an integer between {low} and {high}")
        return value

    return check


# -- call stack ----------------------------------------------------------------------------
def call_frames(n: int) -> list[tuple[int, int]]:
    """``(argument, returned value)`` of every factorial frame, in push order (n down to 1)."""
    return [(k, factorial(k)) for k in range(n, 0, -1)]


# -- Fibonacci -------------------------------------------------------------------------------
def fib(n: int) -> int:
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def fib_calls(n: int, memo: bool) -> tuple[list[FibNode], list[int]]:
    """The calls of ``fib(n)`` in call order and the node indices in return order.

    Naive: a call whose argument was already called before is a repeated subproblem.
    Memo: a call whose argument is already in the cache returns at once (a hit, no children).
    """
    nodes: list[FibNode] = []
    returns: list[int] = []
    seen: set[int] = set()
    cache: set[int] = set()

    def call(k: int, parent: int | None, depth: int) -> None:
        if memo and k in cache:
            kind = HIT
        else:
            kind = REPEAT if k in seen else NEW
        seen.add(k)
        nodes.append((k, parent, depth, kind))
        index = len(nodes) - 1
        if kind != HIT and k > 1:
            call(k - 1, index, depth + 1)
            call(k - 2, index, depth + 1)
        if memo:
            cache.add(k)
        returns.append(index)

    call(n, None, 0)
    return nodes, returns


def table_values(n: int) -> list[int]:
    """F(0)..F(n), the cells of the bottom-up table."""
    return [fib(k) for k in range(n + 1)]


_CAPTION = Param("caption", "str", doc="Short line under the drawing.")

PRIMITIVES: tuple[Primitive, ...] = (
    Primitive(
        "stack_calls",
        "n",
        (
            Param("n", "custom", required=True, check=_bounded(2, MAX_FRAMES),
                  doc=f"factorial(n) with n between 2 and {MAX_FRAMES}: one frame per call."),
            _CAPTION,
        ),
        "Call stack of factorial(n): frames push up to the base case, then pop returning values.",
    ),
    Primitive(
        "stack_fib",
        "n",
        (
            Param("n", "custom", required=True, check=_bounded(2, MAX_TREE),
                  doc=f"fib(n) with n between 2 and {MAX_TREE}."),
            Param("memo", "bool", default=False,
                  doc="Top-down memoization: cached calls return at once and a cache row fills."),
            _CAPTION,
        ),
        "Fibonacci call tree: repeated subproblems marked, or cache hits with memoization.",
    ),
    Primitive(
        "stack_dp",
        "n",
        (
            Param("n", "custom", required=True, check=_bounded(2, MAX_TABLE),
                  doc=f"Fill F(0)..F(n), n between 2 and {MAX_TABLE}."),
            _CAPTION,
        ),
        "Bottom-up DP table: each cell is the sum of the two before it.",
    ),
)
