<p align="center">
  <a href="docs/assets/brand/colabgram-banner.gif">
    <img src="docs/assets/brand/colabgram-banner.gif" width="900" alt="ColabGram: the wordmark over an x axis where a violet curve draws itself and a green point rides it with its tangent, above a terminal typing clg render clase.yaml">
  </a>
</p>

<h1 align="center">ColabGram</h1>

<p align="center"><strong>Animated math and science explainer videos from a YAML script or a few lines of Python.</strong></p>

<p align="center">
  <img src="https://img.shields.io/badge/python-%3E%3D3.10-c08cf0?style=for-the-badge&labelColor=1A1218&logo=python&logoColor=white" alt="Python >=3.10">
  <a href="https://www.manim.community/"><img src="https://img.shields.io/badge/powered%20by-Manim%20Community-c08cf0?style=for-the-badge&labelColor=1A1218" alt="Powered by Manim Community"></a>
  <img src="https://img.shields.io/badge/version-0.8.2-c08cf0?style=for-the-badge&labelColor=1A1218" alt="Version 0.8.2">
  <img src="https://img.shields.io/badge/license-MIT-c08cf0?style=for-the-badge&labelColor=1A1218" alt="MIT license">
</p>

<p align="center">
  <a href="#quickstart">Quickstart</a> ·
  <a href="#install">Install</a> ·
  <a href="#commands">Commands</a> ·
  <a href="#primitives">Primitives</a> ·
  <a href="#themes">Themes</a> ·
  <a href="#roadmap">Roadmap</a> ·
  <a href="#contributing">Contributing</a>
</p>

