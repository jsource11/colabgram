"""T4.C `icons` effects (hero, tiles, bignum, stamp, highlight): contract and layout, no render."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from colabgram import ScriptError, Video
from colabgram.cli import app
from colabgram.primitives import PRIMITIVES, normalize_scene
from colabgram.script import load_script, normalize_script

ROOT = Path(__file__).resolve().parents[1]
ICON_FX = ("hero", "tiles", "bignum", "stamp", "highlight")
ICONS = ("cpu, database, bolt, mail, inbox, send, pencil, check, user, shield, cloud, sun, moon, "
         "mic, laptop, layers, calendar, server")
COMPACT_BRAND = {"top_left": "// tu-marca", "bottom_right": "tu-web.dev"}


def scene_error(raw) -> str:
    with pytest.raises(ScriptError) as exc:
        normalize_scene(0, raw)
    return str(exc.value)


# -- registration ----------------------------------------------------------------------------
def test_icon_primitives_are_registered_and_listed():
    for name in ICON_FX:
        assert name in PRIMITIVES and PRIMITIVES[name].primary
    out = CliRunner().invoke(app, ["primitives"]).output
    for name in ICON_FX:
        assert f"\n{name}" in f"\n{out}"


def test_icon_specs_do_not_import_manim():
    code = "import sys, colabgram.icons_pkg.spec; print('manim' in sys.modules)"
    out = subprocess.run(
        [str(ROOT / ".venv/bin/python"), "-c", code], capture_output=True, text=True, check=True
    ).stdout.strip()
    assert out == "False"


def test_spec_icon_names_match_the_icon_set():
    from colabgram.icons import ICONS as SET
    from colabgram.icons_pkg.spec import ICON_NAMES

    assert ICON_NAMES == SET


# -- shorthand + defaults ----------------------------------------------------------------------
@pytest.mark.parametrize(
    ("raw", "params"),
    [
        ({"hero": "cpu"}, {"icon": "cpu", "label": None, "color": "primary", "orbit": False,
                           "seconds": 3.0}),
        ({"tiles": ["mail", {"icon": "send", "label": "Enviar"}]},
         {"items": ["mail", {"icon": "send", "label": "Enviar"}], "columns": None,
          "color": "primary"}),
        ({"tiles": [{"icon": "mail"}]}, {"items": ["mail"], "columns": None, "color": "primary"}),
        ({"bignum": "1.0.3"}, {"text": "1.0.3", "prefix": None, "label": None, "swoosh": False,
                               "color": "primary"}),
        ({"stamp": "aprobado"}, {"text": "aprobado", "angle": -12.0, "color": "accent"}),
        ({"highlight": "Nunca deja de trabajar"}, {"text": "Nunca deja de trabajar",
                                                  "color": "primary"}),
    ],
)
def test_shorthand_fills_primary_and_defaults(raw, params):
    kind = next(iter(raw))
    assert normalize_scene(0, raw) == {"type": kind, "params": params}


def test_full_params_accepted():
    assert normalize_scene(0, {"hero": {"icon": "shield", "label": "Seguro", "color": "accent",
                                        "orbit": True, "seconds": 0.5}})["params"]["seconds"] == 0.5
    assert normalize_scene(0, {"tiles": {"items": ["cpu"] * 8, "columns": 8,
                                         "color": "secondary"}})["params"]["columns"] == 8
    assert normalize_scene(0, {"bignum": {"text": "123456789012", "prefix": "vvvvvv",
                                          "label": "x", "swoosh": True}})["params"]["swoosh"]
    assert normalize_scene(0, {"stamp": {"text": "a" * 24, "angle": 30}})["params"]["angle"] == 30.0
    assert normalize_scene(0, {"stamp": {"text": "ok", "angle": -30}})["params"]["angle"] == -30.0
    assert normalize_scene(0, {"highlight": {"text": "a" * 60, "color": "secondary"}})


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        # hero
        ({"hero": "rocket"}, f"scene 1 (hero): parameter 'icon' must be one of: {ICONS}"),
        ({"hero": {"label": "x"}}, "scene 1 (hero): missing required parameter 'icon'"),
        ({"hero": {"icon": "cpu", "label": 3}}, "scene 1 (hero): parameter 'label' must be a non-empty string"),
        ({"hero": {"icon": "cpu", "color": "pink"}}, "scene 1 (hero): parameter 'color' must be one of: primary, secondary, accent"),
        ({"hero": {"icon": "cpu", "orbit": "yes"}}, "scene 1 (hero): parameter 'orbit' must be true or false"),
        ({"hero": {"icon": "cpu", "seconds": 0.4}}, "scene 1 (hero): parameter 'seconds' must be a number between 0.5 and 20"),
        ({"hero": {"icon": "cpu", "seconds": 21}}, "scene 1 (hero): parameter 'seconds' must be a number between 0.5 and 20"),
        ({"hero": {"icon": "cpu", "spin": 2}}, "scene 1 (hero): unknown parameter 'spin'; valid: icon, label, color, orbit, seconds"),
        # tiles
        ({"tiles": []}, "scene 1 (tiles): parameter 'items' must be a list of 1 to 8 tiles"),
        ({"tiles": ["cpu"] * 9}, "scene 1 (tiles): parameter 'items' must be a list of 1 to 8 tiles"),
        ({"tiles": "cpu"}, "scene 1 (tiles): parameter 'items' must be a list of 1 to 8 tiles"),
        ({"tiles": ["cpu", 3]}, "scene 1 (tiles): parameter 'items' tile 2 must be an icon name or a mapping with: icon, label"),
        ({"tiles": [{"label": "x"}]}, "scene 1 (tiles): parameter 'items' tile 1 must be an icon name or a mapping with: icon, label"),
        ({"tiles": [{"icon": "cpu", "size": 2}]}, "scene 1 (tiles): parameter 'items' tile 1 must be an icon name or a mapping with: icon, label"),
        ({"tiles": ["cpu", "rocket"]}, f"scene 1 (tiles): parameter 'items' tile 2 has unknown icon 'rocket'; valid: {ICONS}"),
        ({"tiles": [{"icon": "cpu", "label": ""}]}, "scene 1 (tiles): parameter 'items' tile 1 label must be a non-empty string of at most 24 characters on one line"),
        ({"tiles": [{"icon": "cpu", "label": "a" * 25}]}, "scene 1 (tiles): parameter 'items' tile 1 label must be a non-empty string of at most 24 characters on one line"),
        ({"tiles": [{"icon": "cpu", "label": "a\nb"}]}, "scene 1 (tiles): parameter 'items' tile 1 label must be a non-empty string of at most 24 characters on one line"),
        ({"tiles": {"items": ["cpu"], "columns": 0}}, "scene 1 (tiles): parameter 'columns' must be an integer between 1 and 8"),
        ({"tiles": {"items": ["cpu"], "columns": 2.5}}, "scene 1 (tiles): parameter 'columns' must be an integer between 1 and 8"),
        ({"tiles": {"items": ["cpu"], "color": "muted"}}, "scene 1 (tiles): parameter 'color' must be one of: primary, secondary, accent"),
        ({"tiles": {"columns": 2}}, "scene 1 (tiles): missing required parameter 'items'"),
        # bignum
        ({"bignum": ""}, "scene 1 (bignum): parameter 'text' must be a non-empty string of at most 12 characters on one line"),
        ({"bignum": "1234567890123"}, "scene 1 (bignum): parameter 'text' must be a non-empty string of at most 12 characters on one line"),
        ({"bignum": 42}, "scene 1 (bignum): parameter 'text' must be a non-empty string of at most 12 characters on one line"),
        ({"bignum": {"text": "42", "prefix": "version"}}, "scene 1 (bignum): parameter 'prefix' must be a non-empty string of at most 6 characters on one line"),
        ({"bignum": {"text": "42", "label": 1}}, "scene 1 (bignum): parameter 'label' must be a non-empty string"),
        ({"bignum": {"text": "42", "swoosh": 1}}, "scene 1 (bignum): parameter 'swoosh' must be true or false"),
        ({"bignum": {"text": "42", "color": "text"}}, "scene 1 (bignum): parameter 'color' must be one of: primary, secondary, accent"),
        # stamp
        ({"stamp": "a" * 25}, "scene 1 (stamp): parameter 'text' must be a non-empty string of at most 24 characters on one line"),
        ({"stamp": "  "}, "scene 1 (stamp): parameter 'text' must be a non-empty string of at most 24 characters on one line"),
        ({"stamp": {"text": "ok", "angle": 31}}, "scene 1 (stamp): parameter 'angle' must be a number between -30 and 30"),
        ({"stamp": {"text": "ok", "angle": "left"}}, "scene 1 (stamp): parameter 'angle' must be a number between -30 and 30"),
        ({"stamp": {"text": "ok", "color": "pink"}}, "scene 1 (stamp): parameter 'color' must be one of: primary, secondary, accent"),
        # highlight
        ({"highlight": "a" * 61}, "scene 1 (highlight): parameter 'text' must be a non-empty string of at most 60 characters on one line"),
        ({"highlight": "a\nb"}, "scene 1 (highlight): parameter 'text' must be a non-empty string of at most 60 characters on one line"),
        ({"highlight": {"text": "ok", "color": "card"}}, "scene 1 (highlight): parameter 'color' must be one of: primary, secondary, accent"),
        ({"highlight": {"text": "ok", "italic": True}}, "scene 1 (highlight): unknown parameter 'italic'; valid: text, color"),
    ],
)
def test_invalid_icon_params(raw, message):
    assert scene_error(raw) == message


def test_error_names_scene_index_in_a_script():
    with pytest.raises(ScriptError, match=r"^scene 2 \(stamp\): parameter 'angle'"):
        Video.from_dict({"scenes": [{"hero": "cpu"}, {"stamp": {"text": "x", "angle": 90}}]})


def test_rejected_set_leaves_scene_unchanged():
    v = Video()
    ref = v.stamp("ok")
    with pytest.raises(ScriptError, match="parameter 'angle'"):
        ref.set(angle=45)
    assert ref.scene["params"]["angle"] == -12.0


# -- Video methods and round trip -------------------------------------------------------------
def build_icons_video() -> Video:
    v = Video(theme="fruit")
    v.hero("cpu", label="Procesador", orbit=True)
    v.tiles(["mail", {"icon": "send", "label": "Enviar"}], columns=2, color="secondary")
    v.bignum("1.0.3", prefix="v", swoosh=True, label="nueva versión")
    v.stamp("aprobado", angle=10)
    v.highlight("Nunca deja de trabajar", color="accent")
    return v


def test_video_methods_and_round_trip(tmp_path):
    v = build_icons_video()
    data = v.to_dict()
    assert data["theme"] == "fruit" and "background" not in data
    assert data["scenes"] == [
        {"hero": {"icon": "cpu", "label": "Procesador", "orbit": True}},
        {"tiles": {"items": ["mail", {"icon": "send", "label": "Enviar"}], "columns": 2,
                   "color": "secondary"}},
        {"bignum": {"text": "1.0.3", "prefix": "v", "label": "nueva versión", "swoosh": True}},
        {"stamp": {"text": "aprobado", "angle": 10.0}},
        {"highlight": {"text": "Nunca deja de trabajar", "color": "accent"}},
    ]
    assert Video.from_dict(data).to_dict() == data
    path = tmp_path / "icons.yaml"
    path.write_text(v.to_yaml(), encoding="utf-8")
    assert Video.from_yaml(path).to_dict() == data


# -- docs and example ---------------------------------------------------------------------------
def test_showcase_example_uses_every_primitive_with_fruit():
    script = load_script(ROOT / "examples/icons_showcase.yaml")
    assert script["theme"] == "fruit"
    assert set(ICON_FX) <= {s["type"] for s in script["scenes"]}


def test_docs_have_a_section_table_and_example_per_primitive():
    doc = (ROOT / "docs/engines/icons.md").read_text(encoding="utf-8")
    sections = re.split(r"\n### ", doc)
    for name in ICON_FX:
        section = next(s for s in sections if s.startswith(f"`{name}` (primary: "))
        assert "| param | default | meaning |" in section
        for param in PRIMITIVES[name].params:
            assert f"| `{param.name}` |" in section
        block = re.search(r"```yaml\n(.*?)```", section, re.S)
        assert block, name
        script = normalize_script(yaml.safe_load(block.group(1)))
        assert name in {s["type"] for s in script["scenes"]}


# -- layout: inside the stage band in every format, with and without a brand --------------------
LAYOUT_CASES = {
    "hero": [{"hero": {"icon": "cpu", "label": "Procesador central", "orbit": True, "seconds": 1}}],
    "hero_plain": [{"hero": "moon"}],
    "tiles": [{"tiles": [{"icon": n, "label": f"Etiqueta {n}"} for n in
                         ("cpu", "database", "bolt", "mail", "cloud", "server")]}],
    "tiles_row": [{"tiles": {"items": ["mail", "inbox", "send"], "columns": 8}}],
    "bignum": [{"bignum": {"text": "1.0.3", "prefix": "v", "label": "nueva versión",
                           "swoosh": True}}],
    "bignum_long": [{"bignum": "123456789012"}],
    "stamp": [{"stamp": "aprobado"}],
    "stamp_over_hero": [{"hero": "shield"}, {"stamp": {"text": "seguro", "angle": 30}}],
    "highlight": [{"highlight": "Nunca deja de trabajar mientras todos duermen tranquilos"}],
}


def run_inside_band(layout_director, monkeypatch, scenes, fmt, theme, brand):
    """Run ``scenes`` through their handlers on a layout director; after every animation each
    visible part they added stays inside the Director's stage band."""
    from manim import tempconfig

    from colabgram.handlers import HANDLERS
    from colabgram.render import frame_settings

    raw = {"theme": theme, "format": fmt, "scenes": scenes}
    if brand:
        raw["brand"] = COMPACT_BRAND
    script = normalize_script(raw)
    eps = 1e-6
    with tempconfig(frame_settings(fmt, "draft")):
        d = layout_director(script)
        backdrop = {id(p) for m in d.scene.mobjects for p in m.get_family()}
        low, high = d.stage_center[1] - d.max_h / 2, d.stage_center[1] + d.max_h / 2
        left, right = d.stage_center[0] - d.max_w / 2, d.stage_center[0] + d.max_w / 2
        if brand:
            assert high < d.header_rule.get_y() and low > d.footer_rule.get_y()
        jump = d.play
        checks = []

        def check():
            for part in d.scene.get_mobject_family_members():
                if id(part) in backdrop or not part.has_points():
                    continue
                if part.get_stroke_opacity() == 0 and part.get_fill_opacity() == 0:
                    continue
                box = (part.get_left()[0], part.get_bottom()[1], part.get_right()[0], part.get_top()[1])
                inside = (left - eps <= box[0] and box[2] <= right + eps
                          and low - eps <= box[1] and box[3] <= high + eps)
                assert inside, (type(part).__name__, box, (left, low, right, high))
            checks.append(1)

        def play(*anims, run_time=None):
            jump(*anims, run_time=run_time)
            check()

        d.play = play
        stages = []
        for scene in script["scenes"]:
            HANDLERS[scene["type"]](d, **scene["params"])
            check()
            stages.append(d.stage)
    return d, stages, checks


