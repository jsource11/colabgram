# colabgram v0.5.0 — topic library: engines + Math

Builds on v0.4 + omnivoice (main ca85d23). Roadmap: v0.5.x is the topic library, one release per AnimG category
(0.5.0 Math, 0.5.1 CS, 0.5.2 Physics, 0.5.3 Chemistry+Biology+Economics); generate stays 0.6, Studio 1.0.
Extension point as in v0.2: `colabgram/<pkg>/spec.py` (manim-free specs) + `handlers.py` (`@handler`). Renders only via scripts/render_jobs.py.

## Specs

- S1 Source and goal (user, verbatim): "que incluir todo lo que tiene esa web y lo planificas https://animg.app/es/library, que sacar una versión mucho mejor de eso y nuevas formas de animación y efectos". Catalog: 105 topics (Math 34, CS 28, Physics 22, Chemistry 8, Biology 7, Economics 6), URLs in odd/evidence/animg-library-urls.txt. This release covers the 34 Math topics; their AnimG descriptions are in odd/evidence/animg-math.tsv and define what each topic must show (same concept, same worked example unless ours is clearly better).
- S2 Roadmap (verbatim label): "v0.5.x por categoría (Recomendado)" — "0.5.0 motores + Matemática, 0.5.1 Computación, 0.5.2 Física, 0.5.3 Química+Bio+Economía. generate sigue en 0.6 y Studio en 1.0."
- S3 Architecture (verbatim label): "Motores + plantillas YAML (Recomendado)" — "~15 primitivas paramétricas; cada tema es una plantilla con niveles, narración y parámetros editables." Topics are YAML scripts (the single contract of v0.1 S9), built from reusable parametric primitives ("engines"), never one closed handler per topic.
- S4 Narration (verbatim label): "Sí, en español (Recomendado)" — "Cada tema sale listo para render con voz y subtítulos en español." Every template has `say:` in Spanish on its scenes.
- S5 Library access: list the topics (filter by category and level), copy a topic to an editable script, and use it from Python. Each template carries metadata: id, category, level (primary, middle, high_school, university as in AnimG), title (Spanish), description, AnimG source slug. Every template passes `clg check` and round-trips to_dict/from_dict/YAML.
- S6 Better than AnimG: every engine uses the signature motion (materialize, light pen, glass cards, dissolve) and works in every theme; templates get voice, subtitles, music and social export for free. New animation forms the Math engines bring: live parameter sweeps (a coefficient changes and the graph follows), secant-to-tangent limits, partial sums converging (Taylor, Fourier, Riemann), whole-plane linear transformations, visual proofs that rearrange shapes.

## Tasks

- T1 [S3, S5] library infra: `colabgram/library/` (template format + metadata, loader, validation), CLI `clg library` (list, filters) and `clg library new <id> [out]`, Video API, empty engine packages registered (numberline, grid, axes, plane, geometry, tree), first template quadratic_formula (existing morph/equation) to prove the infra so engine tasks have disjoint surfaces, docs/library.md, tests — inline — pending
- T2 [S1, S3, S4, S6] `numberline` engine (hops, marks, mirrored values, stacked lines) + templates: addition_subtraction, negative_numbers, counting_with_dots, chain_rule — worker mxilpqmf-2-4z3o — done (see L9)
- T3 [S1, S3, S4, S6] `grid` engine (dot groups, unit squares, 10x10 shading, place-value blocks, ratio bars) + templates: multiplication_groups, percentage, place_value, perimeter_area, ratios_proportions — worker mxilpqxe-3-0w4w — done (ed5fd98)
- T4 [S1, S3, S4, S6] `axes` engine (axes, points with guides, parameter sweep, secant→tangent, Riemann rectangles, partial sums, reflection on y=x, histogram/distributions, sampling) + templates: cartesian_coordinates, linear_functions, quadratic_parabola, logarithms, derivatives, riemann_sums, taylor_series, fourier_series, probability_distributions, central_limit_theorem — worker mxilpr88-4-xycu — done (see L11)
- T5 [S1, S3, S4, S6] `plane` engine (vectors, tip-to-tail, scalar, matrix transform of the grid, eigenvectors, complex rotations) + templates: vectors_2d, matrix_transformations, eigenvalues_eigenvectors, complex_numbers — worker mxilprml-5-efkh — done (see L10)
- T6 [S1, S3, S4, S6] `geometry` engine (polygons, reflection/rotation symmetry, squares on sides, rearrangement proofs, sliced shapes, halving square, unit circle projections, clock) + templates: shapes_symmetry, fractions_shapes, clock_reading, pythagorean_theorem, area_triangle_circle, geometric_series, trig_unit_circle — worker mxilpsbi-6-a36f — done (45de167)
- T7 [S1, S3, S4, S6] `tree` engine (factor trees, choice trees) + templates: prime_factorization, permutations_combinations; template on existing primitives: introduction_to_variables — worker mxilptjl-7-awsq — done (see L12)
- T8 [S2, S5] docs (README library section + roadmap 0.5.x, docs/library.md catalog), version 0.5.0, full fast suite, render tests one by one via scripts/render_jobs.py — inline — pending
- T9 [S1, S4, S6] real render of one template per engine in a capped scope; user watches — parent — pending

