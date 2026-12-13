# graph engine

Nodes and edges that lay themselves out, and the algorithms that run on them: BFS and DFS
with their queue or stack, Dijkstra with a distance table and a min-heap, A* on a grid,
a Git commit DAG, the CAP theorem on three replicas and a consistent-hashing ring. There
are no screen coordinates: graphs use a layered layout (breadth-first depth from the start
node, layers left to right on wide stages and top to bottom on tall ones; an edge that
would cross a node bends into an arc), and panels stand beside the drawing on landscape
stages and below it otherwise. Everything is fitted with its glass card inside the
Director band, so it works in landscape, vertical and square frames and in every theme
(all colors are theme roles).

Motion follows the house style: nodes `materialize`, the light pen draws edges, a value
that changes dissolves while the new one materializes (nothing replaced stays drawn), and
markers pop into place. Labels are at least font size 26 (captions 30) and are placed
where they overlap no other label, edge or node. Panel headings and verdicts are in
Spanish (`cola`, `pila`, `orden`, `distancia`, `frontera`, `visitada`, `camino`,
`partición`, `claves`, …), like the library narration.

Every parameter is checked before rendering; errors name the scene, e.g.
`scene 3 (graph_dijkstra): edge 'B-C' needs a weight, e.g. 'B-C:4'` or
`scene 2 (graph_git): step 4: no branch 'dev'`. Specs live in `colabgram/graph/spec.py`,
render code in `colabgram/graph/handlers.py`.

## Edges and nodes

An edge is `"A-B"`, or `"A-B:4"` with a weight 1-99. Node names are 1-3 letters or digits;
without `nodes` they are taken from the edges in the order they first appear (that order
also breaks ties: neighbors are visited in node order). At most 10 nodes and 16 edges.

## Primitives

### `graph` (primary: `edges`)

| param | default | meaning |
|---|---|---|
| `edges` | required | 1-16 edges `A-B` or `A-B:4` |
| `nodes` | from the edges | 2-10 node names, in order |
| `directed` | `false` | edges are arrows from the first node to the second |
| `caption` | none | short line under the drawing |

### `graph_traversal` (primary: `edges`)

| param | default | meaning |
|---|---|---|
| `edges` | required | 1-16 edges (taken both ways) |
| `nodes` | from the edges | 2-10 node names, in order |
| `start` | first node | where the traversal starts |
| `mode` | `bfs` | `bfs`: take the queue front, add new neighbors at the back (level by level); `dfs`: the stack holds the current path, go to the first unvisited neighbor or pop and backtrack |
| `caption` | none | short line under the drawing |

Visited nodes fill with the primary color, discovery edges light up, and the visit order
fills a row of chips.

### `graph_dijkstra` (primary: `edges`)

| param | default | meaning |
|---|---|---|
| `edges` | required | 1-16 weighted edges `A-B:4` (every edge needs a weight) |
| `nodes` | from the edges | 2-10 node names, in order |
| `start` | first node | source node (distance 0) |
| `directed` | `true` | edges are one-way arrows |
| `caption` | none | short line under the drawing |

Each step pops the closest node from the min-heap (it settles), relaxes its edges (light
pen along each one; improved distances change in the table), then the heap re-sorts. The
shortest-path tree ends in the accent color.

### `graph_astar` (no primary)

| param | default | meaning |
|---|---|---|
| `rows` | `6` | grid rows, 3-7 |
| `cols` | `8` | grid columns, 3-10 |
| `walls` | `[]` | obstacle cells `[row, column]` |
| `start` | `[0, 0]` | start cell S |
| `goal` | bottom-right | goal cell G |
| `compare` | `true` | end with the explored-cell counts of A* and BFS |
| `caption` | none | short line under the drawing |

Moves are 4-way and cost 1; h is the Manhattan distance. Each opened cell shows its
f = g + h; the panel shows `f = g + h` for the expanded cell. Frontier (open set) and
visited (closed set) cells have their own colors; the path is traced in the accent color.
A grid whose walls block every path is rejected.

### `graph_git` (primary: `steps`)

| param | default | meaning |
|---|---|---|
| `steps` | required | 1-12 of `commit`, `branch <name>`, `checkout <name>`, `merge <name>`, `rebase <name>` |
| `caption` | none | short line under the drawing |

The history starts with one commit on `main` and HEAD on `main`. Commits are circles with
a 4-character hash, one column each in creation order, on their branch's lane; branch
labels and HEAD sit beside their commit and move as the steps run; the current command
shows above. `merge` always makes a commit with two parents; `rebase` replays the
branch's own commits (new hashes) on the other branch and dims the originals. At most 2
branches and 7 commits.

### `graph_cap` (primary: `choice`)

| param | default | meaning |
|---|---|---|
| `choice` | required | `cp`: the cut-off node stops answering; `ap`: it answers with its old value |
| `nodes` | `[N1, N2, N3]` | the three replica names |
| `caption` | none | short line under the drawing |

Three replicas hold x = 1; a write replicates to all; a partition cuts the third node off;
a second write cannot reach it; the verdict shows the CP or AP trade-off.

### `graph_ring` (primary: `servers`)

| param | default | meaning |
|---|---|---|
| `servers` | required | 2-12 positions `A:40` (degrees clockwise from the top, 0-359); a repeated name is a virtual node; at most 5 servers, 20° apart |
| `keys` | `[]` | up to 12 keys `k1:15`, 20° apart |
| `add` | none | a server position to add, e.g. `D:250` |
| `remove` | none | a server to remove (all its positions); not with `add` |
| `caption` | none | short line under the drawing |

Each key travels clockwise to the first server at or after it and takes its color; a
legend counts keys per server. With `add` or `remove` only the affected keys move and
the panel says how many.

## Example

```yaml
theme: cyber
scenes:
  - graph: { edges: ["A-B:3", "B-C:5", "A-C:9"], directed: true }
  - graph_traversal: { edges: ["A-B", "A-C", "B-D", "C-D"], mode: dfs }
  - graph_dijkstra: ["A-B:4", "A-C:2", "C-B:1", "B-D:5"]
  - graph_astar: { rows: 5, cols: 7, walls: [[1, 3], [2, 3], [3, 3]], start: [2, 0], goal: [2, 6] }
  - graph_git: [commit, branch feature, checkout feature, commit, checkout main, merge feature]
  - graph_cap: ap
  - graph_ring: { servers: ["A:30", "B:150", "C:270"], keys: ["k1:10", "k2:200"], add: "D:210" }
```

## Library templates using it

- `graph_traversal` — `graph` and `graph_traversal` (8-node graph, BFS then DFS from A)
- `dijkstra` — `graph` and `graph_dijkstra` (6-node weighted directed graph from A)
- `a_star` — `graph_astar` (6 × 8 grid, a wall between S and G, A* vs BFS)
- `git_internals` — `graph_git` (commit, branch, merge; then rebase)
- `cap_theorem` — `graph_cap` (CP, then AP; real systems in bullets)
- `consistent_hashing` — `graph_ring` (assign, add D, remove B, virtual nodes)
