# colabgram v0.8.0 — continuity between scenes and finer timing

Roadmap: 0.7.0 generate (closing) -> 0.8.0 continuity + timing (this) -> 0.8.1 real 3D -> 1.0 Studio -> 0.5.3.
Every new key is optional, round-trips through `serialize_script`/`dump_script`, the Video API and the `generate` catalog, and a script without it renders exactly as in 0.7.0.

## Specs

- S1 Request (README roadmap, 0.8): "continuity between scenes: an object carries over and transforms into the next scene instead of every scene starting fresh".
- S2 Request (README roadmap, 0.8): "finer timing control: per-step pacing and holds closer to hand-made animation".
- S3 Continuity (user choice, verbatim): "keep: true por escena + pares seguros (Recomendado)" — "La escena marca keep y la siguiente transforma lo que había en su contenido nuevo. Arranca con ecuación, figura, gráfica y texto; los demás pares usan la transición normal con un aviso claro." Example:
  ```yaml
  scenes:
    - equation: {tex: "a^2+b^2"}
      keep: true
    - equation: {tex: "c^2"}   # se transforma
  ```
- S4 Timing (user choice, verbatim): "pace y hold por escena (Recomendado)" — "Claves opcionales en cada escena: velocidad propia (multiplica el pace global) y pausa extra al final. Barato y Studio lo puede editar en la línea de tiempo."
- S5 Timing (user choice, verbatim): "Pausas por paso (step_hold)" — "En primitivos con pasos (bullets, flujos, recorridos): pausa entre pasos. Hay que centralizar los tiempos fijos de muchos handlers."
- S6 Timing (user choice, verbatim): "Pasos sincronizados con la voz" — "Partir say en segmentos y alinear cada paso con su frase. Lo más parecido a lo hecho a mano, pero toca TTS, mezcla y subtítulos."
- S6a T4 decisions (user choices, verbatim):
  - "say como lista, una frase por paso (Recomendado)" — "Si say es una lista, cada frase acompaña un paso; si es texto, todo sigue como hoy." Example:
    ```yaml
    - bullets: [Leer, Pensar, Hacer]
      say:
        - "Primero leemos"
        - "Después pensamos"
        - "Y al final actuamos"
    ```
  - "Error claro en check (Recomendado)" — "Falla antes de renderizar diciendo cuántos pasos y frases hay; Studio y generate pueden corregirlo."
  - "El paso espera a que termine su frase (Recomendado)" — "Cada paso aparece cuando empieza su frase y el siguiente no entra hasta que termina; reemplaza a step_hold en esa escena."
  - "Un subtítulo por frase (Recomendado)" — "Cada frase es su propia línea del .srt, con su tiempo; se leen mejor."
- S7 0.8.1 (out of scope here): "real 3D: surfaces, solids and an orbiting camera; then the 3D Physics topics".

## Design (agent decisions, to refine per task; map: L3)

- Per-scene keys follow the `say` pattern in `primitives.py:192-266` (pop, validate, attach, re-emit only when not default).
- S4: `Director.run` (`director.py:226-256`) applies the scene `pace` as a multiplier of the global one and waits `hold` seconds (times effective pace) after the scene, before voice stretching is measured.
- S5: one shared step helper on the Director replaces the literal waits between steps; `step_hold` is a per-scene key read by that helper, so handlers do not each grow a parameter. Fix the `_bullets` hold that reads the comprehension's leaked `item` (`director.py:339`).
- S3: `keep: true` sets a hand-off slot; the next scene's `clear_stage()` (`director.py:196-200`) skips the exit when the pair is supported and the entrance transforms the kept stage into the new content (reuse `fx morph`: `fx/handlers.py:62,100-102`). Unsupported pair or last scene: `check` prints a warning naming both types and the normal transition runs.
- S6: `say` also accepts a list; with `step_hold`-capable primitives each segment starts a step; TTS, the mix and subtitles get per-segment starts (`render.py:100-150`). Exact rules are decided in T5 with the user before coding.
- Renders only through `scripts/render_jobs.py` by the parent (render-jobs skill); workers run `-m "not render"`.

## Tasks

