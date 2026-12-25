"""v0.6.0 T2: theme ``fruit`` and the static ``terminal`` background (opt-in per video, S2)."""

from __future__ import annotations

import numpy as np
import pytest
from typer.testing import CliRunner

from colabgram import THEMES, ScriptError, Video, get_theme, normalize_script
from colabgram.cli import app

runner = CliRunner()
SCENES = [{"title": "Hola"}]
TERMINAL = {"style": "terminal", "grain": 0.0, "vignette": 0.0}
CONSTELLATION = {"style": "constellation", "grain": 0.0, "vignette": 0.0}
ORIGINAL_THEMES = ["aurora", "synth", "ink", "neon", "cyber", "candy"]


# -- theme ------------------------------------------------------------------------
def test_fruit_palette_fonts_and_defaults():
    t = get_theme("fruit")
    assert (t.background, t.background_light, t.text) == ("#06070b", "#2a2140", "#eef0f3")
    assert (t.primary, t.secondary, t.accent) == ("#d9b85c", "#5fb3d9", "#e07a5f")
    assert (t.muted, t.card, t.glow) == ("#8a909c", "#0f1117", True)
    assert (t.font, t.mono_font, t.default_background) == ("Poppins", "JetBrains Mono", "terminal")
    assert t.description == "Terminal noir: muted gold, sky and coral on near-black with a faint grid."


@pytest.mark.parametrize("name", ORIGINAL_THEMES)
def test_existing_themes_keep_empty_new_fields(name):
    t = get_theme(name)
    assert t.mono_font == "" and t.default_background == ""


def test_cli_themes_lists_fruit_last():
    result = runner.invoke(app, ["themes"])
    assert result.exit_code == 0
    assert result.stderr == ""
    lines = result.stdout.splitlines()
    assert [line.split()[0] for line in lines] == [*ORIGINAL_THEMES, "fruit"]
    assert lines[-1] == (
        "fruit    Terminal noir: muted gold, sky and coral on near-black with a faint grid."
    )


def test_unknown_theme_message_lists_fruit():
    with pytest.raises(ScriptError) as exc:
        normalize_script({"theme": "plasma", "scenes": SCENES})
    assert str(exc.value) == (
        "unknown theme 'plasma'; valid themes: aurora, candy, cyber, fruit, ink, neon, synth"
    )


def test_cli_template_offers_fruit_and_terminal(tmp_path):
    path = tmp_path / "guion.yaml"
    assert runner.invoke(app, ["new", str(path)]).exit_code == 0
    text = path.read_text(encoding="utf-8")
    assert "# aurora | synth | ink | neon | cyber | candy | fruit\n" in text
    assert "constellation | gradient | aurora | grid | plain | terminal" in text


# -- background -------------------------------------------------------------------
def test_backgrounds_lists_terminal_last_and_error_message():
    result = runner.invoke(app, ["backgrounds"])
    assert result.exit_code == 0
    assert result.stdout.splitlines()[-1] == (
        "terminal       Faint static grid with two soft side glows, terminal style."
    )
    with pytest.raises(ScriptError) as exc:
        normalize_script({"background": "stars", "scenes": SCENES})
    assert str(exc.value) == (
        "unknown background style 'stars'; valid: constellation, gradient, aurora, grid, plain, terminal"
    )


def test_fruit_defaults_to_terminal_and_omits_it(tmp_path):
    assert normalize_script({"theme": "fruit", "scenes": SCENES})["background"] == TERMINAL
    v = Video(theme="fruit")
    assert v.background == TERMINAL
    v.title("x")
    assert v.to_dict() == {"theme": "fruit", "scenes": [{"title": {"text": "x"}}]}
    assert "background" not in v.to_yaml()
    path = tmp_path / "f.yaml"
    path.write_text(v.to_yaml(), encoding="utf-8")
    back = Video.from_yaml(path)
    assert back.background == TERMINAL
    assert back.to_dict() == v.to_dict()


