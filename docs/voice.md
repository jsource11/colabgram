# Voice-over, subtitles and social formats (v0.4)

colabgram can narrate every scene, write subtitles for the narration, render directly in
vertical or square frames for social media, and also write a GIF and a thumbnail next to the
video. Everything is a script key, so it is validated before rendering like the rest.

```yaml
voice: edge               # or piper (offline) or omnivoice (most realistic, GPU)
subtitles: burn           # srt (default) | burn
format: vertical          # landscape (default) | vertical | square
export: [gif, thumbnail]
scenes:
  - title: { text: "Derivadas" }
    say: "Hoy vemos qué es una derivada"
  - plot: { fn: "x**2" }
    say: "La pendiente cambia en cada punto"
```

Full example: [examples/social_vertical.yaml](../examples/social_vertical.yaml).

## Install the voice engines

The text-to-speech engines are an optional extra:

```bash
pip install 'colabgram[voice]'    # edge-tts and piper-tts
```

Without it, a script with `say` fails before rendering with
`voice engine 'edge' needs the 'edge-tts' package: pip install 'colabgram[voice]'`
(or the same for `piper` / `piper-tts`).

`omnivoice` is a separate extra, so edge and piper users never install PyTorch. Install a
torch build that matches your NVIDIA driver **first** (for example, with CUDA 12.4 drivers:
`pip install torch==2.6.0 torchaudio==2.6.0`), then:

```bash
pip install 'colabgram[omnivoice]'    # OmniVoice (~9 GB installed with torch)
```

Without it, a script with `voice: omnivoice` fails with
`voice engine 'omnivoice' needs the 'omnivoice' package: pip install 'colabgram[omnivoice]'`.
The first render downloads the model (~3 GB) to the Hugging Face cache (`~/.cache/huggingface`). Mixing and subtitles need `ffmpeg` and `ffprobe`;
burned subtitles need an `ffmpeg` built with libass.

## `say`: narration per scene

Any scene can carry a `say` text, spoken while that scene plays:

```yaml
scenes:
  - title: "Gradiente descendente"
    say: "Vamos a bajar una colina paso a paso"
  - equation: { tex: "x_{n+1} = x_n - \\eta f'(x_n)" }
    say: "Cada paso va en contra de la pendiente"
  - plot: { fn: "x**2", range: [-3, 3] }        # no say: this scene is silent
```

The voice is generated first, then each scene is **stretched** so it lasts at least as long as
its voice plus a short breath (0.35 s); a scene whose animation is already longer keeps its
length. Scenes without `say` are silent. An empty text fails with
`scene 1 (title): 'say' must be a non-empty text`.

In Python, call `.say()` on the scene:

```python
v = Video(voice="piper", subtitles="burn", format="vertical", export=["gif", "thumbnail"])
v.title("Derivadas").say("Hoy vemos qué es una derivada")
v.plot("x**2").say("La pendiente cambia en cada punto")
v.render("derivadas.mp4", quality="draft")
```

### `say` as a list: one phrase per step

In a primitive with steps, `say` may be a list with one phrase per step. Each step appears
when its phrase starts and the next step does not enter until that phrase ends:

```yaml
scenes:
  - bullets: [Leer, Pensar, Hacer]
    say:
      - "Primero leemos"
      - "Después pensamos"
      - "Y al final actuamos"
```

- The steps: `bullets` (one per row), `flow_steps` (one per step plus the end pill, so
  three steps need four phrases), `flow_sequence` (one per message), `flow_pipeline` (one per
  example), `graph_traversal` (one per BFS visit; DFS also counts each step back) and
  `graph_dijkstra` (one per node taken from the heap).
- In such a scene the pause after each step is the rest of its phrase: `step_hold` is ignored
  there, and the scene's `pace` does not stretch the phrases. A phrase shorter than its step
  does not hold it; the next phrase starts with the next step.
- Each phrase is its own subtitle with its own time (a phrase longer than two lines is split
  like any `say`), and each phrase's voice is mixed in at its step.
