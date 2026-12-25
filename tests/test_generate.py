"""v0.7.0 generate, T3 (S1, S5, S6): the repair loop and the CLI command (fast, no network)."""

from __future__ import annotations

import pytest
from typer.testing import CliRunner

from colabgram.cli import app
from colabgram.generate import providers

runner = CliRunner()

VALID = """\
theme: aurora
scenes:
  - title: {text: "Derivadas", subtitle: "La pendiente"}
  - text: "La derivada mide el cambio."
"""
BAD_PARAM = """\
scenes:
  - plot: {fn: 'x', rnge: [0, 1]}
"""
BAD_PARAM_ERROR = "scene 1 (plot): unknown parameter 'rnge'; valid: fn, range, label, color"


@pytest.fixture
def fake(monkeypatch):
    """Replace the provider call: records each call and returns the scripted answers."""

    class Fake:
        def __init__(self):
            self.answers: list[str] = []
            self.calls: list[dict] = []

        def __call__(self, provider, model, system, messages, timeout=None):
            self.calls.append({"provider": provider, "model": model, "system": system,
                               "messages": [dict(m) for m in messages]})
            return self.answers.pop(0)

    stub = Fake()
    monkeypatch.setattr(providers, "complete", stub)

    def no_network(*_args, **_kwargs):
        raise AssertionError("network request attempted")

    monkeypatch.setattr(providers, "_post", no_network)
    return stub


def _generate(tmp_path, *args):
    target = tmp_path / "guion.yaml"
    return target, runner.invoke(app, ["generate", "explica la derivada", "-o", str(target), *args])


def test_valid_first_answer_is_saved_and_passes_check(tmp_path, fake):
    fake.answers = [VALID]
    target, result = _generate(tmp_path)
    assert result.exit_code == 0, result.output
    assert result.stdout == (
        f"ok: wrote {target} (2 scenes, theme aurora) after 1 attempt(s)\n"
        f"render with: clg render {target}\n"
    )
    assert len(fake.calls) == 1
    call = fake.calls[0]
    assert call["provider"] == "anthropic" and call["model"] is None
    assert call["messages"] == [{"role": "user", "content": "explica la derivada"}]
    assert "You write colabgram video scripts" in call["system"]
    checked = runner.invoke(app, ["check", str(target)])
    assert checked.exit_code == 0
    assert checked.stdout == "ok: 2 scenes, theme aurora\n"


@pytest.mark.parametrize("answer", [
    f"```yaml\n{VALID}```\n",
    f"```\n{VALID}```",
    f"Here is your script:\n\n```yml\n{VALID}```\nEnjoy!",
    f"Here is your script:\n{VALID}",
])
def test_fenced_or_prefixed_yaml_is_accepted(tmp_path, fake, answer):
    fake.answers = [answer]
    target, result = _generate(tmp_path)
    assert result.exit_code == 0, result.output
    assert runner.invoke(app, ["check", str(target)]).stdout == "ok: 2 scenes, theme aurora\n"


def test_invalid_then_valid_sends_the_exact_error_back(tmp_path, fake):
    fake.answers = [BAD_PARAM, VALID]
    target, result = _generate(tmp_path)
    assert result.exit_code == 0, result.output
    assert result.stdout.startswith(f"ok: wrote {target} (2 scenes, theme aurora) after 2 attempt(s)\n")
    assert len(fake.calls) == 2
    assert fake.calls[1]["messages"] == [
        {"role": "user", "content": "explica la derivada"},
        {"role": "assistant", "content": BAD_PARAM},
        {"role": "user", "content": f"The script is invalid: {BAD_PARAM_ERROR}. "
                                    "Answer with the corrected full YAML only."},
    ]


def test_three_invalid_answers_exit_1_and_write_nothing(tmp_path, fake):
    fake.answers = [BAD_PARAM, BAD_PARAM, BAD_PARAM, VALID]
    target, result = _generate(tmp_path)
    assert result.exit_code == 1
    assert result.stdout == ""
    assert result.stderr == (
        f"error: no valid script after 3 attempts; last error: {BAD_PARAM_ERROR}\n"
    )
    assert len(fake.calls) == 3
    assert not target.exists()


def test_invalid_yaml_is_retried(tmp_path, fake):
    fake.answers = ["scenes: [unclosed\n", VALID]
    _, result = _generate(tmp_path)
    assert result.exit_code == 0, result.output
    last = fake.calls[1]["messages"][-1]["content"]
    assert last.startswith("The script is invalid: invalid YAML: ")
    assert last.endswith(". Answer with the corrected full YAML only.")