## Log

- L1 (user, verbatim): "retomemos" → "vamos por la siguiente version, me haces recordar la planificacion inicial" → S1 text.
- L2 decisions (verbatim labels): "v0.5.x por categoría (Recomendado)"; "Motores + plantillas YAML (Recomendado)"; "Sí, en español (Recomendado)"; pending improvements: "No, solo temas (Recomendado)".
- L3 evidence: animg.app/sitemap.xml (4260 urls) → 105 library topics + 24 hubs per locale; each topic page has audience, category, description, specification and fixed Manim code; 286 community animations out of scope. Math descriptions fetched for all 34 topics.
- L4 delivery (user, verbatim): "por cada tipo de versión que ir generando una rama nueva para subir el pr por cada parte" → clarified: "una rama v0.5.1 y los commit requeridos de ese tema ya el PR yo lo aplico". One branch per version (renamed, see L6), work-unit commits on it; the user opens the PR.
- L5 T1 evidence: RED tests/test_library.py collection error (no colabgram.library); GREEN 20 passed; fast suite `.venv/bin/pytest -q -m "not render"` 478 passed, 37 deselected; quadratic_formula formulas parse with matplotlib mathtext. Slice 6f7d4c3 = 679 lines (~half is odd/evidence catalog data).
- L6 branch naming (user, verbatim): "podemos poner el nombre de la rama v0.5.0-nombre-de-libreria" → chosen "v0.5.0-math"; next ones v0.5.1-cs, v0.5.2-physics, v0.5.3-chem-bio-econ.
- L7 session plan (user, verbatim): "cuando termine la primera rama me avisas para hacer el push y luego hacemos un stop de los otros workers se puede para retomar mañana?" → chosen "Dejar que terminen y cerrar ahí (Recomendado)": workers T2-T7 finish, parent integrates and commits per engine, then pause; tomorrow T8 renders + docs + T9 user review, then notify the user for the push.
- L8 T3/T6 evidence: workers report RED (84 failed each) → GREEN; parent rerun `pytest -m 'not render' tests/test_grid.py tests/test_geometry.py` 158 passed (215 s under 6-worker CPU load). Unrendered: visuals checked only by a layout-only director stub in 3 formats. Open: tests/test_style.py::test_each_bundled_font_is_really_used_not_a_fallback fails only in the full suite (order-dependent), to diagnose in T8. Slices are ~1.2-1.6k lines each (one engine = one unit).
- L9 T2 evidence: worker RED 90 failed → GREEN; parent rerun `pytest -m 'not render' tests/test_numberline.py` 95 passed. Unrendered.
- L10 T5 evidence: worker RED 75 failed → GREEN; parent rerun `pytest -m 'not render' tests/test_plane.py` 75 passed. Unrendered; worker notes the plane stage top sits ~0.03 above the title bottom in landscape — check in render.
- L11 T4 evidence: worker RED 103 failed (base copy) → GREEN; parent rerun `pytest -m 'not render' tests/test_axes.py` 104 passed. Worker root-caused the order-dependent font failure: its smoke test built Text before register_fonts(); fixed in test_axes.py. Unused options flagged by the worker (axes_series show_terms:false, axes_sampling population bimodal) — review in T8. Unrendered.
- L12 T7 evidence: worker RED 74 failed → GREEN; parent rerun `pytest -m 'not render' tests/test_tree.py` 76 passed. Unrendered.
