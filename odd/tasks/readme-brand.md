# ColabGram README brand: banner, logo, install and contribution guide

Branch docs/readme-brand from main (0762e63, v0.4 merged). Design source: design/colabgram-readme-banner/03-wordmark-stage.html (chosen artboard).
Renders only through an isolated systemd scope run by the parent (skill render-jobs); workers never render.

## Specs

- S1 Brand: "incluir un logo y cambiar el estilo del nombre ColabGram, usando un estilo con logo o gif tipo gentle shell y colores de Pi agent". Decisions: banner "Ambas ideas combinadas" (animated logo made with ColabGram + terminal typing); name "ColabGram solo en marca" (package, CLI, imports stay `colabgram`).
- S2 Chosen design = artboard 03 as finally approved: wordmark "Colab"+"Gram" (Gram in violet), soft grid background ("la primera version de fondo del # 03 más la regillas pero más suave las lineas"), only the horizontal x axis with arrow and evenly spaced ticks including the first one ("falta un linea inicial vertical"), no y axis and no x/y labels, thinner curves ("la cuarva un poco menos el grosor"), green point riding the curve with its tangent ("el punto verde como si fuera una derivada o gradiente") and `m = f′(x)`, terminal strip typing `colabgram render clase.yaml` then `✓ clase.mp4 · clase.srt · clase.gif`. Pi dark palette.
- S3 "generemos todo lo requerido y actualicemos el readme, con todo los requisitos para instalar y para subir a la main": banner GIF (900x506) rendered with ColabGram/Manim, logo SVG, README header (banner, ColabGram title, tagline, badges, nav), complete install requirements, and how to contribute/deliver to main.

## Tasks

- T1 [S1,S2] banner scene script + logo SVG — worker — done
- T2 [S2] render banner GIF in a capped scope, visual check — parent — done
- T3 [S3] README header, install requirements, contributing to main; pyproject version — worker — done

## Log

- L1 (user, verbatim): "antes de continuar podemos afinar el readme.md, para incluir un logo y cambiar el estilo del nombre ColabGram, usando un estilo con logo o gif tipo gentle shell y colores de Pi agent"
- L2 iterations (verbatim): "el #03 me parece genial pero añadirle el fondo de regillas del # 02 y en la linea horizontal como si fuese un  la linea de un plano cartesiano con el punto verde como si fuera una derivada o gradiente"; "las regillas se vea menos notorio"; "solo con la linea horizontal quedaba bien ... si quitamos los textos X, Y como tambien la linea vertical y la cuarva un poco  menos el grosor"; "falta un linea inicial vertical".
- L3 (user, verbatim): "me parece genial esta versión generemos todo lo requerido y actualicemos el readme, con todo los requisitos para instalar y para subir a la main"
- L4 inconsistency: pyproject version 0.1.0 while README announces 0.4.
- L5 evidence: worker mxfrq2mp-6-1y0m wrote scripts/brand_banner.py, logo SVG, README header/Install/Contributing, version 0.4.0 (pyproject + __init__ by parent). Parent rendered the banner in a capped systemd scope: colabgram-banner.gif 900x506, 90 frames, 522 KB; frames checked against artboard 03; shell oom_kill 0. Fast suite 406 passed.
- L6 native review review-f4e1e5ab89034405 (origin/main..7e79f21, readability/reliability): approved, closed. Applied: R3-001 (__version__ asserted equal to pyproject), R2-004 (artboard 03 text says x axis only), R3-002 partly (README local asset paths and nav anchors must resolve). Left as follow-ups: R2-001 glyph-index magic in brand_banner typing, R2-002 redundant copy in partial(), R2-003 unnamed artboard constants, R3-002 unit tests for banner helpers.
- L7 session paused (user, verbatim): "guadalo como sesion luego retomamos". State: branch docs/readme-brand = origin/main + 7e79f21 + 041b38d (+ this note), not pushed; local `main` is stale (at PR #2), run `git switch main && git pull` after merging. Next, when the user asks:
  1. Push docs/readme-brand and open the PR to main (user's call); check banner/badges on GitHub.
  2. PyPI prep (consulted, deferred "más adelante"): LICENSE file, authors/keywords/classifiers/[project.urls], absolute raw.githubusercontent URL for the README banner, verify wheel ships every non-.py asset in a clean venv, TestPyPI first, Trusted Publishing workflow on tags. Name `colabgram` free on PyPI (404 at check time).
  3. CLI short name (consulted, informative): keep `colabgram` and add alias `clg = "colabgram.cli:app"` in [project.scripts] (recommended); ~33 doc mentions only if renaming instead; banner text re-render if renamed.
  4. Follow-ups: brand_banner R2-001/R2-002/R2-003, helper tests (R3-002); v0.4 review advisories R2-001, R3-002, R4-001 (GIF memory), R4-002 (export after mp4) in odd/tasks/colabgram-v0-4.md L15.
  5. Roadmap next: v0.5 topic library.