- A text `say` works exactly as before.

`colabgram check` counts the steps before rendering. A different count fails with, e.g.,
`scene 2 (bullets): 'say' has 2 phrases but the scene has 3 steps`; a list on any other
primitive fails with
`scene 1 (title): 'say' as a list needs a primitive with steps: bullets, flow_steps, flow_sequence, flow_pipeline, graph_traversal, graph_dijkstra`.

In Python: `v.bullets("Leer", "Pensar").say(["Primero leemos", "Después pensamos"])`.

## `voice`: engine and voice

| Engine | Needs | Default voice |
|---|---|---|
| `edge` | internet while rendering (Microsoft Edge online voices, best quality) | `es-MX-JorgeNeural` |
| `piper` | internet once, then offline | `es_MX-ald-medium` |
| `omnivoice` | the most realistic voice; NVIDIA GPU recommended (works on CPU, slowly); internet once for the model | `colabgram` (bundled) |

When the script has `say` but no `voice` key, `edge` is used with its default voice.

The default edge voice is `es-MX-JorgeNeural` (male, Mexico; it was `es-MX-DaliaNeural` before 0.5.0).
For a female voice use `{ engine: edge, voice: es-MX-DaliaNeural }`. Every Spanish country has a
male and a female edge voice (for example `es-AR-TomasNeural` / `es-AR-ElenaNeural`); list them all
with `edge-tts --list-voices`.

```yaml
voice: piper                                     # shorthand: engine with its default voice
# or
voice: { engine: edge, voice: es-ES-AlvaroNeural }      # any edge voice name
voice: { engine: piper, voice: es_ES-davefx-medium }    # any piper voice name
voice: { engine: piper, voice: voces/mi_voz.onnx }      # your own piper model file
voice: omnivoice                                        # the bundled `colabgram` voice
voice: { engine: omnivoice, voice: voces/mia.pt }       # your own OmniVoice voice file
```

Valid keys are `engine`, `voice`, `speed` and `pause_ms`. Edge voices look like `es-MX-DaliaNeural`; piper voices
are a name like `es_MX-ald-medium` or a path to a `.onnx` model; omnivoice voices are `colabgram`
or a path to a `.pt` voice file.

**`speed`.** How fast the voice talks, from `0.5` (half speed) to `2` (double); `1` is the
engine's normal pace and the default for `edge` and `piper`; `omnivoice` defaults to `0.95`:

```yaml
voice: { engine: edge, speed: 0.9 }     # 10% slower
voice: { engine: piper, speed: 1.2 }    # 20% faster
```

Anything else fails before rendering with
`'voice.speed' must be a number from 0.5 to 2, got 3`.

**OmniVoice.** The bundled `colabgram` voice ships with colabgram; to use another voice, give
the path of a `.pt` voice saved with OmniVoice's `VoiceClonePrompt.save` (relative to the
script's folder). Each sentence of a `say` is spoken separately and joined with `pause_ms`
milliseconds of silence (an integer from `0` to `3000`, default `450`); still one clip per
scene:

```yaml
voice: { engine: omnivoice, pause_ms: 300 }    # shorter pauses between sentences
```

Without an NVIDIA GPU, omnivoice runs on the CPU and the progress line says so:
`voz (omnivoice, CPU: lento)`. The model is loaded once per render and freed after the voice.

