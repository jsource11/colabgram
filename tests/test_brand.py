"""v0.6.0 T3: the optional brand frame (S1, S2, S4).

Fast, no video: the Director runs on the frameless layout fixture (conftest ``layout_director``).
"""

from __future__ import annotations

import pytest
import yaml
from typer.testing import CliRunner

from colabgram import ScriptError, Video
from colabgram.cli import TEMPLATE, app
from colabgram.script import dump_script, normalize_script, serialize_script

runner = CliRunner()
FORMATS = ["landscape", "vertical", "square"]
KEYS = "name, url, tag, line_color, line_opacity"
FULL = {"name": "tu-marca", "url": "tu-web.dev", "tag": "sistemas"}


def norm(**top):
    return normalize_script({**top, "scenes": [{"wait": 1}]})


# -- validation ---------------------------------------------------------------------------
@pytest.mark.parametrize(("raw", "message"), [
    ({"name": "x", "web": "y"}, f"'brand' has unknown key 'web'; valid: {KEYS}"),
    (5, f"'brand' must be a name or a mapping with: {KEYS}"),
    (True, f"'brand' must be a name or a mapping with: {KEYS}"),
    (["tu-marca"], f"'brand' must be a name or a mapping with: {KEYS}"),
    ("", "'brand.name' must be a non-empty string"),
    ("   ", "'brand.name' must be a non-empty string"),
    ({}, "'brand.name' must be a non-empty string"),
    ({"url": "tu-web.dev"}, "'brand.name' must be a non-empty string"),
    ({"name": 3}, "'brand.name' must be a non-empty string"),
    ({"name": "x", "url": 3}, "'brand.url' must be a string"),
    ({"name": "x", "tag": ["a"]}, "'brand.tag' must be a string"),
    ({"name": "x", "line_color": "teal"}, "'brand.line_color' must be a hex color like '#ff2e93', got 'teal'"),
    ({"name": "x", "line_color": 12}, "'brand.line_color' must be a hex color like '#ff2e93', got 12"),
    ({"name": "x", "line_opacity": 1.5}, "'brand.line_opacity' must be a number between 0 and 1"),
    ({"name": "x", "line_opacity": -0.1}, "'brand.line_opacity' must be a number between 0 and 1"),
    ({"name": "x", "line_opacity": "0.3"}, "'brand.line_opacity' must be a number between 0 and 1"),
    ({"name": "x", "line_opacity": True}, "'brand.line_opacity' must be a number between 0 and 1"),
])
def test_bad_brand_is_rejected_with_the_exact_message(raw, message):
    with pytest.raises(ScriptError) as exc:
        norm(brand=raw)
    assert str(exc.value) == message
    with pytest.raises(ScriptError) as exc:
        Video(brand=raw)
    assert str(exc.value) == message


def test_brand_is_a_valid_top_level_key():
    with pytest.raises(ScriptError) as exc:
        norm(marca="x")
    assert str(exc.value) == (
        "unknown top-level key 'marca'; valid: theme, pace, palette, font, background, music, "
        "voice, subtitles, format, export, transition, brand, scenes"
    )


# -- normalized form ----------------------------------------------------------------------
def test_shorthand_is_the_name_with_every_default():
    assert norm(brand="tu-marca")["brand"] == {
        "name": "tu-marca", "url": None, "tag": None, "line_color": "#3f5f5a", "line_opacity": 0.3,
    }


def test_mapping_keeps_its_values_and_normalizes_color_and_opacity():
    raw = {**FULL, "line_color": "#2A8F7A", "line_opacity": 1}
    brand = norm(brand=raw)["brand"]
    assert brand == {**FULL, "line_color": "#2a8f7a", "line_opacity": 1.0}
    assert isinstance(brand["line_opacity"], float)


def test_without_brand_the_script_is_exactly_as_before():
    script = norm(theme="fruit")
    assert "brand" not in script
    assert "brand" not in serialize_script(script)
    assert norm(theme="fruit", brand=None) == script
    for video in (Video(), Video(brand=None)):
        video.wait(1)
        assert "brand" not in video.to_dict() and video.brand is None