def test_theme_and_format_overrides_are_applied_and_requested(tmp_path, fake):
    fake.answers = [VALID]
    target, result = _generate(tmp_path, "--theme", "fruit", "--format", "vertical",
                               "--provider", "ollama", "--model", "qwen2.5")
    assert result.exit_code == 0, result.output
    assert "(2 scenes, theme fruit)" in result.stdout
    call = fake.calls[0]
    assert call["provider"] == "ollama" and call["model"] == "qwen2.5"
    assert call["messages"][0]["content"] == (
        "explica la derivada\n\nUse theme fruit. Use format vertical."
    )
    text = target.read_text(encoding="utf-8")
    assert "theme: fruit" in text and "format: vertical" in text


@pytest.mark.parametrize("music, error", [
    ("song.mp3", "'music' must be a preset (ambient, curious, focus, uplifting) or absent; "
                 "a generated script cannot use audio files"),
    ("{source: /tmp/x.wav, volume: 0.2}",
     "'music' must be a preset (ambient, curious, focus, uplifting) or absent; "
     "a generated script cannot use audio files"),
])
def test_music_file_path_is_rejected(tmp_path, fake, music, error):
    answer = f"music: {music}\n{VALID}"
    fake.answers = [answer] * 3
    target, result = _generate(tmp_path)
    assert result.exit_code == 1
    assert result.stderr == f"error: no valid script after 3 attempts; last error: {error}\n"
    assert not target.exists()


@pytest.mark.parametrize("voice", [
    "{engine: piper, voice: models/es.onnx}",
    "{engine: omnivoice, voice: /home/me/voz.pt}",
    "mi/voz.onnx",
])
def test_voice_model_path_is_rejected(tmp_path, fake, voice):
    fake.answers = [f"voice: {voice}\n{VALID}"] * 3
    target, result = _generate(tmp_path)
    assert result.exit_code == 1
    assert result.stderr == (
        "error: no valid script after 3 attempts; last error: 'voice' must be an engine "
        "(edge, piper, omnivoice) or a named voice like 'es-MX-DaliaNeural'; "
        "a generated script cannot use voice model files\n"
    )
    assert not target.exists()


def test_preset_music_and_named_voice_are_allowed(tmp_path, fake):
    fake.answers = [f"music: ambient\nvoice: {{engine: edge, voice: es-MX-DaliaNeural}}\n{VALID}"]
    target, result = _generate(tmp_path)
    assert result.exit_code == 0, result.output
    assert runner.invoke(app, ["check", str(target)]).exit_code == 0


def test_refuses_overwrite_without_force_and_overwrites_with_it(tmp_path, fake):
    target = tmp_path / "guion.yaml"
    target.write_text("mine", encoding="utf-8")
    fake.answers = [VALID]
    result = runner.invoke(app, ["generate", "x", "-o", str(target)])
    assert result.exit_code == 1
    assert result.stderr == f"error: '{target}' already exists (use --force to overwrite)\n"
    assert target.read_text(encoding="utf-8") == "mine"
    assert fake.calls == []
    result = runner.invoke(app, ["generate", "x", "-o", str(target), "--force"])
    assert result.exit_code == 0, result.output
    assert target.read_text(encoding="utf-8") != "mine"


def test_default_output_is_guion_yaml(tmp_path, fake, monkeypatch):
    monkeypatch.chdir(tmp_path)
    fake.answers = [VALID]
    result = runner.invoke(app, ["generate", "x"])
    assert result.exit_code == 0, result.output
    assert (tmp_path / "guion.yaml").is_file()


