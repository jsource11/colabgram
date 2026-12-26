# three_d engine

Real 3D (v0.8.2): surfaces you can see from around, drawn on a camera that turns slowly. 3D is
a separate render path chosen from the script: a script with no 3D scene renders through
exactly the same 2D scene class, camera and code as before, so nothing changes for it. Specs
live in `colabgram/three_d/spec.py`, render code in `colabgram/three_d/handlers.py`, the 3D
scene class and its camera in `colabgram/three_d/scene.py`.

Every parameter is checked before rendering; errors name the scene and the parameter, e.g.
`scene 2 (surface): parameter 'fn' '1/x' is undefined at x=0, y=-2 inside range x [-2, 2], y [-2, 2]`.

## When the 3D path is taken

A script takes the 3D path when at least one of its scenes is a 3D primitive (`surface`,
`descent`; the 3D family also reserves `solid`, `curve3d` and `vectors3d` for later releases).
Then the whole video runs on `ColabgramScene3D`, a Manim `ThreeDScene` with the same Director:
titles, transitions, voice, timing, `keep`, brand frame, progress bar, subtitles and every 2D
primitive work as usual. 2D scenes in a 3D script are shown with the camera looking straight
down at the plane, as in a 2D video.

## Draw tiers

The 3D camera draws in this order, whatever the camera angle:

1. the backdrop (background style and its glow), behind everything;
2. the axes of a 3D scene, so they never cover the surface;
3. the 3D faces, sorted by depth (the far ones first);
4. the flat overlays: contour lines, the descent ball, its trail and gradient arrow, the HUD,
   2D content, then the vignette and the grain.

## What stays still

The backdrop, the brand frame, the progress bar and the HUD of a 3D scene (the `label` formula,
the `caption` and the `descent` chips) are fixed in the frame: they do not turn with the camera. The burned-in
subtitles are added after rendering and are not affected either. The turning content is fitted
inside the stage area, between the HUD lines, for the scene's camera angle `phi`: the bound
holds for every `theta` the orbit passes (each point's distance from the turning axis and its
height, with the perspective magnification), and the content is raised or lowered along its
axis to sit in the middle of the room. So it fills most of the stage and never leaves the frame
while the camera orbits, in landscape, vertical and square frames, with a title band, a
`brand` frame or burned subtitles.

When the next scene starts (or the video ends), a 3D stage leaves with a soft fade of the whole
group, whatever the script's `transition`: a surface has hundreds of faces, and a per-part
dissolve or sweep over them would be slow to render. 2D stages keep the script's `transition`.

## The `camera` key

Any 3D scene may carry `camera`, next to its primitive, like `say` or `hold`:

| key | default | meaning |
|---|---|---|
| `view` | `iso` | starting angle: `iso` (phi 65°, theta -45°), `top` (0°, -90°), `side` (90°, 0°) or `front` (90°, -90°) |
| `phi` | from `view` | angle off the z axis, in degrees (overrides the view's) |
| `theta` | from `view` | angle around the z axis, in degrees (overrides the view's) |
| `orbit` | `true` | the camera turns slowly around the content; `false` keeps it still |
| `zoom` | `1` | a number > 0; the content is fitted for zoom 1 and scales from there |

Values equal to the default are left out when a script is saved. The camera is reset to the
flat 2D view before a 2D scene. `camera` on a 2D scene is an error, before its values are
checked:

```text
scene 1 (equation): 'camera' only applies to 3D scenes (surface, descent, solid, curve3d, vectors3d); scene type 'equation' is 2D
```

In the Python API, `.camera(...)` on a scene sets its whole camera: a second call replaces the
first one instead of merging with it, e.g. `v.surface("x*y").camera(view="top", orbit=False)`.

## Primitives

### `surface` (primary: `fn`)

| param | default | meaning |
|---|---|---|
| `fn` | required | z as an expression in `x` and `y` (the same math as `plot`: numbers, `+ - * / ** %`, `sin`, `exp`, `sqrt`, `pi`...) |
| `x_range` | `[-2, 2]` | [min, max] of x, within ±1e6 and at least 1e-6 apart |
| `y_range` | `[-2, 2]` | [min, max] of y, same limits |
| `style` | `solid` | `solid`: translucent fill colored by height (`primary` low, `secondary`, `accent` high) with a light stroke; `wireframe`: mesh lines only, no fill |
| `contours` | `true` | level curves at a few heights, drawn on the surface |
| `label` | none | LaTeX formula fixed at the top of the frame, in the theme's math color |
| `caption` | none | short text fixed at the bottom of the frame, in the muted color |
| `color` | `primary` | color role of the mesh lines: `primary`, `secondary` or `accent` |

The function is sampled on a 25 x 25 grid when the script is checked, so a function that is
undefined, infinite or too large anywhere on the ranges fails before rendering; the surface is
drawn from those samples only. Every surface is drawn in a box of the same proportions: the base
keeps the x:y aspect of `x_range` and `y_range` (up to 1:4), and the sampled heights, from the
lowest to the highest, fill a height of 0.6 times the longer side of the base, with the z axis
spanning exactly that range. So `x**2 + 2*y**2` (heights up to 12) and `sin(x)*cos(y)`
(heights within ±1) show at the same size; a constant function is a flat sheet in the middle of
its z axis. The axes are drawn first, then the surface fades in, then its
contour lines; the camera keeps turning (unless `orbit: false`). Surfaces have no glow halo.

```yaml
format: vertical
scenes:
  - title: "Superficies 3D"
  - surface: { fn: "x**2 + 2*y**2", label: "E(x,y) = x^2 + 2y^2", caption: "La pérdida es un tazón" }
  - surface: { fn: "sin(x)*cos(y)", style: wireframe, x_range: [-3, 3], y_range: [-3, 3] }
    camera: { view: top }
```

Shorthand: `- surface: "x**2 + y**2"`.

### `descent` (primary: `fn`)

Gradient descent on a surface, step by step: a glowing ball starts at `start` and moves by
x ← x − η ∇f(x) each step, leaving a dotted trail, while the chips `step k`, `loss L` (3
significant digits) and `η = lr` update live at the bottom of the frame.

| param | default | meaning |
|---|---|---|
| `fn` | required | the loss z as an expression in `x` and `y` (the same math as `surface`) |
| `start` | far corner | [x, y] where the ball starts, inside the ranges; default the (x max, y max) corner at 80% of the way from the center (`[1.6, 1.6]` on the default ranges) |
| `lr` | `0.1` | the learning rate η, a number > 0 |
| `steps` | `20` | how many steps, a whole number from 1 to 60 |
| `x_range` | `[-2, 2]` | [min, max] of x, as for `surface` |
| `y_range` | `[-2, 2]` | [min, max] of y, as for `surface` |
| `style` | `wireframe` | the surface: `wireframe` mesh lines, or `solid` translucent height-colored fill with contour lines |
| `label` | none | LaTeX formula fixed at the top of the frame |
| `caption` | none | short text fixed at the bottom of the frame (the chips sit just above it) |

The surface is drawn exactly as `surface` draws it (same box, fit, axes and colors, mesh lines
in `primary`). The path is computed when the script is checked, from the function sampled on a
60 x 60 grid: heights are interpolated between the samples and the gradient comes from central
differences on them, so nothing is evaluated while rendering and the same script always gives
the same path. A step that would leave the ranges ends the run where it is, and so does a loss
that grows 3 steps in a row: the run has diverged. Then the ball and the chips turn red
(`#FF4D5E`, the fixed warning color: no theme role is red) and the note "η too big" appears.
A run that keeps going until its last step shows its last loss as `loss ≈ L`.

At the start a short red arrow, "gradient (uphill)", shows the direction of ∇f along the
surface; it fades with the first step. The ball, its trail and the arrow are drawn over the
surface faces (flat overlays placed at the projection of their point on the drawn surface, the
ball and trail always facing the camera), so they never hide behind the translucent mesh. Each
step takes 0.25 s (times `pace`); a scene's `step_hold` adds a pause after each step. The
`camera` key works as for `surface`: by default the camera keeps a slow orbit, and
`camera: { view: top }` shows the descent over the level curves.

```yaml
format: vertical
scenes:
  - title: "Descenso del gradiente"
  - descent: { fn: "x**2 + 2*y**2", start: [1, 0.05], lr: 0.1, x_range: [-3, 3], y_range: [-3, 3],
               label: "\\theta \\leftarrow \\theta - \\eta \\nabla L" }
  - descent: { fn: "x**2 + 2*y**2", start: [1, 0.05], lr: 1.2, x_range: [-3, 3], y_range: [-3, 3],
               caption: "η too big: it bounces out" }
```

The first run converges to the bottom of the bowl in 20 steps; the second one, with η = 1.2,
overshoots further on every step and stops after 3 steps as diverged.

Shorthand: `- descent: "x**2 + 2*y**2"`.

### `solid` (primary: `kind`)

| param | default | meaning |
|---|---|---|
| `kind` | required | `sphere`, `cube`, `cone`, `cylinder` or `torus` |
| `label` | none | LaTeX formula fixed at the top of the frame, in the theme's math color |
| `caption` | none | short text fixed at the bottom of the frame, in the muted color |
| `color` | `primary` | color role of the solid: `primary`, `secondary` or `accent` |
| `style` | `solid` | `solid`: translucent fill in the role color with a light mesh stroke; `wireframe`: mesh lines only, no fill |

The solids use few faces so the Cairo renderer can draw them (sphere 24 x 12, torus 24 x 16,
cone and cylinder 8 x 24, cube 6 faces). The solid is fitted so it stays between the formula
and the caption at every angle of the orbit, and it fades in (`solid`) or is drawn line by line
(`wireframe`) in one animation. Solids have no glow halo.

```yaml
format: vertical
scenes:
  - solid: { kind: torus, label: "V = 2\\pi^2 R r^2", caption: "Un toro" }
  - solid: { kind: cube, style: wireframe, color: secondary }
    camera: { view: side }
```

Shorthand: `- solid: torus`.

### `curve3d`

| param | default | meaning |
|---|---|---|
| `x` | required | x(t), an expression in `t` (same math as `plot`, with `t` instead of `x`) |
| `y` | required | y(t) |
| `z` | required | z(t) |
| `t_range` | `[0, 2π]` | [min, max] of t, within ±1e6 and at least 1e-6 apart |
| `label` | none | LaTeX formula fixed at the top of the frame |
| `caption` | none | short text fixed at the bottom of the frame |
| `color` | `accent` | color role of the curve and its glowing head |
| `axes` | `true` | 3D axes around the curve (drawn behind it) |

The three expressions are sampled at 201 values of t when the script is checked; an error names
its component, e.g. `scene 2 (curve3d): y(t): '1/t' is undefined at t=0 inside range [0, 6.28319]`.
The curve is drawn from those samples only. The samples' bounding box goes into a box of the
same size for every curve: the real proportions, each side at least a quarter of the longest
(a component that does not change sits in the middle). A light pen traces the curve in about
2 s with a glowing dot at its tip, which stays on the last point; the camera keeps turning.

```yaml
scenes:
  - curve3d: { x: "cos(3*t)", y: "sin(3*t)", z: "t/3", label: "r(t) = (\\cos 3t, \\sin 3t, t/3)", caption: "Una hélice" }
  - curve3d: { x: "cos(t)", y: "sin(2*t)", z: "0", t_range: [0, 6.3], axes: false }
```

`curve3d` has no shorthand: it takes a mapping with `x`, `y` and `z`.

### `vectors3d` (primary: `vectors`)

3D arrows that grow one by one from their origin (small formula labels at their tips that keep
facing the camera) and/or a vector field sampled on a small grid whose arrows fade in together.
Field arrows start at their grid point, the longest is 0.8 of the grid spacing, and they are
colored by magnitude between the weakest and strongest drawn vector (`primary` → `accent`; a
uniform field is all `accent`); zero vectors are skipped. Arrows are light (thin shaft +
low-resolution cone). A tip label that would sit on an earlier label moves beside its arrow's
middle. Give `vectors`, `field` or both:
`needs 'vectors', 'field' or both` otherwise.

| param | default | meaning |
|---|---|---|
| `vectors` | none | 1 to 8 arrows, each `[x, y, z]` (from the origin) or `{from: [x, y, z], to: [x, y, z], label, color}`; `label` is a short LaTeX formula at the tip, `color` a role; numbers within ±1e6, no zero-length arrow |
| `field` | none | `{x: expr, y: expr, z: expr}`, the three components as expressions in `x` and `y` (the same math as `surface`); v1 limit: no `z` variable, so the field is the same on every z slice |
| `density` | `4` | field samples per axis, a whole number from 3 to 5 (27 to 125 points) |
| `range` | `[-2, 2]` | [min, max] of the field grid on each of x, y and z |
| `label` | none | LaTeX formula fixed at the top of the frame |
| `caption` | none | short text fixed at the bottom of the frame |
| `axes` | `true` | 3D axes (middle tier) covering every arrow and the origin |
| `color` | `primary` | color role of the arrows without their own `color` |

```yaml
format: vertical
scenes:
  - vectors3d:
      vectors:
        - { from: [0, 0, 0], to: [2, 0, 1], label: "\\vec{a}" }
        - [0, 2, 1]
      field: { x: "-y", y: "x", z: "0" }
      density: 3
      label: "\\vec{F} = (-y,\\ x,\\ 0)"
      caption: "Un remolino alrededor del eje z"
```

Python: `v.vectors3d([[1, 0, 0], [0, 1, 0]], label=r"\vec{v}")`,
`v.vectors3d(field={"x": "-y", "y": "x", "z": "0"}, density=3)`.
