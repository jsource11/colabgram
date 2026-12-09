# colabgram v0.2 — effects, music, neural networks

Builds on v0.1 (odd/tasks/colabgram-v0-1.md). Three independent units plug into the extension
point: `colabgram/<pkg>/spec.py` (manim-free Primitive specs, auto-registered in primitives.py) and
`colabgram/<pkg>/handlers.py` (`@handler("name")` render functions receiving the Director).
Any registered primitive is automatically a Video method (`v.network([3, 5, 2])`) and a YAML scene.

## Specs

- S1 Visual effects: "implementar unos efectos visuales geniales, animación moderna, mejor a lo que hace en esta web https://animg.app/es/library". AnimG (evidence L2) generates generic default-Manim-look scenes by prompt; colabgram must look clearly more modern and keep its own signature motion (v0.1 S10). New fx primitives, each validated and themed: `morph` (one equation/text morphs into another), `counter` (animated number), `particles` (particle swarm that assembles into a word, then bursts), `kinetic` (kinetic typography: words fly in one by one with emphasis), `field` (flowing vector-field streamlines), `zoom` (push-in/out on the current stage). Plus an upgraded default transition between stage contents (light-sweep), keeping all v0.1 primitives working.
- S2 Music: "que poner musica de fondo tipo 3Blue1Brown". Decision: "Generador original + archivo propio". 3Blue1Brown music is copyrighted (Vincent Rubinetti): never copy or bundle it. colabgram synthesizes ORIGINAL calm/contemplative background music procedurally (numpy, no samples), deterministic per seed, with presets; or mixes a user-provided audio file. Fades in/out, volume control, trimmed/looped to the video length, muxed into the mp4.
- S3 Neural networks: "Efectos + música + redes neuronales". Rewrite ManimML ideas (MIT) natively in colabgram style: `network` (layers like [3, 5, 2], neurons as glowing nodes, edges as light), forward pass (signal pulses travel layer to layer), `backprop` (gradient flow in reverse, edges recolored by gradient magnitude), `conv` (kernel slides over an input grid producing a feature map).
- S4 Contract: every new primitive and option is validated before rendering with errors naming the scene ("scene N (<type>): ..."), round-trips through to_dict/from_dict/YAML, appears in `colabgram primitives`, and works in all three themes (aurora, synth, ink).
- S5 Docs and tests: each unit ships tests (fast contract tests + at least one `render`-marked real render) and a doc page under docs/; README links them.

## Tasks

- T0 [S4] extension point (handlers registry, spec auto-registration, generic Video.add/__getattr__) — inline — done 0ffb571
- T1 [S1,S4,S5] fx package + director/style upgrades — worker (fx) — done 40b3be4
- T2 [S2,S4,S5] music: synthesis + file mixing + script/API/CLI — worker (music) — done c4309bf
- T3 [S3,S4,S5] neural package — worker (neural) — done 70d793a
- T4 [S5] README, example showcase video, integration render in 3 themes — inline — done ac86561 (+ this doc)

## Log

- L1 (user request, verbatim): "ya esta subido, continuemos con la v0.2 que implementar unos efectos visuales geniales, animación moderna, mejor a lo que hace en esta web https://animg.app/es/library y que poner musica de fondo tipo 3Blue1Brown, vamos con esta nueva versión"
- L2 evidence: animg.app/es/library = prompt-to-Manim generator with a topic library (Computer Science 28, Math 34, Biology 7, Chemistry 8, Economics 6, Physics 22; e.g. "Backpropagation — Gradient Flow", "Serie de Fourier — Onda cuadrada", "DNA Double Helix"); no music/audio mentioned; default Manim look.
- L3 decisions: Alcance v0.2 = "Efectos + música + redes neuronales"; Música = "Generador original + archivo propio".
- L4 v0.1 published: origin/main = 0e6f42b.
- L5 session resumed after close ("continuemos con los pasos pendientes se cerro la sesion"): T0 committed in 0ffb571; T1-T3 code+tests found uncommitted; fast suite 230 pass / 1 fail (missing examples/fx_showcase.yaml and docs/effects.md). Added fx showcase example, docs/effects.md, docs/music.md, docs/neural.md and README links -> 231 passed, 11 render deselected.
- L6 checks: fast suite 231 passed; render suite 11 passed (all fx/neural/music renders in aurora, synth, ink, 108s). Slice boundary: v0.2 = 0ffb571..HEAD (~3.2k authored lines in 5 commits, one per unit); delivery shape (single PR vs chained PRs) is the user's decision.