# -- serialization ------------------------------------------------------------------------
@pytest.mark.parametrize(("raw", "out"), [
    ("tu-marca", "tu-marca"),
    ({"name": "tu-marca"}, "tu-marca"),
    ({"name": "tu-marca", "line_color": "#3F5F5A", "line_opacity": 0.3}, "tu-marca"),
    ({"name": "tu-marca", "url": "tu-web.dev"}, {"name": "tu-marca", "url": "tu-web.dev"}),
    (FULL, FULL),
    ({"name": "x", "line_opacity": 0.5}, {"name": "x", "line_opacity": 0.5}),
    ({"name": "x", "line_color": "#2a8f7a"}, {"name": "x", "line_color": "#2a8f7a"}),
])
def test_serialize_shorthand_or_mapping_without_defaults(raw, out):
    script = norm(brand=raw)
    assert serialize_script(script)["brand"] == out
    video = Video(brand=raw)
    video.wait(1)
    assert video.to_dict()["brand"] == out
    assert list(serialize_script(script))[-2:] == ["brand", "scenes"]
    again = normalize_script(yaml.safe_load(dump_script(script)))
    assert again == script
    assert Video.from_dict(serialize_script(script)).to_dict() == serialize_script(script)


# -- CLI -----------------------------------------------------------------------------------
def test_check_accepts_a_brand_script(tmp_path):
    path = tmp_path / "marca.yaml"
    path.write_text("theme: fruit\nbrand: {name: tu-marca, url: tu-web.dev}\nscenes:\n  - wait: 1\n",
                    encoding="utf-8")
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 0
    assert result.stdout == "ok: 1 scenes, theme fruit\n"


def test_check_reports_a_bad_brand(tmp_path):
    path = tmp_path / "bad.yaml"
    path.write_text("brand: {name: tu-marca, line_opacity: 2}\nscenes:\n  - wait: 1\n", encoding="utf-8")
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 1
    assert result.stdout == ""
    assert result.stderr == "error: 'brand.line_opacity' must be a number between 0 and 1\n"


def test_template_shows_a_commented_brand_line():
    lines = [line for line in TEMPLATE.splitlines() if line.startswith("# brand:")]
    assert len(lines) == 1
    assert "brand" not in normalize_script(yaml.safe_load(TEMPLATE.format(name="x.yaml")))


# -- layout without brand: identical to before (S2) -----------------------------------------
# Values measured with the v0.6.0 T2 code, before the brand frame existed.
BEFORE = {
    ("landscape", "srt"): ((12.622222, 6.2, 0.0, -3.1), (3.55, 5.1, -0.55)),
    ("landscape", "burn"): ((12.622222, 5.261111, 0.469444, -2.161111), (3.55, 4.161111, -0.080556)),
    ("vertical", "srt"): ((6.4, 12.422222, 0.0, -6.211111), (6.661111, 11.322222, -0.55)),
    ("vertical", "burn"): ((6.4, 11.267284, 0.577469, -5.056173), (6.661111, 10.167284, 0.027469)),
    ("square", "srt"): ((6.4, 6.2, 0.0, -3.1), (3.55, 5.1, -0.55)),
    ("square", "burn"): ((6.4, 5.261111, 0.469444, -2.161111), (3.55, 4.161111, -0.080556)),
}


def _director(make, fmt, **top):
    from colabgram.render import frame_settings

    from manim import tempconfig

    script = normalize_script({"format": fmt, **top, "scenes": [{"wait": 0}]})
    with tempconfig(frame_settings(fmt, "draft")):
        return make(script)


def _layout(d):
    return d.max_w, d.max_h, float(d.stage_center[1]), d.stage_bottom


