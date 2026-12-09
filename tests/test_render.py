"""Real rendering (slow). Run with: pytest -m render"""

from __future__ import annotations

import subprocess

import pytest

from colabgram import Video
from colabgram.mathtext import _split, build_equation


def test_mathtext_split_keeps_order():
    assert _split("y = Wx + b", ["W"]) == [("y = ", False), ("W", True), ("x + b", False)]


def test_fallback_equation_isolates_highlight(monkeypatch):
    import colabgram.mathtext as mt

    monkeypatch.setattr(mt, "latex_available", lambda: False)
    eq, found = build_equation(r"y = \sigma(Wx + b)", "#ffffff", ["W"], "#ff0000")
    assert len(eq) == 3 and len(found) == 1
    assert found[0].get_fill_color().to_hex().lower() == "#ff0000"


@pytest.mark.render
@pytest.mark.parametrize("theme", ["aurora", "synth", "ink"])
def test_render_every_primitive(tmp_path, theme):
    v = Video(theme=theme, pace=0.3)
    v.title("Test", subtitle="sub")
    v.text("hello world")
    v.bullets("a", "b")
    v.equation("a^2 + b^2 = c^2", caption="pythagoras").highlight("c^2")
    v.plot("sin(x)", range=(-3, 3), label=r"\sin x")
    v.shape("star", label="end")
    v.wait(0.2)
    out = v.render(tmp_path / "t.mp4", quality="draft")
    assert out.exists() and out.stat().st_size > 10_000
    duration = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out)],
        capture_output=True, text=True, check=True,
    ).stdout
    assert float(duration) > 3


def test_entrance_and_exit_animate_the_mobject_already_on_stage():
    """Regression: a fresh Group of parts made Scene.add drop parents with their own
    strokes (axis lines vanished). The animation must own the original mobject."""
    from manim import Axes

    from colabgram import style

    axes = Axes(x_range=[-1, 1, 1], y_range=[-1, 1, 1], tips=False)
    assert style.materialize(axes).mobject is axes
    assert style.dissolve(axes).mobject is axes
