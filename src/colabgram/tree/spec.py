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



# -- binary search trees, AVL, B-trees and LSM-trees (v0.5.1) -------------------------------------
MAX_KEY = 99  # two digits keep every node and cell the same width
MAX_BST, MAX_BST_DEPTH = 9, 5  # nodes; levels that fit a stage
MAX_BKEYS, MAX_LEAVES = 16, 5
MAX_WRITES = 12
ORDERS = (2, 4)  # keys per B-tree node / memtable capacity

Children = dict[int, list]  # value -> [left, right] (None when missing)
Snapshot = tuple[int, Children]  # (root, children)


def _int_list(lo: int, hi: int):  # noqa: ANN202
    def check(value: Any) -> list[int]:
        if (
            not isinstance(value, (list, tuple))
            or not lo <= len(value) <= hi
            or not all(_is_int(v) and 0 <= v <= MAX_KEY for v in value)
            or len(set(value)) != len(value)
        ):
            raise ValueError(
                f"must be a list of {lo} to {hi} distinct integers between 0 and {MAX_KEY}"
            )
        return list(value)

    return check


def _sorted_keys(value: Any) -> list[int]:
    return sorted(_int_list(3, MAX_BKEYS)(value))


def _key(value: Any) -> int:
    if not _is_int(value) or not 0 <= value <= MAX_KEY:
        raise ValueError(f"must be an integer between 0 and {MAX_KEY}")
    return value


def _order(value: Any) -> int:
    if not _is_int(value) or not ORDERS[0] <= value <= ORDERS[1]:
        raise ValueError(f"must be an integer between {ORDERS[0]} and {ORDERS[1]}")
    return value


def _scan(value: Any) -> list[int]:
    if (
        not isinstance(value, (list, tuple))
        or len(value) != 2
        or not all(_is_int(v) and 0 <= v <= MAX_KEY for v in value)
        or value[0] > value[1]
    ):
        raise ValueError(
            f"must be [low, high]: integers between 0 and {MAX_KEY} with low <= high"
        )
    return list(value)


def _side(key: int, node: int) -> str:
    return "<" if key < node else ">" if key > node else "="


def bst_search(root: int | None, kids: Children, key: int) -> list[tuple[int, str]]:
    """Comparisons from the root: ``(node, '<' | '>' | '=')`` until found or a missing child."""
    path: list[tuple[int, str]] = []
    node = root
    while node is not None:
        side = _side(key, node)
        path.append((node, side))
        if side == "=":
            break
        node = kids[node][0 if side == "<" else 1]
    return path


def bst_inserts(values: list[int]) -> list[tuple[int, int | None, list[tuple[int, str]]]]:
    """Per inserted value: ``(value, parent, comparisons on the way down)``."""
    root, kids = None, {}
    out = []
    for v in values:
        path = bst_search(root, kids, v)
        parent = path[-1][0] if path else None
        kids[v] = [None, None]
        if parent is None:
            root = v
        else:
            kids[parent][0 if v < parent else 1] = v
        out.append((v, parent, path))
    return out


def bst_build(values: list[int]) -> Snapshot:
    """``(root, children)`` of the plain BST the values build in insertion order."""
    kids: Children = {}
    for v, parent, _ in bst_inserts(values):
        kids[v] = [None, None]
        if parent is not None:
            kids[parent][0 if v < parent else 1] = v
    return values[0], kids


def bst_depths(root: int, kids: Children) -> dict[int, int]:
    out, todo = {}, [(root, 0)]
    while todo:
        node, depth = todo.pop()
        out[node] = depth
        todo += [(c, depth + 1) for c in kids[node] if c is not None]
    return out


def bst_heights(root: int, kids: Children) -> dict[int, int]:
    """Nodes on the longest downward path (a leaf is 1)."""
    out: dict[int, int] = {}

    def height(node: int | None) -> int:
        if node is None:
            return 0
        out[node] = 1 + max(height(kids[node][0]), height(kids[node][1]))
        return out[node]

    height(root)
    return out


def bst_balances(root: int, kids: Children) -> dict[int, int]:
    """Balance factor: height of the left subtree minus the right one."""
    h = bst_heights(root, kids)
    return {v: h.get(kids[v][0], 0) - h.get(kids[v][1], 0) for v in h}


def _copy(root: int, kids: Children) -> Snapshot:
    return root, {v: list(c) for v, c in kids.items()}


