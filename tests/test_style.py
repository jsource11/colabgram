"""v0.3 visual style: bright themes, palette override (fonts and backgrounds follow)."""

from __future__ import annotations

import pytest
from typer.testing import CliRunner

from colabgram import THEMES, ScriptError, Video, get_theme, normalize_script
from colabgram.cli import app

runner = CliRunner()
SCENES = [{"title": "Hola"}]
ROLES = "background, background_light, text, primary, secondary, accent, muted, card"


# -- S3 bright themes ------------------------------------------------------------
@pytest.mark.parametrize("name", ["neon", "cyber", "candy"])
def test_bright_themes_exist_and_are_saturated(name):
    theme = get_theme(name)
    for role in ("primary", "secondary", "accent"):
        hexa = getattr(theme, role).lstrip("#")
        r, g, b = (int(hexa[i : i + 2], 16) for i in (0, 2, 4))
        assert max(r, g, b) - min(r, g, b) >= 150, f"{name}.{role} is not vivid"


def test_cli_themes_lists_bright_themes_after_originals():
    result = runner.invoke(app, ["themes"])
    assert result.exit_code == 0
    names = [line.split()[0] for line in result.stdout.splitlines()]
    assert names == ["aurora", "synth", "ink", "neon", "cyber", "candy"]


# -- S3 palette override ---------------------------------------------------------
def test_palette_is_normalized_lowercase_and_round_trips(tmp_path):
    script = normalize_script({"theme": "neon", "palette": {"primary": "#FF00AA"}, "scenes": SCENES})
    assert script["palette"] == {"primary": "#ff00aa"}
    v = Video.from_script(script)
    assert v.to_dict() == {
        "theme": "neon",
        "palette": {"primary": "#ff00aa"},
        "scenes": [{"title": {"text": "Hola"}}],
    }
    path = tmp_path / "p.yaml"
    path.write_text(v.to_yaml(), encoding="utf-8")
    assert Video.from_yaml(path).to_dict() == v.to_dict()


def test_video_api_accepts_palette_and_default_is_omitted():
    v = Video(theme="candy", palette={"accent": "#00c2a8", "text": "#123"})
    v.title("x")
    assert v.to_dict()["palette"] == {"accent": "#00c2a8", "text": "#123"}
    plain = Video()
    plain.title("x")
    assert "palette" not in plain.to_dict()


@pytest.mark.parametrize(
    ("palette", "message"),
    [
        ("pink", "'palette' must be a mapping of color roles to hex colors, e.g. {primary: '#ff2e93'}"),
        ({"glow": "#ffffff"}, f"'palette' has unknown color role 'glow'; valid: {ROLES}"),
        ({"primary": "red"}, "'palette.primary' must be a hex color like '#ff2e93', got 'red'"),
        ({"accent": "#12345"}, "'palette.accent' must be a hex color like '#ff2e93', got '#12345'"),
        ({"text": 255}, "'palette.text' must be a hex color like '#ff2e93', got 255"),
    ],
)
def test_invalid_palette_messages(palette, message):
    with pytest.raises(ScriptError) as exc:
        normalize_script({"palette": palette, "scenes": SCENES})
    assert str(exc.value) == message


def test_cli_rejects_bad_palette_before_rendering(tmp_path):
    path = tmp_path / "bad.yaml"
    path.write_text("palette: {primary: red}\nscenes:\n  - wait: 1\n", encoding="utf-8")
    result = runner.invoke(app, ["render", str(path), "-q", "draft"])
    assert result.exit_code == 1
    assert result.stderr == "error: 'palette.primary' must be a hex color like '#ff2e93', got 'red'\n"
    assert not (tmp_path / "bad.mp4").exists()


class _FakeCamera:
    background_color = None


class _FakeScene:
    def __init__(self):
        self.camera = _FakeCamera()
        self.added = []

    def add(self, *mobs):
        self.added.extend(mobs)


def test_director_applies_palette_over_theme():
    from colabgram.director import Director

    script = normalize_script(
        {"theme": "aurora", "palette": {"primary": "#ff00aa", "background": "#000000"}, "scenes": SCENES}
    )
    scene = _FakeScene()
    d = Director(scene, script)
    assert d.role("primary") == "#ff00aa"
    assert d.role("secondary") == THEMES["aurora"].secondary  # untouched roles keep the theme
    assert scene.camera.background_color == "#000000"


@pytest.mark.render
@pytest.mark.parametrize("theme", ["neon", "cyber", "candy"])
def test_render_bright_theme_with_palette(tmp_path, theme):
    v = Video(theme=theme, pace=0.3, palette={"accent": "#ffe600"})
    v.title("Brillo", subtitle="v0.3")
    v.bullets("uno", "dos")
    v.equation("a^2 + b^2 = c^2").highlight("c^2")
    v.shape("star", label="fin")
    out = v.render(tmp_path / f"{theme}.mp4", quality="draft")
    assert out.exists() and out.stat().st_size > 10_000
