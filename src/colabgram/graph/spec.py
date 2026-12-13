"""Primitive specs of the graph engine (must not import manim).

Also hosts the deterministic, manim-free structure the renderer draws (edge parsing, the
layered layout, BFS/DFS/Dijkstra/A* steps, the git commit history and the hash ring), so it
can be tested without rendering. Every number it returns is a plain Python int.
"""

from __future__ import annotations

import hashlib
import re
from collections import deque
from typing import Any

from ..primitives import Param, Primitive

MAX_NODES, MAX_EDGES, MAX_WEIGHT = 10, 16, 99
NAME = re.compile(r"^[A-Za-z0-9]{1,3}$")
EDGE = re.compile(r"^\s*([A-Za-z0-9]{1,3})\s*-\s*([A-Za-z0-9]{1,3})\s*(?::\s*(\d+))?\s*$")
EDGE_HINT = "like 'A-B' or 'A-B:4'"
NAME_HINT = "of 1 to 3 letters or digits"
MODES = ("bfs", "dfs")
CHOICES = ("cp", "ap")

MIN_SIDE, MAX_ROWS, MAX_COLS = 3, 7, 10

MAX_STEPS, MAX_COMMITS, MAX_BRANCHES = 12, 7, 2
GIT_STEP = re.compile(r"^(commit)$|^(branch|checkout|merge|rebase) ([a-z][a-z0-9_-]{0,7})$")
GIT_HINT = "commit, branch <name>, checkout <name>, merge <name>, rebase <name>"

MAX_POSITIONS, MAX_SERVERS, MAX_KEYS = 12, 5, 12
SERVER_GAP, KEY_GAP = 20, 20
POSITION = re.compile(r"^\s*([A-Za-z0-9]{1,3})\s*:\s*(\d{1,3})\s*$")

Edge = tuple[str, str, "int | None"]
Cell = tuple[int, int]


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


# -- graphs ------------------------------------------------------------------------------
def parse_edge(text: str) -> Edge:
    u, v, w = EDGE.match(text).groups()
    return u, v, (int(w) if w is not None else None)


def _edge_text(u: str, v: str, w: int | None) -> str:
    return f"{u}-{v}" + (f":{w}" if w is not None else "")


def _edges(value: Any) -> list[str]:
    if (
        not isinstance(value, (list, tuple))
        or not 1 <= len(value) <= MAX_EDGES
        or not all(isinstance(v, str) for v in value)
    ):
        raise ValueError(f"must be a list of 1 to {MAX_EDGES} edges {EDGE_HINT}")
    out = []
    for raw in value:
        match = EDGE.match(raw)
        if not match:
            raise ValueError(f"has '{raw}', which is not an edge {EDGE_HINT}")
        u, v, w = parse_edge(raw)
        if w is not None and not 1 <= w <= MAX_WEIGHT:
            raise ValueError(f"has '{raw}': weights must be between 1 and {MAX_WEIGHT}")
        if u == v:
            raise ValueError(f"has '{raw}', which joins a node to itself")
        out.append(_edge_text(u, v, w))
    return out


def _nodes(value: Any) -> list[str]:
    if (
        not isinstance(value, (list, tuple))
        or not 2 <= len(value) <= MAX_NODES
        or not all(isinstance(v, str) and NAME.match(v) for v in value)
        or len(set(value)) != len(value)
    ):
        raise ValueError(f"must be a list of 2 to {MAX_NODES} distinct names {NAME_HINT}")
    return list(value)


def _name(value: Any) -> str:
    if not isinstance(value, str) or not NAME.match(value):
        raise ValueError(f"must be a node name {NAME_HINT}")
    return value


def graph_nodes(nodes: list[str] | None, edges: list[str]) -> list[str]:
    """The node list: ``nodes`` when given, else every edge end in first-seen order."""
    if nodes:
        return list(nodes)
    out: list[str] = []
    for u, v, _ in map(parse_edge, edges):
        for name in (u, v):
            if name not in out:
                out.append(name)
    return out


