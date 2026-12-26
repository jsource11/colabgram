# three_d engine

Real 3D (v0.8.2): surfaces you can see from around, drawn on a camera that turns slowly. 3D is
a separate render path chosen from the script: a script with no 3D scene renders through
exactly the same 2D scene class, camera and code as before, so nothing changes for it. Specs
live in `colabgram/three_d/spec.py`, render code in `colabgram/three_d/handlers.py`, the 3D
scene class and its camera in `colabgram/three_d/scene.py`.

Every parameter is checked before rendering; errors name the scene and the parameter, e.g.
`scene 2 (surface): parameter 'fn' '1/x' is undefined at x=0, y=-2 inside range x [-2, 2], y [-2, 2]`.

## When the 3D path is taken

A script takes the 3D path when at least one of its scenes is a 3D primitive (`surface`; the
3D family also reserves `descent`, `solid`, `curve3d` and `vectors3d` for later releases).
Then the whole video runs on `ColabgramScene3D`, a Manim `ThreeDScene` with the same Director:
titles, transitions, voice, timing, `keep`, brand frame, progress bar, subtitles and every 2D
primitive work as usual. 2D scenes in a 3D script are shown with the camera looking straight
down at the plane, as in a 2D video.

## Draw tiers

The 3D camera draws in this order, whatever the camera angle:

1. the backdrop (background style and its glow), behind everything;
2. the axes of a 3D scene, so they never cover the surface;
3. the 3D faces, sorted by depth (the far ones first);
4. the flat overlays: contour lines, the HUD, 2D content, then the vignette and the grain.

## What stays still

The backdrop, the brand frame, the progress bar and the HUD of a 3D scene (the `label` formula
and the `caption`) are fixed in the frame: they do not turn with the camera. The burned-in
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
