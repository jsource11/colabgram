# colabgram v0.6.0 — neon terminal style, brand frame, new animations, shorts layout

Status: IN PROGRESS on branch feat/colabgram-v0.6.0-neon (0.5.3 moved to the end, L4). Brand text: placeholder (L5).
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
- T2 [S2, S3] Theme `fruit` (name L8; `neon` already exists, L6): background, palette, fonts (check licenses), glows. Design (from the approved stills L7-L13, prototype media/v060-samples/samples.py):
  - `Theme` gains two optional fields, defaults keep every existing theme identical: `mono_font: str = ""` (chrome/mono font for brand frame and effects; fruit: "JetBrains Mono") and `default_background: str = ""` (background style used when the script sets no `background`; empty = the global DEFAULT_BACKGROUND).
  - `fruit` theme appended after `candy` (listing order aurora, synth, ink, neon, cyber, candy, fruit): background #06070b, background_light #2a2140 (dark violet, left glow), text #eef0f3, primary #d9b85c (gold), secondary #5fb3d9 (sky), accent #e07a5f (coral), muted #8a909c, card #0f1117, glow True, font "Poppins", mono_font "JetBrains Mono", default_background "terminal". Description: "Terminal noir: muted gold, sky and coral on near-black with a faint grid." Bundled fonts are OFL (src/colabgram/fonts/*-OFL.txt), no new font files.
  - New background style `terminal` appended to BACKGROUNDS ("Faint static grid with two soft side glows, terminal style."): static (no updaters), grid spacing 0.5 in a dark line color derived from the theme (prototype: #161b26 at opacity 0.2, width 1), left glow in background_light and right glow in secondary, each 10 concentric circles at 0.009 opacity, radius ~3.2, at (-w/2, h*0.175) and (w/2, -h*0.2). Usable with any theme.
  - normalize_script: when `background` is absent the theme's default_background (if any) is the style, grain/vignette 0; an explicit `background` always wins. serialize_script / Video.to_dict omit `background` when it equals the theme's default (so `theme: fruit` round-trips without a background key); every other theme still omits only the global default.
  - Update `colabgram themes` output, the CLI template comment (cli.py TEMPLATE theme and background lines), the unknown-theme / unknown-background error lists, docs/style.md theme and background tables, README theme table and `colabgram themes` comment line.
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
- L4 (user, verbatim): "por el momento omitimos la version 0.5.3 para el final pasemos a la version 0.6 indicame los temas" -> 0.5.3 (Chemistry + Biology + Economics, 21 topics) moves to the end of the roadmap; 0.6.0 is next.
- L5 (user, verbatim): "ok arranquemos igual con texto de relleno" -> start 0.6.0 now with placeholder brand text (S4); new order 0.6.0 -> 0.7.0 generate -> 0.8.0 3D/motion -> 1.0 Studio -> 0.5.3.
- L6 explore: a theme named `neon` already exists (themes.py:86-98, "Night club neon", offered in cli.py:24); T2 needs a new name to keep S2. Bundled fonts already cover the look (Poppins Bold headlines, JetBrains Mono chrome, OFL). Stage band lives in director.py (_stage_area/_stage_below/__init__), consumed by every engine via max_w/max_h/stage_center (Risk item 3 for T3).
- L7 T1 prototype stills (scratch, gitignored): media/v060-samples/samples.py -> out/images/samples/{landscape,vertical,square}.png; grid + side glows, header `// brand` + `[ tag ]`, low footer brand/web, accent word, numbered list, chips, neon cards with line icons, dotted arrows, type-on line with cursor; vertical shorts: section label, hero icon in dashed ring, white-to-lime gradient headline, tilted stamp. Shown to the user for choice.
- L8 (user, verbatim): "nombre del tema es fruit y todo esta bien solo que la linea que divide el header y footer se pierde con las lineas de la grilla de forndo, las lineas grillas de fondo puede ser un poco menos notorio y la linea de header y footer creo que seria otro color un poquito  resaltante del fondo (anaranjado u turqueza o amarillo )" -> theme name `fruit`; grid dimmer; header/footer rules in a stand-out color; variants turquoise/orange/yellow rendered for the choice.
- L9 (user, verbatim): "turqueza opaco combinado con verde que no se vea muy llamativo solo para diferenciar del fondo" -> rules in a muted teal-green (#2a8f7a, opacity 0.85, width 1.6); re-rendered the three formats.
- L10 (user, verbatim): "la linea del footer y header más opaco que no resalte mucho tipo un plomo con verde y turqueza pero bajo ya que esta muy resaltante y del fondo los 2 circulos de brillos tambien un poquito más opaco" -> rules grey-green-teal #3f5f5a (opacity 0.85, width 1.6); side glows opacity per ring 0.022 -> 0.014; three formats re-rendered.
- L11 (user, verbatim): "no aún no veo los cambios, más opaco o trasparente las lineas header y footer, la grilla de forndo tambien un poquito más trasparente al igual que los brillos redondos respalndecientes un poco menos brillo" -> rules opacity 0.85 -> 0.45, width 1.6 -> 1.2; grid opacity 0.35 -> 0.2; side glows 0.014 -> 0.009 per ring; re-rendered.
- L12 (user, verbatim): "ok me parece mejor, pero igual las lineas del header y footer que sea configurable pero por default que sea un poquito más trasparente y que ocupen todo el ancho y los colores iniciales que no sean muy brillosos o luminosos pero tampoco muy opaco, te dejo un ejemplo del video de youtube como figuran sus colores y conmbinaciones https://www.youtube.com/watch?v=TPf3cjdzank" -> brand rule color/opacity configurable (T3), default a bit more transparent, rules span the full frame width; palette tuned toward the reference video (mid-saturation, neither glaring nor dull).
- L13 reference frames (YouTube auto-thumbnails maxres1-3 of TPf3cjdzank; yt-dlp 2025.04.30 failed with SABR "The page needs to be reloaded"): muted warm gold as main accent, coral, soft teal tag box `[ explained ]`, muted green chip, grey mono chrome, near-invisible full-width rules, very faint grid and corner glows, section label `• // TITLE` in letter-spaced mono. Prototype updated: palette sky #5fb3d9, coral #e07a5f, lime #9ccc65, violet #9a86d6, gold #d9b85c, teal #6cc5b8, text #eef0f3, muted #8a909c; rules full width, #3f5f5a at opacity 0.3 (configurable in T3); brand/web grey, tag in a teal box; softer card glow; gold accent word and gold-gradient short headline; small dot + `// 03 · CACHÉ` label.
- L14 (user, verbatim): "continuemos" (after the L13 stills). T1 closed.
- L15 T2 by worker (stalled 30 min in the full suite, code complete): theme fruit, Theme.mono_font/default_background, theme_background(), background `terminal`, normalize/serialize theme-aware; tests/test_fruit.py 13 tests; focused (fruit, style, cli, contract) 105 passed. Full fast suite run by parent hit its 25 min timeout at ~3063/3075 with no failure (-x); the last 20 collected ids (tests/test_wave.py) 20 passed. Risk: item 3 (normalize_background/serialize_script shared by every script) covered by test_other_themes_still_default_to_constellation_and_omit_it and the unchanged existing suite.
- L16 T2 native review of 22ed36a..6cf081a (item 3): approved and closed, review-64bf640b51d9a7c4 (lenses risk, reliability; 2 model runs, pi_host_relay). Real render: cs/bubble_sort with theme fruit (no voice/music, draft, landscape) renders; terminal grid + glows, gold/coral/sky bars, cards with gold edge; title still uses the existing spaced-caps style (headline styles are T4).
- L17 independent verify (item 3) of 22ed36a..6cf081a: pass, S2 and S3 met. 82 library templates byte-identical before/after (4 serialization paths); 6 themes x 10 background inputs identical; error messages differ only by the fruit/terminal additions; fruit design values exact; terminal static (0 updaters); focused 105 passed. Advisory: grid color derives to #131419 (prototype #161b26), allowed by the design. T2 done.
