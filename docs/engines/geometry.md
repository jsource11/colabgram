# Geometry engine (v0.5)

Parametric primitives for shapes, symmetry, fractions, clocks and visual area proofs.
Figures are laid out automatically (no screen coordinates), work in every theme and in the
`landscape`, `vertical` and `square` formats, and use the signature motion: the light pen
draws outlines, labels materialize, pieces snap into place, the stage leaves with a light sweep.

## `geometry`

A shape drawn by the light pen; mirror lines flip it, it spins, it slices into fractions.

| Param | Default | Notes |
|---|---|---|
| `shape` | required | `circle`, `triangle`, `square`, `rectangle`, `pentagon`, `hexagon`, `octagon`. |
| `reflect` | `0` | Mirror lines to draw (at most the shape's symmetry lines; circle 8); the shape flips across the first one. |
| `rotate` | `false` | Spin by the rotational-symmetry angle (360°/sides; rectangle 180°, circle shows 90°). |
| `slices` | — | Cut a `circle` (sectors), `square` or `rectangle` (strips) into 2-12 equal parts; the fraction appears beside it. |
| `shade` | `1` with `slices` | Slices highlighted (needs `slices`, at most `slices`). |
| `label` | — | Caption under the shape. |
| `color` | `primary` | `primary`, `secondary` or `accent`. |

```yaml
- geometry: { shape: square, reflect: 1, rotate: true, label: "Cuadrado" }
- geometry: { shape: circle, slices: 4, shade: 3 }
```

Templates: `shapes_symmetry`, `fractions_shapes`.

## `geometry_clock`

Analog clock whose hands sweep forward to each time while a digital label shows it.

| Param | Default | Notes |
|---|---|---|
| `times` | required | 1-6 quoted times `"H:MM"` (hours 1-12). Quote them: YAML reads `3:00` unquoted as a number. |

```yaml
- geometry_clock: { times: ["3:00", "6:30", "9:15"] }
```

Templates: `clock_reading`.

## `geometry_pythagoras`

Squares grow on the sides of a right triangle; their areas and `a² + b² = c²` appear beside it.
Each side length sits inside its square, next to the side (a leg's length moves into the
triangle when its square is too thin to also hold the area), so no two labels overlap.

| Param | Default | Notes |
|---|---|---|
| `legs` | `[3, 4]` | Legs `[a, b]`, integers 1-12. A non-integer hypotenuse shows as a square root. |
| `grid` | `true` | Unit squares inside the squares (the hypotenuse grid only when `c` is an integer). |

```yaml
- geometry_pythagoras: { legs: [5, 12] }
```

Templates: `pythagorean_theorem`.

## `geometry_rearrange`

Visual area proofs that move pieces.

| Param | Default | Notes |
|---|---|---|
| `proof` | required | `triangle`: the outside pieces of the enclosing rectangle turn onto the triangle (A = ½bh). `parallelogram`: a cut-off triangle slides over to form a rectangle (A = bh). `circle`: sectors unroll into a near-rectangle of sides πr and r (A = πr²). |
| `pieces` | `16` | Circle proof only: number of sectors, even, 4-48. |

```yaml
- geometry_rearrange: { proof: circle, pieces: 24 }
```

Templates: `area_triangle_circle`.

## `geometry_halving`

A unit square halved again and again; each piece is a term and the partial sum updates live.
Pieces too small for a readable fraction (under ~25 px at 480p) are left unlabeled.

| Param | Default | Notes |
|---|---|---|
| `terms` | `6` | Terms drawn, 2-10. |
| `whole` | `true` | Start with a whole square: 1 + 1/2 + 1/4 + … = 2. `false`: 1/2 + 1/4 + … = 1. |

```yaml
- geometry_halving: { terms: 8 }
```

Templates: `geometric_series`.

## `geometry_unit_circle`

A point runs around the unit circle; its cosine (horizontal) and sine (vertical) projections
follow live, and the sin and cos waves trace on a panel beside it (below it in vertical frames).

| Param | Default | Notes |
|---|---|---|
| `turns` | `1` | Turns of the point, 0.25-3. |
| `waves` | `true` | Trace the sin and cos waves. |

```yaml
- geometry_unit_circle: { turns: 1 }
```

Templates: `trig_unit_circle`.