@pytest.mark.parametrize(("fmt", "subs"), list(BEFORE))
def test_without_brand_the_layout_is_exactly_as_before(fmt, subs, layout_director):
    from colabgram.render import frame_settings

    from manim import tempconfig

    script = normalize_script({"format": fmt, "subtitles": subs, "scenes": [{"wait": 0}]})
    with tempconfig(frame_settings(fmt, "draft")):
        d = layout_director(script)
        assert d.frame is None and d.footer_lift == 0.0
        empty, titled = BEFORE[fmt, subs]
        assert _layout(d) == pytest.approx(empty, abs=1e-6)
        d._title("Cómo funciona una caché", "subtítulo")
        assert (d.title.get_top()[1], d.max_h, d.stage_center[1]) == pytest.approx(titled, abs=1e-6)
        d.retire_title()
        assert _layout(d) == pytest.approx(empty, abs=1e-6)


def test_without_brand_nothing_is_added_over_the_backdrop(layout_director):
    plain = _director(layout_director, "landscape")
    assert plain.frame is None
    with_brand = _director(layout_director, "landscape", brand="tu-marca")
    assert len(with_brand.scene.mobjects) == len(plain.scene.mobjects) + 1


def test_burn_without_lift_keeps_the_ffmpeg_style(tmp_path, monkeypatch):
    """Pin: lift defaults to 0.0 and then the ffmpeg filter is byte-identical to before."""
    from colabgram.themes import get_theme
    from colabgram.voice import subtitles

    calls = []

    def run(args, **_kwargs):
        calls.append(args[args.index("-vf") + 1])
        open(args[-1], "wb").close()
        return type("P", (), {"returncode": 0, "stderr": ""})()

    monkeypatch.setattr(subtitles, "_tools", lambda: ("ffmpeg", "ffprobe"))
    monkeypatch.setattr(subtitles.subprocess, "run", run)
    theme = get_theme("aurora")
    for size in (None, (480, 854)):
        subtitles.burn("in.mp4", "in.srt", theme, tmp_path / "a.mp4", size=size)
        subtitles.burn("in.mp4", "in.srt", theme, tmp_path / "b.mp4", size=size, lift=0.0)
        subtitles.burn("in.mp4", "in.srt", theme, tmp_path / "c.mp4", size=size, lift=0.1)
    landscape, _, lifted, vertical, _, lifted_v = calls
    assert calls[0] == calls[1] and calls[3] == calls[4]
    assert "MarginV" not in landscape
    assert "MarginV=30\\," in vertical  # 10 * 854 / 288
    assert "MarginV=39\\," in lifted  # (10 + 0.1 * 288) in the 288-tall ASS frame
    assert "MarginV=115\\," in lifted_v  # 10 * 854 / 288 + 0.1 * 854


# -- the frame -----------------------------------------------------------------------------
def _texts(mob):
    from manim import Text

    return [m for m in mob.get_family() if isinstance(m, Text)]


@pytest.mark.parametrize("fmt", FORMATS)
def test_frame_draws_header_footer_and_full_width_rules(fmt, layout_director):
    from manim import ManimColor, config, tempconfig

    from colabgram.render import frame_settings
    from colabgram.themes import get_theme

    theme = get_theme("fruit")
    script = normalize_script({"format": fmt, "theme": "fruit", "brand": FULL, "scenes": [{"wait": 0}]})
    with tempconfig(frame_settings(fmt, "draft")):
        d = layout_director(script)
        w, h = config.frame_width, config.frame_height
    texts = {t.text: t for t in _texts(d.frame)}
    assert set(texts) == {"//tu-marca", "[sistemas]", "tu-marca", "tu-web.dev"}
    size = 16 if fmt == "landscape" else 18
    assert texts["//tu-marca"].font_size == pytest.approx(size)
    assert texts["[sistemas]"].font_size == pytest.approx(size)
    assert all(t.font == "JetBrains Mono" for t in texts.values())
    hex_of = lambda t: ManimColor(t.get_fill_color()).to_hex().lower()  # noqa: E731
    assert hex_of(texts["//tu-marca"]) == theme.muted
    assert hex_of(texts["[sistemas]"]) == theme.secondary
    assert hex_of(texts["tu-marca"]) == hex_of(texts["tu-web.dev"]) == theme.muted
    for rule in (d.header_rule, d.footer_rule):
        assert rule.get_left()[0] == pytest.approx(-w / 2) and rule.get_right()[0] == pytest.approx(w / 2)
        assert ManimColor(rule.get_stroke_color()).to_hex().lower() == "#3f5f5a"
        assert rule.get_stroke_opacity() == pytest.approx(0.3)
        assert rule.get_stroke_width() == pytest.approx(1.2)
    top, bottom = d.header_rule.get_y(), d.footer_rule.get_y()
    assert h / 2 - 1.0 < top < h / 2 and -h / 2 < bottom < -h / 2 + 0.8  # low bands
    assert texts["//tu-marca"].get_bottom()[1] > top and texts["[sistemas]"].get_left()[0] > 0
    assert texts["tu-marca"].get_top()[1] < bottom and texts["tu-web.dev"].get_left()[0] > 0


