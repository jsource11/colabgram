"""v0.3 visual style: bright themes, palette override (fonts and backgrounds follow)."""

from __future__ import annotations

import pytest
from typer.testing import CliRunner

from colabgram import THEMES, ScriptError, Video, get_theme, normalize_script
from colabgram.cli import app

runner = CliRunner()
SCENES = [{"title": "Hola"}]
ROLES = "background, background_light, text, math, primary, secondary, accent, muted, card"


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
    assert names == ["aurora", "synth", "ink", "neon", "cyber", "candy", "fruit"]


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


# -- S2 bundled OFL fonts --------------------------------------------------------
FONT_NAMES = ["Inter", "Montserrat", "Space Grotesk", "JetBrains Mono", "Poppins", "Bebas Neue"]


def test_bundled_fonts_ship_with_their_ofl_license():
    from colabgram.fonts import FONTS

    assert list(FONTS) == FONT_NAMES
    for font in FONTS.values():
        assert font.files and all(f.is_file() and f.suffix == ".ttf" for f in font.files)
        assert "SIL OPEN FONT LICENSE" in font.license.read_text(encoding="utf-8").upper()


def test_register_fonts_makes_families_visible_to_pango():
    import manimpango

    from colabgram.fonts import register_fonts

    register_fonts()
    register_fonts()  # idempotent
    available = set(manimpango.list_fonts())
    assert set(FONT_NAMES) <= available


@pytest.mark.parametrize(("theme", "font"), [("neon", "Space Grotesk"), ("cyber", "JetBrains Mono"), ("candy", "Poppins")])
def test_bright_themes_default_to_bundled_fonts(theme, font):
    assert get_theme(theme).font == font


def test_font_round_trips_and_default_is_omitted(tmp_path):
    v = Video(theme="aurora", font="Montserrat")
    v.title("x")
    assert v.to_dict() == {"theme": "aurora", "font": "Montserrat", "scenes": [{"title": {"text": "x"}}]}
    path = tmp_path / "f.yaml"
    path.write_text(v.to_yaml(), encoding="utf-8")
    assert Video.from_yaml(path).to_dict() == v.to_dict()
    plain = Video()
    plain.title("x")
    assert "font" not in plain.to_dict()


@pytest.mark.parametrize(
    ("font", "message"),
    [
        ("Comic Sans", f"unknown font 'Comic Sans'; valid fonts: {', '.join(FONT_NAMES)}"),
        (12, f"'font' must be one of the bundled fonts: {', '.join(FONT_NAMES)}"),
    ],
)
def test_invalid_font_messages(font, message):
    with pytest.raises(ScriptError) as exc:
        normalize_script({"font": font, "scenes": SCENES})
    assert str(exc.value) == message


def test_cli_fonts_lists_bundled_fonts():
    result = runner.invoke(app, ["fonts"])
    assert result.exit_code == 0
    lines = result.stdout.splitlines()
    assert [line[:15].strip() for line in lines] == FONT_NAMES
    assert all("OFL" in line for line in lines)


def test_cli_rejects_bad_font_before_rendering(tmp_path):
    path = tmp_path / "bad.yaml"
    path.write_text("font: Papyrus\nscenes:\n  - wait: 1\n", encoding="utf-8")
    result = runner.invoke(app, ["render", str(path), "-q", "draft"])
    assert result.exit_code == 1
    assert result.stderr == f"error: unknown font 'Papyrus'; valid fonts: {', '.join(FONT_NAMES)}\n"
    assert not (tmp_path / "bad.mp4").exists()


def test_director_applies_script_font_over_theme():
    from colabgram.director import Director

    d = Director(_FakeScene(), normalize_script({"theme": "ink", "font": "Bebas Neue", "scenes": SCENES}))
    assert d.theme.font == "Bebas Neue"
    assert d.text("hola", 30).font == "Bebas Neue"


@pytest.mark.render
@pytest.mark.parametrize("font", FONT_NAMES)
def test_render_each_bundled_font(tmp_path, font):
    v = Video(theme="neon", pace=0.2, font=font)
    v.title("Tipografía ñ á", subtitle=font)
    v.text("El veloz murciélago hindú comía feliz cardillo y kiwi.")
    out = v.render(tmp_path / "font.mp4", quality="draft")
    assert out.exists() and out.stat().st_size > 5_000


def test_each_bundled_font_is_really_used_not_a_fallback(tmp_path, monkeypatch):
    from manim import Text, tempconfig

    from colabgram.fonts import register_fonts

    register_fonts()
    monkeypatch.chdir(tmp_path)  # Text caches its SVGs under the media dir
    with tempconfig({"media_dir": str(tmp_path)}):
        sample = "Hamburgefonstiv 0123"
        fallback = Text(sample, font="No Such Font Colabgram").width
        widths = {name: round(Text(sample, font=name).width, 3) for name in FONT_NAMES}
    assert all(abs(w - fallback) > 0.01 for w in widths.values()), widths
    assert len(set(widths.values())) == len(FONT_NAMES), widths


