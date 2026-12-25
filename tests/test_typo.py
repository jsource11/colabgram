"""colabgram.typo (v0.6.0 T4.A, S2-S3): headline, section, typewriter.

Fast, no video: contract (validation, Video methods, YAML round trip, docs, example) and the
handlers run on the frameless layout scene (``layout_director``) in every format, with and
without a compact brand, checking that everything visible stays inside the stage band.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from typer.testing import CliRunner

from colabgram import ScriptError, Video
from colabgram.cli import app
from colabgram.primitives import PRIMITIVES, normalize_scene
from colabgram.script import load_script, normalize_script

ROOT = Path(__file__).resolve().parents[1]
NAMES = ("headline", "section", "typewriter")
FORMATS = ("landscape", "vertical", "square")
COMPACT_BRAND = {"top_left": "// tu-marca", "bottom_right": "tu-web.dev"}


def scene_error(raw) -> str:
    with pytest.raises(ScriptError) as exc:
        normalize_scene(0, raw)
    return str(exc.value)


# -- registration ----------------------------------------------------------------------------
def test_typo_primitives_are_registered_and_listed():
    from colabgram.typo.spec import PRIMITIVES as OWN

    assert tuple(p.name for p in OWN) == NAMES
    for name in NAMES:
        assert PRIMITIVES[name].primary
    result = CliRunner().invoke(app, ["primitives"])
    assert result.exit_code == 0
    for name in NAMES:
        assert f"\n{name}" in f"\n{result.output}"


def test_typo_handlers_are_registered():
    from colabgram.handlers import HANDLERS, load_extensions

    load_extensions()
    assert set(NAMES) <= set(HANDLERS)


def test_typo_specs_do_not_import_manim():
    code = "import sys, colabgram.typo.spec; print('manim' in sys.modules)"
    out = subprocess.run(
        [str(ROOT / ".venv/bin/python"), "-c", code], capture_output=True, text=True, check=True
    ).stdout.strip()
    assert out == "False"


# -- shorthand + defaults ----------------------------------------------------------------------
@pytest.mark.parametrize(
    ("raw", "params"),
    [
        (
            {"headline": "Hola mundo"},
            {"lines": ["Hola mundo"], "accent": [], "kicker": None, "subtitle": None,
             "two_tone": False, "color": "primary", "gradient": False},
        ),
        (
            {"headline": ["Línea uno", "Línea dos"]},
            {"lines": ["Línea uno", "Línea dos"], "accent": [], "kicker": None,
             "subtitle": None, "two_tone": False, "color": "primary", "gradient": False},
        ),
        ({"section": "03 · caché"}, {"label": "03 · caché", "color": "primary"}),
        (
            {"typewriter": "npm run build"},
            {"text": "npm run build", "highlight": [], "color": "secondary"},
        ),
    ],
)
def test_shorthand_fills_primary_and_defaults(raw, params):
    kind = next(iter(raw))
    assert normalize_scene(0, raw) == {"type": kind, "params": params}


def test_full_params_accepted():
    assert normalize_scene(0, {"headline": {
        "lines": ["Un agente", "que nunca para"], "accent": ["agente", "Para!"],
        "kicker": "intro", "subtitle": "una dirección distinta", "two_tone": True,
        "color": "secondary"}})["params"]["two_tone"] is True
    assert normalize_scene(0, {"section": {"label": "x", "color": "accent"}})
    assert normalize_scene(0, {"typewriter": {"text": "more voice capabilities",
                                              "highlight": ["Voice"], "color": "accent"}})
    assert normalize_scene(0, {"headline": ["a", "b", "c"]})
    assert normalize_scene(0, {"headline": "x" * 60})
    assert normalize_scene(0, {"section": "x" * 40})
    assert normalize_scene(0, {"typewriter": "x" * 200})
    assert normalize_scene(0, {"typewriter": "línea uno\nlínea dos"})


# -- S4 invalid params (exact messages) ----------------------------------------------------------
LINES = ("must be a text or a list of 1 to 3 lines "
         "(non-empty, one line, at most 60 characters each)")
SHORT = "must be a non-empty string of at most 40 characters on one line"
LONG = "must be a non-empty string of at most 60 characters on one line"
TEXT = "must be a non-empty string of at most 200 characters"
ROLES = "must be one of: primary, secondary, accent"


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        # headline
        ({"headline": ""}, f"scene 1 (headline): parameter 'lines' {LINES}"),
        ({"headline": "  "}, f"scene 1 (headline): parameter 'lines' {LINES}"),
        ({"headline": []}, f"scene 1 (headline): parameter 'lines' {LINES}"),
        ({"headline": ["a", "b", "c", "d"]}, f"scene 1 (headline): parameter 'lines' {LINES}"),
        ({"headline": ["a", ""]}, f"scene 1 (headline): parameter 'lines' {LINES}"),
        ({"headline": ["a", 3]}, f"scene 1 (headline): parameter 'lines' {LINES}"),
        ({"headline": "a\nb"}, f"scene 1 (headline): parameter 'lines' {LINES}"),
        ({"headline": "x" * 61}, f"scene 1 (headline): parameter 'lines' {LINES}"),
        ({"headline": 7}, f"scene 1 (headline): parameter 'lines' {LINES}"),
        ({"headline": {"lines": "a", "accent": [1]}},
         "scene 1 (headline): parameter 'accent' must be a list of non-empty strings"),
        ({"headline": {"lines": "a b", "accent": ["c"]}},
         "scene 1 (headline): accent 'c' is not a word of the lines"),
        ({"headline": {"lines": "a", "kicker": ""}}, f"scene 1 (headline): parameter 'kicker' {SHORT}"),
        ({"headline": {"lines": "a", "kicker": "x" * 41}}, f"scene 1 (headline): parameter 'kicker' {SHORT}"),
        ({"headline": {"lines": "a", "kicker": "a\nb"}}, f"scene 1 (headline): parameter 'kicker' {SHORT}"),
        ({"headline": {"lines": "a", "subtitle": 3}}, f"scene 1 (headline): parameter 'subtitle' {LONG}"),
        ({"headline": {"lines": "a", "subtitle": "x" * 61}}, f"scene 1 (headline): parameter 'subtitle' {LONG}"),
        ({"headline": {"lines": "a", "two_tone": "yes"}},
         "scene 1 (headline): parameter 'two_tone' must be true or false"),
        ({"headline": {"lines": "a", "two_tone": True}},
         "scene 1 (headline): 'two_tone' needs at least 2 lines"),
        ({"headline": {"lines": "a", "color": "red"}}, f"scene 1 (headline): parameter 'color' {ROLES}"),
        ({"headline": {"kicker": "a"}}, "scene 1 (headline): missing required parameter 'lines'"),
        ({"headline": {"lines": "a", "size": 3}},
         "scene 1 (headline): unknown parameter 'size'; valid: lines, accent, kicker, subtitle, "
         "two_tone, color, gradient"),
        ({"headline": {"lines": "a", "gradient": "yes"}},
         "scene 1 (headline): parameter 'gradient' must be true or false"),
        # section
        ({"section": ""}, f"scene 1 (section): parameter 'label' {SHORT}"),
        ({"section": "x" * 41}, f"scene 1 (section): parameter 'label' {SHORT}"),
        ({"section": "a\nb"}, f"scene 1 (section): parameter 'label' {SHORT}"),
        ({"section": 3}, f"scene 1 (section): parameter 'label' {SHORT}"),
        ({"section": {"label": "a", "color": "muted"}}, f"scene 1 (section): parameter 'color' {ROLES}"),
        ({"section": {"color": "accent"}}, "scene 1 (section): missing required parameter 'label'"),
        ({"section": {"label": "a", "number": 3}},
         "scene 1 (section): unknown parameter 'number'; valid: label, color"),
        # typewriter
        ({"typewriter": ""}, f"scene 1 (typewriter): parameter 'text' {TEXT}"),
        ({"typewriter": " \n "}, f"scene 1 (typewriter): parameter 'text' {TEXT}"),
        ({"typewriter": "x" * 201}, f"scene 1 (typewriter): parameter 'text' {TEXT}"),
        ({"typewriter": ["a"]}, f"scene 1 (typewriter): parameter 'text' {TEXT}"),
        ({"typewriter": {"text": "a", "highlight": [""]}},
         "scene 1 (typewriter): parameter 'highlight' must be a list of non-empty strings"),
        ({"typewriter": {"text": "a b", "highlight": ["c"]}},
         "scene 1 (typewriter): highlight 'c' is not a word of the text"),
        ({"typewriter": {"text": "a", "color": "text"}}, f"scene 1 (typewriter): parameter 'color' {ROLES}"),
        ({"typewriter": {"highlight": ["a"]}}, "scene 1 (typewriter): missing required parameter 'text'"),
        ({"typewriter": {"text": "a", "speed": 2}},
         "scene 1 (typewriter): unknown parameter 'speed'; valid: text, highlight, color"),
    ],
)
def test_invalid_typo_params(raw, message):
    assert scene_error(raw) == message


def test_error_names_scene_index_in_a_script():
    with pytest.raises(ScriptError, match=r"^scene 2 \(section\): parameter 'label'"):
        Video.from_dict({"scenes": [{"title": "x"}, {"section": ""}]})


def test_rejected_set_leaves_scene_unchanged():
    v = Video()
    ref = v.headline(["a", "b"])
    with pytest.raises(ScriptError, match="parameter 'color'"):
        ref.set(color="pink")
    assert ref.scene["params"] == normalize_scene(0, {"headline": ["a", "b"]})["params"]


# -- Video methods and round trip ------------------------------------------------------------------
def build_typo_video(theme: str = "fruit") -> Video:
    v = Video(theme=theme)
    v.section("01 · intro", color="accent")
    v.headline(["Un agente", "que nunca para"], accent=["agente"], kicker="intro",
               subtitle="una dirección distinta", two_tone=True)
    v.headline("Hola mundo")
    v.typewriter("more voice capabilities", highlight=["voice"])
    v.typewriter("ls -la")
    return v


def test_video_methods_and_round_trip_dict_and_yaml(tmp_path):
    v = build_typo_video()
    data = v.to_dict()
    assert data["scenes"] == [
        {"section": {"label": "01 · intro", "color": "accent"}},
        {"headline": {"lines": ["Un agente", "que nunca para"], "accent": ["agente"],
                      "kicker": "intro", "subtitle": "una dirección distinta", "two_tone": True}},
        {"headline": {"lines": ["Hola mundo"]}},
        {"typewriter": {"text": "more voice capabilities", "highlight": ["voice"]}},
        {"typewriter": {"text": "ls -la"}},
    ]
    assert Video.from_dict(data).to_dict() == data
    path = tmp_path / "typo.yaml"
    path.write_text(v.to_yaml(), encoding="utf-8")
    assert Video.from_yaml(path).to_dict() == data


def test_showcase_example_and_docs():
    script = load_script(ROOT / "examples/typo_showcase.yaml")
    assert script["theme"] == "fruit"
    assert set(NAMES) <= {s["type"] for s in script["scenes"]}
    doc = (ROOT / "docs/engines/typo.md").read_text(encoding="utf-8")
    for name in NAMES:
        assert f"## `{name}`" in doc
        for param in PRIMITIVES[name].params:
            assert f"`{param.name}`" in doc


# -- layout: built on the frameless scene, inside the stage band -----------------------------------
SCENES = {
    "headline": {"lines": ["Un agente de IA", "que nunca deja de trabajar"],
                 "accent": ["agente"], "kicker": "capítulo uno",
                 "subtitle": "una dirección distinta para tu equipo", "two_tone": True},
    "section": {"label": "03 · caché de consultas", "color": "accent"},
    "typewriter": {"text": "Los agentes ahora tienen more voice capabilities y menos latencia "
                           "en cada respuesta del sistema",
                   "highlight": ["voice", "latencia"]},
}


def _run_in_band(name, params, fmt, brand, theme, layout_director, monkeypatch):
    """Run the handler, checking after every animation that each visible part stays inside the
    stage band (a glass card may reach CARD_MARGIN past it). Returns (director, checks)."""
    from manim import tempconfig

    from colabgram import style
    from colabgram.director import CARD_MARGIN
    from colabgram.handlers import HANDLERS
    from colabgram.render import frame_settings

    raw = {"theme": theme, "format": fmt, "scenes": [{name: params}]}
    if brand:
        raw["brand"] = dict(COMPACT_BRAND)
    script = normalize_script(raw)
    scene = script["scenes"][0]
    cards = set()
    glass_card = style.glass_card

    def recorded_card(*args, **kwargs):
        card = glass_card(*args, **kwargs)
        cards.update(id(p) for p in card.get_family())
        return card

    monkeypatch.setattr(style, "glass_card", recorded_card)
    eps = 1e-6
    with tempconfig(frame_settings(fmt, "draft")):
        d = layout_director(script)
        backdrop = {id(p) for m in d.scene.mobjects for p in m.get_family()}
        low, high = d.stage_center[1] - d.max_h / 2, d.stage_center[1] + d.max_h / 2
        left, right = d.stage_center[0] - d.max_w / 2, d.stage_center[0] + d.max_w / 2
        jump = d.play
        checks = []

        def check():
            seen = 0
            for part in d.scene.get_mobject_family_members():
                if id(part) in backdrop or not part.has_points():
                    continue
                if part.get_stroke_opacity() == 0 and part.get_fill_opacity() == 0:
                    continue
                seen += 1
                box = (part.get_left()[0], part.get_bottom()[1], part.get_right()[0],
                       part.get_top()[1])
                room = eps + (CARD_MARGIN if id(part) in cards else 0.0)
                inside = (left - room <= box[0] and box[2] <= right + room
                          and low - room <= box[1] and box[3] <= high + room)
                assert inside, (type(part).__name__, box, (left, low, right, high))
            checks.append(seen)

        def play(*anims, run_time=None):
            jump(*anims, run_time=run_time)
            check()

        d.play = play
        HANDLERS[name](d, **scene["params"])
        check()
        assert d.stage is not None
    return d, checks


@pytest.mark.parametrize("theme", ["fruit", "aurora"])
@pytest.mark.parametrize("brand", [False, True], ids=["no-brand", "brand"])
@pytest.mark.parametrize("fmt", FORMATS)
@pytest.mark.parametrize("name", NAMES)
def test_scene_builds_inside_the_stage_band(name, fmt, brand, theme, layout_director,
                                            monkeypatch):
    _, checks = _run_in_band(name, SCENES[name], fmt, brand, theme, layout_director, monkeypatch)
    assert len(checks) >= 2 and checks[-1] > 0


@pytest.mark.parametrize("name", NAMES)
def test_shorthand_scene_builds_inside_the_stage_band(name, layout_director, monkeypatch):
    short = {"headline": "Hola", "section": "intro", "typewriter": "ls"}[name]
    _, checks = _run_in_band(name, short, "vertical", True, "fruit", layout_director, monkeypatch)
    assert checks[-1] > 0


def _colors(d):
    """Hex fill colors of every visible glyph left on stage."""
    return {part.get_fill_color().to_hex().lower() for part in d.stage.get_family()
            if part.has_points() and part.get_fill_opacity() > 0}


def test_headline_colors_follow_the_theme_roles(layout_director, monkeypatch):
    from colabgram.themes import get_theme

    theme = get_theme("fruit")
    d, _ = _run_in_band("headline", {"lines": ["uno", "dos"], "accent": ["uno"],
                                     "kicker": "k", "subtitle": "s", "color": "secondary"},
                        "landscape", False, "fruit", layout_director, monkeypatch)
    assert {theme.secondary, theme.text, theme.muted} <= _colors(d)
    d, _ = _run_in_band("headline", {"lines": ["uno", "dos"], "two_tone": True},
                        "landscape", False, "fruit", layout_director, monkeypatch)
    assert {theme.text, theme.primary} <= _colors(d)
    d, _ = _run_in_band("headline", {"lines": ["uno", "dos"]},
                        "landscape", False, "fruit", layout_director, monkeypatch)
    assert theme.primary not in _colors(d) and theme.text in _colors(d)


def _channel_gap(a, b):
    from manim import color_to_rgb

    return max(abs(x - y) for x, y in zip(color_to_rgb(a), color_to_rgb(b)))


@pytest.mark.parametrize("fmt", FORMATS)
@pytest.mark.parametrize("two_tone", [False, True])
def test_headline_gradient_runs_from_text_to_color(fmt, two_tone, layout_director, monkeypatch):
    from colabgram import style
    from colabgram.themes import get_theme

    theme = get_theme("fruit")
    params = {"lines": ["Responde en", "milisegundos"], "gradient": True, "two_tone": two_tone,
              "color": "accent"}
    d, _ = _run_in_band("headline", params, fmt, True, "fruit", layout_director, monkeypatch)
    rows = d.stage[1][0]  # no kicker/subtitle: the layout holds only the rows
    assert len(rows) == 2

    for index, row in enumerate(rows):
        glyphs = sorted(style.leaves(row), key=lambda g: g.get_center()[0])
        colors = [g.get_fill_color().to_hex().lower() for g in glyphs]
        if two_tone and index == 0:  # not an accent line: plain text
            assert set(colors) == {theme.text}
            continue
        assert _channel_gap(colors[0], theme.text) < 0.02, colors
        assert _channel_gap(colors[-1], theme.accent) < 0.02, colors
        assert len(set(colors)) > 2  # in between: a run, not two flat colors
        gaps = [_channel_gap(c, theme.accent) for c in colors]
        assert gaps == sorted(gaps, reverse=True)  # left to right toward the color


def test_headline_without_gradient_keeps_flat_colors(layout_director, monkeypatch):
    from colabgram import style
    from colabgram.themes import get_theme

    theme = get_theme("fruit")
    d, _ = _run_in_band("headline", {"lines": ["uno", "dos"], "two_tone": True},
                        "vertical", False, "fruit", layout_director, monkeypatch)
    rows = d.stage[1][0]  # no kicker/subtitle: the layout holds only the rows
    assert {g.get_fill_color().to_hex().lower() for g in style.leaves(rows[1])} == {theme.primary}
    assert {g.get_fill_color().to_hex().lower() for g in style.leaves(rows[0])} == {theme.text}


def test_section_and_typewriter_colors_follow_the_theme_roles(layout_director, monkeypatch):
    from colabgram.themes import get_theme

    theme = get_theme("fruit")
    d, _ = _run_in_band("section", {"label": "uno", "color": "accent"},
                        "square", False, "fruit", layout_director, monkeypatch)
    assert theme.accent in _colors(d)
    d, _ = _run_in_band("typewriter", {"text": "hola voice mundo", "highlight": ["voice"]},
                        "square", False, "fruit", layout_director, monkeypatch)
    assert {theme.secondary, theme.text} <= _colors(d)
    d, _ = _run_in_band("typewriter", {"text": "hola mundo"},
                        "square", False, "fruit", layout_director, monkeypatch)
    assert theme.secondary not in _colors(d)


def test_typewriter_types_character_by_character_with_a_cursor(layout_director, monkeypatch):
    """Halfway through the typing, only part of the glyphs is visible; the cursor stays."""
    from manim import tempconfig

    from colabgram.handlers import HANDLERS
    from colabgram.render import frame_settings

    script = normalize_script({"theme": "fruit", "scenes": [{"typewriter": "abcdefghij"}]})
    halves = []
    with tempconfig(frame_settings("landscape", "draft")):
        d = layout_director(script)
        jump = d.play

        def play(*anims, run_time=None):
            from manim.animation.animation import prepare_animation

            for anim in map(prepare_animation, anims):
                if getattr(anim, "typing", False):
                    anim._setup_scene(d.scene)
                    anim.begin()
                    anim.interpolate(0.5)
                    halves.append(sum(1 for g in anim.glyphs if g.get_fill_opacity() > 0))
                    anim.finish()
                    anim.clean_up_from_scene(d.scene)
                else:
                    jump(anim, run_time=run_time)

        d.play = play
        HANDLERS["typewriter"](d, **script["scenes"][0]["params"])
    assert halves and 0 < halves[0] < 10
