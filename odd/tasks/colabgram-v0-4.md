# colabgram v0.4 — voice-over, subtitles, social export

Builds on v0.3 (odd/tasks/colabgram-v0-3.md, merged in main 2d5ed82). Roadmap: "**0.4** voice-over (edge-tts or offline Piper) with subtitles, export for social media (9:16, square, GIF, thumbnail)".
Every new key is validated before rendering, round-trips through to_dict/from_dict/YAML, and is exposed by the Video API and CLI. Render checks only through scripts/render_jobs.py (one by one, RAM-gated).

## Specs

- S1 Voice-over: "Voz TTS = Ambos, elegible por script" (edge-tts online or offline Piper). Decision: "`say:` por escena" — "Cada escena lleva su texto hablado; la escena se alarga para que la animación dure lo mismo que la voz." Example accepted:
  ```yaml
  scenes:
    - title: { text: "Derivadas" }
      say: "Hoy vemos qué es una derivada"
    - plot: { fn: "x**2" }
      say: "La pendiente cambia en cada punto"
  ```
  Voice mixes with background music (music ducked under the voice). TTS engines are an optional extra; missing engine/network fails before rendering with an actionable message.
- S2 Piper models: "Descarga automática" — "La primera vez baja una voz en español a ~/.cache/colabgram (internet una sola vez); se puede pasar otro modelo por ruta."
- S3 Subtitles: "Ambos, elegible" — "Siempre un .srt junto al video, y `subtitles: burn` para quemarlos en el video (útil para redes)."
- S4 Formats: "export for social media (9:16, square ...)". Decision: "Re-maquetar" — "Se renderiza directo en el formato: textos y gráficos se reacomodan al cuadro vertical/cuadrado. Se ve nativo."
- S5 Extra outputs: GIF and thumbnail ("export for social media (... GIF, thumbnail)"). Decisions (L12): "Clave en el guion + flags CLI" — `export: [gif, thumbnail]` in the script and Video, `--gif` / `--thumbnail` in the CLI; thumbnail "Final de la 1ª escena"; GIF "Completo, resolución del video".
- S6 Contract and docs: unknown keys/values fail before rendering listing valid values; docs page(s), README, example script; fast contract tests per rule + render tests run with scripts/render_jobs.py.

## Tasks

- T1 [S1,S2,S6] `voice` + scene `say`, edge/piper engines, Piper auto-download, scenes stretched to voice, narration mixed under music — inline — done (commit below; 302 fast + 3 voice renders pass)
- T2 [S3,S6] .srt sidecar from `say` timings + `subtitles: burn` — inline — done (322 fast pass; render_jobs tests/test_subtitles.py: 3 passed)
- T3 [S4,S6] `format: landscape|vertical|square` with re-layout — worker — done (6e750f5 + L10 commit; 370 fast, 4 renders pass)
- T4 [S5,S6] GIF and thumbnail outputs — worker — done (397 fast, 2 export renders pass)
- T5 [S6] docs, README, example, render checks one by one — worker — done (401 fast; render_jobs 36/36; example rendered)

## Log