def _parent_of(kids: Children, node: int) -> int | None:
    return next((p for p, c in kids.items() if node in c), None)


def _rotate(root: int, kids: Children, pivot: int, direction: str) -> int:
    """Rotate ``pivot`` left or right in place; returns the (maybe new) root."""
    up = 1 if direction == "left" else 0  # the child that rises
    child = kids[pivot][up]
    parent = _parent_of(kids, pivot)
    kids[pivot][up] = kids[child][1 - up]
    kids[child][1 - up] = pivot
    if parent is None:
        return child
    kids[parent][kids[parent].index(pivot)] = child
    return root


def avl_steps(values: list[int]) -> list[dict[str, Any]]:
    """Per inserted value: the BST after the insert, the deepest unbalanced ancestor (or None)
    and the rotations that rebalance it, each ``(direction, pivot, snapshot after)``."""
    root, kids = None, {}
    steps = []
    for v in values:
        path = bst_search(root, kids, v)
        parent = path[-1][0] if path else None
        kids[v] = [None, None]
        if parent is None:
            root = v
        else:
            kids[parent][0 if v < parent else 1] = v
        step: dict[str, Any] = {"value": v, "parent": parent, "tree": _copy(root, kids),
                                "unbalanced": None, "rotations": []}
        balance = bst_balances(root, kids)
        bad = next((n for n, _ in reversed(path) if abs(balance[n]) > 1), None)
        if bad is not None:
            step["unbalanced"] = bad
            heavy = 0 if balance[bad] > 0 else 1
            child = kids[bad][heavy]
            moves = []
            if (heavy == 0 and v > child) or (heavy == 1 and v < child):  # zig-zag: two moves
                moves.append((child, "left" if heavy == 0 else "right"))
            moves.append((bad, "right" if heavy == 0 else "left"))
            for pivot, direction in moves:
                root = _rotate(root, kids, pivot, direction)
                step["rotations"].append((direction, pivot, _copy(root, kids)))
        steps.append(step)
    return steps


