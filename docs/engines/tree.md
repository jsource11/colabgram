# tree engine

Trees that grow node by node: the light pen draws each branch and the new nodes
materialize at its end, all on a glass card. Factor trees light up their primes in their
own colors and end with the prime-power form; choice trees enumerate ordered outcomes and
can collapse them into combinations. Layout is automatic (no screen coordinates): choice
trees grow downwards on wide stages and sideways on tall ones; on landscape stages the
equation and caption stand in a column beside the tree. Layouts fit landscape, vertical
and square frames with the whole glass card inside the stage band (clear of the title and
its subtitle), and every color comes from the theme. Specs live in
`colabgram/tree/spec.py`, render code in `colabgram/tree/handlers.py`.

## Primitives

### `tree_factor` (primary: `number`)

| param | default | meaning |
|---|---|---|
| `number` | required | composite integer 4-10000 with at most 8 prime factors |
| `split` | `balanced` | `balanced`: closest factor pair (60 = 6 × 10); `smallest`: peel the smallest prime (60 = 2 × 30) |
| `product` | `true` | end with the prime-power form (`60 = 2² × 3 × 5`), each prime in its color |
| `caption` | none | short line under the tree (beside it, under the equation, on landscape stages) |

### `tree_choice` (primary: `items`)

| param | default | meaning |
|---|---|---|
| `items` | required | 2-5 distinct labels of at most 6 characters |
| `pick` | `2` | how many are chosen in order (1-3); at most 12 outcomes |
| `combine` | `false` | color outcomes with the same items alike, collapse each group into one combination and turn `3 × 2 = 6` into `6 ÷ 2! = 3` (needs `pick` ≥ 2) |
| `caption` | none | short line under the tree (beside it, under the equation, on landscape stages) |

### `tree_bst` (primary: `values`)

Binary search tree built insert by insert: a glowing ring hops down the comparison path
while the line beside the tree reads each comparison (`40 < 50`), then the light pen draws
the new branch. In-order layout: every value keeps its column, so nodes never overlap.

| param | default | meaning |
|---|---|---|
| `values` | required | 2-9 distinct integers 0-99, inserted in this order (the tree may be at most 5 levels deep) |
| `search` | none | value to look for afterwards: left/right comparisons from the root; a hit lights the node, a miss ends in `null` |
| `caption` | none | short line under the tree (beside it on landscape stages) |

### `tree_avl` (primary: `values`)

AVL tree: after every insert the balance factor (left height − right height) under each
node and the height `h` beside the tree update; a node at ±2 lights up and the single or
double rotation moves the nodes to their new levels while the edges re-hook to their new
parents (an edge the rotation drops fades out and leaves the scene).

| param | default | meaning |
|---|---|---|
| `values` | required | 2-9 distinct integers 0-99, inserted in this order |
| `caption` | none | short line under the tree (beside it on landscape stages) |

### `tree_btree` (primary: `keys`)

B+-tree of multi-key nodes: leaves hold every key and are linked left to right; each
internal key is the first key of the subtree to its right. A range scan descends once to
the leaf of `low`, then walks the linked leaves lighting every key up to `high`.

| param | default | meaning |
|---|---|---|
| `keys` | required | 3-16 distinct integers 0-99 (sorted for you) |
| `order` | `3` | keys per node (2-4); a node has up to order + 1 children; at most 5 leaves |
| `scan` | none | `[low, high]` range to scan |
| `caption` | none | short line under the tree |

### `tree_lsm` (primary: `writes`)

LSM-tree sketch: each write lands in the sorted memtable; a full memtable flushes as an
SSTable run into L0; two L0 runs compact into the single sorted L1 run. A read checks the
memtable, then L0 newest first, then L1, and lights the key where it is found.

| param | default | meaning |
|---|---|---|
| `writes` | required | 3-12 distinct integers 0-99 written in this order (at least one full memtable) |
| `memtable` | `3` | memtable capacity (2-4) |
| `read` | none | key read at the end |
| `caption` | none | short line under the structure |

## Example

```yaml
theme: synth
scenes:
  - tree_factor: 60
  - tree_factor: { number: 84, split: smallest, product: false }
  - tree_choice: [A, B, C]
  - tree_choice: { items: [A, B, C], pick: 2, combine: true, caption: "AB = BA" }
```

```yaml
theme: cyber
scenes:
  - tree_bst: { values: [50, 30, 70, 20, 40, 60, 80], search: 60 }
  - tree_avl: [10, 20, 30, 40, 50]
  - tree_btree: { keys: [5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60], scan: [15, 35] }
  - tree_lsm: { writes: [42, 7, 19, 3, 88, 51, 26], read: 19 }
```

## Library templates using it

- `prime_factorization` — `tree_factor` (60 two ways and 84, prime-power form)
- `permutations_combinations` — `tree_choice` (2 of {A, B, C}: 6 permutations, then 3 combinations)
- `introduction_to_variables` — no tree: built on `shape`, `equation` and `morph` (the mystery box x, x + 2 with x = 3 and x = 7)
- `binary_trees` — `tree_bst` (insert 50…80, search 60; sorted input degenerates) and `tree_avl` (10…50: two left rotations)
- `b_trees_lsm` — `tree_btree` (12 keys, order 3, range scan 15-35) and `tree_lsm` (7 writes, memtable 3, read 19)
