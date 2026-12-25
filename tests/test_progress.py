"""Render progress display (odd/tasks/render-progress.md S1-S3): stages, honest percentage,
plain lines off a terminal, a live wave-and-bar display on one. Fast tests stub the pipeline."""

from __future__ import annotations

import io
import re
from pathlib import Path

import pytest
from rich.console import Console
from rich.live import Live
from typer.testing import CliRunner

from colabgram import ScriptError, Video
from colabgram.cli import app

runner = CliRunner()
LINE = re.compile(r"^([✓✗]) (.+?)  (\d+\.\ds|\d\d:\d\d)(?:  (\d+)%)?$")


def _stub_pipeline(monkeypatch, tmp_path, fail_at=None):
    """Replace every heavy step (voice, Manim, ffmpeg) with a fast fake; record what ran."""
    import colabgram.render as render
    from colabgram.voice import subtitles, tts

    ran: list[str] = []

    def synthesize_all(texts, voice, workdir):
        ran.append("tts")
        return [Path(workdir) / f"say-{i}.wav" if t else None for i, t in enumerate(texts)]

    class FakeScene:
        def __init__(self, script, voice_seconds, on_scene=None):
            self.script, self.on_scene = script, on_scene
            movie = tmp_path / "partial.mp4"
            self.renderer = type("R", (), {"file_writer": type("W", (), {"movie_file_path": str(movie)})})
            self.director = type("D", (), {"voice_starts": [], "scene_ends": [1.0], "footer_lift": 0.0})

        def render(self):
            for index, item in enumerate(self.script["scenes"]):
                self.on_scene(index, item)
                if index == fail_at:
                    raise ScriptError(f"scene {index + 1} ({item['type']}): boom")
                self.director.voice_starts.append(float(index) if item.get("say") else None)
            (tmp_path / "partial.mp4").write_bytes(b"video")

    def write(name):
        def fake(*args, **kwargs):
            ran.append(name)
            Path(args[-1] if name != "burn" else args[3]).write_bytes(b"x")
        return fake

    monkeypatch.setattr(tts, "synthesize_all", synthesize_all)
    monkeypatch.setattr(render, "preflight", lambda music: None)
    monkeypatch.setattr(render, "media_duration", lambda path: 1.0)
    monkeypatch.setattr(render, "ColabgramScene", FakeScene)
    monkeypatch.setattr(render, "mix_audio", write("mix"))
    monkeypatch.setattr(subtitles, "burn", write("burn"))
    monkeypatch.setattr(render, "write_gif", write("gif"))
    monkeypatch.setattr(render, "write_thumbnail", write("thumbnail"))
    return ran


def _lines(stderr: str) -> list[tuple[str, str, int | None]]:
    parsed = []
    for line in stderr.splitlines():
        match = LINE.match(line)
        assert match, line
        mark, label, _, pct = match.groups()
        parsed.append((mark, label, int(pct) if pct else None))
    return parsed


FULL = """\
voice: piper
music: ambient
subtitles: burn
export: [gif, thumbnail]
scenes:
  - title: Hola
    say: uno
  - plot: {fn: "x", range: [0, 1]}
    say: dos
  - wait: 1
"""


def test_cli_render_lists_every_stage_with_an_honest_percentage(tmp_path, monkeypatch):
    ran = _stub_pipeline(monkeypatch, tmp_path)
    script = tmp_path / "clase.yaml"
    script.write_text(FULL, encoding="utf-8")
    result = runner.invoke(app, ["render", str(script)])
    assert result.exit_code == 0, result.output
    assert result.stdout == f"rendered {tmp_path / 'clase.mp4'}\n"  # stdout contract unchanged
    lines = _lines(result.stderr)
    assert [(mark, label) for mark, label, _ in lines] == [
        ("✓", "voz (piper) 2 clips"),
        ("✓", "escena 1/3 title"),
        ("✓", "escena 2/3 plot"),
        ("✓", "escena 3/3 wait"),
        ("✓", "mezcla (música + voz)"),
        ("✓", "subtítulos"),
        ("✓", "GIF"),
        ("✓", "miniatura"),
    ]
    percents = [pct for _, _, pct in lines]
    assert percents == sorted(percents) and len(set(percents)) == len(percents)
    assert percents[-1] == 100
    assert ran == ["tts", "mix", "burn", "gif", "thumbnail"]


