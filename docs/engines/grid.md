# Grid engine (v0.5)

Countable things on a grid: equal groups of dots, unit squares (area, perimeter,
percentages), place-value blocks and ratio bars. Outlines are drawn by the light pen, parts
materialize, counters and labels sit on a glass card under the figure, and the stage leaves
through the light sweep. Layout is automatic in every theme and format (landscape, vertical,
square): no screen coordinates. Math labels use the same syntax as `equation`.

## `grid_groups`

Equal groups of colored dots appear one at a time while a counter writes the repeated sum,
then the dots rearrange into a `groups` × `size` array.

| Param | Default | Notes |
|---|---|---|
| `groups` | required | How many equal groups (1-10). |
| `size` | required | Dots per group (1-12). |
| `arrange` | `true` | Rearrange the groups into a neat rows × columns array. |
| `label` | — | Math label shown at the end, e.g. `3 \times 4 = 12`. |
| `caption` | — | Short line under the figure. |

```yaml
- grid_groups: { groups: 3, size: 4, label: "3 \\times 4 = 12", caption: "Tres grupos de cuatro" }
```

Used by: `multiplication_groups`.

## `grid_fill`

A `rows` × `cols` grid of unit squares. Optionally a dot first walks the perimeter while a
counter adds the sides (`5 + 3 + 5 + 3 = 16`); then cells shade one cell, row or column at a
time with a running count or percentage.

| Param | Default | Notes |
|---|---|---|
| `rows` | required | Grid rows (1-12). |
| `cols` | required | Grid columns (1-16). |
| `fill` | all cells | Cells to shade; `0` = outline only. At most `rows × cols`. |
| `by` | `cell` | `cell`, `row` or `column` at a time. |
| `count` | `cells` | Running counter: `cells`, `percent` or `none`. |
| `walk` | `false` | Perimeter walk with a running sum (also labels the sides). |
| `sides` | `false` | Label the side lengths. |
| `label` | — | Math label shown at the end. |
| `caption` | — | Short line under the figure. |

```yaml
- grid_fill: { rows: 10, cols: 10, fill: 20, count: percent, label: "\\frac{20}{100} = 20\\%" }
- grid_fill: { rows: 3, cols: 5, fill: 0, walk: true, count: none, label: "P = 16" }
```

Used by: `percentage`, `perimeter_area`.

## `grid_blocks`

Place-value blocks build a number column by column: hundred squares (10 × 10), ten rods and
unit squares, each column counting its value, then the sum (`200 + 30 + 4 = 234`).

| Param | Default | Notes |
|---|---|---|
| `number` | required | Number to build (1-999). Shorthand: `- grid_blocks: 234`. |
| `labels` | `[]` | Optional names of the hundreds, tens and ones columns (exactly 3). |
| `caption` | — | Short line under the figure. |

```yaml
- grid_blocks: { number: 234, labels: ["centenas", "decenas", "unidades"] }
```

Used by: `place_value`.

## `grid_bars`

Ratio bars made of unit cells. Each factor in `scale` copies every bar that many times, so the
bars grow while the ratio stays the same; the footer writes the chain `3 : 2 = 6 : 4 = 9 : 6`.

| Param | Default | Notes |
|---|---|---|
| `parts` | required | Units per bar, e.g. `[3, 2]` (2-4 bars, 1-12 each). Shorthand: `- grid_bars: [3, 2]`. |
| `names` | `[]` | Optional name of each bar (one per bar). |
| `scale` | `[]` | Factors the bars grow by, in order, e.g. `[2, 3]` (up to 3 factors, 2-4 each). |
| `caption` | — | Short line under the figure. |

```yaml
- grid_bars: { parts: [3, 2], names: ["harina", "azúcar"], scale: [2, 3] }
```

Used by: `ratios_proportions`.
