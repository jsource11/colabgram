# colabgram v0.5.2 — topic library: Physics (2D)

Builds on v0.5.1 (odd/tasks/colabgram-v0-5-1.md, merged in main a60390a, tag v0.5.1 local). Branch feat/colabgram-v0.5.2-physics.
Same template format, `clg library`, Spanish narration (default edge voice es-MX-JorgeNeural), title intro-only and exit transitions from v0.5.1. Renders only one by one via the capped systemd scope (render-jobs skill).

## Specs

- S1 Source: the reference library Physics topics; their descriptions are in odd/evidence/physics-topics.tsv (fetched 22/22, none truncated) and define what each topic must show (same concept and worked example unless ours is clearly better). Category `physics`; levels primary, middle, high_school, university (all already in LEVELS).
- S2 Scope (user choice, verbatim label): "Igual pasarlos a 0.8.0" — quantum_superposition and maxwells_equations move to 0.8.0 even though their reference descriptions are 2D; v0.5.2 delivers the other 20 topics.
- S3 Architecture as v0.5.0 S3: reusable parametric engines + YAML templates, narration in Spanish on every scene (v0.5.0 S4).
- S4 Backgrounds as v0.5.1 S3: templates alternate `aurora` and `cyber`; other themes stay available.
- S5 Out of scope (user choices, verbatim labels): v0.5.1 advisories "No, quedan en backlog"; moving odd/, .agents/, design/ to a private repo "Al cerrar v0.5.2".

## Topics by engine (proposed)

| Engine | Topics | Draws |
|---|---|---|
| `motion` (new) | gravity, newtons_first_law, newtons_second_law, speed_vs_velocity, conservation_of_momentum, projectile_motion, circular_motion | bodies moving over time with attached vectors (v, F, p), traces, friction/no-friction, collisions, tangential release |
| `motion` + `axes` | work_and_energy, simple_harmonic_oscillator, special_relativity | ramp with synced PE/KE bars; mass-spring with synced x(t), v(t) and phase ellipse; moving clock (geometry clock) + ruler contraction + gamma plot |
| `wave` (new) | waves, sound_as_waves, wave_interference | transverse rope wave with labels, compressions/rarefactions arcs, two circular sources + double-slit screen pattern |
| `field` (new) | electric_fields, magnets | field lines of charges/dipole and bar magnets, test charge force, attraction/repulsion |
| `box` (new) | states_of_matter, entropy | particles in a container: vibrate/flow/random by state, heating transitions; spread from one side with microstate counter |
| `apparatus` (new) | light_reflection, simple_machines, ohms_law | ray + mirror with normal and equal angles, curved mirror focus; lever, pulley, incline trade-off; water-pipe analogy, circuit, V-I line (axes) |

## Tasks

- T0 [S1, S3] core: `physics` category in library CATEGORIES + tests; README roadmap (0.5.2 = 20 topics, 3D and the 2 deferred topics in 0.8.0) — parent — done (7e9da78)
- T1 [S1, S3, S4] `motion` engine + gravity, newtons_first_law, newtons_second_law, speed_vs_velocity, conservation_of_momentum, projectile_motion, circular_motion — worker — done (debf98e), 7/7 renders
- T2 [S1, S3, S4] `motion` synced displays + work_and_energy, simple_harmonic_oscillator, special_relativity (depends on T1) — worker — done (2e4b9db), 3/3 renders
- T3 [S1, S3, S4] `wave` engine + waves, sound_as_waves, wave_interference — worker — done (49e49c7), render check in T7
- T4 [S1, S3, S4] `field` engine + electric_fields, magnets — worker — done (204a656, fix 461f25d), renders checked
- T5 [S1, S3, S4] `box` engine + states_of_matter, entropy — worker — done (800be8b, df3aeb3), 2/2 renders
- T6 [S1, S3, S4] `apparatus` engine + light_reflection, simple_machines, ohms_law — worker — done (97be4b3), 3/3 renders
- T7 [S1] early render: one template per engine as soon as its worker returns; visual check — parent — done (20/20 rendered)
- T8 [S1, S4] render all 20 one by one + visual review + fixes — parent + verify — done (c530c4a, b4501ba, 355ffc3)
- T9 docs (docs/library.md, README), version 0.5.2, native review; then S5 private-repo move — parent — done (5fe6aed, 37520ec, 355ffc3; review-80901b50625f2e4d; S5 deferred by user)

Waves (v0.5.1 L5: workers in waves of 3, focused tests only, parent runs the full suite): wave A T1, T3, T4; wave B T2, T5, T6.

## Log

