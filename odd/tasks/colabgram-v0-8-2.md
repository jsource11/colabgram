# colabgram v0.8.2 — real 3D, as a separate path chosen from the YAML

Roadmap: 0.8.1 visual polish (done) -> 0.8.2 real 3D (this) -> 0.8.3 3D Physics topics -> 1.0 Studio -> 0.5.3.
3D is additive: a script with no 3D scene renders through exactly today's 2D path (same Scene class, camera and code); only scripts that use a 3D primitive take the new 3D path.

## Specs

- S1 Request (user, verbatim): "para los 3D, toda la logica core actual de dias y horas procesadas no se estaría tocando para no malograr nada y nuevamente probar todo tomando tiempo, cómo tienes pensado manejar eso con el nuevo 3D con todo lo actual ya realizado, no debería chancar nada deberia manejarse como algo adicional el 3D o como lo planteas?"
- S2 Request (user, verbatim): "exacto eso es manejarlo aparte y que sea configurable la elección desde el yaml que sea algo novedoso los enfoques escenas lo dejo a tu creatividad con los ejemplos pasados y busca otros short en youutube ejemplo https://www.youtube.com/shorts/rlGTonUj80E se ve genial y todo encaja en el video https://www.youtube.com/shorts/a8fnxmC1aq4"
- S3 Primitives (user choice, verbatim): "Superficie z = f(x, y) (Recomendado)", "Sólidos básicos", "Curva paramétrica 3D", "Vectores / campo vectorial 3D".
- S4 Camera (user choice, verbatim): "Órbita automática + ángulo opcional (Recomendado)" — "Por defecto la cámara gira lento alrededor; opcional camera: {phi, theta, orbit: false} por escena."
- S5 Physics 3D (user choice, verbatim): "En una 0.8.3 aparte (Recomendado)" — "0.8.2 deja el motor 3D sólido y probado; los temas van después sobre esa base."
- S6 References (L5): short 1 "Gradient Descent Explained Through 3D Animation" — neon wireframe loss surface, glowing ball descending with a dotted trail, "gradient (uphill)" arrow, fixed HUD (title + formula top, live chips step / loss / η bottom), a second run with η too big diverges with red chips. Short 2 "¿Cómo ayuda el descenso del gradiente a entrenar un modelo?" — translucent gradient-colored bowl with contour lines, point with a vertical drop line, live "Error = 6" chip, camera turns to a top view of the contours with the ∇E vector, descent to "Error ≈ 0.01"; everything fits the vertical frame.

## Design (agent decisions, map: L4)

- Path choice (S1, S2): `render.py` picks `ColabgramScene3D(ThreeDScene)` only when a scene's type belongs to the 3D family; otherwise the current `ColabgramScene(Scene)` runs unchanged. The 3D class lives in its own module with a `ThreeDCamera` subclass that draws `z_index < 0` (backdrop) first, then 3D faces by depth, then flat overlays; backdrop, brand frame, progress bar and the 3D scene's HUD are fixed in frame. Director core (clear_stage, transitions, keep, voice, timing) is not changed; 3D handlers clear their own stage with a light exit (a surface has 1000+ faces).
- New package `colabgram/three_d/` (spec.py manim-free + handlers.py), registered in `EXTENSIONS`; primitives: `surface` (fn of x,y, ranges, style wireframe|solid, contours, label), `descent` (gradient descent on a surface: start, lr, steps; ball + trail + gradient arrow + live chips step/loss/η, red when diverging; optional top view), `solid` (sphere, cube, cone, cylinder, torus), `curve3d` (x(t), y(t), z(t)), `vectors3d` (arrows and a field).
- Scene key `camera: {view: iso|top|side|front, phi, theta, orbit, zoom}` accepted only on 3D primitives (clear error on a 2D scene); default view iso + slow orbit; reset after the scene.
- `safe_math`: new `sample_grid` (f(x,y)) and `sample_curve` (x(t),y(t),z(t)); `compile_expression`/`sample_domain` (plot) unchanged. Validated samples go to handlers (no evaluation at render time). Surface resolution capped (~24-30 per side); no glow halo on surfaces.
- Verification of S1: the existing fast suite as regression net + a differential render of 2D examples on main vs the branch (frames identical) + a test that a script without 3D uses the 2D scene class.
- Renders only by the parent, one at a time, through the render-jobs scope (3 GiB shell cgroup; measure the first 3D render).

## Tasks