@pytest.mark.parametrize(
    ("background", "normalized", "serialized"),
    [
        ("constellation", CONSTELLATION, "constellation"),
        ("grid", {"style": "grid", "grain": 0.0, "vignette": 0.0}, "grid"),
        ({"style": "terminal", "grain": 0.3}, {**TERMINAL, "grain": 0.3},
         {"style": "terminal", "grain": 0.3, "vignette": 0.0}),
    ],
)
def test_explicit_background_on_fruit_wins_and_is_serialized(tmp_path, background, normalized, serialized):
    script = normalize_script({"theme": "fruit", "background": background, "scenes": SCENES})
    assert script["background"] == normalized
    v = Video(theme="fruit", background=background)
    v.title("x")
    assert v.to_dict()["background"] == serialized
    path = tmp_path / "e.yaml"
    path.write_text(v.to_yaml(), encoding="utf-8")
    assert Video.from_yaml(path).to_dict() == v.to_dict()


@pytest.mark.parametrize("name", ORIGINAL_THEMES)
def test_other_themes_still_default_to_constellation_and_omit_it(name):
    assert normalize_script({"theme": name, "scenes": SCENES})["background"] == CONSTELLATION
    v = Video(theme=name)
    v.title("x")
    assert "background" not in v.to_dict()
    explicit = Video(theme=name, background="constellation")
    explicit.title("x")
    assert "background" not in explicit.to_dict()


def test_terminal_background_works_with_another_theme_and_is_serialized():
    script = normalize_script({"theme": "aurora", "background": "terminal", "scenes": SCENES})
    assert script["background"] == TERMINAL
    v = Video.from_script(script)
    assert v.to_dict()["background"] == "terminal"


def test_palette_override_keeps_fruit_default_background():
    v = Video(theme="fruit", palette={"primary": "#ffffff"})
    v.title("x")
    assert v.background == TERMINAL
    assert "background" not in v.to_dict()


# -- drawing (no render) -------------------------------------------------------------
def _glow_checks(glow, color, center):
    from manim import Circle

    assert len(glow.submobjects) == 10
    assert all(isinstance(c, Circle) for c in glow.submobjects)
    assert all(c.get_fill_color().to_hex().lower() == color for c in glow.submobjects)
    assert all(c.get_fill_opacity() == pytest.approx(0.009) for c in glow.submobjects)
    assert max(c.width for c in glow.submobjects) == pytest.approx(2 * 3.2)
    assert np.allclose(glow.get_center(), center)


def test_terminal_backdrop_is_static_grid_and_two_glows():
    from manim import Line, config

    from colabgram import style

    theme = get_theme("fruit")
    layers = style.backdrop(theme, TERMINAL)
    assert len(layers) == 1
    layer = layers[0]
    assert layer.z_index == style.BEHIND
    assert all(not m.get_updaters() for m in layer.get_family())
    lines, left, right = layer.submobjects
    assert lines.submobjects and all(isinstance(m, Line) for m in lines.submobjects)
    xs = sorted({round(m.get_start()[0], 6) for m in lines.submobjects if m.width < 1e-6})
    assert np.allclose(np.diff(xs), 0.5)
    w, h = config.frame_width, config.frame_height
    _glow_checks(left, theme.background_light, [-w / 2, h * 0.175, 0])
    _glow_checks(right, theme.secondary, [w / 2, -h * 0.2, 0])


def test_director_draws_fruit_with_terminal_backdrop():
    from colabgram.director import Director

    class _Camera:
        background_color = None

    class _Scene:
        camera = _Camera()

        def __init__(self):
            self.added = []

        def add(self, *mobs):
            self.added.extend(mobs)

    scene = _Scene()
    Director(scene, normalize_script({"theme": "fruit", "scenes": SCENES}))
    assert scene.camera.background_color == THEMES["fruit"].background
    assert len(scene.added) == 1 and scene.added[0].z_index < 0
    assert all(not m.get_updaters() for m in scene.added[0].get_family())