@pytest.mark.parametrize(
    ("video", "expected"),
    [
        ({}, ["escena 1/2 title", "escena 2/2 wait"]),
        ({"music": "focus"}, ["escena 1/2 title", "escena 2/2 wait", "mezcla (música)"]),
        ({"export": ["gif"]}, ["escena 1/2 title", "escena 2/2 wait", "GIF"]),
    ],
)
def test_video_render_shows_only_the_stages_that_run(tmp_path, monkeypatch, capsys, video, expected):
    _stub_pipeline(monkeypatch, tmp_path)
    v = Video(**video)
    v.title("Hola")
    v.wait(1)
    out = v.render(tmp_path / "v.mp4")
    assert out == tmp_path / "v.mp4" and out.exists()
    captured = capsys.readouterr()
    assert captured.out == ""
    lines = _lines(captured.err)
    assert [label for _, label, _ in lines] == expected
    assert lines[-1][2] == 100


def test_voice_stage_names_engine_and_a_single_clip(tmp_path, monkeypatch, capsys):
    _stub_pipeline(monkeypatch, tmp_path)
    v = Video(voice="edge")
    v.title("Hola").say("hola")
    v.render(tmp_path / "v.mp4")
    labels = [label for _, label, _ in _lines(capsys.readouterr().err)]
    assert labels == ["voz (edge) 1 clip", "escena 1/1 title", "mezcla (voz)"]


def test_cli_render_failure_marks_the_stage_and_keeps_the_error(tmp_path, monkeypatch):
    _stub_pipeline(monkeypatch, tmp_path, fail_at=1)
    script = tmp_path / "clase.yaml"
    script.write_text("scenes:\n  - title: Hola\n  - wait: 1\n", encoding="utf-8")
    result = runner.invoke(app, ["render", str(script)])
    assert result.exit_code == 1
    assert result.stdout == ""
    *stages, error = result.stderr.splitlines()
    assert [(mark, label) for mark, label, _ in _lines("\n".join(stages))] == [
        ("✓", "escena 1/2 title"),
        ("✗", "escena 2/2 wait"),
    ]
    assert error == "error: scene 2 (wait): boom"
    assert not (tmp_path / "clase.mp4").exists()


def _terminal() -> tuple[Console, io.StringIO]:
    buffer = io.StringIO()
    return Console(file=buffer, force_terminal=True, width=100, color_system="truecolor"), buffer


def test_terminal_shows_a_live_wave_bar_and_finished_stages():
    from colabgram.progress import RenderProgress

    console, buffer = _terminal()
    with RenderProgress(3, console=console) as progress:
        progress.start("voz (piper) · 2 clips")
        progress.start("escena 1/2 · title")
        assert progress.percent == 33
        progress.start("escena 2/2 · plot")
        assert progress.percent == 66
    assert progress.percent == 100
    screen = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", buffer.getvalue())
    assert "✓ voz (piper) 2 clips" in screen
    assert "✓ escena 1/2 title" in screen and "✓ escena 2/2 plot" in screen
    assert "100%" in screen and "●" in screen and "∿" in screen
    assert "\x1b[38;2;192;140;240m●" in buffer.getvalue()  # the dot in the soft brand violet
    Live(console=console).start()  # the display was stopped: a new one may start


def test_terminal_error_closes_the_live_display():
    from colabgram.progress import RenderProgress

    console, buffer = _terminal()
    with pytest.raises(ScriptError):
        with RenderProgress(2, console=console) as progress:
            progress.start("escena 1/2 · title")
            progress.start("escena 2/2 · plot")
            raise ScriptError("boom")
    assert progress.percent == 50
    assert "✗ escena 2/2 plot" in re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", buffer.getvalue())
    live = Live(console=console)
    live.start()  # raises LiveError if the failed display were still active
    live.stop()


@pytest.mark.render
def test_real_render_prints_its_stages(tmp_path, capsys):
    v = Video(background="plain")
    v.wait(0.2)
    v.wait(0.2)
    v.render(tmp_path / "tiny.mp4", quality="draft")
    lines = _lines(capsys.readouterr().err)
    assert [label for _, label, _ in lines] == ["escena 1/2 wait", "escena 2/2 wait"]
    assert lines[-1][2] == 100


def test_terminal_colors_are_soft_gram_violet_and_green_checks():
    from colabgram.progress import RenderProgress

    console, buffer = _terminal()
    with RenderProgress(2, console=console) as progress:
        progress.start("escena 1/2 · title")
        progress.start("escena 2/2 · plot")
    out = buffer.getvalue()
    violet, green = "38;2;192;140;240", "38;2;99;214;168"
    assert violet in out  # wave and bar keep the exact Gram violet
    assert f"1;{violet}" not in out  # no bold: the spot stays soft
    assert re.search(rf"\x1b\[{green}m✓", out)  # finished stages are green
