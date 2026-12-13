# colabgram v0.5.1 — topic library: Computer Science

Builds on v0.5.0 (odd/tasks/colabgram-v0-5-0.md, merged in main ee0074f + 10a9bdf). Branch feat/colabgram-v0.5.1-cs.
Same template format, `clg library`, Spanish narration (default edge voice es-MX-JorgeNeural). Renders only one by one via the capped systemd scope.

## Specs

- S1 Source: the 28 AnimG Computer Science topics; their descriptions are in odd/evidence/animg-cs.tsv and define what each topic must show (same concept and worked example unless ours is clearly better). Category `cs`; levels primary, middle, high_school, software_engineer (AnimG's levels for CS).
- S2 Architecture as v0.5.0 S3: reusable parametric engines + YAML templates, narration in Spanish on every scene (v0.5.0 S4).
- S3 Backgrounds (user, verbatim): "para los videos el tema de fondo por defaul que sea un dark o el azul que muestra" → clarified (verbatim): "usar el combinado pero no eliminar los otros temas que queden como temas adicionales". Library templates (Math and CS) alternate `aurora` (dark) and `cyber` (blue); every other theme stays available.
- S4 Scene exit (user, verbatim): "mejorar la animación de borrar las escenad que no se vea muy a golpe y sin esa linea vertical que borra todo hacia la derecha usar una mejor animacion de borrado" → clarified (verbatim): "para los ejemplo una combinacion de todos y luego ya elegimos uno por deault". Offer three exits — dissolve upward (staggered drift + fade), soft fade with slight zoom-out, evaporate into particles — selectable per script; render one example combining all three; the user then picks the default. The current light sweep stays the default until then.
- S5 Title (user, verbatim): "igual el titulo solo al inicio que figure arriba luego cuando empiece la excena retirar para que toda la escena ocupe todo el espacio". A title shows at the top at its start; when the next scene starts the title leaves and the content uses the whole frame.

## Tasks

- T0 [S3, S4, S5] core: shared card-fit helper (replaces the 3 copies in tree/numberline/director, v0.5.0 L25 advisory) + shared test layout fixture; title intro-only with full-frame stage afterwards; three exit transitions selectable per script + example; `cs` category and `software_engineer` level; Math templates moved to aurora/cyber — worker + inline — done (226c2f2 + see L4)
- T1 [S1, S2] `array` engine + arrays, bubble_sort, binary_search, quicksort, merge_sort, hash_tables — worker — pending
- T2 [S1, S2] `graph` engine + graph_traversal, dijkstra, a_star, git_internals, cap_theorem, consistent_hashing — worker — pending
- T3 [S1, S2] `flow` engine + what_is_a_computer, simple_algorithm, conditionals_loops, what_is_a_function, tcp_handshake — worker — done (10d976c)
- T4 [S1, S2] `bits` engine + binary_numbers, boolean_logic_gates, rsa_encryption — worker — pending
- T5 [S1, S2] `stack` engine + recursion, dynamic_programming — worker — pending
- T6 [S1, S2] extend `tree` (BST insert/search/AVL, multi-key B-tree nodes) + binary_trees, b_trees_lsm; extend `neural` (self-attention matrix) + backpropagation, neural_network_forward_pass, transformer_attention; reuse `axes` + big_o — worker — pending
- T7 [S1, S4] early render: one template per engine as soon as its worker returns; visual check — parent — pending
- T8 [S1, S3, S4, S5] render all 28 one by one + visual review + fixes — parent + verify — pending
- T9 docs (docs/library.md, README, docs/style.md for transitions), version 0.5.1, native review — parent — pending

## Log

- L1 (user, verbatim): "ok me parece excelente esa opción del repo privado, luego me haces acordar, por ahora continuemos con la siguiente version v0.5.1 como lo tienes planificado, antes de empezar indicame lo que sigue". Reminder for the close of v0.5.1: move odd/, .agents/, design/ to a private notes repo (git-ignored here) and move odd/evidence/animg-library-urls.txt to tests/data/ (tests/test_library.py reads it).
- L2 (user, verbatim): "si arrancar, y para los videos el tema de fondo por defaul que sea un dark o el azul que muestra tambien mejorar la animación de borrar las escenad que no se vea muy a golpe y sin esa linea vertical que borra todo hacia la derecha usar una mejor animacion de borrado" → S3, S4; clarifications quoted in S3-S5.
- L3 lesson from v0.5.0: stub layout tests missed visual defects (frozen sweep, ghost); render one template per engine as soon as each worker returns (T7).
- L4 T0 core (worker mxkqxnam-c-kiep): single Director.fit(card, margin) used by tree/numberline (differential 642 rows identical); tests/conftest.py LayoutScene + layout_director fixture; title intro-only: retire_title() dissolves the title before the next non-title scene and the band becomes the full frame (landscape band 5.1 -> 6.2 high; 519 rows changed, all content after a title, none outside the frame; test_format LANDSCAPE_BOXES re-pinned on purpose); transitions sweep (default) | dissolve | fade | particles via script key `transition` and Video(transition=), script-level only (per-scene override would need primitives.py); examples/transitions_{dissolve,fade,particles}.yaml; CATEGORIES math, cs and level software_engineer. RED 9+24+9 -> GREEN; parent fixed `clg library --level` help; fast suite 1213 passed. Advisory: zoom right after a title has nothing to zoom; code keeping content under a visible title is now reached only by tests.
- L5 rate_limit: all 6 engine workers and the T0 review failed on provider rate_limit; user (verbatim): "retomemos salio error de rate limit". Resumed in waves of 3; flow and array workers then stalled 30 min on an unbounded full-suite run under parallel load (files complete) — parent ran their focused tests and committed; remaining workers run only focused tests, parent runs the full suite.
- L6 exits (user, verbatim): "generar primero como particles y luego un combinacion entre disolve y particles luego lo resto para elegir" → added `dissolve_particles` (dab6db7); comparison videos in media/v051-review/t0/ (particles, dissolve_particles, dissolve, fade). Default still sweep until the user picks.
- L7 commits: flow 10d976c (128 + 5 passed), array 5183ac7 (123 + 6), graph a544b14 (worker 200 passed; parent 6 template tests). Early renders (media/v051-review/early/): tcp_handshake OK; quicksort OK (array row small inside its card, 'pivote = 4' small — check in T8); dijkstra OK; git_internals DEFECT: rebase draws the copied commits on top of the originals (overlapping circles), and the command label briefly shows the previous command while it changes — fix in T8.
- L8 (user, verbatim): "disolve por defecto" → DEFAULT_TRANSITION = dissolve (sweep stays selectable; an explicit `transition: sweep` keeps it and is written out). RED 2 failed -> GREEN.
- L9 commits: stack 53e5d42 (worker 94 passed), bits c947843 (worker 146), tree+neural 45fc720 (worker 405 + stack 94). Early renders OK: dynamic_programming, boolean_logic_gates. Full fast suite after all engines: 2132 passed, only the 2 expected docs failures; docs + version 0.5.1 in d14c5c6. Open decision for the user: raise network/backprop (v0.2) caption 24->28 and layer labels 22->24. big_o has no live n sweep (would need an axes change): two fixed windows + table.
- L10 (user, verbatim): "dejarlo como estan" → network/backprop (v0.2) caption 24 and layer labels 22 stay unchanged.
- L11 PAUSE / RESUME POINT (user, verbatim): "ok guarda este resumen para retomar luego ya que se vence la cuota de token".
  Done on feat/colabgram-v0.5.1-cs (not pushed): T0 core (title intro-only + full frame, exits sweep/dissolve/fade/particles/dissolve_particles, default dissolve, shared card fit, cs + software_engineer), Math templates aurora/cyber, 6 engines + 28 cs templates (array, graph, flow, bits, stack, tree+neural; big_o reuses axes), docs/library.md + README + version 0.5.1 (d14c5c6). Full fast suite before the docs fix: 2132 passed, only the 2 docs failures, which are now fixed.
  Running at pause: render of all 28 cs topics one by one -> media/v051-review/all/<id>.mp4/.png/.log (script media/v051-review/all/render.sh; it retries once only on edge-tts 1006). If it did not finish, rerun that script (it skips nothing; ~25 min).
  Next steps on resume:
  1. Read the render summary (FAIL lines in each <id>.log); visual review of media/v051-review/all/*.png, first binary_trees, transformer_attention, b_trees_lsm, big_o (never rendered before) and git_internals.
  2. Fix git_internals rebase (copied commits drawn on top of the originals; command label briefly shows the previous command) + whatever the review finds (quicksort row small inside its card).
  3. Full fast suite once (timeout 2400), then native review (RDD on, escalate item 6) over main..HEAD.
  4. Tell the user to push feat/colabgram-v0.5.1-cs and open the PR.
  5. Remind the user: private notes repo for odd/ .agents/ design/ (git-ignored here) and move odd/evidence/animg-library-urls.txt to tests/data/ (tests/test_library.py reads it).
- L12 render finished: 28/28 cs topics passed (22 min) -> media/v051-review/all/; no rerun needed. On resume start at L11 step 1 (visual review).
- L13 (user, verbatim) on the cosmetic review findings (merge_sort contrast, hash_tables small table, what_is_a_function row alignment, recursion empty card, big_o O(1)/O(log n) labels close): "Corregirlos ahora". Skill render-jobs v1.2: "Sí, commit aparte".
- L14 (user) big_o flat-curve labels land on the x tick numbers; chose option c: "Sacarlas de la franja de números del eje" (labels of flat curves stacked at the right end, out of the tick band; axes engine, Math templates too). Cosmetic fixes ecffeb7, 2d8e4a1, 971289c.