- T1 [S1, S6] Spike: 3D scene class with the draw-order camera and fixed-in-frame backdrop; one surface + orbit rendered in draft (vertical and landscape); measure peak memory and time; go/no-go and resolution cap. Done: GO (L6), scratch only, no commit.
- T2 [S1, S2, S4] 3D path selection in render.py, `ColabgramScene3D`, `camera` scene key (validation, round-trip, Video API `.camera()`, catalog text), orbit + reset; test that 2D scripts keep the 2D class. Commit: dffa7b4.
- T3 [S3] `safe_math` sample_grid / sample_curve with the same errors and limits; tests. Commit: d62688d.
- T4 [S3, S6] `surface` primitive (wireframe|solid, contours, gradient fill, label, HUD); docs/engines/three_d.md; tests. Commit: -
- T5 [S6] `descent` primitive (ball, trail, gradient arrow, live chips, divergence in red, optional top view); tests, docs. Commit: -
- T6 [S3] `solid` and `curve3d` primitives; tests, docs. Commit: -
- T7 [S3] `vectors3d` (arrows + field); tests, docs. Commit: -
- T8 [S1, S2] Differential 2D render check (main vs branch), vertical 3D showcase in the style of the references, README table/roadmap (0.8.2, Physics 3D to 0.8.3), version 0.8.2. Commit: -

## Log

- L1 (user, verbatim): "para los 3" -> clarified as S1.
- L2 (user choices): S3, S4, S5.
- L3 (user, verbatim): S2.
- L4 explore (my3wujy0): plain `ColabgramScene(Scene)` (render.py:47), Cairo; ThreeDScene/Surface/Sphere/Torus/Arrow3D exist; blocker 1: ThreeDCamera.get_mobjects_to_display (three_d_camera.py:151-164) draws every flat mobject (backdrop included) after 3D faces; blocker 2: every non-fixed mobject is projected (identity at phi=0, theta=-90). Fixed-in-frame needed: backdrop (director.py:162), brand (:164), progress bar (:176), HUD. Burned subtitles (ffmpeg) and shorts sizing unaffected. safe_math allows only `x` (:58, :96), 401 samples, MAX_LENGTH 400. Extension pattern: spec.py PRIMITIVES + @handler + EXTENSIONS (primitives.py:313; test_extensions_skeleton pins EXTENSIONS[-4:]); scene keys SCENE_KEYS (primitives.py:193) + check_scene_key; SceneRef (video.py:46-72). Surface default 32x32 = 1024 faces, each shaded/sorted per frame; materialize/dissolve on 1000+ leaves is heavy.
- L5 references (oEmbed titles + YouTube auto thumbnails at 25/50/75%): S6.
- L6 T1 spike (/tmp/spike3d/spike.py, scratch): `OrderedThreeDCamera(ThreeDCamera)` overriding get_mobjects_to_display to return z_index<0 mobjects first, then the rest (3D faces by depth, flat overlays last) puts the backdrop behind the surface; add_fixed_in_frame_mobjects keeps backdrop + HUD (title, chip) still while begin_ambient_camera_rotation(rate=0.25) orbits; Surface 24x24 with set_fill_by_value colorscale + opacity 0.55 looks like the reference. Draft 480p15, 6 s: 22.9 s, maxrss 248 MB. Findings: ThreeDAxes lines are flat so they draw over the surface -> give axes a middle tier (e.g. z_index -50: after the backdrop, before 3D faces); the surface overflowed the top -> fit with a rotation-proof bound (T4). /usr/bin/time is not installed: measure with a python getrusage(RUSAGE_CHILDREN) wrapper.
- L7 T2 (worker my3xfdi9): three_d package (spec FAMILY, check_camera, camera_view; scene.py OrderedThreeDCamera tiers z<-60 / -60..0 / faces / overlays, ColabgramScene3D pins backdrop/brand/progress in frame, enter_scene hook turns/orbits the camera and resets before a 2D scene); render.scene_class picks it only for 3D types; director.run calls the hook only if the scene has it; camera scene key (3D only, error on 2D scenes), Video .camera(), catalog text; EXTENSIONS += three_d. Docs page moved to T4 (must cover path choice, tiers, pinned items, camera key, reset). Not rendered yet.
- L8 T3 (worker my3xfdic): sample_grid (n 2..60, zs[i][j]=f(xs[i],ys[j])) and sample_curve (3 exprs in t, n 2..401, component-prefixed errors); whitelist and limits unchanged; compile_expression/sample_domain pinned. Full fast suite on T2+T3: 4601 passed.
- L9 reviews: T3 d62688d review-c8588ccf85a021c0 approved, no findings; T2 dffa7b4 review-53b6bec3829bc86d approved with advisories R3-construct-duplicated (ColabgramScene3D.construct re-implements the base construct instead of delegating) and R3-scene3d-init-unproved (no test instantiates ColabgramScene3D / runs OrderedThreeDCamera.get_mobjects_to_display) -> both go into T4. Verify my3zu27q: S1-S4 met at code level, no blockers; plot maths and all 16 examples identical to main; whitelist not widened (adversarial probes in a 500M scope); real OrderedThreeDCamera tiers back -> axes -> faces by depth -> flat -> vignette -> grain. Advisories: Video .camera() replaces the whole camera (document in T4); within a 3D script the 2D scenes are drawn by the 3D camera (check in T8). Suggested tests: 2D path does not import three_d.scene; camera on 2D reports 2D before a bad value; ordered camera tiers with real mobjects.
