# colabgram v0.7.0 — `colabgram generate "prompt"`: an LLM writes a validated script

Status: IN PROGRESS on branch feat/colabgram-v0.7.0-generate (from main 4beefbb).
Roadmap: 0.6.0 (done, PR #12) -> 0.7.0 generate (this) -> 0.8.0 3D/motion -> 1.0 Studio -> 0.5.3.

## Specs

- S1 Request (roadmap, README): "`colabgram generate \"prompt\"`: LLM writes a validated script".
- S2 Provider (user choice, verbatim label): "Enchufable (varios)" — `--provider` with Anthropic, OpenAI and Ollama.
- S3 API key (user choice, verbatim label): "Solo variable de entorno (Recomendado)" — ANTHROPIC_API_KEY / OPENAI_API_KEY; never written to disk or into the YAML.
- S4 Catalog (user choice, verbatim label): "Núcleo + 2-3 plantillas parecidas (Recomendado)" — core and style primitives plus the engines of the 2-3 library templates that best match the prompt; small prompt.
- S5 Output (user choice, verbatim label): "Guarda el YAML validado (Recomendado)" — `clg generate "prompt" -o guion.yaml`; the user reviews it and then runs `clg render`; optional `--theme` and `--format`.
- S6 Validation (agent decision, explore L2): the generated YAML is validated with `normalize_script` before it is saved; on a ScriptError the YAML and the exact error go back to the model, at most 3 attempts; after the last failure nothing is written and the command exits 1 with the last error. Only a script that passes `colabgram check` is ever saved.

## Design (agent decisions, to refine per task)

- HTTP with the standard library (`urllib.request`, JSON): no new dependency, no SDK, no extra. One private seam per call (`_complete(provider, model, system, messages) -> str`) so tests run offline with a fake provider.
- Providers: `anthropic` (Messages API, header x-api-key from ANTHROPIC_API_KEY), `openai` (Chat Completions, Bearer OPENAI_API_KEY), `ollama` (local http://localhost:11434/api/chat, no key; host from OLLAMA_HOST when set). `--model` overrides each provider's default model. A missing key fails before any request with an actionable message naming the variable.
- Prompt: system text = contract summary built from `PRIMITIVES` (name, doc, params with kind/required/default/choices/doc) for the selected primitives + the top-level keys + 2-3 matching library templates as examples (keyword match of the prompt against topic title/description). The model answers with YAML only (fenced or plain; the fence is stripped).
- Safety: generated scripts may not set `music` file paths or `voice` model paths (only presets/engines); `safe_math` already guards expressions.
- `--force` like `new`; refuses to overwrite otherwise.

## Tasks

- T1 [S4] Contract description: build the per-primitive description from PRIMITIVES and pick primitives + example templates for a prompt. Tests without network.
- T2 [S2, S3] Providers over urllib with the `_complete` seam: request shape per provider, key from env, errors (missing key, HTTP error, empty answer). Tests with a fake urlopen.
- T3 [S5, S6] `generate` loop + CLI command (`-o`, `--force`, `--provider`, `--model`, `--theme`, `--format`) + repair attempts + safety; docs (README, docs/generate.md, CLI help). Tests with a fake provider.
- T4 Real run check with one provider the user has a key for (user-run), full fast suite, version 0.7.0.

## Log

- L1 (user, verbatim): "ok, continuemos que sigue?" then chose "Arrancar v0.7.0 generate (planificación)".
- L2 explore (my2dosg3): contract in primitives.py (7 core + 22 extension packages, ~107 primitives, ~376 params, ~211 `custom` documented only by doc strings); no machine-readable schema; `normalize_script` fail-fast with repair-friendly ScriptError messages; no LLM/HTTP dependency, no API-key handling; 82 library templates (Spanish `say`, `voice: edge`) usable as examples; tests mock external services through private seams and monkeypatch.
- L3 (user choices): S2-S5 above.
- L4 (2026-12-24 21:52): the shell was OOM-killed by a T3 verify running a billion-laughs YAML probe bare; render-jobs skill now isolates resource-abuse probes (a98699d).
- L5 re-verify T3 (my2ej9q9): S1, S3 met; S5, S6 blocked by B1: error messages in script.py printed rejected values in full, so YAML alias expansion in palette/voice/subtitles/background exhausted memory (exit 137 at 500M). Pre-existing, first reached by untrusted model output in `generate`. Fixed at the root with a bounded repr in script.py error messages. Advisories left open: A1 `theme: [1]` TypeError traceback (pre-existing, themes.py:174); A2 invalid --theme/--format caught only after 3 model calls; A3 `-o` into a missing directory gives a traceback after one call; A4 `pace: .nan/.inf` accepted (pre-existing).
- L6 A1-A4 fixed (f528471, verify my2gm0tf: A1-A4 met); its B1 (quotes dropped for non-text values) fixed in c5420e4; full fast suite 4439 passed. Version 0.7.0 (d5e89e6).
- L7 (user, verbatim): "las pruebas lo realizo despues cerremos por el momento la v 0.7" -> T1-T3 done; T4 real provider run deferred to the user.