Animated explainer videos from **one line per idea**, with a **signature motion language**
of its own. Built as an independent library on top of [Manim Community](https://www.manim.community/)
(used as a dependency, not a fork). The Python package and the command are `colabgram`.

## Quickstart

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

Add `say:` to any scene and ColabGram narrates it (edge-tts online, Piper fully offline, or
the most realistic OmniVoice with `pip install 'colabgram[omnivoice]'`),
stretches the scene to the voice, ducks the music under it and writes a `.srt` next to the
video. Render straight to vertical or square with the content re-laid out, burn the
subtitles in, and get a GIF and a thumbnail too: [docs/voice.md](docs/voice.md).

```yaml
voice: piper              # edge (default, online) | piper (offline) | omnivoice (GPU)
subtitles: burn           # srt (default) | burn
format: vertical          # landscape | vertical | square
export: [gif, thumbnail]
scenes:
  - title: { text: "Derivadas" }
    say: "Hoy vemos qué es una derivada"
```

## Topic library (v0.5)

Ready-made, narrated lessons (Spanish voice-over, subtitles and music) you can list, copy and
edit like any script. v0.5.1 ships 34 Math and 28 Computer Science topics, from counting to
Fourier series and from binary numbers to self-attention: [docs/library.md](docs/library.md).

```bash
clg library                          # list topics: id, category, level, title
clg library --level primary          # filter by level (-l) or category (-c)
clg library new pythagorean_theorem  # copy it to pythagorean_theorem.yaml and edit it
clg render pythagorean_theorem.yaml -q draft
```

From Python: `Video.from_topic("pythagorean_theorem")`.

## Signature style

ColabGram does not use the classic math-video vocabulary (Write, Create, flat FadeIn on black).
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

### Requirements

| Need | Why |
|---|---|
| Python **3.10 or newer** | `requires-python = ">=3.10"` |
| `ffmpeg` (with `ffprobe`) | Manim writes the video with it; ColabGram also uses it for music, voice-over, burned subtitles, GIF and thumbnail |
| Cairo, Pango and `pkg-config` (plus their dev headers) | Manim draws with Cairo and lays out text with Pango; the headers are needed when `pycairo` or `manimpango` build from source |
| LaTeX + `dvisvgm` (**optional**) | equations use LaTeX when both `latex` and `dvisvgm` are on `PATH`; otherwise ColabGram falls back to matplotlib mathtext automatically |

**Debian / Ubuntu**

```bash
sudo apt install python3-venv python3-dev build-essential pkg-config ffmpeg libcairo2-dev libpango1.0-dev
# optional, full LaTeX for equations:
sudo apt install texlive-latex-base texlive-latex-extra texlive-fonts-recommended dvisvgm
```

**macOS (Homebrew)**

```bash
brew install python ffmpeg cairo pango pkg-config
# optional, full LaTeX for equations (includes dvisvgm):
brew install --cask mactex-no-gui
```

**Windows**: the simplest path is WSL2 with the Debian / Ubuntu steps above. Natively, install
Python 3.10+ and ffmpeg (for example `winget install Gyan.FFmpeg`) and make sure `ffmpeg` is on
`PATH`; `pycairo` and `manimpango` ship Windows wheels, and LaTeX (e.g. MiKTeX) stays optional.
See the [Manim installation guide](https://docs.manim.community/en/stable/installation.html)
for details.

### ColabGram

```bash
git clone https://github.com/jsource11/colabgram.git && cd colabgram   # or your fork
python3 -m venv .venv && . .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e .            # library + `colabgram` command
pip install -e ".[voice]"   # optional: voice-over engines (edge-tts, piper-tts)
pip install -e ".[omnivoice]"   # optional: OmniVoice engine (install PyTorch for your GPU first, see docs/voice.md)
pip install -e ".[dev]"     # optional: pytest, to run the tests
```

With `voice: piper` the voice model is downloaded once, on first use, to
`~/.cache/colabgram/piper` (or `$XDG_CACHE_HOME/colabgram/piper`); after that Piper works fully
offline. `voice: edge` (the default) needs internet.

### Check it works

```bash
colabgram check examples/gradiente.yaml                                 # validate only, instant
colabgram render examples/gradiente.yaml -q draft -o out/gradiente.mp4  # first (fast, low quality) render
```

## Commands

`clg` is a short alias of `colabgram`: `clg render guion.yaml` is the same as `colabgram render guion.yaml`.

```bash
colabgram new guion.yaml                 # starter script
colabgram generate "prompt" -o guion.yaml   # an LLM writes a validated script (docs/generate.md)
colabgram check guion.yaml               # validate only, instant
colabgram render guion.yaml -q draft     # draft | medium | high | 4k
colabgram render guion.yaml -o out/video.mp4
colabgram render guion.yaml --format vertical --gif --thumbnail   # social outputs
colabgram themes                         # aurora, synth, ink, neon, cyber, candy, fruit
colabgram fonts                          # bundled OFL fonts
colabgram backgrounds                    # background styles
colabgram primitives                     # primitives and their parameters
```

While rendering, a live progress display on stderr shows a dot riding a violet ∿ wave, the
current stage (`escena 3/5 · morph`), a percentage bar (finished stages over planned ones) and
the elapsed time; finished stages are listed with ✓ and their time: voice (`voz`), each scene,
audio mix (`mezcla`), burned subtitles, GIF and thumbnail (`miniatura`), only those that run.
When stderr is not a terminal (CI, pipes) each finished stage is one plain line instead, e.g.
`✓ escena 1/5 title  3.2s  20%`. stdout still prints only `rendered <path>`.

Scripts are validated before rendering; errors name the scene, e.g.
`error: scene 2 (plot): unknown parameter 'rnge'; valid: fn, range, label, color`.

### Generate a script with an LLM

`clg generate "explica la derivada" -o guion.yaml` asks Anthropic (default), OpenAI or a local
Ollama model (`--provider`, `--model`) for a script, validates it like `colabgram check` and
saves it only when valid; on an error the model gets the exact message back, up to 3 attempts.
Keys come only from `ANTHROPIC_API_KEY` / `OPENAI_API_KEY`. Review the YAML, then
`clg render guion.yaml`. See [docs/generate.md](docs/generate.md).

## Primitives

| Primitive | Shorthand | Parameters (`*` required) |
|---|---|---|
| `title` | `- title: "Text"` | `text*`, `subtitle` |
| `text` | `- text: "..."` | `text*`, `size` (small, medium, large) |
| `bullets` | `- bullets: [a, b]` | `items*` |
| `equation` | `- equation: "E=mc^2"` | `tex*`, `highlight` (list), `caption` |
| `plot` | `- plot: "sin(x)"` | `fn*`, `range` [min, max] (within ±1e6, span ≥ 1e-6), `label` (formula in the theme's math color, in the corner farthest from the curve, or above the plot), `color` (primary, secondary, accent) |
| `shape` | `- shape: star` | `kind*` (circle, square, triangle, hexagon, star), `label`, `color` |
| `wait` | `- wait: 2` | `seconds` |
| `morph`, `counter`, `particles`, `kinetic`, `field`, `zoom` | | visual effects, see [docs/effects.md](docs/effects.md) |
| `network`, `backprop`, `conv` | | neural networks, see [docs/neural.md](docs/neural.md) |
| `headline`, `section`, `typewriter` | | titles with accent words, gradient, kicker and section labels, typed mono text, see [docs/engines/typo.md](docs/engines/typo.md) |
| `cardlist`, `numbered`, `chips`, `cta` | | glowing cards with status pills, numbered lists, chips, dashed call-to-action box, see [docs/engines/panels.md](docs/engines/panels.md) |
| `hero`, `tiles`, `bignum`, `stamp`, `highlight` | | icon in a dashed ring, icon tiles, giant glowing number, tilted stamp, highlighter band, see [docs/engines/icons.md](docs/engines/icons.md) |
| `waveform`, `orbit` | | audio waveform, orbit diagram, see [docs/engines/motionfx.md](docs/engines/motionfx.md) |
| `surface` | `- surface: "x**2 + y**2"` | `fn*` (in x and y), `x_range`, `y_range` [min, max] (default [-2, 2]), `style` (solid, wireframe), `contours` (default true), `label` (formula fixed at the top), `caption`, `color`; real 3D on a turning camera (`camera` scene key), see [docs/engines/three_d.md](docs/engines/three_d.md) |
| `descent` | `- descent: "x**2 + 2*y**2"` | `fn*` (loss in x and y), `start` [x, y] (default the far corner at 80%), `lr` (η, default 0.1), `steps` (1-60, default 20), `x_range`, `y_range`, `style` (wireframe, solid), `label`, `caption`; gradient descent on a 3D surface: ball, trail, gradient arrow, live step / loss / η chips, red when it diverges, see [docs/engines/three_d.md](docs/engines/three_d.md) |
| `solid` | `- solid: torus` | `kind*` (sphere, cube, cone, cylinder, torus), `label` (formula fixed at the top), `caption`, `color` (default primary), `style` (solid, wireframe); a basic 3D solid on a turning camera, see [docs/engines/three_d.md](docs/engines/three_d.md) |
| `curve3d` | `- curve3d: { x: "cos(3*t)", y: "sin(3*t)", z: "t/3" }` | `x*`, `y*`, `z*` (in t), `t_range` [min, max] (default [0, 2π]), `label`, `caption`, `color` (default accent), `axes` (default true); a parametric 3D curve traced by a light pen with a glowing head, see [docs/engines/three_d.md](docs/engines/three_d.md) |
| `vectors3d` | `- vectors3d: [[1, 0, 0], [0, 2, 1]]` | `vectors` (1-8: [x, y, z] or {from, to, label, color}), `field` {x, y, z} (expressions in x and y), `density` (3-5, default 4), `range` (default [-2, 2]), `label`, `caption`, `axes` (default true), `color`; 3D arrows growing one by one and/or a vector field colored by magnitude, see [docs/engines/three_d.md](docs/engines/three_d.md) |

Top-level keys: `theme` (default `aurora`), `pace` (default 1.0; 2.0 is twice as slow),
`palette`, `font`, `background` (colors, bundled fonts, background style with grain and vignette, see [docs/style.md](docs/style.md)),
`music` (original procedural presets or your own audio file, see [docs/music.md](docs/music.md)),
`voice`, `subtitles`, `format`, `export` (voice-over, subtitles and social outputs, see [docs/voice.md](docs/voice.md)),
`brand` (optional compact header/footer with up to four corner texts: `brand: {top_left: "// tu-marca", bottom_right: tu-web.dev}`, see [docs/style.md](docs/style.md#brand-header-and-footer)), `progress` (optional top progress bar),
`shorts` (`true` with `format: vertical`: bigger text, narrower margins, short look, see [docs/style.md](docs/style.md#shorts-short-layout-vertical)), `scenes`.
Any scene may also carry `say:`, the text spoken during it, `pace:` / `hold:` for its own
speed and a still pause at its end, and `step_hold:` for the pause between its steps in bullets,
flows and traversals (see [docs/style.md](docs/style.md#scene-timing-pace-hold-and-step_hold)).
`keep: true` makes a scene's content morph into the next scene's instead of leaving (between
`equation`, `shape`, `plot` and `text`; see [docs/style.md](docs/style.md#continuity-keep)).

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
| `fruit` | terminal noir: muted gold, sky, coral on near-black with a faint grid |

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
- **0.4** voice-over (edge-tts or offline Piper) with subtitles, export for social media (9:16, square, GIF, thumbnail)
- **0.5** topic library: narrated, editable topics, one category per release ([docs/library.md](docs/library.md))
  - **0.5.0** Math: engines + 34 topics
  - **0.5.1** Computer Science: 28 topics
  - **0.5.2** Physics: 5 engines + 20 2D topics (quantum superposition and Maxwell's equations move to 0.8.3)
- **0.6** terminal noir style, all opt-in per video: theme `fruit` and background `terminal`, `brand` header/footer, `progress` bar, `shorts` layout, new primitives (`typo`, `panels`, `icons`, `motionfx`)
- **0.7** `colabgram generate "prompt"`: LLM writes a validated script
- **0.8** Motion upgrades:
  - **0.8.0** continuity between scenes (`keep: true`: equation, shape, plot and text turn into the next scene) and finer timing (per-scene `pace`/`hold`, `step_hold` between steps) ([examples/continuity_showcase.yaml](examples/continuity_showcase.yaml))
  - **0.8.1** visual polish: formulas in their own `math` color per theme, a breath between scenes (slower exit, longer voice gap), plot labels clear of their curve ([examples/backprop_llm.yaml](examples/backprop_llm.yaml))
  - **0.8.2** real 3D as a separate path chosen by the script (2D videos render exactly as before): `surface`, `descent` (gradient descent with live chips), `solid`, `curve3d`, `vectors3d` and a per-scene `camera` with a slow orbit ([examples/showcase_3d.yaml](examples/showcase_3d.yaml), [docs/engines/three_d.md](docs/engines/three_d.md)) *(this release)*
  - **0.8.3** 3D Physics topics (quantum superposition, Maxwell's equations)
- **1.0** Studio: web canvas with timeline and live preview editing the same script
- **0.5.3** Chemistry, Biology and Economics (topic library, moved after 1.0)

## Contributing

1. Branch from an up-to-date `main`:

   ```bash
   git switch main && git pull
   git switch -c feat/short-description
   ```

2. Run the fast tests (contract, CLI and docs; no rendering):

   ```bash
   .venv/bin/pytest -q -m "not render"
   ```

3. Run the render tests **only** through the job runner, never with a plain `pytest -m render`.
   It runs one test at a time, waits for enough free RAM and puts each test in its own
   memory-capped systemd scope (Linux with a systemd user session):

   ```bash
   python scripts/render_jobs.py                       # every render test
   python scripts/render_jobs.py tests/test_style.py   # only one file
   ```

4. Commit with [Conventional Commits](https://www.conventionalcommits.org/)
   (`feat(cli): ...`, `fix(export): ...`, `docs(readme): ...`, `test: ...`), push the branch and
   open a pull request to `main`.

The README banner is rendered with ColabGram's own stack (Manim + ffmpeg) by
`scripts/brand_banner.py`. It is a real render, so run it alone, like the render tests:

```bash
.venv/bin/python scripts/brand_banner.py docs/assets/brand   # writes colabgram-banner.gif and .png
```

The logo is a hand-written SVG: `docs/assets/brand/colabgram-logo.svg`.

License: MIT.