def _check_graph(params: dict[str, Any], weighted: bool = False) -> None:
    nodes = graph_nodes(params.get("nodes"), params["edges"])
    directed = params.get("directed", False)
    seen: set[Any] = set()
    for text in params["edges"]:
        u, v, w = parse_edge(text)
        if params.get("nodes"):
            for name in (u, v):
                if name not in nodes:
                    raise ValueError(f"edge '{text}' uses '{name}', which is not in 'nodes'")
        key = (u, v) if directed else frozenset((u, v))
        if key in seen:
            raise ValueError(f"edge '{text}' repeats an earlier edge")
        seen.add(key)
        if weighted and w is None:
            raise ValueError(f"edge '{text}' needs a weight, e.g. '{u}-{v}:4'")
    if len(nodes) > MAX_NODES:
        raise ValueError(f"the graph has {len(nodes)} nodes; at most {MAX_NODES} fit")
    start = params.get("start")
    if start is not None and start not in nodes:
        raise ValueError(f"'start' '{start}' is not a node of the graph")


def _neighbors(nodes: list[str], edges: list[str], directed: bool) -> dict[str, list[tuple[str, int]]]:
    """Adjacency in node-list order: ``{u: [(v, weight or 1), ...]}``."""
    order = {n: i for i, n in enumerate(nodes)}
    adj: dict[str, list[tuple[str, int]]] = {n: [] for n in nodes}
    for u, v, w in map(parse_edge, edges):
        adj[u].append((v, w or 1))
        if not directed:
            adj[v].append((u, w or 1))
    for n in adj:
        adj[n].sort(key=lambda vw: order[vw[0]])
    return adj


def graph_layers(nodes: list[str], edges: list[str], start: str | None = None) -> list[list[str]]:
    """Nodes by breadth-first depth from ``start`` (edges taken both ways).

    Inside a layer nodes follow the mean slot of their neighbors in the layer before
    (fewer crossings); nodes the start cannot reach continue in later layers.
    """
    adj = _neighbors(nodes, edges, directed=False)
    layers: list[list[str]] = []
    placed: set[str] = set()
    for root in [start or nodes[0]] + list(nodes):
        if root in placed:
            continue
        frontier = [root]
        placed.add(root)
        while frontier:
            layers.append(frontier)
            nxt = []
            for u in frontier:
                for v, _ in adj[u]:
                    if v not in placed:
                        placed.add(v)
                        nxt.append(v)
            frontier = nxt
    for i in range(1, len(layers)):
        slot = {n: k for k, n in enumerate(layers[i - 1])}

        def center(n: str, slot: dict[str, int] = slot) -> float:
            near = [slot[v] for v, _ in adj[n] if v in slot]
            return sum(near) / len(near) if near else float(len(slot))

        layers[i] = sorted(layers[i], key=center)
    return layers


def bfs_steps(nodes: list[str], edges: list[str], start: str) -> list[dict[str, Any]]:
    """Per visit: the node taken from the queue front, the nodes it adds, the queue after."""
    adj = _neighbors(nodes, edges, directed=False)
    queue, seen, steps = deque([start]), {start}, []
    while queue:
        u = queue.popleft()
        added = [v for v, _ in adj[u] if v not in seen]
        seen.update(added)
        queue.extend(added)
        steps.append({"visit": u, "added": added, "queue": list(queue)})
    return steps


def dfs_steps(nodes: list[str], edges: list[str], start: str) -> list[dict[str, Any]]:
    """Depth first with the path as a stack: each step visits (push) or backtracks (pop)."""
    adj = _neighbors(nodes, edges, directed=False)
    stack, seen = [start], {start}
    steps = [{"kind": "visit", "node": start, "parent": None, "stack": [start]}]
    while stack:
        u = stack[-1]
        nxt = next((v for v, _ in adj[u] if v not in seen), None)
        if nxt is None:
            stack.pop()
            steps.append({"kind": "back", "node": u, "parent": None, "stack": list(stack)})
        else:
            seen.add(nxt)
            stack.append(nxt)
            steps.append({"kind": "visit", "node": nxt, "parent": u, "stack": list(stack)})
    return steps


