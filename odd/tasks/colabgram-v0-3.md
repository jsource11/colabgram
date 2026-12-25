# colabgram v0.3 — visual style: backgrounds, fonts, bright colors

Builds on v0.2 (odd/tasks/colabgram-v0-2.md, merged in main 40c5318). Roadmap agreed with the user:
v0.3 = visual style (this doc), v0.4 = voice-over + subtitles + social export, v0.5 = topic library.
Every new script key is validated before rendering, round-trips through to_dict/from_dict/YAML and works in every theme.

## Specs

- S1 Backgrounds: pending from v0.2 review ("luego vemos sobre el fondo"); accepted proposal "Fondos y estilo visual — fondos animados/degradados, grano, viñeta, más temas". A script-level background style (static gradient, animated gradient/aurora light, subtle grid) plus film grain and vignette options, themed, with the current radial light kept as default.
- S2 Fonts: "añadir adicional los estilos para letras". Decision: "Incluir fuentes libres (OFL)" — "Empaquetar 4-6 fuentes Google con licencia OFL (ej. Inter, Montserrat, Space Grotesk, JetBrains Mono) para que se vea igual en cualquier PC". Bundled with their OFL license files; selectable per script; each theme keeps a default.
- S3 Bright colors: "colores brillantes". Decision: "Temas nuevos + paleta propia" — "Temas neón y además poder definir tus propios colores en el script". New saturated themes (e.g. neon, cyber, candy) plus a script-level palette override of theme colors, validated as hex colors.
- S4 Contract: unknown keys/values fail before rendering with messages listing valid values; new keys round-trip through to_dict/from_dict/YAML; Video API and CLI expose them; `colabgram themes` (or equivalent listing) shows new themes/fonts/backgrounds.
- S6 Render runner (L5): "crea un skill donde se ejecute por jobs validando el estado actual de la ram y lanzarlo uno a uno". `scripts/render_jobs.py` runs each render test in its own process, waits for free RAM before each, kills a test below a RAM floor; skill `.agents/skills/render-jobs` makes agents launch it as one background job, never all-in-one.
- S5 Tests and docs: fast contract tests per rule + `render`-marked real renders; render checks run one test per process, sequentially, with a RAM guard (user constraint L2). Doc page docs/style.md, README links it, example script.

## Tasks

- T1 [S3,S4,S5] bright themes + script `palette` override — inline — done (this commit)
- T2 [S2,S4,S5] bundled OFL fonts + script `font` — inline — done (this commit)
- T3 [S1,S4,S5] background styles + grain + vignette — inline — done (this commit)
- T4 [S5,S6] docs/style.md, README, example, scripts/render_jobs.py + render-jobs skill, one-by-one render checks (25 passed, lowest free RAM 6.6 GB) — inline — done (this commit)

## Log

- L1 (user request, verbatim): "vamos por todo lo que indicas paso a paso ya esta fusionado en main esta version, añadir adicional los estilos para letras y colores brillantes" (in reply to the proposal: Fondos y estilo visual / Biblioteca de temas (tipo [reference library]) / Voz en off + subtítulos / Exportar para redes).
- L2 user constraint (verbatim): "cuando hagas el test no satures mucho y mandalo por partes" — gentle-shell was OOM-killed during renders (Chrome 7G peak). One-by-one render runs peak at ~2.7 GB.
- L3 decisions (verbatim): Voz TTS = "Ambos, elegible por script" (v0.4); Tipografías = "Incluir fuentes libres (OFL)"; Colores = "Temas nuevos + paleta propia"; Entrega = "Una versión por parte".
- L4 Engram memory tools unavailable this session: no mirror; this file is the only tracker.
- L5 user request (verbatim, new session): "continuar donde te quedaste ya que la otra sesion se cerro y para las pruebas de rednder a futuro no aplique todo en uno ya que me afectas la memoria crea un skill donde se ejecute por jobs validando el estado actual de la ram y lanzarlo uno a uno"
- L6 review-f6db760aafb68213 approved T4; follow-up fixes: kill the running render on SIGTERM/Ctrl-C, nothing collected = exit 2, a RAM stop before launch counts as not run (not aborted).
