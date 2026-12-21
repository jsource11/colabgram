# Visual style (v0.3)

Six script-level keys control the look of a whole video. All of them are optional, are validated
before rendering, round-trip through `Video.to_dict()` / YAML, and combine with every theme.

```yaml
theme: cyber                 # base palette, glow and default font
font: Space Grotesk          # bundled font, overrides the theme font
palette: { accent: "#ff2bd6" }  # override single theme colors
background: { style: aurora, grain: 0.35, vignette: 0.6 }
transition: dissolve          # how each scene's content leaves
brand: { name: tu-marca, url: tu-web.dev, tag: sistemas }  # fixed header/footer
scenes: [...]
```

```python
Video(theme="cyber", font="Space Grotesk", palette={"accent": "#ff2bd6"},
      background={"style": "aurora", "grain": 0.35, "vignette": 0.6}, transition="dissolve",
      brand={"name": "tu-marca", "url": "tu-web.dev", "tag": "sistemas"})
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

Error: `unknown transition 'x'; valid: sweep, dissolve, fade, particles, dissolve_particles`.
Examples: [`examples/transitions_dissolve.yaml`](../examples/transitions_dissolve.yaml),
[`examples/transitions_fade.yaml`](../examples/transitions_fade.yaml),
[`examples/transitions_particles.yaml`](../examples/transitions_particles.yaml),
[`examples/transitions_dissolve_particles.yaml`](../examples/transitions_dissolve_particles.yaml).

## `brand`: header and footer

An optional signature frame, fixed for the whole video and in every format: a low header with
`// name` on the left and `[ tag ]` in a thin box on the right, a low footer with the name on the
left and the url on the right, each band divided from the stage by a thin full-width rule. The
title and the stage shrink to fit between the rules (burned subtitles sit above the footer rule).
Without `brand` nothing is drawn and the layout is exactly as before. Works with every theme;
the texts use the theme's mono font, or JetBrains Mono when the theme has none.

`brand: tu-marca` is shorthand for `{name: tu-marca}`.

| Key | Default | Notes |
|---|---|---|
| `name` | required | non-empty string, header (`// name`) and footer left |
| `url` | none | footer right, only when set |
| `tag` | none | header right in a `[ tag ]` box, only when set |
| `line_color` | `#3f5f5a` | hex color of both rules |
| `line_opacity` | `0.3` | 0-1, opacity of both rules |

```yaml
theme: fruit
brand: { name: tu-marca, url: tu-web.dev, tag: sistemas, line_opacity: 0.45 }
```

`to_dict()` / YAML write the name alone when only `name` is set, otherwise the mapping without
default keys. Errors: `'brand' has unknown key 'x'; valid: name, url, tag, line_color, line_opacity`,
`'brand.name' must be a non-empty string`, `'brand.line_opacity' must be a number between 0 and 1`.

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
