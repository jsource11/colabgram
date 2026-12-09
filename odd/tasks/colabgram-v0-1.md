# colabgram v0.1 — core

New Python library layered on Manim Community (dependency, not fork). v0.1 delivers the
core: fluent `Video` API, themes, YAML script, CLI. ML module, AI generation and Studio are later versions.

## Specs

- S1 Base: layer on top of ManimCE as a pip dependency ("Capa sobre ManimCE (recomendado)"); ManimML ideas get rewritten in a later version.
- S2 Name: the library is called "colabgram".
- S3 Scope v0.1: "Núcleo: API + temas + YAML + CLI".
- S4 Simple commands: a video is built with one call per idea, e.g.
  ```python
  from colabgram import Video
  v = Video(theme="aurora")
  v.title("¿Qué es una red neuronal?")
  v.equation(r"y = \sigma(Wx + b)").highlight("W")
  v.render("intro.mp4")
  ```
- S5 Themes: global visual style (palette, fonts, background, glow), at least 3 built-in themes, selectable by name; unknown theme is a clear error listing valid names. No theme imitates the 3Blue1Brown look (see S10).
- S6 YAML script: the same video can be described declaratively and rendered with `colabgram render guion.yaml`, e.g.
  ```yaml
  theme: synth
  scenes:
    - title: "Gradiente descendente"
    - plot: { fn: "x**2", range: [-3, 3] }
  ```
  Invalid scripts fail with a message naming the scene index and problem, before rendering.
- S7 Equations: use LaTeX when available; otherwise fall back automatically to matplotlib mathtext (LaTeX not installable in this environment: "Sí, texlive mínimo (sudo apt)" was chosen but sudo is blocked).
- S8 Auto layout: the user never passes coordinates; title stays on top, content replaces previous content on stage.
- S10 Own style: "generar un versión nueva y novedosa que tenga un estilo propio de animaciones que distinga de los estilos actuales y de 3Blue1Brown". colabgram ships a signature motion language used by default by every primitive: elements *materialize* (scatter-to-form with overshoot) instead of Write/Create; strokes are traced by a glowing *light pen* tip; content sits on translucent *glass cards*; exits *dissolve* upward; background is a living *constellation* of drifting dots over a radial light; titles are tracked caps with an animated accent bar; custom snap easing.
- S11 Own repository: "hacer este un nuevo repositorio propio y distinto" — an independent git repo, ManimCE only as a pip dependency, no fork.
- S9 Future-proofing for Studio: the script (dict/YAML) is the single contract between API, CLI, future AI generator and future canvas Studio (`Video.to_dict()` / `Video.from_dict()` round-trip).

## Tasks

- T1 [S1,S2] package skeleton, pyproject, venv, README — inline — done 2cdaa0f, 37fe51d
- T2 [S5,S8] themes + stage/layout + effects (glow, gradient bg) — inline — done 2cdaa0f, d0c713d
- T3 [S4,S7,S9] Video fluent API, primitives, equation fallback, render — inline — done 2cdaa0f, d0c713d
- T4 [S6,S9] YAML loader/validator + CLI (render, check, themes, primitives, new) — inline — done 2cdaa0f, 37fe51d
- T2b [S10] signature motion language (style.py) used by all primitives — inline — done d0c713d
- T5 [S3] tests + example videos rendered + docs — inline

## Log

- L1 (user request, verbatim): "usando la libreria de python y el repositorio de manim y manin ml para crear videos animados,deseo crear una nueva libreria más actualizada integrando ambos proyectos y asi generar algo nuevo, novedoso y sencillo usando comandos simples para crear animaciones, efectos, dibujos, y tener un video con animaciones tipo generados con inteligecia artificial mucho mejor que el estilo como lo realiza el canal de youtube 3Blue1Brown, brindame una propuesta donde superemos el actual proyecto que esta descontinuado y comencemos con la primera versión, a futuro quiero integrarlo un studio tipo canvas que me permita generar el video con estilo visual"
- L2 decisions: Base = "Capa sobre ManimCE (recomendado)"; Nombre = "colabgram"; Alcance v0.1 = "Núcleo: API + temas + YAML + CLI"; LaTeX = "Sí, texlive mínimo (sudo apt)".
- L3 evidence: `sudo -n` fails ("no new privileges" flag) → user must install texlive; fallback implemented (S7). No Engram memory tools available in this session → no mirror.
- L4 (user correction, verbatim): "que generar un versión nueva y novedosa que tenga un estilo propio de animaciones que distinga de los estilos actuales y de 3Blue1Brown, que hacer este un nuevo repositorio propio y distinto" → S5 rewritten, S10/S11 added, 'classic' theme removed, T2b added. Themes are now aurora/synth/ink, so the S4/S6 examples use those names.
- L5 evidence: the first draft render showed text dissolving before it could be read, dim axes and small equations; fixed with reading_time-based holds, brighter axes and larger equations. The render test found a `kind` keyword collision in Video.shape; fixed after RED->GREEN with test_every_api_method_builds_its_scene.
- L6 evidence: render frames showed axis lines missing; cause: LaggedStart's fresh Group made Scene.add restructure families, dropping parents with own strokes; fix group=mob + regression test. 40/40 tests pass.
- L7 evidence: safe_math hung on '9**9**9**9' (RED: pytest killed by timeout); constants now evaluated as float -> OverflowError fast. 41/41 tests pass.
- L8 evidence: independent verify (Risk: item 2) found floor/ceil int-pow hang, uncaught RecursionError/MemoryError, unchecked arity, render-time-only domain errors; fixed (float results, arity, length/depth caps, domain sampled at validation) RED->GREEN with tests/test_safe_math_guard.py. 65/65 tests pass.
- L9 evidence: re-verify found blocker D (x**0.5 on negative x -> complex -> TypeError traceback) plus advisories (tiny y span hang, degenerate ranges, render-time-only domain errors). Fixed: complex results are undefined, ranges bounded (±1e6, span ≥ 1e-6), tiny y spans get a unit window, the graph is drawn from validated samples. RED->GREEN, 76/76 tests pass.
- L10 evidence: final re-verify: S6 met, S9 met; advisory huge |y| (1e17, exp(40), 1e308*sin(x)) passed check and crashed render (pre-existing). Fixed: |y| > 1e12 rejected at validation. RED->GREEN, 80/80 tests pass.