# -- S1 backgrounds, grain, vignette ---------------------------------------------
STYLES = ["constellation", "gradient", "aurora", "grid", "plain", "terminal"]


def test_background_shorthand_mapping_defaults_and_round_trip(tmp_path):
    script = normalize_script({"background": "aurora", "scenes": SCENES})
    assert script["background"] == {"style": "aurora", "grain": 0.0, "vignette": 0.0}
    assert normalize_script({"scenes": SCENES})["background"] == {
        "style": "constellation", "grain": 0.0, "vignette": 0.0
    }
    v = Video(theme="neon", background={"style": "grid", "grain": 0.4, "vignette": 1})
    v.title("x")
    assert v.to_dict()["background"] == {"style": "grid", "grain": 0.4, "vignette": 1.0}
    path = tmp_path / "b.yaml"
    path.write_text(v.to_yaml(), encoding="utf-8")
    assert Video.from_yaml(path).to_dict() == v.to_dict()
    only_style = Video(background="gradient")
    only_style.title("x")
    assert only_style.to_dict()["background"] == "gradient"
    plain = Video()
    plain.title("x")
    assert "background" not in plain.to_dict()


@pytest.mark.parametrize(
    ("background", "message"),
    [
        (3, "'background' must be a style name or a mapping with: style, grain, vignette"),
        ({"style": "grid", "blur": 1}, "'background' has unknown key 'blur'; valid: style, grain, vignette"),
        ("stars", f"unknown background style 'stars'; valid: {', '.join(STYLES)}"),
        ({"grain": 1.5}, "'background.grain' must be a number between 0 and 1"),
        ({"vignette": True}, "'background.vignette' must be a number between 0 and 1"),
    ],
)
def test_invalid_background_messages(background, message):
    with pytest.raises(ScriptError) as exc:
        normalize_script({"background": background, "scenes": SCENES})
    assert str(exc.value) == message


def test_cli_backgrounds_lists_styles():
    result = runner.invoke(app, ["backgrounds"])
    assert result.exit_code == 0
    assert [line.split()[0] for line in result.stdout.splitlines()] == STYLES


def test_cli_rejects_bad_background_before_rendering(tmp_path):
    path = tmp_path / "bad.yaml"
    path.write_text("background: {grain: 2}\nscenes:\n  - wait: 1\n", encoding="utf-8")
    result = runner.invoke(app, ["render", str(path), "-q", "draft"])
    assert result.exit_code == 1
    assert result.stderr == "error: 'background.grain' must be a number between 0 and 1\n"
    assert not (tmp_path / "bad.mp4").exists()


@pytest.mark.parametrize("style", STYLES)
def test_director_layers_background_behind_and_overlays_in_front(style):
    from colabgram.director import Director

    scene = _FakeScene()
    spec = {"style": style, "grain": 0.5, "vignette": 0.5}
    Director(scene, normalize_script({"theme": "cyber", "background": spec, "scenes": SCENES}))
    assert scene.camera.background_color == THEMES["cyber"].background
    behind = [m for m in scene.added if m.z_index < 0]
    front = [m for m in scene.added if m.z_index > 0]
    assert len(front) == 2  # grain + vignette above every scene
    assert (len(behind) == 0) == (style == "plain")


def test_director_adds_no_overlay_when_grain_and_vignette_are_off():
    from colabgram.director import Director

    scene = _FakeScene()
    Director(scene, normalize_script({"background": "plain", "scenes": SCENES}))
    assert scene.added == []


def test_grain_changes_every_frame():
    from colabgram.style import film_grain

    grain = film_grain(0.6)
    before = grain.pixel_array.copy()
    grain.update(1 / 30)
    assert (grain.pixel_array != before).any()
    assert grain.pixel_array[..., 3].max() > 0


@pytest.mark.render
@pytest.mark.parametrize("style", STYLES)
def test_render_each_background_style(tmp_path, style):
    v = Video(theme="neon", pace=0.2, background={"style": style, "grain": 0.5, "vignette": 0.6})
    v.title("Fondo", subtitle=style)
    v.text("contenido encima del fondo")
    v.wait(0.5)
    out = v.render(tmp_path / "bg.mp4", quality="draft")
    assert out.exists() and out.stat().st_size > 5_000


# -- S5 docs and example ---------------------------------------------------------
def test_style_example_and_docs_cover_every_option():
    from pathlib import Path

    from colabgram.fonts import FONTS
    from colabgram.script import load_script
    from colabgram.themes import BACKGROUNDS, PALETTE_ROLES

    root = Path(__file__).resolve().parents[1]
    script = load_script(root / "examples/style_showcase.yaml")
    assert script["theme"] in ("neon", "cyber", "candy")
    assert script["palette"] and script["font"]
    assert script["background"]["grain"] > 0 and script["background"]["vignette"] > 0
    doc = (root / "docs/style.md").read_text(encoding="utf-8")
    for name in [*THEMES, *FONTS, *BACKGROUNDS, *PALETTE_ROLES, "grain", "vignette"]:
        assert f"`{name}`" in doc, name
    readme = (root / "README.md").read_text(encoding="utf-8")
    assert "docs/style.md" in readme