- T1 [S4] Per-scene `pace` and `hold`: validation, round-trip, Video API, `generate` catalog, docs (README, docs/style.md), tests. Commits: 6d7ffc3, review advisories fix (next commit).
- T2 [S5] Shared step helper + `step_hold`: centralize step waits in step primitives (bullets, flow, graph/tree traversals; list fixed in T2), fix the `_bullets` hold, docs, tests. Commit: 8bd56d3 (bullets, flow_steps, flow_sequence, flow_pipeline, graph_traversal BFS/DFS, graph_dijkstra).
- T3 [S3] `keep: true` with safe pairs (equation, shape, plot, text) and the warning for other pairs; layout jumps from the title and `fit()` handled; docs, tests. Commits: f5c87c1, b767207.
- T4 [S6] Design checkpoint with the user: `say` segments to steps (rules, errors, subtitles, mix). Done: S6a.
- T5 [S6] Voice-synced steps per T4; docs, tests. Dropped by the user (L10): implemented in 92e997a + dcd2ba8, reverted.
- T6 Render checks (parent, one job at a time), showcase video, version 0.8.0. Done: examples/continuity_showcase.yaml (draft render checked), version 0.8.0, roadmap 0.8.0/0.8.1.

## Log

- L1 (user, verbatim): "si las pruebas son despues, luego tenemos que seguir la planificación de las versiones" then chose "0.8.0 continuidad + tiempos, 0.8.1 3D (Recomendado)".
- L2 (user choices): S3-S6 above.
- L3 explore (my2gllhm): scene loop `director.py:226-256`; 105 `clear_stage()` call sites; stage is one opaque VGroup; durations are literals in handlers; only global `pace`, `wait` scenes and voice stretching exist; per-scene keys follow `say`; new top-level keys need a `generate/catalog.py` entry or the generator raises KeyError.
- L4 T1 committed by accident on local main (a checkout to main happened between 95382ef and the T1 commit); not pushed. Cherry-picked to the feature branch as 6d7ffc3 and local main reset to origin/main.
- L5 native review review-e5ed86143c74a33f approved T1 with advisories: R1 no upper bound on pace/hold (left: global pace and wait have none either); R2 implicit hold branch and SCENE_KEYS defined after use (fixed); R3 pace/hold null ignored in YAML (kept: matches say); R3 Video API say/pace/hold(None) silently dropped the key, say(None) raised before (fixed: raises again, scene unchanged).
- L6 Slice 1 boundary: T1 + T2 (6d7ffc3..01c5188, ~470 lines); full fast suite 4484 passed on 01c5188. Native reviews approved (review-e5ed86143c74a33f, review-04310bab135f8b0a); verify T1 blocker fixed in 5f16d97, verify T2 S5 met. Open advisories: step_hold ignored on non-step primitives (documented); pause also after the last step (as before); tree/array/grid still use fixed step waits. T3 starts slice 2.
- L7 T3: native review review-e0be3b7cc15f8fa5 approved (advisory: duplicated shape finish, fixed in b767207). Verify my35ogdf: blocker plot->plot with other axes crashed in TransformMatchingShapes (zip); fixed in b767207 (probe on copies, reshape whole on ValueError; fx morph shares it). Draft render /tmp/keepdemo/keep.mp4: equation->equation, equation->shape, circle->star, star->plot, plot->text and x->x^3 morph cleanly; bullets keeps the normal transition with its check warning.
- L8 T4 (user answers): S6a.
- L9 Slice 2 boundary: T3 (f5c87c1..5ac9ef5); full fast suite 4516 passed on b767207. T5 starts slice 3.
- L10 (user, verbatim): "los pasos y la sincronización con los pasos, ya en otras versiones estos tipos de videos estaba genial, ya hemos validado varios videos, por eso quiero saber ahora en esta versión que de nuevo estamos integrando por que el video de muestra es el correcto que me indicas pero no veo ninguna novedad" -> side-by-side comparison (/tmp/voicedemo/comparacion.mp4) showed little visible change; user chose "Quitarla de la 0.8": T5 reverted. 0.8.0 keeps keep, pace, hold and step_hold.
- L11 T6: showcase draft render /tmp/keepdemo/continuity_showcase.mp4 checked (keep chain, hold, pace, step_hold); version 0.8.0; README roadmap splits 0.8.0 (this release) and 0.8.1 3D. Code since the last full suite (4516 passed, b767207) changes only the version string; test_library_docs + test_docs pass.
