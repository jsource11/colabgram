"""Primitive specs of the array engine (must not import manim).

Also hosts the deterministic, manim-free algorithms the renderer replays (bubble sort
comparisons, binary search halvings, quicksort partition events, the merge sort split tree
and the hash function), so they can be tested without rendering. Every number they return
is a plain Python int.
"""

from __future__ import annotations

import re
from typing import Any

from ..primitives import Param, Primitive

MAX_CELLS = 10  # boxes in an ``array`` row (appended one included)
MAX_LABEL = 4  # characters of a cell value
MAX_SORT = 8  # bars / boxes the sorting primitives animate
SORT_MIN, SORT_MAX = 1, 99
MAX_SEARCH = 16
SEARCH_MIN, SEARCH_MAX = 0, 999
MAX_ITEMS = 6  # hash table pairs
MAX_KEY = 6
MIN_BUCKETS, MAX_BUCKETS = 2, 7
KEY_RE = re.compile(r"^[A-Za-z0-9]{1,%d}$" % MAX_KEY)


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_cell(value: Any) -> bool:
    """A number or a short label that fits a box."""
    if _is_int(value):
        return len(str(value)) <= MAX_LABEL
    return isinstance(value, str) and bool(value.strip()) and len(value) <= MAX_LABEL


CELL_MESSAGE = f"a number or label of at most {MAX_LABEL} characters"


def _cells(value: Any) -> list[Any]:
    if (
        not isinstance(value, (list, tuple))
        or not 1 <= len(value) <= MAX_CELLS
        or not all(_is_cell(v) for v in value)
    ):
        raise ValueError(f"must be a list of 1 to {MAX_CELLS} cells, each {CELL_MESSAGE}")
    return list(value)


def _cell(value: Any) -> Any:
    if not _is_cell(value):
        raise ValueError(f"must be {CELL_MESSAGE}")
    return value


def _index(value: Any) -> int:
    if not _is_int(value) or value < 0:
        raise ValueError("must be an integer index >= 0")
    return value


def _sortable(value: Any) -> list[int]:
    if (
        not isinstance(value, (list, tuple))
        or not 2 <= len(value) <= MAX_SORT
        or not all(_is_int(v) and SORT_MIN <= v <= SORT_MAX for v in value)
    ):
        raise ValueError(f"must be a list of 2 to {MAX_SORT} integers between {SORT_MIN} and {SORT_MAX}")
    return list(value)


def _sorted_values(value: Any) -> list[int]:
    if (
        not isinstance(value, (list, tuple))
        or not 2 <= len(value) <= MAX_SEARCH
        or not all(_is_int(v) and SEARCH_MIN <= v <= SEARCH_MAX for v in value)
        or any(a >= b for a, b in zip(value, value[1:]))
    ):
        raise ValueError(
            f"must be a list of 2 to {MAX_SEARCH} integers between {SEARCH_MIN} and {SEARCH_MAX} "
            "in strictly increasing order"
        )
    return list(value)


def _target(value: Any) -> int:
    if not _is_int(value) or not SEARCH_MIN <= value <= SEARCH_MAX:
        raise ValueError(f"must be an integer between {SEARCH_MIN} and {SEARCH_MAX}")
    return value


def _items(value: Any) -> dict[str, Any]:
    if (
        not isinstance(value, dict)
        or not 2 <= len(value) <= MAX_ITEMS
        or not all(isinstance(k, str) and KEY_RE.match(k) for k in value)
        or not all(_is_cell(v) for v in value.values())
    ):
        raise ValueError(
            f"must be a mapping of 2 to {MAX_ITEMS} keys (1 to {MAX_KEY} letters or digits) "
            f"to values ({CELL_MESSAGE})"
        )
    return dict(value)


def _buckets(value: Any) -> int:
    if not _is_int(value) or not MIN_BUCKETS <= value <= MAX_BUCKETS:
        raise ValueError(f"must be an integer between {MIN_BUCKETS} and {MAX_BUCKETS}")
    return value


def _key(value: Any) -> str:
    if not isinstance(value, str) or not KEY_RE.match(value):
        raise ValueError(f"must be a key of 1 to {MAX_KEY} letters or digits")
    return value


