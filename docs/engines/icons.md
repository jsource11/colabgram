# icons engine

Icon and highlight effects of the v0.6.0 neon terminal style: a hero icon in a glowing disc
inside a turning dashed ring, rounded icon tiles, a giant glowing number, a tilted stamp and a
highlighter band. Each one is an opt-in scene primitive usable with any theme (it looks its
best with `theme: fruit`). Layout is automatic: everything is fitted inside the stage band in
landscape, vertical and square frames, with or without a `brand` frame. Specs live in
`colabgram/icons_pkg/spec.py`, render code in `colabgram/icons_pkg/handlers.py` (the package
is named `icons_pkg` because `colabgram/icons.py` is the line-icon set).

Colors come from the theme: `color` picks a role (`primary`, `secondary` or `accent`); labels
are letter-spaced mono caps in the theme's mono font (`JetBrains Mono` when the theme has
none). Glows are drawn only by themes with glow. Like every primitive, each one is also a
`Video` method: `v.hero("cpu", orbit=True)`, `v.tiles(["mail", "send"])`, `v.bignum("42")`,
`v.stamp("ok")`, `v.highlight("...")`.

Icons: `cpu`, `database`, `bolt`, `mail`, `inbox`, `send`, `pencil`, `check`, `user`,
`shield`, `cloud`, `sun`, `moon`, `mic`, `laptop`, `layers`, `calendar`, `server`.

## Primitives

### `hero` (primary: `icon`)

| param | default | meaning |
|---|---|---|
| `icon` | required | one of the icons above, drawn in the background color on the disc |
| `label` | none | letter-spaced caps line under the disc |
| `color` | `primary` | disc and ring color |
| `orbit` | `false` | three small glowing dots ride the ring |
| `seconds` | `3` | how long the ring turns (0.5-20) |

The disc grows from its center with a soft glow, the icon materializes on it, the dashed ring
pops around it and turns slowly (with its dots when `orbit` is on).

```yaml
theme: fruit
scenes:
  - hero: cpu
  - hero: { icon: shield, label: "Seguridad", color: accent, orbit: true, seconds: 4 }
```

### `tiles` (primary: `items`)

| param | default | meaning |
|---|---|---|
| `items` | required | 1 to 8 tiles: an icon name, or `{icon, label}` (label: at most 24 characters, one line) |
| `columns` | fits the frame | tiles per row (1-8); by default 4 in landscape, 3 in square, 2 in vertical |
| `color` | `primary` | tile stroke, tint, glow and icon color |

Each tile is a rounded square with a dark tinted fill, a colored stroke and a soft glow, its
line icon centered and its label (muted mono) below. Tiles pop in one after another.

```yaml
theme: fruit
scenes:
  - tiles: [mail, inbox, send]
  - tiles:
      items: [{ icon: cpu, label: "CPU" }, { icon: database, label: "Datos" }, { icon: cloud, label: "Nube" }]
      columns: 3
      color: secondary
```

### `bignum` (primary: `text`)

| param | default | meaning |
|---|---|---|
| `text` | required | the number or word, at most 12 characters on one line |
| `prefix` | none | dimmer lead-in before it (at most 6 characters), e.g. `v` |
| `label` | none | letter-spaced caps line underneath |
| `swoosh` | `false` | a curved underline in `accent`, drawn by the light pen, ending in an arrow |
| `color` | `primary` | text and glow color |

Huge heavy text that materializes and lights up with an outer glow; the prefix stays dimmer.

```yaml
theme: fruit
scenes:
  - bignum: "42"
  - bignum: { text: "1.0.3", prefix: "v", label: "nueva versión", swoosh: true }
```

### `stamp` (primary: `text`)

| param | default | meaning |
|---|---|---|
| `text` | required | stamp text, at most 24 characters on one line (shown in caps) |
| `angle` | `-12` | tilt in degrees (-30 to 30) |
| `color` | `accent` | border, text and glow color |

A double-bordered mono caps stamp slams in from big and transparent. It keeps the current
stage and lands over its lower right corner, or in the first free corner of the stage band when
that would cover text (shrinking if no corner is free); it always stays inside the band. With
nothing on stage it lands in the center.

```yaml
theme: fruit
scenes:
  - hero: shield
  - stamp: { text: "aprobado", angle: -10 }
```

### `highlight` (primary: `text`)

| param | default | meaning |
|---|---|---|
| `text` | required | at most 60 characters on one line (wrapped automatically) |
| `color` | `primary` | highlighter band color |

A solid rounded highlighter band sweeps in from the left, then the text materializes on it in
dark (the theme's background color) heavy italic.

```yaml
theme: fruit
scenes:
  - highlight: "Nunca deja de trabajar"
  - highlight: { text: "Siempre encendido", color: accent }
```

## Example

`examples/icons_showcase.yaml` uses every primitive with `theme: fruit` and a placeholder brand.