- L1 (user, verbatim): "sigamos con el v0.5.2"
- L2 (user choices) 3D topics: first "Pasarlos a 0.8.0 (recomendado)" on the premise that both need 3D; the fetched descriptions showed both are 2D in the reference library, the question was reopened and the user chose "Igual pasarlos a 0.8.0" -> S2. Private repo: "Al cerrar v0.5.2". Advisories: "No, quedan en backlog" -> S5.
- L3 evidence: odd/evidence/physics-topics.tsv built from tests/data/topic-sources.txt:54-75 (longest description string per page, HTML entities decoded).
- L4 T0 7e9da78: fast suite 2193 passed + 2 docs tests fixed (docs/library.md physics, README this-release marker stays on 0.5.1 until T9); test_library + test_library_docs 95 passed.
- L5 T4 204a656: field engine, 71 tests (focused 235 passed). One engine per commit, ~1.3k lines each (engine + tests + docs + templates are one unit); slice boundary: one engine commit = one review slice. Skeleton registration ab69a60. T7 to check: magnet lines cut at box edge in landscape, square repel pair scaled ~0.6.
- L6 T3 49e49c7: wave engine (wave, wave_sound, wave_sources, wave_slits), 120 tests (focused 287 passed). T7 to check: vertical/square labels ~17-21 pt; slit envelope a = d/4. T4 render: electric_fields ok; magnets single off-center and asymmetric, stray marks in ns -> fix worker.
- L7 T4 fix 461f25d (magnet lines into S, visible part only, MIN_LINE 0.5). T1 debf98e: motion engine (drop, track, path, collide, projectile, orbit), 182 tests. History rebuilt from 204a656 (soft reset, unpushed) after two commit -a sweeps took workers' in-progress files; commit by explicit paths only while workers run. Wave tests 120 passed; wave renders 3/3 pass.
- L8 T7 renders (landscape draft, tile sheets): magnets after 461f25d symmetric, no gap fragments -> T4 done. gravity, newtons_second_law, speed_vs_velocity, conservation_of_momentum, projectile_motion, circular_motion pass and match their reference descriptions; newtons_first_law failed on an edge-tts connection timeout (external), rerun. Cosmetic for T8: motion cards keep equations and readouts small inside a large card (collide, orbit, track); wave_interference 'dsinθ' needs a space.
- L9 newtons_first_law rerun passes. For T8: the braking car is tiny in its card, so the passenger lurch (the reference inertia demo) is barely visible; enlarge the car/passenger. T1 done (debf98e), 7/7 renders.
- L10 T6 97be4b3: test_apparatus 227 passed; renders 3/3 pass and match the reference library (equal angles, parabolic focus, lever/pulley/incline same work, pipe analogy, circuit, V-I lines). For T8: ohms_law V-I plot axes read x/y, not V/I (axes engine has no axis names; caption explains). T2 2e4b9db committed (478 focused per worker). T5 800be8b; worker removing unused thermometer/chart/formula switches.
- L11 T2 renders 3/3 pass and match the reference library (ramp with PE/KE/total bars constant at 98 J; spring with synced x(t), v(t), phase ellipse, 4x mass doubles T; relativity clocks 12 s vs 7.2 s at 0.8c, ruler 0.6 m, gamma curve to 7.09 at 0.99c). For T8: gamma plot axes read x/y (same axes limitation as ohms_law); moving-ruler label L sits far from the contracted ruler. T5 cleanup df3aeb3 (75 tests).
- L12 T5 renders 2/2 pass and match the reference library (solid lattice vibrating, liquid sliding, gas bouncing, heating with thermometer; entropy spreading with live counts, Omega bars and S, 4/12/30 particles). T7 done: 20/20 topics rendered once (landscape draft). T8 cosmetic list: (a) newtons_first_law braking car too small to see the passenger lurch; (b) special_relativity moving-ruler label L far from the contracted ruler; (c) wave_interference 'dsinθ' needs a space; (d) open question for the user: axis names on the V-I and gamma plots need a new axes option (shared engine).
- L13 T8 a-c c530c4a (724 focused per worker); re-render: newtons_first_law car clearly visible with passenger, wave_interference reads d·sinθ = mλ. Version 0.5.2 37520ec; library.md 5fe6aed. Item d (axes names) in progress; special_relativity re-render waits for it.
- L14 T8 d: axes x_label/y_label b4501ba (177 axes tests, Math templates identical in a differential check), names in ohms_law (V, I) and special_relativity (v/c, gamma) + README badge 355ffc3. Re-render: axis names visible, ruler label L beside the contracted ruler. T8 done.
- L15 native review of 4852a266..HEAD (axes x_label/y_label, item 3): approved and closed, review-80901b50625f2e4d (lenses risk, reliability; 2 model runs; no findings). Private-repo move (user): "Postergarlo"; public-repo handling: "omitir por ahora" -> S5 move deferred past v0.5.2.
- L16 independent verify (item 3) of b4501ba~1..ebb54d1: pass. 16 template sets x 3 formats (76 scenes, every axes* user in math, cs, physics) identical without names; params and 69 error messages identical except the expected x_label/y_label additions; names validated and drawn as documented; 293 tests passed.
- L17 full fast suite: 3046 passed, 3 failed in tests/test_tree.py (a test stub of axes _frame lacked the new x_name/y_name kwargs; production code fine). Stub fixed ca7b4a4; the 3 cases pass. Every other test passed in the same full run. T9 done; S5 private-repo move deferred by the user.
- L18 independent verify (item 3) of ca7b4a4: pass. Only the stub signature changed, no assertion weakened; old stub fails 3/3 with the TypeError, new passes 3/3; stub matches _frame; no other axes stubs; tests/test_tree.py + tests/test_axes.py 495 passed.