# -- v0.8.1 S1: formulas get their own color per theme ------------------------------
class _Built(Exception):
    """Stops a primitive right after it built its first formula."""


def _spy_formula_colors(monkeypatch, module):
    colors = []

    def spy(tex, color, *args, **kwargs):
        colors.append(color)
        raise _Built

    monkeypatch.setattr(module, "build_equation", spy)
    return colors


@pytest.mark.parametrize("name", sorted(THEMES))
def test_every_theme_has_a_math_color_distinct_from_text_and_accent(name):
    theme = THEMES[name]
    assert theme.math.startswith("#")
    assert theme.math.lower() not in {theme.text.lower(), theme.accent.lower()}


def test_palette_overrides_the_math_color():
    from colabgram.director import Director

    script = normalize_script({"theme": "aurora", "palette": {"math": "#123456"}, "scenes": SCENES})
    assert script["palette"] == {"math": "#123456"}
    assert Director(_FakeScene(), script).role("math") == "#123456"


@pytest.mark.parametrize("theme", ["aurora", "ink"])
def test_equation_scene_draws_the_formula_in_the_math_color(monkeypatch, theme):
    from colabgram import director as director_mod

    colors = _spy_formula_colors(monkeypatch, director_mod)
    d = director_mod.Director(_FakeScene(), normalize_script({"theme": theme, "scenes": SCENES}))
    with pytest.raises(_Built):
        d._equation("a^2+b^2", [], None)
    assert colors == [THEMES[theme].math]


def test_morph_draws_its_formulas_in_the_math_color(monkeypatch):
    from colabgram.director import Director
    from colabgram.fx import handlers as fx

    colors = _spy_formula_colors(monkeypatch, fx)
    d = Director(_FakeScene(), normalize_script({"theme": "aurora", "scenes": SCENES}))
    with pytest.raises(_Built):
        fx.morph(d, steps=["x", "x^2"], mode="math", caption=None)
    assert colors == [THEMES["aurora"].math]


# Helpers that wrap ``build_equation``: their color argument is a formula body color.
FORMULA_HELPERS = {"build_equation", "_math", "_tex", "_formula", "_lines", "product_equation", "equation"}


def _formula_calls_in_text_color(path):
    import ast

    tree = ast.parse(path.read_text(encoding="utf-8"))
    found = []
    for call in ast.walk(tree):
        if not isinstance(call, ast.Call):
            continue
        func = call.func
        name = func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else ""
        if name not in FORMULA_HELPERS:
            continue
        for arg in [*call.args, *(k.value for k in call.keywords)]:
            for node in ast.walk(arg):
                if (isinstance(node, ast.Attribute) and node.attr == "text"
                        and ast.unparse(node.value).split(".")[-1] == "theme"):
                    found.append(f"{path.parent.name}:{call.lineno}")
    return found


def test_module_formula_helpers_use_the_math_color_not_the_text_color():
    from pathlib import Path

    src = Path(__file__).resolve().parents[1] / "src/colabgram"
    found = [hit for path in sorted(src.glob("*/handlers.py")) for hit in _formula_calls_in_text_color(path)]
    assert found == []


def test_theme_without_math_falls_back_to_the_text_color():
    from colabgram.themes import Theme

    theme = Theme(name="t", description="d", background="#000000", background_light="#111111",
                  text="#eeeeee", primary="#ff0000", secondary="#00ff00", accent="#0000ff",
                  muted="#777777", card="#222222", glow=False)
    assert theme.math == "#eeeeee"
    assert THEMES["aurora"].math == "#7dd3fc"  # built-in themes keep their explicit math color


def test_brand_banner_theme_still_constructs():
    """scripts/brand_banner.py builds a Theme without ``math``; exec only that block (no render)."""
    import ast
    from pathlib import Path

    from colabgram.themes import Theme

    source = (Path(__file__).resolve().parents[1] / "scripts/brand_banner.py").read_text(encoding="utf-8")
    block = next(node for node in ast.parse(source).body
                 if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "BRAND" for t in node.targets))
    scope = {"Theme": Theme}
    exec(compile(ast.Module(body=[block], type_ignores=[]), "brand_banner.py", "exec"), scope)
    assert scope["BRAND"].math == scope["BRAND"].text


def test_plane_matrix_names_the_matrix_in_the_math_color(monkeypatch):
    from colabgram.director import Director
    from colabgram.plane import handlers as plane

    real, seen = plane.build_equation, {}

    def spy(tex, color, *args, **kwargs):
        if tex == "A =":
            seen["color"] = color
            raise _Built
        return real(tex, color, *args, **kwargs)

    monkeypatch.setattr(plane, "build_equation", spy)
    d = Director(_FakeScene(), normalize_script({"theme": "aurora", "scenes": SCENES}))
    with pytest.raises(_Built):
        plane.plane_matrix(d, matrix=[[2, 0], [0, 1]], vectors=[], eigen=False, caption=None)
    assert seen["color"] == THEMES["aurora"].math
