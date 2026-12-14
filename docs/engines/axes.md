# The `axes` engine

Function plots on axes that lay themselves out: every value is in math units and the axes
fit the stage in landscape, vertical and square formats, in every theme. Axes and points
come in with `materialize`, curves are drawn by the light pen, captions sit on glass cards,
and the scene leaves with the light sweep. Expressions use the same safe syntax as `plot`
(`x`, numbers, `+ - * / ** %`, `sin`, `cos`, `exp`, `log`, `sqrt`, `floor`, `pi`, `e`, …).
Labels and formulas are mathtext (no LaTeX needed).

Every parameter is checked before rendering; errors name the scene and the parameter, e.g.
`scene 3 (axes_tangent): 'at' + 'h' must lie inside x_range [-3, 3]`.

## Primitives

| Primitive | Parameters (`*` required, default) | What it shows |
|---|---|---|
| `axes` | `curves` ([]), `labels` ([]), `points` ([]), `guides` (true), `grid` (true), `quadrants` (false), `mirror` (false), `inverse_label`, `x_range` ([-5, 5]), `y_range` (auto), `x_label` (x), `y_label` (y), `caption` | Axes with grid; the axis names `x_label` and `y_label` (mathtext of at most 12 characters, e.g. `V` and `I`, or `v/c` and `\gamma`; plain x and y when omitted) sit at the end of each axis; curves, points with dashed guides to the axes (curve, point and y = x labels are placed where they overlap nothing; names never sit on the x axis numbers; the names of curves that stay within one name height of those numbers stand in a column above the axis, first curve lowest, at the right end of the plot or, where other curves cross it there, slid left until no curve passes under them), quadrant names, and `mirror`: the line y = x and the first curve flipping across it into its inverse. |
| `axes_sweep` | `fn`*, `start`*, `steps`*, `tex`, `marker` (none \| slope \| vertex), `x_range` ([-5, 5]), `y_range` (= x_range), `caption` | Live parameter sweep: the parameters in `fn` glide through `steps` and the graph, the formula (`{m}` shows the current value of `m`, written as a person would: `1x` → `x`, `-1x` → `-x`, zero terms dropped, so `y = {m}x + {b}` reads `y = x` at m = 1, b = 0) and the marker follow. `slope` draws a rise/run triangle, `vertex` leaves a trail behind the turning point. |
| `axes_tangent` | `fn`*, `at`*, `h` (1.5), `x_range` ([-3, 3]), `y_range` (auto), `caption` | A secant through x = at and at + h; h shrinks to 0 with a live readout of its slope, and the secant becomes the tangent with the value of f′(at). |
| `axes_area` | `fn`*, `interval` ([0, 1]), `n` ([4, 8, 16, 32]), `rule` (left \| right \| midpoint; right), `x_range` (interval + margin), `y_range` (auto), `caption` | Riemann rectangles refine through each `n` with the sum Sₙ; then the exact area is shaded with the value of the integral. |
| `axes_series` | `terms`*, `labels` ([]), `target`, `show_terms` (true), `x_range` ([-6, 6]), `y_range` (target ± margin), `caption` | Partial sums converge: each term (in its own color) is drawn alone, then added to the running sum; the target is dashed. The header keeps one glyph size for every term; when the sum no longer fits, the oldest terms fold into a leading ⋯. |
| `axes_dist` | `kind`* (normal \| binomial \| poisson), `mean` (0), `sd` (1), `n` (10), `p` (0.5), `rate` (3), `shade` ([]), `formula` (true), `caption` | A bell curve whose regions mean ± k·sd are shaded with their probability (`shade: [1, 2, 3]` is the 68-95-99.7 rule), or probability bars with the most likely value spotlighted; the formula sits above. |
| `axes_sampling` | `population` (uniform \| exponential \| bimodal), `n` (30), `samples` (200), `bins` (15), `seed` (0), `caption` | Central limit theorem: samples of size `n` light up on the population, their means drop into a histogram that grows into a bell curve N(μ, σ/√n). |

## Example

```yaml
theme: aurora
scenes:
  - title: "Funciones lineales"
  - axes_sweep:
      fn: "m*x + b"
      start: { m: 1, b: 0 }
      steps: [{ m: -2 }, { m: 2 }]
      tex: "y = {m}x + {b}"
      marker: slope
      caption: "La recta gira al cambiar la pendiente"
  - axes:
      curves: ["2**x"]
      labels: ["y = 2^x"]
      mirror: true
      inverse_label: "y = \\log_2 x"
      points: [[3, 8], [8, 3]]
      x_range: [-3, 3]
  - axes_dist: { kind: normal, shade: [1, 2, 3] }
  - axes:
      curves: ["1/sqrt(1 - x**2)"]
      labels: ["\\gamma"]
      x_range: [0, 0.99]
      y_range: [0, 8]
      x_label: "v/c"
      y_label: "\\gamma"
```

## Templates that use it

| Template | Primitives |
|---|---|
| `cartesian_coordinates` | `axes` (quadrants, points with guides) |
| `linear_functions` | `axes_sweep` (slope marker) |
| `quadratic_parabola` | `axes_sweep` (vertex marker) |
| `logarithms` | `axes` (mirror, points) |
| `derivatives` | `axes_tangent` |
| `riemann_sums` | `axes_area` |
| `taylor_series` | `axes_series` |
| `fourier_series` | `axes_series` |
| `probability_distributions` | `axes_dist` |
| `central_limit_theorem` | `axes_sampling` |
