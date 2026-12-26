# Visual style (v0.3)

Six script-level keys control the look of a whole video. All of them are optional, are validated
before rendering, round-trip through `Video.to_dict()` / YAML, and combine with every theme.

```yaml
theme: cyber                 # base palette, glow and default font
font: Space Grotesk          # bundled font, overrides the theme font
palette: { accent: "#ff2bd6" }  # override single theme colors
background: { style: aurora, grain: 0.35, vignette: 0.6 }
transition: dissolve          # how each scene's content leaves
brand: { top_left: "// tu-marca", bottom_right: tu-web.dev }  # fixed header/footer
scenes: [...]
```

```python
Video(theme="cyber", font="Space Grotesk", palette={"accent": "#ff2bd6"},
      background={"style": "aurora", "grain": 0.35, "vignette": 0.6}, transition="dissolve",
      brand={"top_left": "// tu-marca", "bottom_right": "tu-web.dev"})
```

Full example: [`examples/style_showcase.yaml`](../examples/style_showcase.yaml).
List the options from the terminal with `colabgram themes`, `colabgram fonts` and
`colabgram backgrounds`.

## Themes

| Theme | Look | Default font |
|---|---|---|
| `aurora` | deep night, teal/violet aurora light, glowing strokes | Noto Sans (system) |
| `synth` | retro-futurist sunset: magenta, orange, electric blue | Nimbus Sans (system) |
| `ink` | editorial paper, ink strokes, vermilion accent | URW Bookman (system) |
| `neon` | night club neon: acid green, hot pink and cyan on black | Space Grotesk |
| `cyber` | cyberpunk HUD: electric cyan, signal yellow, red alerts on deep blue | JetBrains Mono |
| `candy` | bright pop: hot pink, violet and mint on a light blush background | Poppins |
| `fruit` | terminal noir: muted gold, sky and coral on near-black with a faint grid | Poppins (mono: JetBrains Mono) |

`fruit` brings its own default background, `terminal`: a script with `theme: fruit` and no
`background` gets it, and `to_dict()` / YAML omit it. An explicit `background` always wins.
Every other theme defaults to `constellation`.

## `palette`: your own colors

A mapping of color roles to hex colors (`#rgb` or `#rrggbb`, any case). Roles you leave out keep
the theme color. Valid roles:

| Role | Used for |
|---|---|
| `background` | camera background color |
| `background_light` | light behind the stage (radial light, gradient end) |
| `text` | all body text |
| `math` | formula bodies (equations, morphs, formula labels), so they stand apart from text |
| `primary` | main strokes, plots, network nodes |
| `secondary` | second series, edges, gradients |
| `accent` | highlights, spotlights, counters |
| `muted` | captions, subtitles, backdrop dots |
| `card` | glass card fill |

Errors: `'palette.primary' must be a hex color like '#ff2e93', got 'red'`,
`'palette' has unknown color role 'glow'; valid: ...`.

## `font`: bundled fonts

Six open fonts ship inside colabgram, so a video looks the same on every machine. They are
licensed under the SIL Open Font License 1.1 (license files next to each font in
`src/colabgram/fonts/`). Equations keep using LaTeX fonts.

| Font | Character |
|---|---|
| `Inter` | clean neutral sans for UI-like explanations |
| `Montserrat` | geometric sans with strong, wide titles |
| `Space Grotesk` | techy grotesk with personality |
| `JetBrains Mono` | monospace for code and HUD looks |
| `Poppins` | rounded geometric sans, friendly and bold |
| `Bebas Neue` | tall all-caps display for punchy titles |

Error: `unknown font 'Papyrus'; valid fonts: Inter, Montserrat, ...`.

## `background`: style, grain and vignette

`background: aurora` is shorthand for `{style: aurora, grain: 0, vignette: 0}`.

| Style | Look |
|---|---|
| `constellation` | radial light + slowly rotating field of linked dots (default) |
| `gradient` | static diagonal gradient with a soft glow in the primary color |
| `aurora` | soft lights in the theme colors drifting behind the stage |
| `grid` | subtle blueprint grid that slowly scrolls, over a radial light |
| `plain` | solid theme background only |
| `terminal` | faint static grid with two soft side glows (default of `fruit`; works with any theme) |

| Key | Default | Notes |
|---|---|---|
| `grain` | `0` | 0-1, film grain over the whole frame, changes every frame |
| `vignette` | `0` | 0-1, darkens the edges to focus the center |

Grain and vignette sit in front of every scene; the background style sits behind it.

## `transition`: how a scene leaves

When the next scene starts, the content on stage leaves with the script's `transition`
(one for the whole script; default `dissolve`, dropped from `to_dict()` / YAML when default):