def test_frame_without_tag_or_url_and_with_custom_rules(layout_director):
    d = _director(layout_director, "landscape",
                  brand={"name": "tu-marca", "line_color": "#2a8f7a", "line_opacity": 0.6})
    from manim import ManimColor

    assert sorted(t.text for t in _texts(d.frame)) == ["//tu-marca", "tu-marca"]
    assert ManimColor(d.header_rule.get_stroke_color()).to_hex().lower() == "#2a8f7a"
    assert d.footer_rule.get_stroke_opacity() == pytest.approx(0.6)


def test_frame_uses_the_theme_mono_font(layout_director):
    from dataclasses import replace

    from colabgram import director as director_module

    d = _director(layout_director, "landscape", brand="tu-marca")
    assert {t.font for t in _texts(d.frame)} == {"JetBrains Mono"}  # aurora has no mono font
    original = director_module.resolve_theme
    try:
        director_module.resolve_theme = lambda s: replace(original(s), mono_font="Space Grotesk")
        d = _director(layout_director, "landscape", brand="tu-marca")
    finally:
        director_module.resolve_theme = original
    assert {t.font for t in _texts(d.frame)} == {"Space Grotesk"}


# -- layout with brand: the stage band shrinks inside the rules --------------------------------
@pytest.mark.parametrize("subs", ["srt", "burn"])
@pytest.mark.parametrize("fmt", FORMATS)
def test_stage_band_is_strictly_inside_the_rules(fmt, subs, layout_director):
    from manim import config, tempconfig

    from colabgram.director import CARD_MARGIN
    from colabgram.render import frame_settings
    from colabgram.voice.subtitles import burn_band

    script = normalize_script({"format": fmt, "subtitles": subs, "brand": FULL, "scenes": [{"wait": 0}]})
    with tempconfig(frame_settings(fmt, "draft")):
        d = layout_director(script)
        plain = _layout(layout_director({**script, "brand": None}))
        h = config.frame_height
        band = burn_band(config.frame_width, h)
        top, bottom = d.header_rule.get_y(), d.footer_rule.get_y()
        assert d.footer_lift == pytest.approx((bottom + h / 2) / h)
        for _ in range(2):
            assert d.max_w == plain[0]
            assert d.stage_center[1] + d.max_h / 2 + CARD_MARGIN < top
            assert d.stage_bottom - CARD_MARGIN > bottom
            if subs == "burn":  # the burned lines sit above the footer rule, the stage above them
                assert d.stage_bottom - CARD_MARGIN >= bottom + band - 1e-9
            assert d.max_h < plain[1]
            d._title("Cómo funciona una caché por dentro", "subtítulo largo de la escena")
            assert d.title.get_top()[1] < top
            assert d.stage_center[1] + d.max_h / 2 < d.title.get_bottom()[1]
            d.retire_title()


def _drawn_outside(d, keep):
    return [m for m in d.scene.get_mobject_family_members()
            if m.has_points() and id(m) not in keep]


