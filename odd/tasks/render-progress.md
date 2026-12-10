# ColabGram: render progress display

Branch feat/render-progress from main (01b6160). `clg render` today prints nothing until `rendered <path>` (Manim progress_bar "none" in src/colabgram/render.py:87).
Renders only through an isolated systemd scope run by the parent (skill render-jobs); workers never render.

## Specs

- S1 Request (verbatim): "cuando genero el clg render la terminal se queda pensando como si estuviera estancado o lajeado, no hay un progreso que me indique que esta renderizando, se puede mejorar eso, con un loading novedoso?"
- S2 Style decision (verbatim label): "Ambas: curva + barra" — preview chosen:
  ```
    ∿∿●∿∿  escena 3/5 · morph  ━━━━━━━━╸━━━━  58%  00:41
    ✓ voz (piper) 5 clips
    ✓ escena 1/5 title  ✓ escena 2/5 plot
  ```
  Brand spinner: a dot riding a ∿ wave in the brand violet, plus a percentage bar and elapsed time.
- S3 Stages decision (verbatim label): "Todas" — "Voz, cada escena, mezcla de audio, subtítulos, GIF y miniatura, cada una con su ✓ y su tiempo."

## Tasks

- T1 [S1-S3] progress display for `render` (CLI and Video.render), tests, docs — worker — done
- T2 [S1] real render check in a capped scope, visual check of the terminal output — parent — done

## Log

- L1 (user, verbatim): see S1.
- L2 decisions (verbatim labels): "Ambas: curva + barra"; "Todas".
- L3 pending improvements the user collected for later (not in this feature): LaTeX probe + conda note (broken conda texlive-core `latex` shadowed the mathtext fallback), `music.duck` option.
- L4 evidence: worker mxgszk54-1-ukec (src/colabgram/progress.py, render.py stages, director on_scene hook, tests/test_progress.py, README note); 416 fast passed; render_jobs tests/test_progress.py 1 passed; live display captured with `script` on examples/social_vertical.yaml (capped scope): spinner frames cycle, percent 0→100 by stage, all stages listed with ✓ and times, no Manim/ffmpeg noise, stdout `rendered <path>`, shell oom_kill 0. Known limit: percent moves per finished stage, not inside a scene.
- L5 user (verbatim): "podemos cambiar el color violeta por el color más suave como el gif de gram o el verde"; decision (verbatim label): "Combinado" — spinner and bar in soft Gram violet #c08cf0 (no bold, truecolor forced on terminals so it is not rounded to #af87ff), finished ✓ in banner green #63d6a8. Evidence: 417 fast passed; real TTY check without COLORTERM emits only 38;2 truecolor escapes.
