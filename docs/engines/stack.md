# stack engine

Recursion made visible: a call stack whose frames push up to the base case and pop
returning their values, the Fibonacci call tree with its repeated subproblems (or its cache
hits under memoization) and the bottom-up DP table that fills cell by cell. Everything sits
on a glass card; frames unfold, nodes grow along branches drawn by the light pen, values
materialize, returned frames dim (keeping their value bright) while a copy of their value
flies to the frame waiting for it. Layout is automatic (no screen coordinates): the drawing uses the Director stage
band and takes whichever arrangement (side parts beside it or under it) keeps it largest;
the caption keeps its readable size under it. Every color comes from the theme. Specs live
in `colabgram/stack/spec.py`, render code in `colabgram/stack/handlers.py`.

## Primitives

### `stack_calls` (primary: `n`)

| param | default | meaning |
|---|---|---|
| `n` | required | `factorial(n)`, integer 2-6: one frame per call, `factorial(1)` is the base case (highlighted) |
| `caption` | none | short line under the drawing |

Frames show `factorial(k)` and `k × ?`; after the base case answers, each frame receives its
child's value, shows `= k!` and dims, keeping its value readable; the base case stays
highlighted and the card ends with every frame and `factorial(n) = n!`.

### `stack_fib` (primary: `n`)

| param | default | meaning |
|---|---|---|
| `n` | required | `fib(n)`, integer 2-5 (fib(5): 15 calls) |
| `memo` | `false` | top-down memoization: a `memo` cache row fills as calls return, cached calls return at once (marked in the secondary color, no children) |
| `caption` | none | short line under the drawing |

Calls appear in call order. Without `memo`, every call whose argument was already called is
a repeated subproblem, marked in the accent color; the badge reads `O(2^n)`. With `memo` the
badge reads `O(n)`.

### `stack_dp` (primary: `n`)

| param | default | meaning |
|---|---|---|
| `n` | required | fill `F(0)`..`F(n)`, integer 2-12 |
| `caption` | none | short line under the drawing |

The base cases `F(0)`, `F(1)` appear first; then the two previous values fly into each new
cell as it fills. The table wraps into balanced rows on narrow stages; badge `O(n)`.

## Example

```yaml
theme: aurora
scenes:
  - stack_calls: 4
  - stack_fib: 5
  - stack_fib: { n: 5, memo: true, caption: "Each F(k) is computed once" }
  - stack_dp: { n: 10, caption: "Each cell adds the two before it" }
```

## Readability

Labels are at least 24 pt and captions at least 28 pt at 854×480 (landscape) and in the
vertical format. In the square format the drawing always fits, but the largest Fibonacci
trees and tables shrink below that.

## Library templates using it

- `recursion` — `stack_calls` (factorial(4) growing to the base case, then unwinding to 24)
- `dynamic_programming` — `stack_fib` (fib(5) naive with repeated subproblems, then memoized with its cache) and `stack_dp` (F(0)..F(10))
