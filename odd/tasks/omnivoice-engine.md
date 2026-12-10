# ColabGram: OmniVoice engine, `speed` and `pause_ms`

Branch feat/omnivoice-engine from main (9a1b0ae). Voice engines today: edge/piper in an if/else (src/colabgram/voice/tts.py:74-96), keys only engine+voice (script.py normalize_voice), one clip per scene.
Engine research and ear-validated settings live in /home/jjgu/PROYECTO/CLAUDE/VOICE-LAB (README "Conclusion", NEXT.md).

## Specs

- S1 Request (verbatim): "si retomemos el proyecto de colabgram y sigamos mejorando nuestra libreria ahora lo vere mucho más robusta con omnivoice que obtenimos, vamos con el plan y la estrategia de incluir esta libreria adicional y hacer que sea flexible para una elección y en la instalación sea eficiente"
- S2 New engine `omnivoice` (VOICE-LAB decision, verbatim): "omnivoice es super más realista, entonces que pulir lo de omnivoice y dejemos como secundario a chaterbox y kokoro". Default voice = the user's chosen clone prompt (VOICE-LAB samples/omnivoice_voice_auto.pt, picked "omnivoice_auto.wav"), shipped in the package; a `.pt` path is also accepted. Ear-validated settings: num_step 32 ("no pronuncia bien el 1.5" with 16), normalize_text off (`para` "lo lee mejor el 1.5 como lo restante").
- S3 Pauses (verbatim): "esta excelente el split450ms y el 450 ms dejarlo como parametro configurable pero esta excelente" — omnivoice speaks each sentence of a scene separately and joins them with `pause_ms` of silence, default 450; still one clip per scene.
- S4 Efficient install (S1 "en la instalación sea eficiente"): separate extra `colabgram[omnivoice]`; `[voice]` (edge, piper) unchanged so edge/piper users never install torch; the missing-package error names the right extra.
- S5 Flexible choice (S1 "flexible para una elección"): engines dispatched per engine instead of the if/else, so Chatterbox/Kokoro can be added later. Decision (verbatim label): "Después (Recomendado)" — Chatterbox and Kokoro are NOT in this feature.
- S6 Default engine (verbatim label): "Seguir con edge (Recomendado)" — a script without `voice` still uses edge.
- S7 `speed` (verbatim label): "Todos (Recomendado)" — `voice.speed` for edge (rate), piper (length_scale) and omnivoice; omnivoice default 0.95 ("la velocidad esta entre 0.9 y 1.0"), edge/piper default 1.0.
- S8 No NVIDIA GPU (verbatim label): "Usar CPU con aviso (Recomendado)" — omnivoice runs on CPU and the progress line says so.

## Tasks

- T1 [S7] `speed` key for edge and piper: validation, rate/length_scale, serialize, docs, tests — inline — done (2725bb5)
- T2 [S2-S6, S8] engine dispatch + `omnivoice` engine (bundled prompt, `.pt` path, sentence split + `pause_ms`, CPU notice), `[omnivoice]` extra, docs, tests — worker mxh5dr9y-5-v48b — done (see L5)
- T3 [S2, S3, S8] real render of a Spanish script with omnivoice in a capped scope; user listens — parent — done (L6, L9)

## Log

- L1 (user, verbatim): see S1.
- L2 decisions (verbatim labels): "Seguir con edge (Recomendado)"; "Todos (Recomendado)"; "Usar CPU con aviso (Recomendado)"; "Después (Recomendado)".
- L4 T1 evidence: RED 12 failed (new speed tests + docs); GREEN `.venv/bin/pytest -q -m "not render"` 428 passed. speed 1 is dropped from the normalized voice so existing scripts and their serialization are unchanged; edge rate = round((speed-1)*100) %, piper length_scale = model length_scale / speed.
- L3 evidence (VOICE-LAB): omnivoice 0.2.1 runs on Python 3.13 with torch 2.6.0 cu124 (driver 550); ~16 s of narration in ~4 s on an RTX 3060, 6.6 s split in 4 sentences; peak VRAM < 4 GiB; ~9 GB installed; model k2-fsa/OmniVoice (~3 GB) via Hugging Face cache.
- L5 T2 evidence (worker mxh5dr9y-5-v48b, context backstop): RED 34 failed in test_voice/test_docs; GREEN parent rerun `.venv/bin/pytest -q -m "not render"` 456 passed, 37 deselected. Real OmniVoice/torch calls only faked so far; T3 checks them. Bundled voice src/colabgram/voice/colabgram.pt = VOICE-LAB samples/omnivoice_voice_auto.pt (11165 bytes).
- L6 T3 evidence (parent): .[omnivoice] installed into .venv in 1m19s from the pip cache (torch 2.6.0+cu124, cuda True, numpy 2.5.5, manim 0.22.1, `pip check` clean, .venv 6.5G). `clg render /tmp/colabgram-omni/omni.yaml -q draft` (voice: omnivoice, 3 scenes, multi-sentence say with "1.5" and "f prima de x") in a 6000M capped scope: exit 0, `✓ voz (omnivoice) 3 clips 13:13` (first ~3 GB model download), scenes 1.0/4.2/2.3 s, mix 0.7 s; omni.mp4 25.2 s with video+audio streams, omni.srt written. Waiting on the user listening.
- L7 verify (gentle-ai-verify mxh657ev-6-xvgf): S1-S8 met, no blockers. Findings fixed: 1 (medium) ScriptError raised inside except kept the model alive through __context__ -> errors now raised after the except block; 2 omnivoice generate pins num_step=32, normalize_text=False; 4 README says install PyTorch first. Finding 3 (CPU label flashes before the missing-package error) left as is: cosmetic, final error correct. RED 2 failed with the old tts.py; GREEN 458 passed.
- L8 native review (RDD, escalate item 5), lineage review-1ece66ae6f33678f over 2725bb5..d2c675c (lenses risk, resilience, reliability): first group admission refused (risk reviewer declared inspection completed while its evidence said it could not inspect); user authorized the rerun ("Sí, correrlos"); rerun approved, acknowledgement completed (authority burned). Delivery follows ordinary repository policy.
- L9 user listening of omni.mp4 (verbatim label): "Bien, como en VOICE-LAB". Delivery (verbatim label): "Un PR con los 4 commits (Recomendado)".
