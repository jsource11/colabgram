# array engine

Arrays and the classic algorithms on them: a row of indexed boxes that stores, reads,
iterates and appends; bars that bubble-sort themselves; binary search halving a sorted
row; quicksort partitioning around a pivot with two pointers; the merge sort split tree
and its bottom-up merge; and a hash table that maps keys to buckets with chaining. Boxes
are drawn with the light pen on a glass card, values materialize, and counters and
readouts morph in place (no ghost of the old value stays on screen). Layout is automatic
(no screen coordinates): every scene is fitted into the Director band, the caption keeps
its readable size, and texts never overlap each other or a box they do not belong to.
Layouts fit landscape, vertical and square frames, and every color comes from the theme.
Specs live in `colabgram/array/spec.py`, render code in `colabgram/array/handlers.py`.

## Primitives

### `array` (primary: `values`)

| param | default | meaning |
|---|---|---|
| `values` | required | 1-10 cells: numbers or labels of at most 4 characters (index labels 0, 1, 2… under the boxes) |
| `access` | none | index to read: its box lights up and the readout shows `a[i] = v` |
| `iterate` | `false` | a pointer `i` walks every index in order, reading each value |
| `append` | none | value appended at the end in a new box (at most 10 cells in total) |
| `caption` | none | short line under the row |

### `array_bubble` (primary: `values`)

| param | default | meaning |
|---|---|---|
| `values` | required | 2-8 bar heights (1-99), each bar in its own color |
| `complexity` | `true` | end with `O(n²)` |
| `caption` | none | short line under the bars |

Adjacent bars are compared (bright outline), swaps flash in the accent color and the
`pasada` / `intercambios` counters update live; a bar turns solid when it is in place.

### `array_binary_search` (primary: `values`)

| param | default | meaning |
|---|---|---|
| `values` | required | 2-16 strictly increasing integers (0-999) |
| `target` | required | the value searched; it must be in `values` |
| `caption` | none | short line under the row |

Each step lights the middle box, shows `a[mid] = v < target` (or `>`, `=`), dims the
discarded half and shrinks the bracket under the live range; a `pasos` counter runs and
the end compares it with the linear search (`lineal: k pasos`).

### `array_quicksort` (primary: `values`)

| param | default | meaning |
|---|---|---|
| `values` | required | 2-8 integers (1-99) |
| `complexity` | `true` | end with `promedio O(n log n)` and `peor caso O(n²)` |
| `caption` | none | short line under the row |

The last element of each range is the pivot (accent outline, `pivote = p`); pointer `i`
(below) looks for a value not smaller than the pivot, `j` (above) for one not larger; the
classified boxes take the primary / secondary color, swaps arc over each other, the pivot
lands in its final place and the same runs on each side.

### `array_merge_sort` (primary: `values`)

| param | default | meaning |
|---|---|---|
| `values` | required | 2-8 integers (1-99) |
| `complexity` | `true` | end with `O(n log n)` (beside the tree on wide stages) |
| `caption` | none | short line under the tree |

The light pen splits every group down to single boxes, one row per level; then, bottom
up, the values climb a row in merge order and the row below dims.

### `array_hash` (primary: `items`)

| param | default | meaning |
|---|---|---|
| `items` | required | 2-6 `key: value` pairs (keys of 1-6 letters or digits; values a number or label of at most 4 characters), inserted in order |
| `buckets` | `5` | number of buckets (2-7) |
| `lookup` | none | key looked up at the end (it must be in `items`) |
| `caption` | none | short line under the table |

The hash is `h = (sum of the character codes) mod buckets`, shown as
`h = 304 mod 5 = 4`; a key landing in a busy bucket is a collision (`colisión,
encadenar`) and is chained after the last node; a lookup walks the chain to its key.

## Example

```yaml
theme: cyber
scenes:
  - array: { values: [7, 3, 9, 4, 1], access: 2, iterate: true, append: 6 }
  - array_bubble: [5, 2, 8, 1, 9, 3, 7, 4]
  - array_binary_search: { values: [3, 8, 12, 17, 21, 25, 30, 34, 38, 42], target: 42 }
  - array_quicksort: [5, 3, 8, 1, 9, 2, 7, 4]
  - array_merge_sort: { values: [5, 3, 8, 1, 9, 2, 7, 4], caption: "Divide y mezcla" }
  - array_hash: { items: { ana: 25, luis: 31, eva: 28, sol: 19 }, lookup: sol }
```

## Library templates using it

- `arrays` — `array` (store [7, 3, 9, 4, 1], read a[2], iterate with a pointer, append 6)
- `bubble_sort` — `array_bubble` (8 bars, live pass and swap counters, O(n²))
- `binary_search` — `array_binary_search` (16 sorted numbers, find 42 in 3 steps vs 10)
- `quicksort` — `array_quicksort` ([5, 3, 8, 1, 9, 2, 7, 4], average and worst case)
- `merge_sort` — `array_merge_sort` ([5, 3, 8, 1, 9, 2, 7, 4], split tree and merge, O(n log n))
- `hash_tables` — `array_hash` (ana and sol collide in bucket 4, chaining, lookup of sol)
