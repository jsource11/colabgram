# typo engine

Terminal-style typography (v0.6.0): a big headline with accent words, a section label and a
type-on mono line with a block cursor. Opt-in per scene, usable with any theme: colors come
from the theme roles (`primary`, `secondary`, `accent` for the highlights, `text` for the
body, `muted` for the caps subtitle), mono text uses the theme's mono font (`fruit`:
JetBrains Mono; other themes fall back to the bundled JetBrains Mono). Layout is automatic:
everything is fitted inside the stage band in landscape, vertical and square frames, with or
without a `brand` frame. Specs live in `colabgram/typo/spec.py`, render code in
`colabgram/typo/handlers.py`. Each primitive is also a `Video` method
(`v.headline(["Un agente", "que nunca para"], accent=["agente"])`).

Words in `accent` / `highlight` match whole words of the text, ignoring case and
punctuation (`Para!` matches `para`).

## `headline` (primary: `lines`)

Big heavy lines in the theme font, centered. Accent words (and the last line with
`two_tone`) are drawn in `color` and glow on glowing themes. A small mono `// kicker`
line sits above, a letter-spaced muted caps `subtitle` below. Long lines wrap. With
`gradient: true` the accent line(s) (the last line with `two_tone`, otherwise every line)
run left to right from the theme's text white to `color` instead of flat colors (the shorts
look; any format).

| param | default | meaning |
|---|---|---|
| `lines` | required | a text (one line) or a list of 1-3 lines, 60 characters each, no line breaks |
| `accent` | `[]` | words of the lines drawn in `color` |
| `kicker` | none | small mono line above, drawn as `// kicker` in `color` (40 characters) |
| `subtitle` | none | letter-spaced muted caps line under the lines (60 characters) |
| `two_tone` | `false` | last line in `color` (needs at least 2 lines) |
| `color` | `primary` | `primary`, `secondary` or `accent` |
| `gradient` | `false` | accent line(s) run from text white to `color`, left to right |

```yaml
- headline:
    lines: ["Un agente que", "nunca deja de trabajar"]
    accent: [agente]
    kicker: tu-tema
    subtitle: una dirección distinta
    two_tone: true
- headline: { lines: ["Responde en", "milisegundos"], two_tone: true, gradient: true, color: accent }
```

## `section` (primary: `label`)

A glowing dot and `// LABEL` in letter-spaced mono caps, both in `color`; the label types
in after the dot pops.

| param | default | meaning |
|---|---|---|
| `label` | required | section name, one line, 40 characters (e.g. `03 · caché`) |
| `color` | `primary` | `primary`, `secondary` or `accent` |

```yaml
- section: "01 · introducción"
- section: { label: "02 · detalles", color: accent }
```

## `typewriter` (primary: `text`)

Mono text typed character by character on a glass card, a block cursor riding after the
last character; the cursor blinks when the typing ends. Highlighted words are drawn in
`color` (and glow on glowing themes). Long lines wrap; line breaks in the text are kept.

| param | default | meaning |
|---|---|---|
| `text` | required | the text, 200 characters at most |
| `highlight` | `[]` | words of the text drawn in `color` |
| `color` | `secondary` | `primary`, `secondary` or `accent` |

```yaml
- typewriter:
    text: "Ahora con more voice capabilities y menos latencia."
    highlight: [voice, latencia]
```

## Example

`examples/typo_showcase.yaml` uses every primitive with the `fruit` theme and a compact
brand.

## Errors

Checked before rendering, e.g.:

- `scene 2 (headline): parameter 'lines' must be a text or a list of 1 to 3 lines (non-empty, one line, at most 60 characters each)`
- `scene 2 (headline): accent 'c' is not a word of the lines`
- `scene 2 (headline): 'two_tone' needs at least 2 lines`
- `scene 2 (headline): parameter 'gradient' must be true or false`
- `scene 1 (section): parameter 'label' must be a non-empty string of at most 40 characters on one line`
- `scene 3 (typewriter): parameter 'text' must be a non-empty string of at most 200 characters`
- `scene 3 (typewriter): highlight 'c' is not a word of the text`
