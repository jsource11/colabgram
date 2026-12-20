"""CLI through its public interface."""

from __future__ import annotations

from typer.testing import CliRunner

from colabgram.cli import app

runner = CliRunner()


def test_new_then_check(tmp_path):
    path = tmp_path / "guion.yaml"
    result = runner.invoke(app, ["new", str(path)])
    assert result.exit_code == 0
    assert result.stdout == f"created {path}\n"
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 0
    assert result.stdout == "ok: 6 scenes, theme aurora\n"


def test_new_refuses_overwrite_and_keeps_file(tmp_path):
    path = tmp_path / "guion.yaml"
    path.write_text("mine", encoding="utf-8")
    result = runner.invoke(app, ["new", str(path)])
    assert result.exit_code == 1
    assert result.stderr == f"error: '{path}' already exists (use --force to overwrite)\n"
    assert path.read_text(encoding="utf-8") == "mine"


def test_check_reports_scene_error(tmp_path):
    path = tmp_path / "bad.yaml"
    path.write_text("scenes:\n  - title: ok\n  - plot: {fn: 'x', rnge: [0, 1]}\n", encoding="utf-8")
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 1
    assert result.stdout == ""
    assert result.stderr == (
        "error: scene 2 (plot): unknown parameter 'rnge'; valid: fn, range, label, color\n"
    )


def test_render_validates_before_rendering(tmp_path):
    path = tmp_path / "bad.yaml"
    path.write_text("theme: plasma\nscenes:\n  - wait: 1\n", encoding="utf-8")
    result = runner.invoke(app, ["render", str(path), "-q", "draft"])
    assert result.exit_code == 1
    assert result.stderr == "error: unknown theme 'plasma'; valid themes: aurora, candy, cyber, fruit, ink, neon, synth\n"
    assert not (tmp_path / "bad.mp4").exists()


def test_themes_and_primitives_listing():
    result = runner.invoke(app, ["themes"])
    assert result.exit_code == 0
    assert [line.split()[0] for line in result.stdout.splitlines()] == ["aurora", "synth", "ink", "neon", "cyber", "candy", "fruit"]
    result = runner.invoke(app, ["primitives"])
    assert result.exit_code == 0
    assert "equation  Math on a glass card" in result.stdout
    assert "params: tex*, highlight, caption" in result.stdout
