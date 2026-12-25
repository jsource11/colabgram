"""colabgram.panels (v0.6.0 T4.B: S2, S3): cardlist, numbered, chips and cta.

Fast, no video: handlers run on the frameless layout fixture (conftest ``layout_director``).
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np
import pytest
import yaml
from typer.testing import CliRunner

from colabgram import ScriptError, Video
from colabgram.cli import app
from colabgram.primitives import PRIMITIVES, normalize_scene
from colabgram.script import load_script, normalize_script

ROOT = Path(__file__).resolve().parents[1]
NAMES = ("cardlist", "numbered", "chips", "cta")
FORMATS = ("landscape", "vertical", "square")
COMPACT_BRAND = {"top_left": "// tu-marca", "bottom_right": "tu-web.dev"}
ICON_LIST = ("cpu, database, bolt, mail, inbox, send, pencil, check, user, shield, cloud, sun, "
             "moon, mic, laptop, layers, calendar, server")
CARD_KEYS = "title, icon, color, status, status_icon"


def scene_error(raw) -> str:
    with pytest.raises(ScriptError) as exc:
        normalize_scene(0, raw)
    return str(exc.value)


# -- registration ----------------------------------------------------------------------
def test_panels_primitives_are_registered_in_order_and_listed():
    from colabgram.panels.spec import PRIMITIVES as OWN

    assert [p.name for p in OWN] == list(NAMES)
    for name in NAMES:
        assert PRIMITIVES[name].primary
    out = CliRunner().invoke(app, ["primitives"]).output
    for name in NAMES:
        assert f"\n{name}" in f"\n{out}"


def test_panels_spec_does_not_import_manim():
    code = "import sys, colabgram.panels.spec; print('manim' in sys.modules)"
    out = subprocess.run(
        [str(ROOT / ".venv/bin/python"), "-c", code], capture_output=True, text=True, check=True
    ).stdout.strip()
    assert out == "False"


def test_spec_icon_names_match_the_icon_set():
    from colabgram.icons import ICONS
    from colabgram.panels.spec import ICON_NAMES

    assert ICON_NAMES == ICONS


# -- shorthand and defaults ---------------------------------------------------------------
@pytest.mark.parametrize(("raw", "params"), [
    ({"cardlist": ["Agentes"]}, {"items": [{"title": "Agentes"}], "pulse": False}),
    ({"cardlist": [{"title": "Agentes", "icon": "cpu", "color": "accent",
                    "status": "STABLE", "status_icon": "check"}]},
     {"items": [{"title": "Agentes", "icon": "cpu", "color": "accent",
                 "status": "STABLE", "status_icon": "check"}], "pulse": False}),
    ({"cardlist": [{"title": "A", "icon": None}]}, {"items": [{"title": "A"}], "pulse": False}),
    ({"numbered": ["uno", "dos"]},
     {"items": ["uno", "dos"], "colors": ["primary", "secondary", "accent"]}),
    ({"chips": ["multi-agent"]}, {"items": [{"text": "multi-agent"}]}),
    ({"chips": [{"text": "STABLE", "icon": "check"}, {"text": "NEEDS YOU", "icon": "user", "color": "accent"}]},
     {"items": [{"text": "STABLE", "icon": "check"}, {"text": "NEEDS YOU", "icon": "user", "color": "accent"}]}),
    ({"cta": "THAT'S A GUARDRAIL"}, {"text": "THAT'S A GUARDRAIL", "icon": None, "color": "secondary"}),
])
def test_shorthand_and_defaults(raw, params):
    assert normalize_scene(0, raw) == {"type": next(iter(raw)), "params": params}


@pytest.mark.parametrize("raw", [
    {"cardlist": {"items": ["x" * 32] * 4, "pulse": True}},
    {"cardlist": [{"title": "t", "status": "s" * 14, "status_icon": "user"}]},
    {"numbered": {"items": ["x" * 48] * 6, "colors": ["accent"] * 6}},
    {"chips": ["x" * 20] * 6},
    {"cta": {"text": "x" * 32, "icon": "server", "color": "primary"}},
])
def test_bounds_are_accepted(raw):
    assert normalize_scene(0, raw)["type"] == next(iter(raw))


CARDS = ("must be a list of 1 to 4 cards; each card is a title or a mapping with keys: " + CARD_KEYS)


@pytest.mark.parametrize(("raw", "message"), [
    ({"cardlist": None}, "missing required parameter 'items'"),
    ({"cardlist": []}, f"parameter 'items' {CARDS}"),
    ({"cardlist": ["a"] * 5}, f"parameter 'items' {CARDS}"),
    ({"cardlist": "solo"}, f"parameter 'items' {CARDS}"),
    ({"cardlist": [3]}, f"parameter 'items' {CARDS}"),
    ({"cardlist": ["a", {"title": "b", "name": "x"}]},
     f"parameter 'items' card 2: unknown key 'name'; valid: {CARD_KEYS}"),
    ({"cardlist": [{"icon": "cpu"}]}, "parameter 'items' card 1: missing 'title'"),
    ({"cardlist": ["x" * 33]},
     "parameter 'items' card 1: 'title' must be a non-empty text of at most 32 characters"),
    ({"cardlist": [{"title": " "}]},
     "parameter 'items' card 1: 'title' must be a non-empty text of at most 32 characters"),
    ({"cardlist": [{"title": "a", "subtitle": "x"}]},  # v0.6.0 L42: cards have no second line
     f"parameter 'items' card 1: unknown key 'subtitle'; valid: {CARD_KEYS}"),
    ({"cardlist": [{"title": "a", "icon": "rocket"}]},
     f"parameter 'items' card 1: 'icon' must be one of: {ICON_LIST}"),
    ({"cardlist": [{"title": "a", "color": "muted"}]},
     "parameter 'items' card 1: 'color' must be one of: primary, secondary, accent"),
    ({"cardlist": [{"title": "a", "status": "x" * 15}]},
     "parameter 'items' card 1: 'status' must be a non-empty text of at most 14 characters"),
    ({"cardlist": [{"title": "a", "status": "OK", "status_icon": "star"}]},
     "parameter 'items' card 1: 'status_icon' must be one of: check, user"),
    ({"cardlist": [{"title": "a", "status_icon": "user"}]},
     "parameter 'items' card 1: 'status_icon' needs a 'status'"),
    ({"cardlist": {"items": ["a"], "pulse": "yes"}}, "parameter 'pulse' must be true or false"),
    ({"cardlist": {"items": ["a"], "glow": True}}, "unknown parameter 'glow'; valid: items, pulse"),
    ({"numbered": ["solo"]},
     "parameter 'items' must be a list of 2 to 6 non-empty texts of at most 48 characters"),
    ({"numbered": ["a"] * 7},
     "parameter 'items' must be a list of 2 to 6 non-empty texts of at most 48 characters"),
    ({"numbered": ["a", "x" * 49]},
     "parameter 'items' must be a list of 2 to 6 non-empty texts of at most 48 characters"),
    ({"numbered": {"items": ["a", "b"], "colors": []}},
     "parameter 'colors' must be a list of 1 to 6 colors from: primary, secondary, accent"),
    ({"numbered": {"items": ["a", "b"], "colors": ["primary", "muted"]}},
     "parameter 'colors' must be a list of 1 to 6 colors from: primary, secondary, accent"),
    ({"chips": []},
     "parameter 'items' must be a list of 1 to 6 chips; each chip is a text or a mapping with keys: "
     "text, icon, color"),
    ({"chips": ["a"] * 7},
     "parameter 'items' must be a list of 1 to 6 chips; each chip is a text or a mapping with keys: "
     "text, icon, color"),
    ({"chips": [{"text": "a", "label": "b"}]},
     "parameter 'items' chip 1: unknown key 'label'; valid: text, icon, color"),
    ({"chips": [{"icon": "check"}]}, "parameter 'items' chip 1: missing 'text'"),
    ({"chips": ["ok", "x" * 21]},
     "parameter 'items' chip 2: 'text' must be a non-empty text of at most 20 characters"),
    ({"chips": [{"text": "a", "icon": "cpu"}]},
     "parameter 'items' chip 1: 'icon' must be one of: check, user"),
    ({"chips": [{"text": "a", "color": "text"}]},
     "parameter 'items' chip 1: 'color' must be one of: primary, secondary, accent"),
    ({"cta": None}, "missing required parameter 'text'"),
    ({"cta": "x" * 33}, "parameter 'text' must be a non-empty text of at most 32 characters"),
    ({"cta": {"text": "GO", "icon": "rocket"}}, f"parameter 'icon' must be one of: {ICON_LIST}"),
    ({"cta": {"text": "GO", "color": "muted"}},
     "parameter 'color' must be one of: primary, secondary, accent"),
])
def test_invalid_params_report_the_exact_message(raw, message):
    assert scene_error(raw) == f"scene 1 ({next(iter(raw))}): {message}"


def test_error_names_scene_index_in_a_script():
    with pytest.raises(ScriptError, match=r"^scene 2 \(chips\): parameter 'items' chip 1: missing 'text'$"):
        Video.from_dict({"scenes": [{"title": "x"}, {"chips": [{"icon": "user"}]}]})


def test_rejected_set_leaves_scene_unchanged():
    v = Video()
    ref = v.cta("GO")
    with pytest.raises(ScriptError, match="parameter 'color'"):
        ref.set(color="muted")
    assert ref.scene["params"] == {"text": "GO", "icon": None, "color": "secondary"}


# -- Video methods and round trip -------------------------------------------------------------
def build_panels_video(theme: str = "fruit") -> Video:
    v = Video(theme=theme, brand=dict(COMPACT_BRAND))
    v.cardlist([{"title": "Agentes", "icon": "cpu", "status": "STABLE"},
                {"title": "Revisión", "icon": "user", "color": "accent", "status": "NEEDS YOU",
                 "status_icon": "user"},
                "Despliegue"], pulse=True)
    v.numbered(["Leer el ticket", "Escribir la prueba", "Hacer el cambio"], colors=["accent", "primary"])
    v.chips(["multi-agent", {"text": "STABLE", "icon": "check"}, {"text": "NEEDS YOU", "icon": "user"}])
    v.cta("THAT'S A GUARDRAIL", icon="shield")
    return v


def test_video_methods_build_the_normalized_scenes():
    v = build_panels_video()
    scenes = v._script()["scenes"]
    assert [s["type"] for s in scenes] == list(NAMES)
    assert scenes[0]["params"]["pulse"] is True
    assert scenes[0]["params"]["items"][2] == {"title": "Despliegue"}
    assert scenes[3]["params"] == {"text": "THAT'S A GUARDRAIL", "icon": "shield", "color": "secondary"}


def test_round_trip_dict_and_yaml(tmp_path):
    v = build_panels_video()
    data = v.to_dict()
    assert data["scenes"][1] == {"numbered": {"items": ["Leer el ticket", "Escribir la prueba",
                                                        "Hacer el cambio"], "colors": ["accent", "primary"]}}
    assert data["scenes"][3] == {"cta": {"text": "THAT'S A GUARDRAIL", "icon": "shield"}}
    assert data["scenes"][2] == {"chips": {"items": [{"text": "multi-agent"},
                                                     {"text": "STABLE", "icon": "check"},
                                                     {"text": "NEEDS YOU", "icon": "user"}]}}
    assert Video.from_dict(data).to_dict() == data
    path = tmp_path / "panels.yaml"
    path.write_text(v.to_yaml(), encoding="utf-8")
    assert Video.from_yaml(path).to_dict() == data


def test_showcase_example_and_docs():
    script = load_script(ROOT / "examples/panels_showcase.yaml")
    assert script["theme"] == "fruit"
    assert {s["type"] for s in script["scenes"]} >= set(NAMES)
    doc = (ROOT / "docs/engines/panels.md").read_text(encoding="utf-8")
    for name in NAMES:
        prim = PRIMITIVES[name]
        assert f"### `{name}` (primary: `{prim.primary}`)" in doc
        for param in prim.params:
            assert f"| `{param.name}` |" in doc


# -- layout: every part inside the stage band, 3 formats, with and without brand ---------------
SCENES = {
    "cardlist": {"cardlist": {"items": [
        {"title": "Agentes autónomos", "icon": "cpu",
         "status": "STABLE"},
        {"title": "Revisión humana", "icon": "user", "color": "accent",
         "status": "NEEDS YOU", "status_icon": "user"},
        {"title": "Base de datos", "icon": "database", "color": "secondary"},
        "Despliegue continuo sin pausa",
    ], "pulse": True}},
    "numbered": {"numbered": ["Leer el ticket con calma", "Escribir la prueba primero",
                              "Hacer el cambio más pequeño", "Revisar el diff",
                              "Publicar la versión", "x" * 48]},
    "chips": {"chips": ["multi-agent", "streaming", {"text": "STABLE", "icon": "check"},
                        {"text": "NEEDS YOU", "icon": "user"}, "x" * 20, "tool use"]},
    "cta": {"cta": {"text": "THAT'S A GUARDRAIL " + "X" * 13, "icon": "shield"}},
}


def _box(part):
    return part.get_left()[0], part.get_bottom()[1], part.get_right()[0], part.get_top()[1]


def _run_contained(layout_director, fmt, theme, brand, name, raw=None):
    from manim import tempconfig

    from colabgram.handlers import HANDLERS
    from colabgram.render import frame_settings

    data = {"theme": theme, "format": fmt, "scenes": [raw or SCENES[name]]}
    if brand:
        data["brand"] = dict(COMPACT_BRAND)
    script = normalize_script(data)
    scene = script["scenes"][0]
    eps = 1e-6
    checks = []
    with tempconfig(frame_settings(fmt, "draft")):
        d = layout_director(script)
        backdrop = {id(p) for m in d.scene.mobjects for p in m.get_family()}
        low, high = d.stage_center[1] - d.max_h / 2, d.stage_center[1] + d.max_h / 2
        left, right = d.stage_center[0] - d.max_w / 2, d.stage_center[0] + d.max_w / 2
        jump = d.play

        def check():
            for part in d.scene.get_mobject_family_members():
                if id(part) in backdrop or not part.has_points():
                    continue
                if part.get_stroke_opacity() == 0 and part.get_fill_opacity() == 0:
                    continue
                box = _box(part)
                inside = (left - eps <= box[0] and box[2] <= right + eps
                          and low - eps <= box[1] and box[3] <= high + eps)
                assert inside, (name, type(part).__name__, box, (left, low, right, high))
            checks.append(1)

        def play(*anims, run_time=None):
            jump(*anims, run_time=run_time)
            check()

        d.play = play
        HANDLERS[scene["type"]](d, **scene["params"])
        check()
        assert d.stage is not None
        visible = [p for p in d.scene.get_mobject_family_members()
                   if id(p) not in backdrop and p.has_points()
                   and (p.get_stroke_opacity() > 0 or p.get_fill_opacity() > 0)]
    assert len(checks) >= 2
    return d, visible


@pytest.mark.parametrize("theme", ["fruit", "aurora"])
@pytest.mark.parametrize("brand", [False, True], ids=["no-brand", "brand"])
@pytest.mark.parametrize("fmt", FORMATS)
@pytest.mark.parametrize("name", NAMES)
def test_every_part_stays_inside_the_stage_band(name, fmt, brand, theme, layout_director):
    _, visible = _run_contained(layout_director, fmt, theme, brand, name)
    assert visible


def _showcase_scene(name):
    """The raw ``name`` scene of examples/panels_showcase.yaml (the content of the L33 render)."""
    scenes = yaml.safe_load((ROOT / "examples/panels_showcase.yaml").read_text(encoding="utf-8"))
    return next(s for s in scenes["scenes"] if name in s)


@pytest.mark.parametrize("content", ["tests", "showcase"])
@pytest.mark.parametrize("brand", [False, True], ids=["no-brand", "brand"])
@pytest.mark.parametrize("fmt", FORMATS)
@pytest.mark.parametrize("name", NAMES)
def test_content_uses_the_stage_band(name, fmt, brand, content, layout_director):
    """L33 P1: the content grows to use the band (not only shrinks): at least 70% of its width or
    of its height, whichever binds first, and it stays inside it."""
    raw = SCENES[name] if content == "tests" else _showcase_scene(name)
    d, _ = _run_contained(layout_director, fmt, "fruit", brand, name, raw)
    used = max(d.stage.width / d.max_w, d.stage.height / d.max_h)
    assert used >= 0.7, (name, fmt, brand, round(d.stage.width / d.max_w, 2),
                         round(d.stage.height / d.max_h, 2))


@pytest.mark.parametrize("raw", [{"cardlist": ["Uno"]}, {"chips": ["ok"]}, {"cta": "GO"},
                                 {"numbered": ["a", "b"]}])
def test_a_single_short_item_grows_but_is_not_stretched_to_the_band(raw, layout_director):
    from colabgram.panels.handlers import MAX_GROW

    name = next(iter(raw))
    d, _ = _run_contained(layout_director, "landscape", "fruit", False, name, raw)
    assert d.stage.width < 0.6 * d.max_w and d.stage.height < 0.6 * d.max_h
    texts = [m for m in d.stage.get_family() if type(m).__name__ in ("Text", "MarkupText")]
    natural = {"cardlist": 30, "chips": 22, "cta": 36, "numbered": 30}[name]
    biggest = max(t.font_size for t in texts)
    assert natural * 1.5 < biggest <= natural * MAX_GROW + 1e-6


def test_stage_is_cleared_between_two_panels(layout_director):
    """A second panel replaces the first one (it leaves through the stage exit)."""
    from manim import tempconfig

    from colabgram.handlers import HANDLERS
    from colabgram.render import frame_settings

    script = normalize_script({"theme": "fruit", "scenes": [SCENES["chips"], SCENES["cta"]]})
    with tempconfig(frame_settings("landscape", "draft")):
        d = layout_director(script)
        for scene in script["scenes"]:
            HANDLERS[scene["type"]](d, **scene["params"])
            first = d.stage if scene["type"] == "chips" else first
        stage_ids = {id(p) for p in d.stage.family_members_with_points()}
        on_scene = {id(p) for p in d.scene.get_mobject_family_members()}
        assert not {id(p) for p in first.family_members_with_points()} & on_scene
        assert stage_ids <= on_scene


def _icon_spy(monkeypatch):
    from colabgram.panels import handlers as H

    names = []
    real = H.icon

    def spy(name, color, size=1.0):
        names.append((name, str(color).lower()))
        return real(name, color, size)

    monkeypatch.setattr(H, "icon", spy)
    return names


def test_status_pills_use_the_check_and_user_icons(layout_director, monkeypatch):
    from colabgram.themes import THEMES

    theme = THEMES["fruit"]
    names = _icon_spy(monkeypatch)
    _run_contained(layout_director, "landscape", "fruit", False, "chips")
    assert ("check", theme.secondary.lower()) in names
    assert ("user", theme.accent.lower()) in names
    names.clear()
    _run_contained(layout_director, "landscape", "fruit", False, "cardlist")
    assert [n for n, _ in names] == ["cpu", "check", "user", "user", "database"]


def test_cta_draws_its_icon_and_caps_text(layout_director, monkeypatch):
    names = _icon_spy(monkeypatch)
    d, visible = _run_contained(layout_director, "vertical", "fruit", True, "cta",
                                {"cta": {"text": "Go now", "icon": "bolt", "color": "accent"}})
    assert names == [("bolt", d.theme.accent.lower())]
    texts = [m for m in d.stage.get_family() if hasattr(m, "original_text")]
    assert any("GO NOW" in t.original_text for t in texts)


def test_numbered_rows_show_two_digit_numbers_colored_per_item(layout_director):
    d, _ = _run_contained(layout_director, "square", "fruit", False, "numbered",
                          {"numbered": {"items": ["a", "b", "c"], "colors": ["accent", "primary"]}})
    numbers = {m.text: m.get_color().to_hex().lower() for m in d.stage.get_family()
               if type(m).__name__ == "Text" and m.text.startswith("0")}
    assert numbers == {"01": d.theme.accent.lower(), "02": d.theme.primary.lower(),
                       "03": d.theme.accent.lower()}


def test_pulse_breathes_the_glow_without_moving_anything(layout_director):
    """``pulse: true`` adds one animation at the end: mid-way the glow dims, nothing moves, and it
    ends exactly as it started."""
    from manim import tempconfig
    from manim.animation.animation import prepare_animation

    from colabgram.handlers import HANDLERS
    from colabgram.render import frame_settings

    def run(pulse):
        raw = {"cardlist": {"items": ["Uno", "Dos"], "pulse": pulse}}
        script = normalize_script({"theme": "fruit", "scenes": [raw]})
        frames = []
        with tempconfig(frame_settings("landscape", "draft")):
            d = layout_director(script)

            def play(*anims, run_time=None):
                for anim in map(prepare_animation, anims):
                    anim._setup_scene(d.scene)
                    anim.begin()
                    snap = []
                    for alpha in (0.0, 0.25, 1.0):
                        anim.interpolate(alpha)
                        parts = d.scene.get_mobject_family_members()
                        snap.append((sum(p.get_stroke_opacity() for p in parts),
                                     [p.points.copy() for p in parts]))
                    anim.finish()
                    anim.clean_up_from_scene(d.scene)
                    frames.append(snap)

            d.play = play
            HANDLERS["cardlist"](d, **script["scenes"][0]["params"])
        return frames

    plain, pulsed = run(False), run(True)
    assert len(pulsed) == len(plain) + 1
    (start, start_pts), (mid, mid_pts), (end, end_pts) = pulsed[-1]
    assert mid < start - 1e-3 and abs(end - start) < 1e-6
    assert all(np.allclose(a, b) for a, b in zip(start_pts, mid_pts))
    assert all(np.allclose(a, b) for a, b in zip(start_pts, end_pts))


@pytest.mark.parametrize("fmt", ["landscape", "vertical", "square"])
def test_card_draws_only_icon_title_and_pill(fmt, layout_director):  # v0.6.0 L42
    from manim import MarkupText, Text, tempconfig

    from colabgram.handlers import HANDLERS
    from colabgram.render import frame_settings
    from colabgram.script import normalize_script

    script = normalize_script({"theme": "fruit", "format": fmt, "scenes": [
        {"cardlist": [{"title": "Agentes", "icon": "cpu", "status": "STABLE"}]}]})
    scene = script["scenes"][0]
    with tempconfig(frame_settings(fmt, "draft")):
        d = layout_director(script)
        HANDLERS[scene["type"]](d, **scene["params"])
        texts = [m for m in d.stage.get_family() if isinstance(m, (Text, MarkupText))]
    assert [m.text for m in texts] == ["Agentes", "STABLE"]
    assert not any(isinstance(m, MarkupText) for m in texts)


def test_check_rejects_card_subtitle(tmp_path):  # v0.6.0 L42, CLI path
    f = tmp_path / "s.yaml"
    f.write_text('scenes:\n  - cardlist: [{ title: "A", subtitle: "x" }]\n')
    res = CliRunner().invoke(app, ["check", str(f)])
    assert res.exit_code == 1
    assert ("scene 1 (cardlist): parameter 'items' card 1: unknown key 'subtitle'; "
            "valid: title, icon, color, status, status_icon") in res.output