@pytest.mark.parametrize("theme", ["fruit", "aurora"])
@pytest.mark.parametrize("brand", [False, True], ids=["no_brand", "brand"])
@pytest.mark.parametrize("fmt", ["landscape", "vertical", "square"])
@pytest.mark.parametrize("case", list(LAYOUT_CASES))
def test_primitive_stays_inside_the_stage_band(case, fmt, brand, theme, layout_director, monkeypatch):
    d, stages, checks = run_inside_band(layout_director, monkeypatch, LAYOUT_CASES[case], fmt,
                                        theme, brand)
    assert len(checks) >= 2
    assert stages[-1] is not None
    on_scene = {id(p) for p in d.scene.get_mobject_family_members()}
    assert all(id(p) in on_scene for p in stages[-1].get_family() if p.has_points())


# -- band use: content grows (not only shrinks) to use the stage band (L33 P2) -------------------
BAND_USE_CASES = {
    "hero": LAYOUT_CASES["hero"],
    "hero_plain": LAYOUT_CASES["hero_plain"],
    "tiles": LAYOUT_CASES["tiles"],
    "tiles_row": LAYOUT_CASES["tiles_row"],
    "tiles_showcase": [{"tiles": [{"icon": n, "label": t} for n, t in
                                   (("mail", "Correo"), ("calendar", "Agenda"),
                                    ("database", "Datos"), ("cloud", "Nube"))]}],
    "bignum": LAYOUT_CASES["bignum"],
    "bignum_long": LAYOUT_CASES["bignum_long"],
    "highlight": LAYOUT_CASES["highlight"],
    "highlight_short": [{"highlight": "Texto de ejemplo destacado"}],
}