def _assert_inside_rules(d, keep):
    top, bottom = d.header_rule.get_y(), d.footer_rule.get_y()
    drawn = _drawn_outside(d, keep)
    assert drawn
    for m in drawn:
        assert m.get_top()[1] < top and m.get_bottom()[1] > bottom, (type(m).__name__, m.get_top(), m.get_bottom())


SCENES = [
    {"text": "Cada escena es una línea. El diseño es automático y se ajusta al marco de marca."},
    {"bullets": ["Pedido llega al servidor", "Busca en la caché", "Si falla, va a la base", "Responde"]},
    {"equation": {"tex": "E = mc^2", "highlight": ["c^2"], "caption": "Energía y masa"}},
    {"plot": {"fn": "sin(x) * x", "range": [-6, 6], "label": "x \\sin x"}},
    {"shape": {"kind": "hexagon", "label": "Listo"}},
    {"wave": {"wavelength": 2, "amplitude": 1, "frequency": 2, "caption": "Una onda transversal en una cuerda"}},
    {"wave_slits": {"separation": 2, "wavelength": 0.5, "orders": 2, "caption": "Franjas en la pantalla"}},
    {"axes": "x**2"},
    {"graph": {"edges": ["A-B:3", "B-C:12", "A-C:5", "C-D", "A-D"], "directed": True,
               "caption": "Un grafo dirigido con pesos"}},
]


@pytest.mark.parametrize("subs", ["srt", "burn"])
@pytest.mark.parametrize("fmt", FORMATS)
def test_nothing_on_stage_overlaps_the_header_or_footer(fmt, subs, layout_director):
    from manim import tempconfig

    from colabgram.handlers import HANDLERS
    from colabgram.render import frame_settings

    script = normalize_script({"format": fmt, "subtitles": subs, "theme": "fruit", "brand": FULL,
                               "scenes": [{"title": {"text": "Cómo funciona una caché", "subtitle": "Por dentro"}},
                                          *SCENES]})
    with tempconfig(frame_settings(fmt, "draft")):
        d = layout_director(script)
        keep = {id(p) for m in d.scene.mobjects for p in m.get_family()}  # backdrop + frame
        title, *scenes = script["scenes"]
        d._title(**title["params"])
        _assert_inside_rules(d, keep)
        d._bullets(["Con título encima", "la escena sigue dentro"])  # a stage under the title
        _assert_inside_rules(d, keep)
        d.retire_title()
        for scene in scenes:
            builtin = getattr(d, f"_{scene['type']}", None)
            (builtin or (lambda **p: HANDLERS[scene["type"]](d, **p)))(**scene["params"])
            _assert_inside_rules(d, keep)


@pytest.mark.parametrize("transition", ["dissolve", "sweep", "particles", "dissolve_particles", "fade"])
@pytest.mark.parametrize("fmt", FORMATS)
def test_frame_persists_through_scenes_transitions_and_titles(fmt, transition, layout_director):
    from manim import tempconfig

    from colabgram.render import frame_settings

    script = normalize_script({"format": fmt, "transition": transition, "brand": FULL, "scenes": [
        {"title": "Uno"}, {"text": "hola"}, {"title": "Dos"}, {"title": "Tres"},
        {"bullets": ["a", "b"]}, {"shape": "circle"},
    ]})
    with tempconfig(frame_settings(fmt, "draft")):
        d = layout_director(script)
        frame = d.frame.get_family()
        before = {id(p) for p in d.scene.get_mobject_family_members()}  # backdrop + frame
        d.run(script["scenes"])
    live = d.scene.get_mobject_family_members()
    assert all(any(p is q for q in live) for p in frame)
    assert d.stage is None and d.title is None
    assert not _drawn_outside(d, before)


def test_frame_sits_above_the_backdrop(layout_director):
    d = _director(layout_director, "landscape", theme="fruit", brand="tu-marca")
    assert d.scene.mobjects[-1] is d.frame