# -- algorithms the renderer replays ---------------------------------------------------------
def bubble_steps(values: list[int]) -> list[tuple]:
    """Events in order: ``("compare", pass, i, swapped)`` for the pair (i, i + 1) and
    ``("sorted", k)`` when position k holds its final value. Stops after a pass without swaps."""
    a = list(values)
    n = len(a)
    events: list[tuple] = []
    for p in range(n - 1):
        swapped_any = False
        for i in range(n - 1 - p):
            swap = a[i] > a[i + 1]
            if swap:
                a[i], a[i + 1] = a[i + 1], a[i]
                swapped_any = True
            events.append(("compare", p + 1, i, swap))
        events.append(("sorted", n - 1 - p))
        if not swapped_any:
            events.extend(("sorted", k) for k in range(n - 2 - p, -1, -1))
            return events
    events.append(("sorted", 0))
    return events


def binary_search_steps(values: list[int], target: int) -> list[tuple[int, int, int]]:
    """``(lo, hi, mid)`` of every probe; the last probe finds ``target``."""
    lo, hi = 0, len(values) - 1
    steps = []
    while lo <= hi:
        mid = (lo + hi) // 2
        steps.append((lo, hi, mid))
        if values[mid] == target:
            return steps
        if values[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return steps


def quicksort_steps(values: list[int]) -> tuple[list[tuple], list[int]]:
    """In-place quicksort with the last element as pivot and two pointers.

    Events: ``("range", lo, hi)`` a partition starts (pivot at hi); ``("i", k)`` /
    ``("j", k)`` a pointer moves to k; ``("low", k)`` / ``("high", k)`` position k is
    classified smaller / larger than the pivot; ``("swap", a, b)``; ``("place", k)`` position k
    holds its final value. Returns the events and the sorted list.
    """
    a = list(values)
    events: list[tuple] = []

    def sort(lo: int, hi: int) -> None:
        if lo > hi:
            return
        if lo == hi:
            events.append(("place", lo))
            return
        events.append(("range", lo, hi))
        pivot = a[hi]
        i, j = lo, hi - 1
        events.extend([("i", i), ("j", j)])
        while True:
            while i <= j and a[i] < pivot:
                events.extend([("low", i), ("i", i + 1)])
                i += 1
            while j >= i and a[j] > pivot:
                events.extend([("high", j), ("j", j - 1)])
                j -= 1
            if i >= j:
                break
            a[i], a[j] = a[j], a[i]
            events.extend([("swap", i, j), ("low", i), ("high", j), ("i", i + 1), ("j", j - 1)])
            i, j = i + 1, j - 1
        if i != hi:
            a[i], a[hi] = a[hi], a[i]
            events.append(("swap", i, hi))
        events.append(("place", i))
        sort(lo, i - 1)
        sort(i + 1, hi)

    sort(0, len(a) - 1)
    return events, a


def merge_sort_plan(values: list[int]) -> tuple[list[list[tuple[int, int]]], list[list[int]], list[list[list[int]]]]:
    """The split tree and the bottom-up merges of a top-down merge sort.

    ``rows[d]``: the groups ``(lo, hi)`` (hi exclusive) of depth d, left to right; a group of
    one is carried down unchanged. ``merged[d]``: the values of row d once its groups are
    merged (``merged[-1]`` is the input). ``picks[d][g]``: for group g of row d, the slots of
    row d + 1 taken in merge order.
    """
    n = len(values)
    rows: list[list[tuple[int, int]]] = [[(0, n)]]
    while any(hi - lo > 1 for lo, hi in rows[-1]):
        nxt = []
        for lo, hi in rows[-1]:
            if hi - lo > 1:
                mid = lo + (hi - lo + 1) // 2
                nxt += [(lo, mid), (mid, hi)]
            else:
                nxt.append((lo, hi))
        rows.append(nxt)
    depth = len(rows) - 1
    merged: list[list[int]] = [[] for _ in rows]
    merged[depth] = list(values)
    picks: list[list[list[int]]] = [[] for _ in range(depth)]
    for d in range(depth - 1, -1, -1):
        child = merged[d + 1]
        for lo, hi in rows[d]:
            kids = [g for g in rows[d + 1] if lo <= g[0] and g[1] <= hi]
            if len(kids) == 1:
                seq = list(range(lo, hi))
            else:
                (l0, l1), (r0, r1) = kids
                seq, i, j = [], l0, r0
                while i < l1 or j < r1:
                    if j >= r1 or (i < l1 and child[i] <= child[j]):
                        seq.append(i)
                        i += 1
                    else:
                        seq.append(j)
                        j += 1
            picks[d].append(seq)
            merged[d] += [child[k] for k in seq]
    return rows, merged, picks


def hash_code(key: str) -> int:
    """Sum of the character codes of ``key``."""
    return sum(ord(c) for c in key)


def hash_index(key: str, buckets: int) -> int:
    return hash_code(key) % buckets


def hash_tex(key: str, buckets: int) -> str:
    """The hash computation as mathtext, e.g. ``h = 304\\ \\mathrm{mod}\\ 5 = 4``."""
    return f"h = {hash_code(key)}\\ \\mathrm{{mod}}\\ {buckets} = {hash_index(key, buckets)}"


def hash_chains(items: dict[str, Any], buckets: int) -> list[list[str]]:
    """Keys per bucket, in insertion order (chaining)."""
    chains: list[list[str]] = [[] for _ in range(buckets)]
    for key in items:
        chains[hash_index(key, buckets)].append(key)
    return chains


# -- cross-parameter checks ---------------------------------------------------------------------
def _array_check(params: dict[str, Any]) -> None:
    n = len(params["values"])
    access = params["access"]
    if access is not None and access >= n:
        raise ValueError(f"'access' index {access} is outside the {n} values (0 to {n - 1})")
    if params["append"] is not None and n + 1 > MAX_CELLS:
        raise ValueError(f"appending makes {n + 1} cells; at most {MAX_CELLS} fit")


def _search_check(params: dict[str, Any]) -> None:
    if params["target"] not in params["values"]:
        raise ValueError(f"'target' {params['target']} is not in 'values'")


def _hash_check(params: dict[str, Any]) -> None:
    if params["lookup"] is not None and params["lookup"] not in params["items"]:
        raise ValueError(f"'lookup' key '{params['lookup']}' is not in 'items'")


_CAPTION = Param("caption", "str", doc="Short line under the animation.")
_COMPLEXITY = Param("complexity", "bool", default=True, doc="End with the time complexity.")

PRIMITIVES: tuple[Primitive, ...] = (
    Primitive(
        "array",
        "values",
        (
            Param("values", "custom", required=True, check=_cells,
                  doc=f"1-{MAX_CELLS} cells: numbers or labels of at most {MAX_LABEL} characters."),
            Param("access", "custom", check=_index, doc="Index to read: its box lights up, a[i] = v."),
            Param("iterate", "bool", default=False, doc="A pointer walks every index in order."),
            Param("append", "custom", check=_cell, doc="Value appended at the end in a new box."),
            _CAPTION,
        ),
        "A row of indexed boxes: values are stored, read by index, iterated and appended.",
        check=_array_check,
    ),
    Primitive(
        "array_bubble",
        "values",
        (
            Param("values", "custom", required=True, check=_sortable,
                  doc=f"2-{MAX_SORT} bar heights ({SORT_MIN}-{SORT_MAX})."),
            _COMPLEXITY,
            _CAPTION,
        ),
        "Bubble sort on bars: adjacent comparisons, swaps in the accent color, live counters.",
    ),
    Primitive(
        "array_binary_search",
        "values",
        (
            Param("values", "custom", required=True, check=_sorted_values,
                  doc=f"2-{MAX_SEARCH} increasing integers ({SEARCH_MIN}-{SEARCH_MAX})."),
            Param("target", "custom", required=True, check=_target, doc="The value searched (in values)."),
            _CAPTION,
        ),
        "Binary search: the middle box lights up and half the array goes dark each step.",
        check=_search_check,
    ),
    Primitive(
        "array_quicksort",
        "values",
        (
            Param("values", "custom", required=True, check=_sortable,
                  doc=f"2-{MAX_SORT} integers ({SORT_MIN}-{SORT_MAX})."),
            _COMPLEXITY,
            _CAPTION,
        ),
        "Quicksort: pivot partitioning with two pointers, then the same on each side.",
    ),
    Primitive(
        "array_merge_sort",
        "values",
        (
            Param("values", "custom", required=True, check=_sortable,
                  doc=f"2-{MAX_SORT} integers ({SORT_MIN}-{SORT_MAX})."),
            _COMPLEXITY,
            _CAPTION,
        ),
        "Merge sort: the array splits down a tree to single boxes, then merges back sorted.",
    ),
    Primitive(
        "array_hash",
        "items",
        (
            Param("items", "custom", required=True, check=_items,
                  doc=f"2-{MAX_ITEMS} key: value pairs, inserted in order."),
            Param("buckets", "custom", default=5, check=_buckets,
                  doc=f"Number of buckets ({MIN_BUCKETS}-{MAX_BUCKETS})."),
            Param("lookup", "custom", check=_key, doc="Key looked up at the end (in items)."),
            _CAPTION,
        ),
        "Hash table: h(key) = sum of character codes mod buckets; chaining on collisions.",
        check=_hash_check,
    ),
)