- L1 (user request, verbatim): "ok ya esta fusionada la version 0.3 a la main, continuemos" (next roadmap item v0.4).
- L2 constraint carried from v0.3 (verbatim): "para las pruebas de rednder a futuro no aplique todo en uno ya que me afectas la memoria" — renders only via scripts/render_jobs.py.
- L3 decisions (verbatim labels): Narración "`say:` por escena"; Subtítulos "Ambos, elegible"; Voces Piper "Descarga automática"; Formato redes "Re-maquetar".
- L4 Probe: ffmpeg has libass (subtitles) and palettegen; edge-tts 7.4.2 and piper-tts 1.9.0 wheels available for Python 3.13. Engram tools unavailable: this file is the only tracker.
- L5 T1 review-09f81ec143ff83b6 approved; verifier (mxfo2kmp-1-bawq) S1 met, S6 met, S2 blocker: piper .onnx path without .onnx.json passed check then crashed render. Fixed: config checked at validation, piper load/synthesis errors become ScriptError; regression tests added. Open product question (review R1): default engine is online edge when `voice` is omitted.
- L6 T2: top-level `subtitles: srt|burn` (default srt, omitted when serialized; Video(subtitles=...)); src/colabgram/voice/subtitles.py builds cues (≤84-char chunks, ≤2 lines of 42, sentence>comma>word breaks, time ∝ characters), writes `<video>.srt` whenever a scene has `say`, burns with ffmpeg libass using the bundled fonts dir and theme text color; theme resolution moved to themes.resolve_theme (director + burn). Evidence: `.venv/bin/pytest -q -m "not render"` 322 passed; `scripts/render_jobs.py tests/test_subtitles.py` summary: 3 passed, 0 failed, 0 aborted; test_voice stretch render re-run: 1 passed.
- L7 decision (verbatim label): default engine when `voice` is omitted = "edge (online, mejor calidad)"; review R1 closed as intended.
- L8 incident: sessions cut by OOM (journal: gentle-shell-*.service killed by the OOM killer 22:03, 22:16, 22:50, 23:33, 00:27). Cause: the shell service cgroup has memory.max 3 GiB, swap 0; renders run from the shell (parent or worker) shared it, while the runner only gated system MemAvailable. Fix: render_jobs runs each test in its own `systemd-run --user --scope` capped at --max-mb (4000), OOM status, exit 2 without a scope; skill: workers never render. Evidence: tests/test_render_jobs.py 7 passed (hog killed alone, shell oom_kill 0); render_jobs tests/test_subtitles.py 3 passed; 325 fast passed at a95a4a0. Verifier mxfp2x5b-2-btpp: checks 1-5 met; gap fixed next commit: a child process (ffmpeg) over the cap reported FAIL/1 -> now OOM/3 via the named scope Result; --max-mb <= 0 rejected.
- L9 T3 base (worker mxfp2gmz-1-u62u): format key, CLI --format, frame sizes, re-layout incl. content under the real title bottom. Evidence: 356 fast passed; render_jobs tests/test_format.py 3 passed (vertical, square, vertical+voice+burn), shell oom_kill 0.
- L10 decisions (verbatim labels): vertical plot shape = "Limitar alto ≈ ancho"; bottom band for burned subtitles = "Reservar solo si hay subtítulos".
- L11 T3 L10 decisions applied (worker mxfpdo7p-3-yocl): plot height capped at width when stage is taller than wide; with `subtitles: burn` stage bottom raised above burn_band (any format). Evidence: 370 fast passed; render_jobs 4 passed (vertical, square, vertical+voice+burn, burns_subtitles), shell oom_kill 0.
- L12 T4 decisions (verbatim labels): request = "Clave en el guion + flags CLI" (`export: [gif, thumbnail]` in YAML and Video(export=...), `--gif` / `--thumbnail` in CLI); thumbnail = "Final de la 1ª escena"; GIF = "Completo, resolución del video".
- L13 T4 (worker mxfpow6j-4-2k30): `export: [gif, thumbnail]` key + Video(export=) + CLI --gif/--thumbnail; src/colabgram/export.py writes <video>.gif (whole video, video size/fps, palettegen) and <video>.png (end of first scene, from final mp4) after mix and burn. Evidence: 397 fast passed; render_jobs tests/test_export.py 2 passed, shell oom_kill 0. Not built (nobody asked): string shorthand, GIF without mp4, GIF size cap.
- L14 T5 (worker mxfpylbo-5-rm3w): docs/voice.md, README v0.4 section + roadmap, examples/social_vertical.yaml, tests/test_docs.py. Evidence: 401 fast passed; scripts/render_jobs.py (all render tests) summary: 36 passed, 0 failed, 0 aborted, shell oom_kill 0; example rendered in a capped scope at draft: mp4/gif/png 480x854, 25.3 s, srt written; frames checked visually (plot ~square, burned subtitles in free bottom band).
- L15 native review review-c45e6dc174833a85 (a675ccf..d721878, lenses resilience/reliability/readability): approved, closed. Advisory: R2-001 private mix helpers imported by export.py; R3-001 CLI --gif/--thumbnail hid a falsy invalid `export` value -> fixed (flags merge only into an absent or list export; CLI test); R3-002 no test pins the thumbnail at end of scene 1 (render frame check suggested); R4-001 GIF palettegen holds all frames in memory (GB at high quality/long videos); R4-002 export failure after mp4 written exits with error and ffmpeg is not preflighted. Open follow-ups for the user: R2-001, R3-002, R4-001, R4-002.
