# Generate a script with an LLM

`colabgram generate "prompt"` asks a language model to write a colabgram script, validates
it exactly like `colabgram check` and saves it only when it is valid. You review the YAML,
edit it if you like, and then render it yourself.

```bash
clg generate "explica la derivada como la pendiente de la recta tangente"
# ok: wrote guion.yaml (6 scenes, theme aurora) after 1 attempt(s)
# render with: clg render guion.yaml
clg render guion.yaml -q draft
```

## Usage

```bash
colabgram generate PROMPT [-o guion.yaml] [--force] [--provider anthropic|openai|ollama]
                          [--model M] [--theme T] [--format F]
```

| Option | Default | Meaning |
|---|---|---|
| `-o`, `--output` | `guion.yaml` | file to create |
| `--force` | off | overwrite an existing file (without it the command refuses, like `new`) |
| `--provider` | `anthropic` | `anthropic`, `openai` or `ollama` |
| `--model` | the provider's default | any model name the provider accepts |
| `--theme` | the model's choice | force a theme (`colabgram themes`); it is also asked of the model |
| `--format` | the model's choice | force `landscape`, `vertical` or `square`; also asked of the model |

On failure nothing is written, the command prints `error: <message>` and exits 1.
An unknown `--theme` or `--format`, or an `-o` whose directory does not exist, fails before
any request to the model.

## Providers and API keys

| Provider | API | Key / host | Default model |
|---|---|---|---|
| `anthropic` | Messages API | `ANTHROPIC_API_KEY` | `claude-sonnet-4-5` |
| `openai` | Chat Completions | `OPENAI_API_KEY` | `gpt-4o` |
| `ollama` | local `/api/chat` | no key; `OLLAMA_HOST` (default `http://localhost:11434`) | `llama3.1` |

Keys are read only from the environment, at call time. They are never written to disk, to
the YAML or to an error message. A missing key fails before any request:
`error: set ANTHROPIC_API_KEY to use --provider anthropic`.

```bash
export ANTHROPIC_API_KEY=...            # or OPENAI_API_KEY for --provider openai
clg generate "bubble sort paso a paso"
clg generate "how a neural network learns" --provider openai --model gpt-4o-mini
clg generate "la segunda ley de Newton" --provider ollama --model qwen2.5
```

HTTP uses only the Python standard library: no SDK and no extra dependency.

## What the model sees

The system prompt is small and built from the script contract itself:

- the top-level keys (`theme`, `pace`, `music`, `voice`, `format`, ...) and their values;
- the core primitives (`title`, `text`, `bullets`, `equation`, `plot`, `shape`, `wait`) and
  the style primitives, with every parameter, its kind, default and choices;
- the 2-3 [library](library.md) topics whose title and description best match your prompt,
  as complete example scripts, plus the primitives those examples use.

The model is told to answer with YAML only, to write the on-screen text and the `say`
narration in the language of your prompt, and never to use file paths. A fenced answer
(```` ```yaml ````) or one with a sentence before the YAML is accepted: the fence and the
leading prose are removed.

## Validation and attempts

Every answer is parsed and validated with the same rules as `colabgram check`. When it is
invalid, the model gets its own answer back with the exact error and is asked again:

```
The script is invalid: scene 2 (plot): unknown parameter 'rnge'; valid: fn, range, label, color. Answer with the corrected full YAML only.
```

At most 3 model calls are made. After the third invalid answer the command exits 1 with
`error: no valid script after 3 attempts; last error: <error>` and writes nothing. Only a
script that passes `colabgram check` is ever saved; it is written in colabgram's normalized
form, so comments from the model are not kept.

## Safety

- `music` may only be a preset (`ambient`, `curious`, `focus`, `uplifting`) or absent; an
  audio file path is rejected.
- `voice` may only be an engine (`edge`, `piper`, `omnivoice`) or a named voice such as
  `es-MX-DaliaNeural`; `.onnx` / `.pt` model files and paths are rejected.
- Plot expressions go through colabgram's safe math evaluator, as in any script.

Add your own music file or voice model by editing the saved YAML afterwards.

## Examples

Español:

```bash
clg generate "explica qué es una derivada para bachillerato" --theme ink
clg generate "el teorema de Pitágoras en un short" --format vertical -o pitagoras.yaml
```

English:

```bash
clg generate "explain binary search to beginners" --theme neon
clg generate "what is a Fourier series" --provider openai -o fourier.yaml --force
```