| Transition | Look |
|---|---|
| `sweep` | a slanted band of light crosses the stage left to right; content evaporates behind it (the default before 0.5.1) |
| `dissolve` | each element drifts up a little and fades, one after another (default) |
| `fade` | the whole stage eases back to 95% and fades out together |
| `particles` | the content breaks into glowing particles that drift apart and fade |
| `dissolve_particles` | each element drifts up and fades while shedding glowing particles (dissolve + particles) |

Every exit takes 1.1 s and is followed by a 0.4 s breath of empty stage before the next scene
enters (both times the effective `pace`), so the old content is gone before the new one appears.
A `keep: true` stage skips both: it morphs straight into the next scene.

Error: `unknown transition 'x'; valid: sweep, dissolve, fade, particles, dissolve_particles`.
Examples: [`examples/transitions_dissolve.yaml`](../examples/transitions_dissolve.yaml),
[`examples/transitions_fade.yaml`](../examples/transitions_fade.yaml),
[`examples/transitions_particles.yaml`](../examples/transitions_particles.yaml),
[`examples/transitions_dissolve_particles.yaml`](../examples/transitions_dissolve_particles.yaml).

## Scene timing: `pace`, `hold` and `step_hold`

Optional keys next to a scene's primitive tune that scene alone:

```yaml
pace: 1.2                       # the whole video, as before
scenes:
  - equation: { tex: "a^2+b^2=c^2" }
    pace: 1.5                   # this scene 1.5x slower: 1.2 * 1.5
    hold: 2                     # then 2 s still (scaled by the pace: 2 * 1.8)
  - text: "Siguiente idea"      # back to pace 1.2, no hold
```

- `pace` multiplies the script's `pace` for that scene, including the exit of the previous
  scene's content, which happens as the scene starts. It must be a number > 0; `1` is the default.
- `hold` adds seconds of stillness after the scene's animations, before the next scene. It must
  be a number >= 0; `0` is the default. A voice longer than the scene still stretches it.
- `step_hold` sets the seconds of pause between the steps of a step primitive (scaled by the
  pace). Without it each primitive keeps its own pauses; `0` means no pause at all. It must be a
  number >= 0. Honored by `bullets` (between rows), `flow_steps` (the final walk),
  `flow_pipeline` (between examples), `flow_sequence` (between messages), `graph_traversal`
  (between visits) and `graph_dijkstra` (between settled nodes); other primitives ignore it.
- Video API: `v.equation("a^2+b^2=c^2").pace(1.5).hold(2)`, `v.bullets("a", "b").step_hold(1)`.

Errors fail before rendering, e.g. `scene 1 (text): 'hold' must be a number of seconds >= 0`.

## Continuity: `keep`