def visit_order(nodes: list[str], edges: list[str], start: str, mode: str) -> list[str]:
    if mode == "bfs":
        return [s["visit"] for s in bfs_steps(nodes, edges, start)]
    return [s["node"] for s in dfs_steps(nodes, edges, start) if s["kind"] == "visit"]


def dijkstra_steps(
    nodes: list[str], edges: list[str], start: str, directed: bool
) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Greedy steps (pop the closest node, relax its edges) and the shortest-path tree.

    Each step: ``pop``, ``dist`` (its distance), ``relax`` ``[(v, w, candidate, improved)]``,
    ``heap`` (sorted ``[(distance, node)]`` after the step) and ``dists`` (None = infinity).
    """
    adj = _neighbors(nodes, edges, directed)
    order = {n: i for i, n in enumerate(nodes)}
    dists: dict[str, int | None] = {n: None for n in nodes}
    dists[start] = 0
    frontier = {start: 0}
    parent: dict[str, str] = {}
    done: set[str] = set()
    steps = []
    while frontier:
        u = min(frontier, key=lambda n: (frontier[n], order[n]))
        du = frontier.pop(u)
        done.add(u)
        relax = []
        for v, w in adj[u]:
            if v in done:
                continue
            cand = du + w
            better = dists[v] is None or cand < dists[v]
            relax.append((v, w, cand, better))
            if better:
                dists[v] = cand
                parent[v] = u
                frontier[v] = cand
        heap = sorted(((d, n) for n, d in frontier.items()), key=lambda dn: (dn[0], order[dn[1]]))
        steps.append({"pop": u, "dist": du, "relax": relax, "heap": heap, "dists": dict(dists)})
    return steps, parent


def _check_traversal(params: dict[str, Any]) -> None:
    _check_graph(params)


def _check_dijkstra(params: dict[str, Any]) -> None:
    _check_graph(params, weighted=True)


# -- A* on a grid ----------------------------------------------------------------------------
def _side(low: int, high: int):  # noqa: ANN202
    def check(value: Any) -> int:
        if not _is_int(value) or not low <= value <= high:
            raise ValueError(f"must be an integer between {low} and {high}")
        return value

    return check


def _is_cell(value: Any) -> bool:
    return (
        isinstance(value, (list, tuple)) and len(value) == 2
        and all(_is_int(v) and v >= 0 for v in value)
    )


def _cell(value: Any) -> list[int]:
    if not _is_cell(value):
        raise ValueError("must be a cell [row, column] of two integers >= 0")
    return [value[0], value[1]]


def _walls(value: Any) -> list[list[int]]:
    if not isinstance(value, (list, tuple)) or not all(_is_cell(v) for v in value):
        raise ValueError("must be a list of cells [row, column] of two integers >= 0")
    return [[v[0], v[1]] for v in value]


def _goal(params: dict[str, Any]) -> list[int]:
    return params["goal"] or [params["rows"] - 1, params["cols"] - 1]


def _check_grid(params: dict[str, Any]) -> None:
    rows, cols = params["rows"], params["cols"]
    size = f"{rows} x {cols}"
    walls = set()
    for r, c in params["walls"]:
        if r >= rows or c >= cols:
            raise ValueError(f"wall [{r}, {c}] is outside the {size} grid")
        if (r, c) in walls:
            raise ValueError(f"wall [{r}, {c}] repeats")
        walls.add((r, c))
    start, goal = params["start"], _goal(params)
    for name, (r, c) in (("start", start), ("goal", goal)):
        if r >= rows or c >= cols:
            raise ValueError(f"'{name}' [{r}, {c}] is outside the {size} grid")
        if (r, c) in walls:
            raise ValueError(f"'{name}' [{r}, {c}] is a wall")
    if start == goal:
        raise ValueError("'start' and 'goal' must be different cells")
    if astar(rows, cols, params["walls"], start, goal)[1] is None:
        raise ValueError("no path from 'start' to 'goal' around the walls")


def _grid_neighbors(rows: int, cols: int, walls: set[Cell], cell: Cell) -> list[Cell]:
    r, c = cell
    out = []
    for dr, dc in ((-1, 0), (0, 1), (1, 0), (0, -1)):
        nr, nc = r + dr, c + dc
        if 0 <= nr < rows and 0 <= nc < cols and (nr, nc) not in walls:
            out.append((nr, nc))
    return out


def astar(
    rows: int, cols: int, walls: list[list[int]], start: list[int], goal: list[int]
) -> tuple[list[dict[str, Any]], list[Cell] | None]:
    """A* with the Manhattan heuristic on a 4-connected grid (each move costs 1).

    Each step expands the open cell with the lowest f = g + h (ties: lower h, then first
    opened): ``cell``, ``g``, ``h`` and ``opened`` ``[(cell, g, h)]`` (new or improved).
    Returns the steps and the path start → goal (None when the walls block it).
    """
    blocked = {tuple(w) for w in walls}
    s, t = tuple(start), tuple(goal)

    def h(cell: Cell) -> int:
        return abs(cell[0] - t[0]) + abs(cell[1] - t[1])

    open_set: dict[Cell, tuple[int, int, int]] = {s: (0, h(s), 0)}  # g, h, opened order
    came: dict[Cell, Cell] = {}
    closed: set[Cell] = set()
    steps, counter = [], 1
    while open_set:
        cell = min(open_set, key=lambda c: (open_set[c][0] + open_set[c][1], open_set[c][1], open_set[c][2]))
        g, hc, _ = open_set.pop(cell)
        closed.add(cell)
        opened = []
        if cell != t:
            for nb in _grid_neighbors(rows, cols, blocked, cell):
                if nb in closed:
                    continue
                ng = g + 1
                if nb not in open_set or ng < open_set[nb][0]:
                    order = open_set[nb][2] if nb in open_set else counter
                    counter += 1
                    open_set[nb] = (ng, h(nb), order)
                    came[nb] = cell
                    opened.append((nb, ng, h(nb)))
        steps.append({"cell": cell, "g": g, "h": hc, "opened": opened})
        if cell == t:
            path = [t]
            while path[-1] != s:
                path.append(came[path[-1]])
            return steps, path[::-1]
    return steps, None


def bfs_explored(rows: int, cols: int, walls: list[list[int]], start: list[int], goal: list[int]) -> int:
    """Cells breadth-first search takes from its queue until it reaches the goal."""
    blocked = {tuple(w) for w in walls}
    s, t = tuple(start), tuple(goal)
    queue, seen, count = deque([s]), {s}, 0
    while queue:
        cell = queue.popleft()
        count += 1
        if cell == t:
            return count
        for nb in _grid_neighbors(rows, cols, blocked, cell):
            if nb not in seen:
                seen.add(nb)
                queue.append(nb)
    return count


# -- git commit DAG --------------------------------------------------------------------------
def _git_steps(value: Any) -> list[str]:
    if (
        not isinstance(value, (list, tuple))
        or not 1 <= len(value) <= MAX_STEPS
        or not all(isinstance(v, str) for v in value)
    ):
        raise ValueError(f"must be a list of 1 to {MAX_STEPS} git steps")
    out = []
    for raw in value:
        step = " ".join(raw.split())
        if not GIT_STEP.match(step):
            raise ValueError(f"has '{raw}', which is not one of: {GIT_HINT}")
        out.append(step)
    return out


def _hash(index: int, parents: tuple[int, ...], used: set[str]) -> str:
    salt = 0
    while True:
        digest = hashlib.sha1(f"{index}:{parents}:{salt}".encode()).hexdigest()[:4]
        if digest not in used:
            used.add(digest)
            return digest
        salt += 1


def git_history(steps: list[str]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Simulate the steps from one commit on ``main``.

    Returns ``commits`` (``hash``, ``parents`` indices, ``lane``: the lane of the branch it
    was made on, ``replays``: the commit a rebase copied or None; its column is its index)
    and ``frames``: the state before any step and after each one (``tips`` branch → commit,
    ``head`` branch, ``lanes`` branch → lane, ``dropped`` commits a rebase left behind,
    ``new`` commits the step made). Raises ValueError("step N: ...") on an invalid step.
    """
    used: set[str] = set()
    commits = [{"hash": _hash(0, (), used), "parents": (), "lane": 0, "replays": None}]
    tips, lanes, head = {"main": 0}, {"main": 0}, "main"
    dropped: set[int] = set()

    def frame(step: str | None, new: list[int]) -> dict[str, Any]:
        return {"step": step, "tips": dict(tips), "head": head, "lanes": dict(lanes),
                "dropped": set(dropped), "new": new}

    def ancestors(i: int) -> set[int]:
        out, todo = set(), [i]
        while todo:
            c = todo.pop()
            if c not in out:
                out.add(c)
                todo.extend(commits[c]["parents"])
        return out

    def add(parents: tuple[int, ...], replays: int | None = None) -> int:
        index = len(commits)
        commits.append({"hash": _hash(index, parents, used), "parents": parents,
                        "lane": lanes[head], "replays": replays})
        return index

    frames = [frame(None, [])]
    for n, step in enumerate(steps, 1):
        kind, _, name = step.partition(" ")
        if kind != "commit" and kind != "branch" and name not in tips:
            raise ValueError(f"step {n}: no branch '{name}'")
        new: list[int] = []
        if kind == "commit":
            new = [add((tips[head],))]
            tips[head] = new[0]
        elif kind == "branch":
            if name in tips:
                raise ValueError(f"step {n}: branch '{name}' already exists")
            if len(tips) >= MAX_BRANCHES:
                raise ValueError(f"step {n}: at most {MAX_BRANCHES} branches fit")
            tips[name], lanes[name] = tips[head], len(lanes)
        elif kind == "checkout":
            if name == head:
                raise ValueError(f"step {n}: already on '{name}'")
            head = name
        elif kind == "merge":
            if name == head:
                raise ValueError(f"step {n}: cannot merge '{name}' into itself")
            if tips[name] in ancestors(tips[head]):
                raise ValueError(f"step {n}: '{name}' is already merged into '{head}'")
            new = [add((tips[head], tips[name]))]
            tips[head] = new[0]
        else:  # rebase
            if name == head:
                raise ValueError(f"step {n}: cannot rebase '{name}' onto itself")
            base = ancestors(tips[name])
            moving = sorted(ancestors(tips[head]) - base)
            if not moving:
                raise ValueError(f"step {n}: '{head}' has nothing to rebase onto '{name}'")
            if any(len(commits[c]["parents"]) > 1 for c in moving):
                raise ValueError(f"step {n}: cannot rebase merge commits")
            parent = tips[name]
            for old in moving:
                parent = add((parent,), replays=old)
                new.append(parent)
            tips[head] = parent
            kept = set().union(*(ancestors(t) for b, t in tips.items()))
            dropped |= set(moving) - kept
        frames.append(frame(step, new))
    if len(commits) > MAX_COMMITS:
        raise ValueError(f"the history has {len(commits)} commits; at most {MAX_COMMITS} fit")
    return commits, frames