**Piper models.** The first time a piper voice name is used, its model is downloaded to
`~/.cache/colabgram/piper` (or `$XDG_CACHE_HOME/colabgram/piper`); later renders are fully
offline. To use another model, give its `.onnx` path (relative to the script's folder); its
`.onnx.json` config must sit next to it, otherwise the script fails with
`piper model config not found: '…/mi_voz.onnx.json' (download it next to the .onnx model)`.

Network problems also fail before anything is rendered: edge says
`edge-tts could not speak scene 1: …; check your internet connection or use voice: piper (offline)`,
and a piper download that cannot reach the internet says
`… connect to the internet once or set voice to a .onnx model path`.

Errors:

```text
unknown voice engine 'azure'; valid: edge, piper, omnivoice
edge voice 'Dalia' must look like 'es-MX-DaliaNeural'
piper voice 'mivoz' must be a name like 'es_MX-ald-medium' or a path to a .onnx model
omnivoice voice 'mivoz' must be 'colabgram' (the bundled voice) or a path to a .pt voice file
omnivoice voice file not found: 'voces/mia.pt'
'voice.pause_ms' must be an integer from 0 to 3000, got 5000
'voice.pause_ms' only applies to engine omnivoice
```

OmniVoice failures also stop before rendering: `omnivoice could not load its model: …` (the
first use needs internet; check that torch matches your NVIDIA driver),
`omnivoice could not use voice '…': …` (not a valid `.pt` voice) and
`omnivoice could not speak scene 1: …` (for example, the GPU ran out of memory).

## Voice and music

The voice is mixed with the background [music](music.md). While the voice speaks, the music
is **ducked** (pushed down under the voice) and comes back up in the pauses, so you can keep
`music:` in narrated videos without lowering its volume by hand.

## `subtitles`: .srt and burned-in

| Mode | Result |
|---|---|
| `srt` (default) | a `<video>.srt` file next to the video |
| `burn` | the same `.srt`, and the subtitles are also drawn into the video (useful for social media, where videos often play muted) |

A `.srt` is written **whenever a scene has `say`**. Each scene's text (or each phrase of a
`say` list) is shown during its voice,
split into cues of at most two lines of 42 characters (at sentence ends, then commas, then
spaces), each shown for a time proportional to its length. Burned subtitles use the theme's
text color and font, sized to the frame. With `subtitles: burn` the content is laid out above
the subtitle band, so subtitles never cover it.

`subtitles: on` fails with `unknown subtitles mode 'on'; valid: srt, burn`.

## `format`: landscape, vertical, square

| Format | Aspect | `draft` | `medium` | `high` | `4k` |
|---|---|---|---|---|---|
| `landscape` (default) | 16:9 | 854×480 | 1280×720 | 1920×1080 | 3840×2160 |
| `vertical` | 9:16 (Reels, Shorts, TikTok) | 480×854 | 720×1280 | 1080×1920 | 2160×3840 |
| `square` | 1:1 | 480×480 | 720×720 | 1080×1080 | 2160×2160 |

The video is rendered **directly in the format** and the content is re-laid out for it, so it
looks native rather than cropped or letterboxed: titles wrap to the narrow width, the stage
starts under the title, and texts, cards and equations shrink to fit. In frames taller than
wide, plots are kept about as tall as they are wide instead of stretching. A bottom band is
kept free only with `subtitles: burn`; otherwise the content uses the full height.

`format: portrait` fails with `unknown format 'portrait'; valid: landscape, vertical, square`.

## `export`: GIF and thumbnail

```yaml
export: [gif, thumbnail]
```

| Output | File | What |
|---|---|---|
| `gif` | `<video>.gif` | the **whole** video, looping, at the video's resolution and frame rate |
| `thumbnail` | `<video>.png` | one frame: the **end of the first scene** (usually the finished title) |

Both are taken from the final mp4, so the format and burned subtitles are already in them.
The GIF has no audio and can be **large**, since it keeps every frame at full size; render with
`-q draft` or `-q medium` when the GIF is what you share. `export: [mp3]` fails with
`unknown export 'mp3'; valid: gif, thumbnail`, and a single string fails with
`'export' must be a list of: gif, thumbnail`.

## CLI

```bash
colabgram render guion.yaml --format vertical       # override the script's format
colabgram render guion.yaml --gif --thumbnail       # add to the script's export list
colabgram check guion.yaml                          # validate voice, subtitles, format, export
```

`--format` takes `landscape`, `vertical` or `square`. `--gif` and `--thumbnail` add `gif` and
`thumbnail` to the script's `export`. `voice` and `subtitles` are set in the script.