@pytest.mark.parametrize("brand", [False, True], ids=["no_brand", "brand"])
@pytest.mark.parametrize("fmt", ["landscape", "vertical", "square"])
@pytest.mark.parametrize("case", list(BAND_USE_CASES))
def test_content_uses_the_stage_band(case, fmt, brand, layout_director, monkeypatch):
    d, stages, _ = run_inside_band(layout_director, monkeypatch, BAND_USE_CASES[case], fmt,
                                   "fruit", brand)
    use_w, use_h = stages[-1].width / d.max_w, stages[-1].height / d.max_h
    assert max(use_w, use_h) >= 0.7, (round(use_w, 3), round(use_h, 3))


@pytest.mark.parametrize("fmt", ["landscape", "vertical", "square"])
def test_a_single_short_item_does_not_grow_absurdly(fmt, layout_director, monkeypatch):
    from manim import Text

    d, stages, _ = run_inside_band(layout_director, monkeypatch, [{"tiles": ["cpu"]}], fmt,
                                   "fruit", False)
    assert stages[-1].height <= 0.5 * d.max_h and stages[-1].width <= 0.5 * d.max_w
    d, stages, _ = run_inside_band(layout_director, monkeypatch, [{"bignum": "1"}], fmt,
                                   "fruit", False)
    texts = [p for p in stages[-1].get_family() if isinstance(p, Text)]
    assert texts and max(t.height for t in texts) <= 0.6 * d.max_h