def _check_git(params: dict[str, Any]) -> None:
    git_history(params["steps"])


# -- CAP theorem -------------------------------------------------------------------------------
def _three(value: Any) -> list[str]:
    if (
        not isinstance(value, (list, tuple)) or len(value) != 3
        or not all(isinstance(v, str) and NAME.match(v) for v in value)
        or len(set(value)) != 3
    ):
        raise ValueError(f"must be a list of 3 distinct names {NAME_HINT}")
    return list(value)


# -- consistent hashing ------------------------------------------------------------------------
def parse_position(text: str) -> tuple[str, int]:
    name, deg = POSITION.match(text).groups()
    return name, int(deg)


def _position_ok(text: Any) -> bool:
    return isinstance(text, str) and bool(POSITION.match(text)) and parse_position(text)[1] < 360


def _servers(value: Any) -> list[str]:
    if (
        not isinstance(value, (list, tuple))
        or not 2 <= len(value) <= MAX_POSITIONS
        or not all(_position_ok(v) for v in value)
    ):
        raise ValueError(
            f"must be a list of 2 to {MAX_POSITIONS} positions like 'A:40' (name:degrees 0-359)"
        )
    out = ["{}:{}".format(*parse_position(v)) for v in value]
    names = {parse_position(v)[0] for v in out}
    if len(names) > MAX_SERVERS:
        raise ValueError(f"has {len(names)} servers; at most {MAX_SERVERS} fit")
    return out


