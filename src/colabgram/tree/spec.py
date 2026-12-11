"""Primitive specs of the tree engine (must not import manim).

Also hosts the deterministic, manim-free structure the renderer draws (factor splits,
tree layout, choice outcomes and their equations), so it can be tested without rendering.
"""

from __future__ import annotations

from itertools import permutations
from math import factorial, isqrt
from typing import Any

from ..primitives import Param, Primitive

MIN_NUMBER, MAX_NUMBER = 4, 10000
MAX_FACTORS = 8  # leaves of a factor tree
MAX_ITEMS, MAX_LABEL = 5, 6
MAX_PICK = 3
MAX_OUTCOMES = 12  # leaves of a choice tree
SPLITS = ("balanced", "smallest")

Node = tuple[int, "int | None", int]  # (value, parent index, depth)


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _number(value: Any) -> int:
    if not _is_int(value) or not MIN_NUMBER <= value <= MAX_NUMBER:
        raise ValueError(f"must be an integer between {MIN_NUMBER} and {MAX_NUMBER}")
    return value


def _items(value: Any) -> list[str]:
    if (
        not isinstance(value, (list, tuple))
        or not 2 <= len(value) <= MAX_ITEMS
        or not all(isinstance(v, str) and v.strip() and len(v) <= MAX_LABEL for v in value)
        or len(set(value)) != len(value)
    ):
        raise ValueError(
            f"must be a list of 2 to {MAX_ITEMS} distinct labels of at most {MAX_LABEL} characters"
        )
    return list(value)


def _pick(value: Any) -> int:
    if not _is_int(value) or not 1 <= value <= MAX_PICK:
        raise ValueError(f"must be an integer between 1 and {MAX_PICK}")
    return value


# -- number theory ----------------------------------------------------------------------
def _smallest_prime(n: int) -> int:
    for p in range(2, isqrt(n) + 1):
        if n % p == 0:
            return p
    return n


def prime_powers(n: int) -> list[tuple[int, int]]:
    """``[(prime, exponent), ...]`` in increasing prime order."""
    out: list[tuple[int, int]] = []
    while n > 1:
        p = _smallest_prime(n)
        if out and out[-1][0] == p:
            out[-1] = (p, out[-1][1] + 1)
        else:
            out.append((p, 1))
        n //= p
    return out


def product_terms(n: int) -> list[str]:
    """Mathtext terms of the prime-power form; double braces keep each term unique."""
    return [f"{{{{{p}}}}}^{{{k}}}" if k > 1 else f"{{{{{p}}}}}" for p, k in prime_powers(n)]


def _split(n: int, split: str) -> tuple[int, int]:
    if split == "smallest":
        p = _smallest_prime(n)
        return p, n // p
    a = next(a for a in range(isqrt(n), 1, -1) if n % a == 0)
    return a, n // a


def factor_tree(n: int, split: str) -> list[Node]:
    """Nodes in reveal order (breadth first); every leaf is a prime."""
    nodes: list[Node] = [(n, None, 0)]
    i = 0
    while i < len(nodes):
        value, _, depth = nodes[i]
        if _smallest_prime(value) != value:
            for child in _split(value, split):
                nodes.append((child, i, depth + 1))
        i += 1
    return nodes


def tree_x(nodes: list[tuple[Any, "int | None", int]]) -> list[float]:
    """Horizontal slot of every node: leaves 0, 1, 2… left to right, parents centered."""
    children: dict[int, list[int]] = {}
    for i, (_, parent, _) in enumerate(nodes):
        if parent is not None:
            children.setdefault(parent, []).append(i)
    xs = [0.0] * len(nodes)
    leaf = 0

    def place(i: int) -> None:
        nonlocal leaf
        kids = children.get(i, [])
        if not kids:
            xs[i] = float(leaf)
            leaf += 1
            return
        for k in kids:
            place(k)
        xs[i] = (xs[kids[0]] + xs[kids[-1]]) / 2

    place(0)
    return xs


