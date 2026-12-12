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

- T0 [S3, S4, S5] core: shared card-fit helper (replaces the 3 copies in tree/numberline/director, v0.5.0 L25 advisory) + shared test layout fixture; title intro-only with full-frame stage afterwards; three exit transitions selectable per script + example; `cs` category and `software_engineer` level; Math templates moved to aurora/cyber — worker + inline — pending
- T1 [S1, S2] `array` engine + arrays, bubble_sort, binary_search, quicksort, merge_sort, hash_tables — worker — pending
- T2 [S1, S2] `graph` engine + graph_traversal, dijkstra, a_star, git_internals, cap_theorem, consistent_hashing — worker — pending
- T3 [S1, S2] `flow` engine + what_is_a_computer, simple_algorithm, conditionals_loops, what_is_a_function, tcp_handshake — worker — pending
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