def _keys(value: Any) -> list[str]:
    if (
        not isinstance(value, (list, tuple))
        or not 1 <= len(value) <= MAX_KEYS
        or not all(_position_ok(v) for v in value)
    ):
        raise ValueError(
            f"must be a list of 1 to {MAX_KEYS} keys like 'k1:15' (name:degrees 0-359)"
        )
    out = ["{}:{}".format(*parse_position(v)) for v in value]
    names = [parse_position(v)[0] for v in out]
    for name in names:
        if names.count(name) > 1:
            raise ValueError(f"has key '{name}' twice")
    return out


def _add(value: Any) -> str:
    if not _position_ok(value):
        raise ValueError("must be a position like 'D:250' (name:degrees 0-359)")
    return "{}:{}".format(*parse_position(value))


def _gap(a: int, b: int) -> int:
    d = abs(a - b) % 360
    return min(d, 360 - d)


def _too_close(items: list[str], least: int, what: str) -> None:
    pos = [parse_position(v) for v in items]
    for i in range(len(pos)):
        for j in range(i + 1, len(pos)):
            gap = _gap(pos[i][1], pos[j][1])
            if gap < least:
                raise ValueError(
                    f"{what} '{items[i]}' and '{items[j]}' are {gap} degrees apart; keep at least {least}"
                )


