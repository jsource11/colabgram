# colabgram

Animated explainer videos from **one line per idea**, with a **signature motion language**
of its own. Built as an independent library on top of [Manim Community](https://www.manim.community/)
(used as a dependency, not a fork).

```python
from colabgram import Video

v = Video(theme="aurora")
v.title("¿Qué es una red neuronal?")
v.equation(r"y = \sigma(Wx + b)").highlight("W")
v.render("intro.mp4")
```

```yaml
# guion.yaml  ->  colabgram render guion.yaml
theme: synth
scenes:
  - title: "Gradiente descendente"
  - plot: { fn: "x**2", range: [-3, 3] }
```

## Voice-over and social formats

Add `say:` to any scene and colabgram narrates it (edge-tts online, or Piper fully offline),
stretches the scene to the voice, ducks the music under it and writes a `.srt` next to the
video. Render straight to vertical or square with the content re-laid out, burn the
subtitles in, and get a GIF and a thumbnail too: [docs/voice.md](docs/voice.md).

```yaml
voice: piper              # edge (default, online) | piper (offline)
subtitles: burn           # srt (default) | burn
format: vertical          # landscape | vertical | square
export: [gif, thumbnail]
scenes:
  - title: { text: "Derivadas" }
    say: "Hoy vemos qué es una derivada"
```

## Signature style

colabgram does not use the classic math-video vocabulary (Write, Create, flat FadeIn on black).
Every primitive uses the same motion language (`colabgram/style.py`):

| Effect | What it does |
|---|---|
| **materialize** | parts converge from a scattered cloud and snap into place |
| **light pen** | a glowing tip draws strokes, then a halo lights up |
| **glass cards** | text and math sit on translucent cards that unfold from a line of light |
| **dissolve** | outgoing content drifts upward and evaporates |
| **constellation** | living background of slowly rotating, linked dots over radial light |
| **spotlight** | a breathing rounded halo marks highlighted parts of an equation |
| **comet** | a glowing dot runs along every plotted curve |
| **snap** | back-out easing with a small overshoot, used everywhere |

Layout is automatic: the title is pinned at the top, content fills the stage and replaces
the previous content. You never pass coordinates. Pauses scale with the amount of text so
viewers have time to read.

## Install

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pip install -e ".[voice]"   # optional: voice-over engines (edge-tts, piper-tts)
```

System requirements: `ffmpeg`, Cairo and Pango (see the Manim install guide).
LaTeX is **optional**: with `latex` + `dvisvgm` installed equations use LaTeX; otherwise
colabgram falls back to matplotlib mathtext automatically. For full LaTeX on Debian/Ubuntu:

```bash
sudo apt install texlive-latex-base texlive-latex-extra texlive-fonts-recommended dvisvgm
```

## Commands

```bash
colabgram new guion.yaml                 # starter script
colabgram check guion.yaml               # validate only, instant
colabgram render guion.yaml -q draft     # draft | medium | high | 4k
colabgram render guion.yaml -o out/video.mp4
colabgram render guion.yaml --format vertical --gif --thumbnail   # social outputs
colabgram themes                         # aurora, synth, ink, neon, cyber, candy
colabgram fonts                          # bundled OFL fonts
colabgram backgrounds                    # background styles
colabgram primitives                     # primitives and their parameters
```

Scripts are validated before rendering; errors name the scene, e.g.
`error: scene 2 (plot): unknown parameter 'rnge'; valid: fn, range, label, color`.

## Primitives

| Primitive | Shorthand | Parameters (`*` required) |
|---|---|---|
| `title` | `- title: "Text"` | `text*`, `subtitle` |
| `text` | `- text: "..."` | `text*`, `size` (small, medium, large) |
| `bullets` | `- bullets: [a, b]` | `items*` |
| `equation` | `- equation: "E=mc^2"` | `tex*`, `highlight` (list), `caption` |
| `plot` | `- plot: "sin(x)"` | `fn*`, `range` [min, max] (within ±1e6, span ≥ 1e-6), `label`, `color` (primary, secondary, accent) |
| `shape` | `- shape: star` | `kind*` (circle, square, triangle, hexagon, star), `label`, `color` |
| `wait` | `- wait: 2` | `seconds` |
| `morph`, `counter`, `particles`, `kinetic`, `field`, `zoom` | | visual effects, see [docs/effects.md](docs/effects.md) |
| `network`, `backprop`, `conv` | | neural networks, see [docs/neural.md](docs/neural.md) |

Top-level keys: `theme` (default `aurora`), `pace` (default 1.0; 2.0 is twice as slow),
`palette`, `font`, `background` (colors, bundled fonts, background style with grain and vignette, see [docs/style.md](docs/style.md)),
`music` (original procedural presets or your own audio file, see [docs/music.md](docs/music.md)),
`voice`, `subtitles`, `format`, `export` (voice-over, subtitles and social outputs, see [docs/voice.md](docs/voice.md)), `scenes`.
Any scene may also carry `say:`, the text spoken during it.

Plot expressions are evaluated safely (whitelisted math only, max 400 chars, 40 nesting levels and |y| ≤ 1e12: `x`, numbers, `+ - * / ** %`,
`sin cos tan exp log sqrt abs ...`, `pi e tau`). Scripts can therefore come from untrusted
sources such as AI generators. `colabgram check` also samples the function over its range, so
expressions undefined inside the range (e.g. `log(x)` on `[-3, 3]`) fail before rendering.

## Themes

| Theme | Look |
|---|---|
| `aurora` | deep night, teal/violet aurora light, glowing strokes |
| `synth` | retro-futurist sunset: magenta, orange, electric blue |
| `ink` | editorial paper, ink strokes, vermilion accent |
| `neon` | night club neon: acid green, hot pink, cyan on black |
| `cyber` | cyberpunk HUD: cyan, signal yellow, red alerts on deep blue |
| `candy` | bright pop: hot pink, violet, mint on light blush |

Override any color with `palette`, pick a bundled font and a background: [docs/style.md](docs/style.md).

## Architecture

```
Video (Python API) ─┐
YAML / CLI ─────────┼─► script contract (primitives.py, script.py) ─► Director ─► Manim ─► mp4
AI / Studio (next) ─┘          validated dict, no manim import          style.py motion language
```

The script dict is the single contract: `Video.to_dict()` / `Video.from_dict()` round-trip
losslessly, which is what the future AI generator and canvas Studio will read and write.

## Roadmap

- **0.1** core: API, themes, YAML, CLI, signature motion
- **0.2** visual effects, original background music, neural networks
- **0.3** visual style: bright themes, own palette, bundled fonts, backgrounds, grain, vignette
- **0.4** voice-over (edge-tts or offline Piper) with subtitles, export for social media (9:16, square, GIF, thumbnail) *(this release)*
- **0.5** topic library: ready-made scenes (Fourier, DNA helix, physics, CS algorithms)
- **0.6** `colabgram generate "prompt"`: LLM writes a validated script
- **1.0** Studio: web canvas with timeline and live preview editing the same script

## Development

```bash
pytest -m "not render"   # fast contract + CLI tests
python scripts/render_jobs.py   # real renders, one process at a time behind a RAM guard (slow)
```

License: MIT.
