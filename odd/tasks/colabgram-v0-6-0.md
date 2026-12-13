# colabgram v0.6.0 — neon terminal style, brand frame, new animations, shorts layout

Status: PLANNED, not started. Starts on a new branch after the v0.5.x releases are closed.
Inspiration (style only, never its identity): https://www.youtube.com/@thekernelcast/videos and /shorts.

## Specs

- S1 Request (user, verbatim): "podemos incluir esa combinación a nustra base de colores y animaciones como tambien tipo un footer inferior dividido por una linea pero con poca altura para dejar una firma o marca de mi web y para short [...] algo similar lo adapta".
- S2 Activation (user choice, verbatim label): "Opcional por video" — theme and brand are chosen in the script YAML; videos that do not choose them render exactly as before (no re-render of existing work).
- S3 Scope of the first version (user choice, verbatim labels): "Tema negro neón", "Marco de marca", "Animaciones nuevas", "Diseño de shorts".
- S4 Brand text (user, verbatim label): "Te lo paso después" — samples use placeholder text until the user gives the name/web.
- S5 Timing (user, verbatim): "despues de cerrar el v0.5.x es decir para la version 6.0 y reorganizamos nuestras versiones faltantes anotalo en la planificacion".

## Observed style (from 4 video and 2 short thumbnails, 2026-12-13)

- Near-black background with a faint grid and one or two soft color glows at the sides.
- Short neon palette on black: sky blue, orange, lime green, violet; white body text; one accent word colored inside titles.
- Two typefaces: heavy sans for headlines; monospace for chrome, numbered lists (`01 •`) and boxed chips (`multi-agent`).
- Terminal chrome: header `// brand` left, `[ tag ]` right, thin rule; footer thin rule, brand left, web right, small mono, very low height; optional corner brackets.
- Neon-glow rounded cards, line icons, arrows with dots.
- Shorts: same chrome, section label `03 · TITLE`, big icon inside a dashed ring, white-to-green gradient headline, tilted stamp badge.
- Tool: likely browser-based (Remotion or Motion Canvas), inferred from web fonts, Apple emoji and CSS-like glows; not confirmed. Decision proposed: stay on Manim (engines, math, narration already built); every piece above is doable with Manim (custom fonts, set_color_by_gradient, existing glow, SVGMobject icons such as Lucide).

## Tasks (proposed)

- T1 [S2, S3] Still samples first: last-frame stills of one topic in landscape, vertical and square with the theme and frame; the user picks before coding.
- T2 [S2, S3] Theme `neon` (name to confirm): background, palette, fonts (check licenses), glows.
- T3 [S1, S2, S4] Brand frame: optional `brand:` block (name, url, tag) drawn by the Director as fixed header/footer; the stage band shrinks; all three formats tested (shared layout code: Risk item 3).
- T4 [S1, S3] New style animations as reusable effects: type-on mono text with cursor, pulsing neon cards, accent word in titles, numbered lists and chips, icon in a rotating dashed ring, tilted stamp.
- T5 [S1, S3] Shorts layout (vertical): section label, hero icon, larger type, gradient headline.
- T6 Tests, docs, sample renders through the render-jobs skill, visual review.

## Roadmap reorganization (proposal, to confirm with the user)

Before (v0.5.0 S2 and L28): 0.5.0 Math, 0.5.1 CS, 0.5.2 Physics, 0.5.3 Chemistry+Biology+Economics, generate in 0.6, Studio in 1.0, "Motion upgrades" (3D, carry-over transitions, fine timing) unscheduled.

Proposed:
- 0.5.1 Computer Science (closing now)
- 0.5.2 Physics (2D topics; 3D ones wait for 0.8)
- 0.5.3 Chemistry + Biology + Economics
- 0.6.0 Neon terminal style, brand frame, new animations, shorts layout (this document)
- 0.7.0 generate (moved from 0.6)
- 0.8.0 Motion upgrades: 3D engine `space` after a one-topic spike measuring render time and RAM (surfaces, vectors, gradient descent on a loss surface, tensors), carry-over transitions, fine timing; then the 3D Physics topics
- 1.0 Studio

## Log

- L1 (user, verbatim): "mientras termino te traigo un reto mira este canal de youtube y los videos son asombroso muy similar a lo que estamos generando, pero tienen una combinacion de colores genial con el fondo negro y animaciones https://www.youtube.com/@thekernelcast/videos podemos incluir esa combinación a nustra base de colores y animaciones como tambien tipo un footer inferior dividido por una linea pero con poca altura para dejar una firma o marca de mi web y para short https://www.youtube.com/@thekernelcast/shorts algo similar lo adapta con qué herramienta crees que lo haga, veamos una planificacion para incluirlo y tener algo bien novedoso a lo que ya tenermos"
- L2 earlier question (user, verbatim): "consulta si se añaden tambien animaciones en 3D, para que tipos de temas seria bueno incluir y se podría manejar por separado o es que va afectar toda la lógica ya hecha y es recomendable aplicarlo desde ahora ya que demoraria mucho tiempo en procesar todo?" — answered: separate engine, opt-in 3D scene only for videos that use it, spike first; scheduled in 0.8.0 above.
- L3 decisions: S2-S5 above.