def _check_ring(params: dict[str, Any]) -> None:
    servers, add, remove = params["servers"], params["add"], params["remove"]
    if add and remove:
        raise ValueError("use 'add' or 'remove', not both")
    names = {parse_position(s)[0] for s in servers}
    if remove is not None:
        if remove not in names:
            raise ValueError(f"'remove' '{remove}' is not a server")
        if names == {remove}:
            raise ValueError("'remove' would leave no server")
    if add is not None and len(names | {parse_position(add)[0]}) > MAX_SERVERS:
        raise ValueError(f"at most {MAX_SERVERS} servers fit")
    _too_close(servers + ([add] if add else []), SERVER_GAP, "servers")
    _too_close(params["keys"], KEY_GAP, "keys")


def ring_owner(angle: int, servers: list[str]) -> str:
    """The server a key at ``angle`` belongs to: the first one clockwise (angle >= key)."""
    pos = sorted(parse_position(s)[::-1] for s in servers)
    return next((name for deg, name in pos if deg >= angle), pos[0][1])


def ring_assign(servers: list[str], keys: list[str]) -> dict[str, str]:
    return {name: ring_owner(deg, servers) for name, deg in map(parse_position, keys)}


def ring_after(servers: list[str], add: str | None, remove: str | None) -> list[str]:
    if add:
        return servers + [add]
    if remove:
        return [s for s in servers if parse_position(s)[0] != remove]
    return list(servers)


def ring_loads(servers: list[str], keys: list[str]) -> dict[str, int]:
    """Keys per server, in first-listed server order."""
    owners = ring_assign(servers, keys)
    names = list(dict.fromkeys(parse_position(s)[0] for s in servers))
    return {name: sum(1 for o in owners.values() if o == name) for name in names}