# -- choices ----------------------------------------------------------------------------
def choice_outcomes(items: list[str], pick: int) -> list[tuple[str, ...]]:
    """Ordered selections (permutations) in tree order."""
    return list(permutations(items, pick))


def choice_groups(items: list[str], pick: int) -> list[int]:
    """Per outcome, the index of its combination (same set, same index; first-seen order)."""
    seen: dict[frozenset[str], int] = {}
    return [seen.setdefault(frozenset(o), len(seen)) for o in choice_outcomes(items, pick)]


def choice_tree(items: list[str], pick: int) -> list[tuple[str, "int | None", int]]:
    """Nodes (label, parent index, depth) in reveal order; node 0 is the start."""
    nodes: list[tuple[str, int | None, int]] = [("", None, 0)]
    level = [(0, ())]
    for depth in range(1, pick + 1):
        nxt = []
        for parent, used in level:
            for item in items:
                if item not in used:
                    nodes.append((item, parent, depth))
                    nxt.append((len(nodes) - 1, (*used, item)))
        level = nxt
    return nodes


def choice_equations(n: int, pick: int) -> tuple[str, str]:
    """(permutation count, combination count) as mathtext."""
    perms = factorial(n) // factorial(n - pick)
    factors = " \\times ".join(str(n - i) for i in range(pick))
    perm = f"{factors} = {perms}" if pick > 1 else str(n)
    return perm, f"{perms} \\div {pick}! = {perms // factorial(pick)}"


# -- cross-parameter checks -------------------------------------------------------------------
def _factorable(params: dict[str, Any]) -> None:
    n = params["number"]
    if _smallest_prime(n) == n:
        raise ValueError(f"{n} is prime; a factor tree needs a composite number")
    count = sum(k for _, k in prime_powers(n))
    if count > MAX_FACTORS:
        raise ValueError(
            f"{n} has {count} prime factors; at most {MAX_FACTORS} fit in a factor tree"
        )


def _choosable(params: dict[str, Any]) -> None:
    n, pick = len(params["items"]), params["pick"]
    if pick > n:
        raise ValueError(f"'pick' {pick} is more than the {n} items")
    outcomes = factorial(n) // factorial(n - pick)
    if outcomes > MAX_OUTCOMES:
        raise ValueError(
            f"{n} items taken {pick} at a time give {outcomes} outcomes; "
            f"at most {MAX_OUTCOMES} fit in a choice tree"
        )
    if params["combine"] and pick < 2:
        raise ValueError("'combine' needs 'pick' of at least 2")


_CAPTION = Param("caption", "str", doc="Short line under the tree.")

PRIMITIVES: tuple[Primitive, ...] = (
    Primitive(
        "tree_factor",
        "number",
        (
            Param("number", "custom", required=True, check=_number,
                  doc=f"Composite integer {MIN_NUMBER}-{MAX_NUMBER} (at most {MAX_FACTORS} prime factors)."),
            Param("split", "choice", default="balanced", choices=SPLITS,
                  doc="balanced: closest factor pair (60 = 6 x 10); smallest: peel the smallest prime."),
            Param("product", "bool", default=True, doc="End with the prime-power form."),
            _CAPTION,
        ),
        "Factor tree that grows branch by branch; primes light up in their own colors.",
        check=_factorable,
    ),
    Primitive(
        "tree_choice",
        "items",
        (
            Param("items", "custom", required=True, check=_items,
                  doc=f"2-{MAX_ITEMS} distinct labels (at most {MAX_LABEL} characters)."),
            Param("pick", "custom", default=2, check=_pick,
                  doc=f"How many are chosen in order (1-{MAX_PICK}, at most {MAX_OUTCOMES} outcomes)."),
            Param("combine", "bool", default=False,
                  doc="Collapse outcomes with the same items into combinations."),
            _CAPTION,
        ),
        "Choice tree enumerating ordered outcomes; can collapse them into combinations.",
        check=_choosable,
    ),
)
