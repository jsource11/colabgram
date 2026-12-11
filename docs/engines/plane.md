# `plane` engine (v0.5)

A coordinate plane in math units for linear algebra and complex numbers. The plane lays
itself out on the stage in every format (landscape, vertical, square): you give vectors and
matrices in plane units, never screen coordinates. A side card shows the formulas, and the
background grid stretches to fill the stage. It works in every theme and uses the signature
motion: the grid materializes, the light pen draws the axes, and arrows grow with a glowing
tip.

Math labels use matplotlib mathtext (no LaTeX needed) and are checked before rendering.

## `plane_vectors`

Vectors as arrows from the origin: show them, scale one, or add two tip-to-tail.

| Param | Default | Notes |
|---|---|---|
| `vectors` | required | 1-4 nonzero vectors `[x, y]`, numbers between -6 and 6. |
| `labels` | `[]` | One math label per vector (default `\vec{v}`, `\vec{w}`, ...). |
| `op` | `show` | `show`, `scale` (exactly 1 vector, multiplied by `factor`), `add` (exactly 2 vectors, tip-to-tail and the resultant). |
| `factor` | `2` | Scalar for `scale`, between -3 and 3, not 0. |
| `components` | `false` | Dashed x/y components of the first vector and its magnitude formula. |
| `caption` | — | Short line under the plane. |

```yaml
- plane_vectors: { vectors: [[3, 1], [1, 2]], op: add, caption: "Suma punta con cola" }
```

## `plane_matrix`

The grid transforms under a 2x2 matrix. i-hat and j-hat land on the matrix columns; a faint
fixed grid stays behind for reference.

| Param | Default | Notes |
|---|---|---|
| `matrix` | required | `[[a, b], [c, d]]`, numbers between -4 and 4. |
| `vectors` | `[]` | Up to 4 extra arrows carried by the transformation; a dashed line marks each one's span, so you can see it leave the line. |
| `eigen` | `false` | Draw the eigenvectors and their spans: they only stretch, by λ. Needs real eigenvalues. |
| `caption` | — | Short line under the plane. |

```yaml
- plane_matrix: { matrix: [[3, 1], [0, 2]], eigen: true }
```

## `plane_complex`

The complex plane: multiplying `z` by `by` turns and scales its arrow along a glowing arc.

| Param | Default | Notes |
|---|---|---|
| `z` | required | Starting number `[re, im]`, nonzero, numbers between -4 and 4. |
| `by` | `[0, 1]` (i) | Multiplier `[re, im]`, nonzero, numbers between -2 and 2. |
| `times` | `1` | How many multiplications (1-4); every step must stay within 10 of the origin. |
| `circle` | `false` | Draw the unit circle. |
| `label` | — | Math shown at the end, e.g. `e^{i\pi} = -1`. |
| `caption` | — | Short line under the plane. |

```yaml
- plane_complex: { z: [1, 0], by: [-1, 0], circle: true, label: "e^{i\\pi} = -1" }
```

## Templates

| Template | Uses |
|---|---|
| `vectors_2d` | `plane_vectors` (`show` with `components`, `scale`, `add`) |
| `matrix_transformations` | `plane_matrix` (identity, 90° rotation, shear, stretch) |
| `eigenvalues_eigenvectors` | `plane_matrix` (`vectors`, then `eigen`) |
| `complex_numbers` | `plane_complex` (multiply by i, by e^{iθ}, e^{iπ} = -1) |