# -- primitives ----------------------------------------------------------------------------------
_CAPTION = Param("caption", "str", doc="Short line under the drawing.")
_EDGES = Param("edges", "custom", required=True, check=_edges,
               doc=f"1-{MAX_EDGES} edges 'A-B' or weighted 'A-B:4' (weights 1-{MAX_WEIGHT}).")
_NODES = Param("nodes", "custom", check=_nodes,
               doc=f"2-{MAX_NODES} node names in order (default: as the edges name them).")
_START = Param("start", "custom", check=_name, doc="Start node (default: the first node).")

PRIMITIVES: tuple[Primitive, ...] = (
    Primitive(
        "graph",
        "edges",
        (_EDGES, _NODES, Param("directed", "bool", default=False, doc="Edges are arrows."),
         _CAPTION),
        "Nodes and edges (weighted, directed or not) with an automatic layered layout.",
        check=_check_graph,
    ),
    Primitive(
        "graph_traversal",
        "edges",
        (_EDGES, _NODES, _START,
         Param("mode", "choice", default="bfs", choices=MODES,
               doc="bfs: level by level with a queue; dfs: deep first with a stack."),
         _CAPTION),
        "BFS or DFS over an undirected graph with its queue or stack and the visit order.",
        check=_check_traversal,
    ),
    Primitive(
        "graph_dijkstra",
        "edges",
        (_EDGES, _NODES, _START,
         Param("directed", "bool", default=True, doc="Edges are one-way arrows."),
         _CAPTION),
        "Dijkstra's shortest paths: distance table, min-heap and the final tree in the accent color.",
        check=_check_dijkstra,
    ),
    Primitive(
        "graph_astar",
        None,
        (
            Param("rows", "custom", default=6, check=_side(MIN_SIDE, MAX_ROWS),
                  doc=f"Grid rows ({MIN_SIDE}-{MAX_ROWS})."),
            Param("cols", "custom", default=8, check=_side(MIN_SIDE, MAX_COLS),
                  doc=f"Grid columns ({MIN_SIDE}-{MAX_COLS})."),
            Param("walls", "custom", default=[], check=_walls, doc="Obstacle cells [row, column]."),
            Param("start", "custom", default=[0, 0], check=_cell, doc="Start cell S."),
            Param("goal", "custom", check=_cell, doc="Goal cell G (default: bottom-right)."),
            Param("compare", "bool", default=True, doc="End with A* vs BFS explored cells."),
            _CAPTION,
        ),
        "A* on a grid with walls: f = g + h per cell, open vs closed sets, the path in the accent color.",
        check=_check_grid,
    ),
    Primitive(
        "graph_git",
        "steps",
        (Param("steps", "custom", required=True, check=_git_steps,
               doc=f"1-{MAX_STEPS} of: {GIT_HINT}."),
         _CAPTION),
        "Git commit DAG from one commit on main: hashes, branch labels and HEAD move step by step.",
        check=_check_git,
    ),
    Primitive(
        "graph_cap",
        "choice",
        (Param("choice", "choice", required=True, choices=CHOICES,
               doc="cp: the cut-off node refuses; ap: it answers with an old value."),
         Param("nodes", "custom", default=["N1", "N2", "N3"], check=_three,
               doc="The three node names."),
         _CAPTION),
        "CAP theorem: 3 replicas, a network partition and the CP or AP trade-off.",
    ),
    Primitive(
        "graph_ring",
        "servers",
        (
            Param("servers", "custom", required=True, check=_servers,
                  doc=f"2-{MAX_POSITIONS} positions 'A:40' (degrees clockwise from the top); "
                      "a repeated name is a virtual node."),
            Param("keys", "custom", default=[], check=lambda v: _keys(v) if v != [] else [],
                  doc=f"Up to {MAX_KEYS} keys 'k1:15'."),
            Param("add", "custom", check=_add, doc="Server position to add, e.g. 'D:250'."),
            Param("remove", "custom", check=_name, doc="Server to remove (all its positions)."),
            _CAPTION,
        ),
        "Consistent hashing ring: keys go clockwise to the next server; adding or removing one moves few keys.",
        check=_check_ring,
    ),
)
