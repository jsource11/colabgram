# numberline engine

Number lines traced by the light pen on a glass card: hops with a live equation, marked
values, values mirrored through zero, dot groups and stacked lines for compositions.
Layout is automatic (no screen coordinates): it fits landscape, vertical and square
frames with the whole glass card inside the stage band (clear of the title and its
subtitle), and every color comes from the theme. Specs live in
`colabgram/numberline/spec.py`, render code in `colabgram/numberline/handlers.py`.

## Primitives

### `numberline` (primary: `range`)

| param | default | meaning |
|---|---|---|
| `range` | required | `[min, max]` integers, at most 40 apart, within ±1000 |
| `start` | none | where the hopping marker starts (needed by `hops`) |
| `hops` | `[]` | signed jumps, one arc each: positive right (add), negative left (subtract); up to 12, each within ±40, every landing inside `range` |
| `marks` | `[]` | up to 12 numbers to spotlight |
| `mirror` | `[]` | up to 6 positive numbers reflected through zero onto their negatives (both must be in `range`) |
| `equation` | `true` | live equation above the line, updated after every hop (`5 + 1 = 6`, `5 + 2 = 7`, …) |
| `caption` | none | short line under the number line |

### `numberline_dots` (primary: `groups`)

| param | default | meaning |
|---|---|---|
| `groups` | required | dots per group, 1-6 groups of 1-10 dots, at most 20 dots in total |
| `caption` | none | short line under the number line |

Each group lands one dot per number (line from 0 to `max(10, total)`), its numerals light
up, a bracket shows the group size and the running sum updates (`3 + 2 = 5`) as the dots
arrive, so the sum on screen always counts the dots on screen.

### `numberline_chain` (primary: `functions`)

| param | default | meaning |
|---|---|---|
| `functions` | required | 1-3 expressions in `x` applied in order (same syntax as `plot`), e.g. `["x**2", "sin(x)"]` |
| `x` | `1` | input value (±1000) |
| `dx` | `0.1` | the small change of the input (0.001-1) |
| `labels` | `x, g(x), f(g(x))` | one name per line (functions + 1) |
| `caption` | none | short line under the chain |

Stacked lines share one scale, zoomed around each value: the change Δx on the top line
propagates down, each step labelled with its stretch factor, and the result reads
`Δy/Δx ≈ 2.01 × 0.53 = 1.07`. Expressions must be defined along the chain. On wide
stages the names stand left of the lines, the stretch factors right of them and the
caption beside the result, so the numerals stay readable at 480p.

## Example

```yaml
theme: candy
scenes:
  - numberline: { range: [0, 20], start: 5, hops: [1, 1, 1], caption: "5 + 3" }
  - numberline: { range: [-10, 10], mirror: [3, 7] }
  - numberline_dots: [3, 2]
  - numberline_chain: { functions: ["x**2", "sin(x)"], x: 1, dx: 0.01 }
```

## Library templates using it

- `addition_subtraction` — `numberline` (hops right and left, live equation)
- `negative_numbers` — `numberline` (marks, mirror, hops across zero)
- `counting_with_dots` — `numberline_dots`
- `chain_rule` — `numberline_chain`