def test_missing_key_surfaces_the_provider_error(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    def no_network(*_args, **_kwargs):
        raise AssertionError("network request attempted")

    monkeypatch.setattr(providers, "_post", no_network)
    target, result = _generate(tmp_path)
    assert result.exit_code == 1
    assert result.stdout == ""
    assert result.stderr == "error: set ANTHROPIC_API_KEY to use --provider anthropic\n"
    assert not target.exists()


def test_unknown_provider_exits_1(tmp_path, fake):
    target, result = _generate(tmp_path, "--provider", "gemini")
    assert result.exit_code == 1
    assert result.stderr == (
        "error: unknown provider 'gemini'; valid: anthropic, openai, ollama\n"
    )
    assert fake.calls == []
    assert not target.exists()


def test_help_lists_generate():
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "generate" in result.stdout


_LEVELS = ['&a0 ["l","l","l","l","l","l","l","l","l"]'] + [
    f"&a{i} [" + ",".join([f"*a{i - 1}"] * 9) + "]" for i in range(1, 6)]  # 9**6 leaves: safe size
_ALIAS = "[" + ", ".join(_LEVELS) + "]"


@pytest.mark.parametrize("snippet", [
    f"palette: {{primary: {_ALIAS}}}",
    f"voice: {{engine: edge, voice: {_ALIAS}}}",
    f"subtitles: {_ALIAS}",
    f"background: {{style: {_ALIAS}}}",
])
def test_alias_expansion_error_is_bounded(tmp_path, fake, snippet):  # S6: untrusted answer
    fake.answers = [f"{snippet}\nscenes:\n  - text: hi\n"] * 3
    target, result = _generate(tmp_path)
    assert result.exit_code == 1 and not target.exists()
    assert len(result.output) < 2000
    assert all(len(m["content"]) < 5000 for c in fake.calls for m in c["messages"])


@pytest.mark.parametrize("theme", ["[1]", "{a: 1}"])
def test_non_text_theme_gets_a_repair_round(tmp_path, fake, theme):  # S6: no traceback
    fake.answers = [f"theme: {theme}\nscenes:\n  - text: hi\n", VALID]
    target, result = _generate(tmp_path)
    assert result.exit_code == 0 and len(fake.calls) == 2
    assert "unknown theme" in fake.calls[1]["messages"][-1]["content"]


@pytest.mark.parametrize(("args", "message"), [
    (["--theme", "nope"], "error: unknown theme 'nope'; valid themes: "),
    (["--format", "wide"], "error: unknown format 'wide'; valid: landscape, vertical, square\n"),
])
def test_invalid_override_fails_before_any_model_call(tmp_path, fake, args, message):  # S5
    target, result = _generate(tmp_path, *args)
    assert result.exit_code == 1 and not target.exists() and fake.calls == []
    assert result.stderr.startswith(message)


def test_missing_output_directory_fails_before_any_model_call(tmp_path, fake):  # S5
    target = tmp_path / "nodir" / "guion.yaml"
    result = runner.invoke(app, ["generate", "explica la derivada", "-o", str(target)])
    assert result.exit_code == 1 and fake.calls == []
    assert result.stderr == f"error: directory '{target.parent}' does not exist\n"
    assert not target.parent.exists()


@pytest.mark.parametrize("pace", [".nan", ".inf", "-.inf"])
def test_non_finite_pace_is_rejected(tmp_path, fake, pace):  # S6
    fake.answers = [f"pace: {pace}\nscenes:\n  - text: hi\n"] * 3
    target, result = _generate(tmp_path)
    assert result.exit_code == 1 and not target.exists() and len(fake.calls) == 3
    assert "'pace' must be a number > 0" in result.stderr


@pytest.mark.parametrize(("snippet", "message"), [  # non-text scalars keep their quoted wording
    ("theme: 1", "unknown theme '1'; valid themes: "),
    ("theme: null", "unknown theme 'None'; valid themes: "),
    ("subtitles: 3", "unknown subtitles mode '3'; valid: srt, burn"),
    ("background: {style: 3}", "unknown background style '3'; valid: "),
])
def test_check_non_text_scalar_message_unchanged(tmp_path, snippet, message):
    path = tmp_path / "v.yaml"
    path.write_text(f"{snippet}\nscenes:\n  - text: hi\n", encoding="utf-8")
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 1 and result.stderr.startswith(f"error: {message}")


@pytest.mark.parametrize("pace", [".nan", ".inf"])
def test_check_rejects_non_finite_pace(tmp_path, pace):  # A4 through check
    path = tmp_path / "v.yaml"
    path.write_text(f"pace: {pace}\nscenes:\n  - text: hi\n", encoding="utf-8")
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 1
    assert result.stderr == "error: 'pace' must be a number > 0 (2 = twice as slow)\n"


def test_empty_theme_override_fails_before_any_call(tmp_path, fake):  # A2 boundary
    target, result = _generate(tmp_path, "--theme", "")
    assert result.exit_code == 1 and fake.calls == [] and not target.exists()
    assert result.stderr.startswith("error: unknown theme ''; valid themes: ")


def test_output_parent_that_is_a_file_fails_before_any_call(tmp_path, fake):  # A3 wording
    parent = tmp_path / "ans.json"
    parent.write_text("{}", encoding="utf-8")
    result = runner.invoke(app, ["generate", "x", "-o", str(parent / "g.yaml")])
    assert result.exit_code == 1 and fake.calls == []
    assert result.stderr == f"error: '{parent}' is not a directory\n"
    assert parent.read_text(encoding="utf-8") == "{}"
