# panels engine

Terminal-style panels (v0.6.0): stacked neon cards with a colored left bar and an optional
status pill, a `01 •` numbered list, a row of boxed mono chips and status pills, and a dashed
glowing call-to-action box. Every color comes from the theme roles (`primary`, `secondary`,
`accent`, with `text`, `muted` and `card`); mono texts use the theme's mono font (JetBrains
Mono when the theme has none). Layout is automatic: each panel fits the Director stage band in
landscape, vertical and square frames, with or without a `brand` frame. Glows follow the
theme's `glow` setting. Specs live in `colabgram/panels/spec.py`, render code in
`colabgram/panels/handlers.py`.

Icons are the built-in line icons: `cpu`, `database`, `bolt`, `mail`, `inbox`, `send`,
`pencil`, `check`, `user`, `shield`, `cloud`, `sun`, `moon`, `mic`, `laptop`, `layers`,
`calendar`, `server`.

## Primitives

### `cardlist` (primary: `items`)

| param | default | meaning |
|---|---|---|
| `items` | required | 1-4 cards, each a title or a mapping (see below) |
| `pulse` | `false` | at the end the cards' glow breathes (dims and comes back twice); nothing moves |

A card has `title` (required, at most 32 characters), `subtitle` (at most 40, shown in
letter-spaced mono caps), `icon` (a line icon, left), `color` (`primary`, `secondary` or
`accent`; default cycles primary, secondary, accent by position), `status` (at most 14
characters: a pill on the right) and `status_icon` (`check`, default, or `user`; needs a
`status`). A `check` pill is drawn in `secondary`, a `user` pill in `accent`. Each card has a
colored left bar, a tinted fill and a glow in its color; cards unfold one after another.

### `numbered` (primary: `items`)

| param | default | meaning |
|---|---|---|
| `items` | required | 2-6 points, at most 48 characters each |
| `colors` | `[primary, secondary, accent]` | 1-6 color roles of the numbers, cycled over the items |

Each row is a bold mono two-digit number (`01`, `02`, ...) in its color, a muted `•` and
the text.

### `chips` (primary: `items`)

| param | default | meaning |
|---|---|---|
| `items` | required | 1-6 chips, each a text or a mapping with `text`, `icon`, `color` |

`text` is required (at most 20 characters, drawn verbatim in mono). Without `icon` a chip is a
boxed mono label; with `icon` (`check` or `user`) it is a rounded status pill with that icon.
`color` (`primary`, `secondary`, `accent`) defaults to `accent` for a `user` pill and to
`secondary` otherwise. Chips have a tinted fill, pop in one after another and wrap to more rows
when they do not fit the stage width.

### `cta` (primary: `text`)

| param | default | meaning |
|---|---|---|
| `text` | required | at most 32 characters, shown in letter-spaced bold caps |
| `icon` | none | line icon left of the text |
| `color` | `secondary` | color role of the dashed border, glow and icon |

## Example

```yaml
theme: fruit
brand: { top_left: "// tu-marca", bottom_right: "tu-web.dev" }
scenes:
  - cardlist:
      items:
        - { title: "Agentes", subtitle: "multi agent", icon: cpu, status: "STABLE" }
        - { title: "Revisión humana", icon: user, color: accent, status: "NEEDS YOU", status_icon: user }
        - "Base de datos"
      pulse: true
  - numbered: ["Leer el ticket", "Escribir la prueba", "Hacer el cambio"]
  - chips: ["multi-agent", { text: "STABLE", icon: check }, { text: "NEEDS YOU", icon: user }]
  - cta: { text: "Eso es una guía", icon: shield }
```

From Python every primitive is a `Video` method:

```python
from colabgram import Video

v = Video(theme="fruit")
v.cardlist(["Agentes", {"title": "Revisión", "status": "NEEDS YOU", "status_icon": "user"}], pulse=True)
v.numbered(["Leer", "Probar", "Cambiar"], colors=["accent"])
v.chips(["multi-agent", {"text": "STABLE", "icon": "check"}])
v.cta("Eso es una guía", icon="shield")
```