# -- stamp keeps clear of the stage's text (L33 P3) ---------------------------------------------
STAMP_OVER_TEXT = {
    "hero_label": [{"hero": {"icon": "cpu", "label": "Tu producto", "orbit": True}},
                   {"stamp": {"text": "nuevo", "angle": -12}}],
    "tiles_labels": BAND_USE_CASES["tiles_showcase"] + [{"stamp": "aprobado"}],
    "bignum_label": LAYOUT_CASES["bignum"] + [{"stamp": {"text": "estable", "angle": 20}}],
    "highlight": BAND_USE_CASES["highlight_short"] + [{"stamp": "ok"}],
}


@pytest.mark.parametrize("brand", [False, True], ids=["no_brand", "brand"])
@pytest.mark.parametrize("fmt", ["landscape", "vertical", "square"])
@pytest.mark.parametrize("case", list(STAMP_OVER_TEXT))
def test_stamp_does_not_cover_the_stage_text(case, fmt, brand, layout_director, monkeypatch):
    from manim import MarkupText, Text

    d, stages, _ = run_inside_band(layout_director, monkeypatch, STAMP_OVER_TEXT[case], fmt,
                                   "fruit", brand)
    under, stamped = stages
    badge = next(m for m in stamped.submobjects if m is not under)
    texts = [p for p in under.get_family() if isinstance(p, (Text, MarkupText))]
    assert texts
    bx0, by0, bx1, by1 = badge.get_left()[0], badge.get_bottom()[1], badge.get_right()[0], badge.get_top()[1]
    for t in texts:
        apart = (bx1 <= t.get_left()[0] or t.get_right()[0] <= bx0
                 or by1 <= t.get_bottom()[1] or t.get_top()[1] <= by0)
        assert apart, ((bx0, by0, bx1, by1), (t.get_left()[0], t.get_bottom()[1],
                                             t.get_right()[0], t.get_top()[1]))


def test_stamp_keeps_the_current_stage(layout_director, monkeypatch):
    d, stages, _ = run_inside_band(layout_director, monkeypatch, LAYOUT_CASES["stamp_over_hero"],
                                   "landscape", "fruit", False)
    hero, stamped = stages
    assert hero in stamped.submobjects
    on_scene = {id(p) for p in d.scene.get_mobject_family_members()}
    assert all(id(p) in on_scene for p in hero.get_family() if p.has_points())
