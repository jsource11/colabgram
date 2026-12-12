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

## Example

```yaml
theme: synth
scenes:
  - tree_factor: 60
  - tree_factor: { number: 84, split: smallest, product: false }
  - tree_choice: [A, B, C]
  - tree_choice: { items: [A, B, C], pick: 2, combine: true, caption: "AB = BA" }
```

## Library templates using it

- `prime_factorization` — `tree_factor` (60 two ways and 84, prime-power form)
- `permutations_combinations` — `tree_choice` (2 of {A, B, C}: 6 permutations, then 3 combinations)
- `introduction_to_variables` — no tree: built on `shape`, `equation` and `morph` (the mystery box x, x + 2 with x = 3 and x = 7)
