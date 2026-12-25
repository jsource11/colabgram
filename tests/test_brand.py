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
SIZES = ["compact", "normal"]
KEYS = "top_left, top_right, bottom_left, bottom_right, size, line_color, line_opacity"
POSITIONS = "top_left, top_right, bottom_left, bottom_right"
FULL = {"top_left": "// tu-marca", "top_right": "sistemas", "bottom_left": "tu-marca",
        "bottom_right": "tu-web.dev"}
DEFAULTS = {"size": "compact", "line_color": "#3f5f5a", "line_opacity": 0.3}
NO_TEXT = dict.fromkeys(("top_left", "top_right", "bottom_left", "bottom_right"))


def norm(**top):
    return normalize_script({**top, "scenes": [{"wait": 1}]})


# -- validation ---------------------------------------------------------------------------
@pytest.mark.parametrize(("raw", "message"), [
    ({"top_left": "x", "name": "y"}, f"'brand' has unknown key 'name'; valid: {KEYS}"),
    ({"top_left": "x", "url": "y"}, f"'brand' has unknown key 'url'; valid: {KEYS}"),
    ({"top_left": "x", "tag": "y"}, f"'brand' has unknown key 'tag'; valid: {KEYS}"),
    (5, f"'brand' must be a text or a mapping with: {KEYS}"),
    (True, f"'brand' must be a text or a mapping with: {KEYS}"),
    (["tu-marca"], f"'brand' must be a text or a mapping with: {KEYS}"),
    ({}, f"'brand' needs at least one of: {POSITIONS}"),
    ({"size": "normal"}, f"'brand' needs at least one of: {POSITIONS}"),
    ({"top_left": None}, f"'brand' needs at least one of: {POSITIONS}"),
    ("", "'brand.top_left' must be a non-empty string"),
    ("   ", "'brand.top_left' must be a non-empty string"),
    ({"top_left": 3}, "'brand.top_left' must be a non-empty string"),
    ({"top_right": ""}, "'brand.top_right' must be a non-empty string"),
    ({"bottom_left": ["a"]}, "'brand.bottom_left' must be a non-empty string"),
    ({"top_left": "x", "bottom_right": " "}, "'brand.bottom_right' must be a non-empty string"),
    ({"top_left": "x", "size": "big"}, "unknown brand size 'big'; valid: compact, normal"),
    ({"top_left": "x", "size": 3}, "unknown brand size '3'; valid: compact, normal"),
    ({"top_left": "x", "line_color": "teal"}, "'brand.line_color' must be a hex color like '#ff2e93', got 'teal'"),
    ({"top_left": "x", "line_color": 12}, "'brand.line_color' must be a hex color like '#ff2e93', got 12"),
    ({"top_left": "x", "line_opacity": 1.5}, "'brand.line_opacity' must be a number between 0 and 1"),
    ({"top_left": "x", "line_opacity": -0.1}, "'brand.line_opacity' must be a number between 0 and 1"),
    ({"top_left": "x", "line_opacity": "0.3"}, "'brand.line_opacity' must be a number between 0 and 1"),
    ({"top_left": "x", "line_opacity": True}, "'brand.line_opacity' must be a number between 0 and 1"),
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
        "voice, subtitles, format, export, transition, brand, progress, shorts, scenes"
    )


# -- normalized form ----------------------------------------------------------------------
def test_shorthand_is_top_left_with_every_default_in_key_order():
    brand = norm(brand="tu-marca")["brand"]
    assert brand == {**NO_TEXT, "top_left": "tu-marca", **DEFAULTS}
    assert list(brand) == KEYS.split(", ")


@pytest.mark.parametrize("raw", [
    {"top_left": "// tu-marca", "bottom_right": "tu-web.dev"},  # one up left, one down right
    {"top_right": "sistemas"},
    {"bottom_left": "tu-marca"},
])
def test_each_position_is_optional_and_independent(raw):
    assert norm(brand=raw)["brand"] == {**NO_TEXT, **raw, **DEFAULTS}


def test_mapping_keeps_its_values_and_normalizes_color_and_opacity():
    raw = {**FULL, "size": "normal", "line_color": "#2A8F7A", "line_opacity": 1}
    brand = norm(brand=raw)["brand"]
    assert brand == {**FULL, "size": "normal", "line_color": "#2a8f7a", "line_opacity": 1.0}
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
    ({"top_left": "tu-marca"}, "tu-marca"),
    ({"top_left": "tu-marca", "size": "compact", "line_color": "#3F5F5A", "line_opacity": 0.3}, "tu-marca"),
    ({"bottom_right": "tu-web.dev"}, {"bottom_right": "tu-web.dev"}),
    ({"top_left": "x", "bottom_right": "w"}, {"top_left": "x", "bottom_right": "w"}),
    (FULL, FULL),
    ({"top_left": "x", "size": "normal"}, {"top_left": "x", "size": "normal"}),
    ({"top_left": "x", "line_opacity": 0.5}, {"top_left": "x", "line_opacity": 0.5}),
    ({"top_left": "x", "line_color": "#2a8f7a"}, {"top_left": "x", "line_color": "#2a8f7a"}),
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


def test_serialized_mapping_keeps_the_key_order():
    raw = {"line_opacity": 0.5, "line_color": "#2a8f7a", "size": "normal", "bottom_right": "w",
           "bottom_left": "z", "top_right": "y", "top_left": "x"}
    assert list(serialize_script(norm(brand=raw))["brand"]) == KEYS.split(", ")


# -- CLI -----------------------------------------------------------------------------------
def test_check_accepts_a_brand_script(tmp_path):
    path = tmp_path / "marca.yaml"
    path.write_text("theme: fruit\nbrand: {top_left: \"// tu-marca\", bottom_right: tu-web.dev}\nscenes:\n  - wait: 1\n",
                    encoding="utf-8")
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 0
    assert result.stdout == "ok: 1 scenes, theme fruit\n"


def test_check_reports_a_bad_brand(tmp_path):
    path = tmp_path / "bad.yaml"
    path.write_text("brand: {top_left: tu-marca, size: big}\nscenes:\n  - wait: 1\n", encoding="utf-8")
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 1
    assert result.stdout == ""
    assert result.stderr == "error: unknown brand size 'big'; valid: compact, normal\n"


def test_template_shows_a_commented_brand_line():
    lines = [line for line in TEMPLATE.splitlines() if line.startswith("# brand:")]
    assert len(lines) == 1 and "top_left" in lines[0] and "bottom_right" in lines[0]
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


def _layout_of(size, fmt):
    from colabgram.style import BRAND_LAYOUTS

    return BRAND_LAYOUTS[size]["landscape" if fmt == "landscape" else "narrow"]


# Edge-to-rule distances (scene units) the b4ed245 frame drew with name + url + tag.
NORMAL_BANDS = {"landscape": (0.7786, 0.5437), "vertical": (0.8052, 0.5641), "square": (0.8052, 0.5641)}


@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("fmt", FORMATS)
def test_frame_draws_four_positions_and_full_width_rules(fmt, size, layout_director):
    from manim import ManimColor, config, tempconfig

    from colabgram.render import frame_settings
    from colabgram.themes import get_theme

    theme = get_theme("fruit")
    script = normalize_script({"format": fmt, "theme": "fruit", "brand": {**FULL, "size": size},
                               "scenes": [{"wait": 0}]})
    with tempconfig(frame_settings(fmt, "draft")):
        d = layout_director(script)
        w, h = config.frame_width, config.frame_height
    layout = _layout_of(size, fmt)
    texts = {t.text: t for t in _texts(d.frame)}
    assert set(texts) == {"//tu-marca", "sistemas", "tu-marca", "tu-web.dev"}  # verbatim, no brackets
    assert texts["//tu-marca"].font_size == pytest.approx(layout.head_size)
    assert texts["sistemas"].font_size == pytest.approx(layout.head_size)
    assert texts["tu-marca"].font_size == pytest.approx(layout.foot_size)
    assert texts["tu-web.dev"].font_size == pytest.approx(layout.foot_size)
    assert all(t.font == "JetBrains Mono" for t in texts.values())
    hex_of = lambda t: ManimColor(t.get_fill_color()).to_hex().lower()  # noqa: E731
    assert hex_of(texts["//tu-marca"]) == theme.muted
    assert hex_of(texts["sistemas"]) == theme.secondary
    assert hex_of(texts["tu-marca"]) == hex_of(texts["tu-web.dev"]) == theme.muted
    boxes = [m for m in d.frame.get_family() if type(m).__name__ == "SurroundingRectangle"]
    assert len(boxes) == 1 and boxes[0].get_left()[0] < texts["sistemas"].get_left()[0]
    assert boxes[0].get_right()[0] > texts["sistemas"].get_right()[0]
    for rule in (d.header_rule, d.footer_rule):
        assert rule.get_left()[0] == pytest.approx(-w / 2) and rule.get_right()[0] == pytest.approx(w / 2)
        assert ManimColor(rule.get_stroke_color()).to_hex().lower() == "#3f5f5a"
        assert rule.get_stroke_opacity() == pytest.approx(0.3)
        assert rule.get_stroke_width() == pytest.approx(1.2)
    head, foot = h / 2 - d.header_rule.get_y(), d.footer_rule.get_y() + h / 2
    assert (head, foot) == pytest.approx((layout.head_band, layout.foot_band))
    if size == "compact":  # the L21 reference frames: ~4% landscape, ~2.3% vertical, 0.32-0.4 units
        assert 0.32 - 1e-9 <= head <= 0.4 and 0.32 - 1e-9 <= foot <= 0.4
        share = {"landscape": 0.04, "vertical": 0.023, "square": 0.04}[fmt]
        assert head / h == pytest.approx(share, abs=0.003) and foot / h == pytest.approx(share, abs=0.003)
    else:  # the b4ed245 sizes
        assert (head, foot) == pytest.approx(NORMAL_BANDS[fmt], abs=0.01)
    for name in ("//tu-marca", "sistemas"):  # inside the header band, left and right
        assert d.header_rule.get_y() < texts[name].get_bottom()[1] and texts[name].get_top()[1] < h / 2
    assert boxes[0].get_bottom()[1] > d.header_rule.get_y() and boxes[0].get_top()[1] < h / 2
    for name in ("tu-marca", "tu-web.dev"):
        assert -h / 2 < texts[name].get_bottom()[1] and texts[name].get_top()[1] < d.footer_rule.get_y()
    assert texts["//tu-marca"].get_right()[0] < 0 < boxes[0].get_left()[0]
    assert texts["tu-marca"].get_right()[0] < 0 < texts["tu-web.dev"].get_left()[0]
    assert texts["//tu-marca"].get_left()[0] == pytest.approx(-w / 2 + layout.inset)
    assert boxes[0].get_right()[0] == pytest.approx(w / 2 - layout.inset)
    assert texts["tu-marca"].get_left()[0] == pytest.approx(-w / 2 + layout.inset)
    assert texts["tu-web.dev"].get_right()[0] == pytest.approx(w / 2 - layout.inset)


@pytest.mark.parametrize("fmt", FORMATS)
def test_compact_is_the_default_and_smaller_than_normal(fmt, layout_director):
    from manim import tempconfig

    from colabgram.render import frame_settings

    with tempconfig(frame_settings(fmt, "draft")):
        compact = layout_director(normalize_script({"format": fmt, "brand": FULL, "scenes": [{"wait": 0}]}))
        normal = layout_director(normalize_script(
            {"format": fmt, "brand": {**FULL, "size": "normal"}, "scenes": [{"wait": 0}]}))
    small, big = _layout_of("compact", fmt), _layout_of("normal", fmt)
    assert small.head_size / big.head_size == pytest.approx(0.6, abs=0.05)
    assert small.foot_size / big.foot_size == pytest.approx(0.6, abs=0.05)
    assert small.stage_gap < big.stage_gap
    assert compact.header_rule.get_y() > normal.header_rule.get_y()
    assert compact.footer_rule.get_y() < normal.footer_rule.get_y()
    assert compact.max_h > normal.max_h
    assert compact.footer_lift < normal.footer_lift


@pytest.mark.parametrize(("fmt", "subs"), list(BEFORE))
def test_only_top_positions_keep_the_bottom_of_the_stage(fmt, subs, layout_director):
    from manim import tempconfig

    from colabgram.render import frame_settings

    script = normalize_script({"format": fmt, "subtitles": subs,
                               "brand": {"top_left": "// tu-marca", "top_right": "sistemas"},
                               "scenes": [{"wait": 0}]})
    with tempconfig(frame_settings(fmt, "draft")):
        d = layout_director(script)
    assert d.footer_rule is None and d.footer_lift == 0.0 and d.header_rule is not None
    assert sorted(t.text for t in _texts(d.frame)) == ["//tu-marca", "sistemas"]
    assert d.stage_bottom == pytest.approx(BEFORE[fmt, subs][0][3], abs=1e-6)
    assert d.stage_center[1] + d.max_h / 2 < d.header_rule.get_y()


@pytest.mark.parametrize(("fmt", "subs"), list(BEFORE))
def test_only_bottom_positions_keep_the_top_of_the_stage(fmt, subs, layout_director):
    from manim import tempconfig

    from colabgram.render import frame_settings

    script = normalize_script({"format": fmt, "subtitles": subs,
                               "brand": {"bottom_right": "tu-web.dev"}, "scenes": [{"wait": 0}]})
    with tempconfig(frame_settings(fmt, "draft")):
        d = layout_director(script)
        assert d.header_rule is None and d.footer_rule is not None and d.footer_lift > 0
        assert [t.text for t in _texts(d.frame)] == ["tu-web.dev"]
        empty, titled = BEFORE[fmt, subs]
        assert d.stage_center[1] + d.max_h / 2 == pytest.approx(empty[2] + empty[1] / 2, abs=1e-6)
        d._title("Cómo funciona una caché", "subtítulo")
        assert d.title.get_top()[1] == pytest.approx(titled[0], abs=1e-6)
        assert d.stage_center[1] - d.max_h / 2 > d.footer_rule.get_y()


def test_frame_with_one_position_and_custom_rules(layout_director):
    d = _director(layout_director, "landscape",
                  brand={"top_left": "tu-marca", "line_color": "#2a8f7a", "line_opacity": 0.6})
    from manim import ManimColor

    assert [t.text for t in _texts(d.frame)] == ["tu-marca"]
    assert ManimColor(d.header_rule.get_stroke_color()).to_hex().lower() == "#2a8f7a"
    assert d.header_rule.get_stroke_opacity() == pytest.approx(0.6)
    assert d.footer_rule is None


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
@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("subs", ["srt", "burn"])
@pytest.mark.parametrize("fmt", FORMATS)
def test_stage_band_is_strictly_inside_the_rules(fmt, subs, size, layout_director):
    from manim import config, tempconfig

    from colabgram.director import CARD_MARGIN
    from colabgram.render import frame_settings
    from colabgram.voice.subtitles import burn_band

    script = normalize_script({"format": fmt, "subtitles": subs, "brand": {**FULL, "size": size},
                               "scenes": [{"wait": 0}]})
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