def _chunks(items: list[Any], size: int) -> list[list[Any]]:
    """Split into the fewest chunks of at most ``size``, as even as possible."""
    count = -(-len(items) // size)
    base, extra = divmod(len(items), count)
    out, i = [], 0
    for k in range(count):
        n = base + (k < extra)
        out.append(items[i:i + n])
        i += n
    return out


BNode = tuple[list[int], list[int]]  # (keys, child indices in the next level down)


def btree_levels(keys: list[int], order: int) -> list[list[BNode]]:
    """B+-tree levels top-down (leaves hold every key; separators are a subtree's first key)."""
    leaves = _chunks(sorted(keys), order)
    levels: list[list[BNode]] = [[(leaf, []) for leaf in leaves]]
    firsts = [leaf[0] for leaf in leaves]
    while len(levels[0]) > 1:
        groups = _chunks(list(range(len(levels[0]))), order + 1)
        levels.insert(0, [([firsts[i] for i in g[1:]], g) for g in groups])
        firsts = [firsts[g[0]] for g in groups]
    return levels


def btree_scan(
    levels: list[list[BNode]], lo: int, hi: int
) -> tuple[list[int], list[tuple[int, int]], tuple[int, int] | None]:
    """Range scan: node index per level on the way down, then ``(leaf, position)`` of every
    key in ``[lo, hi]`` along the leaf chain and the first key past ``hi`` (or None)."""
    path, node = [], 0
    for level in levels[:-1]:
        path.append(node)
        keys, children = level[node]
        node = children[sum(1 for k in keys if k <= lo)]
    path.append(node)
    leaves = [keys for keys, _ in levels[-1]]
    hits = []
    for li in range(node, len(leaves)):
        for pos, key in enumerate(leaves[li]):
            if key > hi:
                return path, hits, (li, pos)
            if key >= lo:
                hits.append((li, pos))
    return path, hits, None


LsmState = tuple[tuple[int, ...], tuple[tuple[int, ...], ...], tuple[int, ...]]
L0_RUNS = 2  # SSTables in level 0 before they are compacted into level 1


def lsm_steps(writes: list[int], memtable: int) -> list[tuple[str, int | None, LsmState]]:
    """Events ``(kind, key, state after)``: 'put' a key into the sorted memtable, 'flush' it
    as an SSTable into L0, 'compact' the L0 runs into the single sorted L1 run."""
    mem: tuple[int, ...] = ()
    l0: tuple[tuple[int, ...], ...] = ()
    l1: tuple[int, ...] = ()
    out: list[tuple[str, int | None, LsmState]] = []
    for key in writes:
        mem = tuple(sorted((*mem, key)))
        out.append(("put", key, (mem, l0, l1)))
        if len(mem) == memtable:
            mem, l0 = (), (*l0, mem)
            out.append(("flush", None, (mem, l0, l1)))
            if len(l0) == L0_RUNS:
                l1 = tuple(sorted((*l1, *[k for run in l0 for k in run])))
                l0 = ()
                out.append(("compact", None, (mem, l0, l1)))
    return out


def lsm_read(state: LsmState, key: int) -> list[tuple[str, int, bool]]:
    """Read path: memtable, then L0 newest first, then L1; stops at the first hit."""
    mem, l0, l1 = state
    out = [("mem", 0, key in mem)]
    if key in mem:
        return out
    for i in range(len(l0) - 1, -1, -1):
        out.append(("L0", i, key in l0[i]))
        if key in l0[i]:
            return out
    if l1:
        out.append(("L1", 0, key in l1))
    return out


def _bst_fits(params: dict[str, Any]) -> None:
    root, kids = bst_build(params["values"])
    depth = max(bst_depths(root, kids).values()) + 1
    if depth > MAX_BST_DEPTH:
        raise ValueError(
            f"the values build a tree {depth} levels deep; at most {MAX_BST_DEPTH} fit "
            "(insert a middle value first)"
        )


def _btree_fits(params: dict[str, Any]) -> None:
    n, order = len(params["keys"]), params["order"]
    leaves = -(-n // order)
    if leaves > MAX_LEAVES:
        raise ValueError(f"{n} keys with order {order} need {leaves} leaves; at most {MAX_LEAVES} fit")


def _lsm_fits(params: dict[str, Any]) -> None:
    n, cap = len(params["writes"]), params["memtable"]
    if n < cap:
        raise ValueError(f"'writes' has {n} keys; at least {cap} fill the memtable once")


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
    Primitive(
        "tree_bst",
        "values",
        (
            Param("values", "custom", required=True, check=_int_list(2, MAX_BST),
                  doc=f"2-{MAX_BST} distinct integers 0-{MAX_KEY}, inserted in this order "
                      f"(at most {MAX_BST_DEPTH} levels)."),
            Param("search", "custom", check=_key,
                  doc="Value to look for afterwards: left/right comparisons from the root."),
            _CAPTION,
        ),
        "Binary search tree built insert by insert (each comparison shown); then a search.",
        check=_bst_fits,
    ),
    Primitive(
        "tree_avl",
        "values",
        (
            Param("values", "custom", required=True, check=_int_list(2, MAX_BST),
                  doc=f"2-{MAX_BST} distinct integers 0-{MAX_KEY}, inserted in this order."),
            _CAPTION,
        ),
        "AVL tree: balance factors update after every insert; an unbalanced node is rotated.",
    ),
    Primitive(
        "tree_btree",
        "keys",
        (
            Param("keys", "custom", required=True, check=_sorted_keys,
                  doc=f"3-{MAX_BKEYS} distinct integers 0-{MAX_KEY} (sorted for you)."),
            Param("order", "custom", default=3, check=_order,
                  doc=f"Keys per node ({ORDERS[0]}-{ORDERS[1]}); a node has up to order + 1 "
                      f"children (at most {MAX_LEAVES} leaves)."),
            Param("scan", "custom", check=_scan,
                  doc="[low, high]: descend to low, then walk the linked leaves up to high."),
            _CAPTION,
        ),
        "B+-tree of multi-key nodes with linked leaves; optional range scan.",
        check=_btree_fits,
    ),
    Primitive(
        "tree_lsm",
        "writes",
        (
            Param("writes", "custom", required=True, check=_int_list(3, MAX_WRITES),
                  doc=f"3-{MAX_WRITES} distinct integers 0-{MAX_KEY} written in this order."),
            Param("memtable", "custom", default=3, check=_order,
                  doc=f"Memtable capacity ({ORDERS[0]}-{ORDERS[1]}); a full one flushes to L0."),
            Param("read", "custom", check=_key,
                  doc="Key to read at the end: memtable, then L0 newest first, then L1."),
            _CAPTION,
        ),
        "LSM-tree: writes fill a sorted memtable, flush as SSTables into L0, compact into L1.",
        check=_lsm_fits,
    ),
)