`keep: true` on a scene carries its content into the next scene: instead of leaving with the
`transition`, it morphs into the next scene's content (matching shapes travel, the rest fades
across), which then goes on as usual (spotlights, the plot's comet, the pauses).

```yaml
scenes:
  - equation: {tex: "a^2+b^2"}
    keep: true
  - equation: {tex: "c^2"}   # morphs from a^2+b^2
```

- It carries over only between `equation`, `shape`, `plot` and `text`, both the kept scene and
  the next one. Any other pair, a `title` next (it changes the layout) or a last scene uses the
  normal `transition`; `transition` still governs every scene that is not carried over.
- It must be `true` or `false`; `false` is the default. Error:
  `scene 1 (equation): 'keep' must be true or false`.
- `colabgram check` prints one warning per `keep` that cannot carry over and still passes:

  ```text
  warning: scene 2 (bullets): 'keep' carries only equation, shape, plot and text into the next one; scene 3 (text) starts fresh
  warning: scene 3 (text): 'keep' has no next scene
  ```

- Video API: `v.equation("a^2+b^2").keep()`, `v.equation("c^2")`; `.keep(False)` removes it.

## `brand`: header and footer

An optional signature frame, fixed for the whole video and in every format: up to four short
texts, one per corner, each optional and independent (at least one). They are drawn verbatim
(write `// ` yourself if you want it); `top_right` sits inside a thin box. A thin full-width
rule divides each band from the stage. The header band (texts + rule) is drawn and its space
reserved only when a top position is set, the footer band only when a bottom one is, so the
stage keeps the space of an absent band. The title and the stage fit between the rules (burned
subtitles sit above the footer rule). Without `brand` nothing is drawn and the layout is exactly
as before. Works with every theme; the texts use the theme's mono font, or JetBrains Mono when the
theme has none.

`brand: "// tu-marca"` is shorthand for `{top_left: "// tu-marca"}`.

| Key | Default | Notes |
|---|---|---|
| `top_left` | none | non-empty string, header left |
| `top_right` | none | non-empty string, header right inside a thin box |
| `bottom_left` | none | non-empty string, footer left |
| `bottom_right` | none | non-empty string, footer right |
| `size` | `compact` | `compact`: low bands (rule ~4% of the height from the edge in landscape, ~2.3% in vertical) and small text; `normal`: taller bands and larger text |
| `line_color` | `#3f5f5a` | hex color of both rules |
| `line_opacity` | `0.3` | 0-1, opacity of both rules |

```yaml
theme: fruit
brand: { top_left: "// tu-marca", top_right: sistemas, bottom_left: tu-marca, bottom_right: tu-web.dev }
# one text up left and one down right only:
# brand: { top_left: "// tu-marca", bottom_right: tu-web.dev, size: normal }
```

`to_dict()` / YAML write the text alone when only `top_left` is set and `size`/`line_*` are
default, otherwise the mapping without unset or default keys. Errors:
`'brand' has unknown key 'x'; valid: top_left, top_right, bottom_left, bottom_right, size, line_color, line_opacity`,
`'brand' needs at least one of: top_left, top_right, bottom_left, bottom_right`,
`'brand.top_left' must be a non-empty string`, `unknown brand size 'x'; valid: compact, normal`,
`'brand.line_opacity' must be a number between 0 and 1`.

## `progress`: top progress bar

An optional thin full-width bar on the very top edge of the frame that fills as the video plays
(scene by scene: while scene k of n plays it glides toward k/n, and it is full at the end). It is
drawn once, never leaves with a scene, and sits above the header band when a `brand` is set. It
takes no stage space: the title, the stage and the brand frame are exactly where they are
without it. Without `progress` (or with `progress: false`) nothing is drawn. Works with every
theme and format.

`progress: true` uses a left-to-right gradient from the theme's `secondary` to its `primary`;
a mapping sets either end:

| Key | Default | Notes |
|---|---|---|
| `color_from` | theme `secondary` | hex color at the left end |
| `color_to` | theme `primary` | hex color at the right end |

```yaml
theme: fruit
progress: { color_from: "#8b7cf6", color_to: "#67d4e8" }  # or: progress: true
scenes:
  - title: Hola
```

`to_dict()` / YAML write `true` when both colors are the theme's, otherwise the mapping with the
set keys, and omit `progress` when it is absent. Errors:
`'progress' must be true or a mapping with: color_from, color_to`,
`'progress' has unknown key 'x'; valid: color_from, color_to`,
`'progress.color_from' must be a hex color like '#ff2e93', got 'red'`.

## `shorts`: short layout (vertical)

`shorts: true` gives a `vertical` video the short look: the title, body text, bullets,
captions and the engine labels drawn through the Director's text helper are 1.3x bigger
(`SHORTS_TEXT_SCALE`, wrapping sooner so lines still fit), the side margins are narrower (the
stage is the frame width minus 1.0 instead of minus 1.6) and the title sits a bit lower, with
more air above it. Everything stays inside the stage band and the `brand` bands. It only
means something with `format: vertical`; without `shorts` (or with `shorts: false`) every
size and position is exactly as before. Pairs well with the `typo` headline `gradient`
(see [engines/typo.md](engines/typo.md)).

```yaml
format: vertical
shorts: true
theme: fruit
scenes:
  - title: Hola
```

`Video(format="vertical", shorts=True)`; `to_dict()` / YAML write `shorts: true` after
`progress` and omit it when false. Errors (also when `colabgram render --format landscape` or
`--format square` overrides the format of a shorts script; exit code 1, nothing rendered):
`'shorts' must be true or false`, `'shorts' needs format: vertical`.
Full example: [`examples/shorts_showcase.yaml`](../examples/shorts_showcase.yaml).

## Rendering without saturating RAM

Renders are memory-hungry (up to ~2.7 GB per effects render). Close heavy apps and render one
video at a time. `scripts/render_jobs.py` runs the render tests one process at a time: before each
test it waits until enough RAM is free, and it kills a test whose run drops free RAM below a floor.
Each test runs in its own `systemd-run --user --scope` capped at `--max-mb` (default 4000, no swap),
so a runaway render is killed alone instead of taking down the terminal or agent that launched it
(those often run under their own, lower memory limit). The runner refuses to start (exit 2) when
no systemd user scope is available.

```bash
python scripts/render_jobs.py                          # every render test
python scripts/render_jobs.py tests/test_style.py -k aurora
python scripts/render_jobs.py --min-start-mb 5000 --floor-mb 1500 --keep-going
```

Each test prints `[n/N] PASS|FAIL|ABORTED <id> <time> free=<MB> lowest=<MB>`, then a `summary:`
line; `OOM` marks a test whose scope (pytest or a child such as ffmpeg) exceeded `--max-mb`. Exit codes: 0 all passed, 1 a test failed,
2 bad arguments, no test collected or no systemd scope, 3 stopped for low RAM or OOM.
