# motionfx engine

Motion and diagram effects of the v0.6.0 neon terminal style (catalog E1, E7, E15): a
`waveform` of rounded glowing bars, an `orbit` diagram, and the script option `progress`, a
thin bar on the top edge that fills with the video. They are opt-in (a video that does not use
them renders exactly as before) and work with every theme: colors come from the theme roles
(`primary`, `secondary`, `accent`, `muted`, `text`, `card`) and mono text uses the theme's mono
font, or JetBrains Mono when the theme has none. Layout is automatic: each primitive is fitted
to the stage band, in landscape, vertical and square frames, with or without a `brand` frame,
and every moving part stays inside the band during its motion. Specs live in
`colabgram/motionfx/spec.py`, render code in `colabgram/motionfx/handlers.py`, the progress
bar in `colabgram/motionfx/bar.py`.

Every parameter is checked before rendering; errors name the scene and the parameter, e.g.
`scene 2 (waveform): parameter 'bars' must be an integer between 8 and 64`.

## Primitives

### `waveform` (primary: `bars`)

| param | default | meaning |
|---|---|---|
| `bars` | `24` | number of bars, integer 8-64 |
| `seconds` | `3` | how long the amplitudes move, 1-20 |
| `color` | `accent` | color role of the bars: `primary`, `secondary` or `accent` |
| `label` | none | caption under the bars |

A row of rounded vertical bars, symmetric about the middle line, with a soft glow (themes with
glow). They grow from flat, left to right, then their amplitudes move like a voice (taller in
the middle, each bar at its own speed) for `seconds`, and settle at a resting shape. The bars
never grow past the fitted height, so the whole motion stays inside the stage band.

```yaml
theme: fruit
scenes:
  - waveform: { bars: 32, seconds: 3, label: "Tu voz, en ondas" }
```

### `orbit` (primary: `text`)

| param | default | meaning |
|---|---|---|
| `text` | required | central card text, at most 24 characters on one line |
| `nodes` | `[sun, moon]` | 1-6 icon names riding the orbit (the line-icon set of `colabgram.icons`) |
| `pill` | none | pill under the orbit with two circular arrows cycling around it, at most 12 characters |
| `seconds` | `4` | one full clockwise turn of the nodes (and of the arrows), 1-20 |

A glowing ellipse with an `accent` -> `primary` -> `secondary` gradient is traced by the light
pen around a glass card with `text`. The icon nodes (each in a dark disc, colors cycling
`secondary`, `primary`, `accent`) materialize on the orbit, spread evenly, and ride it for one
full turn. With `pill`, a mono pill with a `secondary` -> `primary` gradient border sits under
the orbit and two circular arrows cycle around it during the turn. Valid icons: `cpu`,
`database`, `bolt`, `mail`, `inbox`, `send`, `pencil`, `check`, `user`, `shield`, `cloud`,
`sun`, `moon`, `mic`, `laptop`, `layers`, `calendar`, `server`; another name fails with
`scene 1 (orbit): parameter 'nodes' has unknown icon 'rocket'; valid: cpu, database, ...`.

```yaml
theme: fruit
scenes:
  - orbit: { text: "Agente", nodes: [sun, moon], pill: "24/7" }
```

## Script option `progress`

`progress: true` draws a thin full-width bar on the very top edge (above the header band when
a `brand` is set) with a gradient from the theme's `secondary` to its `primary`, or
`{color_from, color_to}` with hex colors. It fills scene by scene and is full at the end; it
takes no stage space, so the layout is identical with or without it. Details and errors in
[style.md](../style.md#progress-top-progress-bar).

## Example

```yaml
theme: fruit
progress: true
brand: { top_left: "// tu-marca", bottom_right: tu-web.dev }
scenes:
  - waveform: { bars: 24, color: accent, label: "Así suena tu voz" }
  - orbit: { text: "Agente", nodes: [sun, moon, cpu], pill: "24/7", seconds: 4 }
```

Full example: [`examples/motionfx_showcase.yaml`](../../examples/motionfx_showcase.yaml).
