"""colabgram.motionfx: waveform, orbit and the script option ``progress`` (v0.6.0 T4.D: S2, S3).

Fast, no video: handlers run on the frameless layout fixture (conftest ``layout_director``).
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from colabgram import ScriptError, Video
from colabgram.cli import TEMPLATE, app
from colabgram.primitives import PRIMITIVES, normalize_scene
from colabgram.script import dump_script, load_script, normalize_script, serialize_script

runner = CliRunner()
ROOT = Path(__file__).resolve().parents[1]
NAMES = ("waveform", "orbit")
FORMATS = ("landscape", "vertical", "square")
COMPACT_BRAND = {"top_left": "// tu-marca", "bottom_right": "tu-web.dev"}
ICON_NAMES = ("cpu, database, bolt, mail, inbox, send, pencil, check, user, shield, cloud, sun, "
              "moon, mic, laptop, layers, calendar, server")
CASES = [
    ("waveform", {}),
    ("waveform", {"bars": 64, "seconds": 2, "color": "secondary", "label": "Tu voz, en ondas"}),
    ("waveform", {"bars": 8, "label": "Pocas barras"}),
    ("orbit", {"text": "Agente"}),
    ("orbit", {"text": "Agente siempre activo", "nodes": ["sun", "moon", "cpu", "cloud", "mail", "user"],
               "pill": "24/7", "seconds": 2}),
    ("orbit", {"text": "Ciclo", "nodes": ["bolt"], "pill": "siempre on"}),
]


# -- registration ----------------------------------------------------------------------------
def test_motionfx_primitives_are_registered_and_listed():
    from colabgram.motionfx.spec import PRIMITIVES as OWN

    assert [p.name for p in OWN] == list(NAMES)
    assert set(NAMES) <= set(PRIMITIVES)
    result = runner.invoke(app, ["primitives"])
    assert result.exit_code == 0
    for name in NAMES:
        assert f"\n{name} " in "\n" + result.output


def test_spec_does_not_import_manim():
    code = "import sys, colabgram.motionfx.spec; print('manim' in sys.modules)"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "False"


def test_handlers_are_registered():
    from colabgram.handlers import HANDLERS, load_extensions

    load_extensions()
    assert set(NAMES) <= set(HANDLERS)


# -- shorthand and defaults --------------------------------------------------------------------
@pytest.mark.parametrize(("raw", "params"), [
    ({"waveform": None}, {"bars": 24, "seconds": 3.0, "color": "accent", "label": None}),
    ({"waveform": 32}, {"bars": 32, "seconds": 3.0, "color": "accent", "label": None}),
    ({"waveform": {"bars": 8, "seconds": 1, "color": "primary", "label": "Voz"}},
     {"bars": 8, "seconds": 1.0, "color": "primary", "label": "Voz"}),
    ({"waveform": {"bars": 64, "seconds": 20}},
     {"bars": 64, "seconds": 20.0, "color": "accent", "label": None}),
    ({"orbit": "Agente"}, {"text": "Agente", "nodes": ["sun", "moon"], "pill": None, "seconds": 4.0}),
    ({"orbit": {"text": "x" * 24, "nodes": "cpu", "pill": "y" * 12, "seconds": 1}},
     {"text": "x" * 24, "nodes": ["cpu"], "pill": "y" * 12, "seconds": 1.0}),
    ({"orbit": {"text": "A", "nodes": ["sun", "moon", "cpu", "cloud", "mail", "user"]}},
     {"text": "A", "nodes": ["sun", "moon", "cpu", "cloud", "mail", "user"], "pill": None, "seconds": 4.0}),
])
def test_shorthand_and_defaults(raw, params):
    assert normalize_scene(0, raw) == {"type": next(iter(raw)), "params": params}


# -- validation: exact messages naming the scene ------------------------------------------------
@pytest.mark.parametrize(("raw", "message"), [
    ({"waveform": 7}, "scene 1 (waveform): parameter 'bars' must be an integer between 8 and 64"),
    ({"waveform": 65}, "scene 1 (waveform): parameter 'bars' must be an integer between 8 and 64"),
    ({"waveform": 12.5}, "scene 1 (waveform): parameter 'bars' must be an integer between 8 and 64"),
    ({"waveform": True}, "scene 1 (waveform): parameter 'bars' must be an integer between 8 and 64"),
    ({"waveform": {"seconds": 0.5}}, "scene 1 (waveform): parameter 'seconds' must be a number between 1 and 20"),
    ({"waveform": {"seconds": 21}}, "scene 1 (waveform): parameter 'seconds' must be a number between 1 and 20"),
    ({"waveform": {"color": "muted"}},
     "scene 1 (waveform): parameter 'color' must be one of: primary, secondary, accent"),
    ({"waveform": {"label": " "}}, "scene 1 (waveform): parameter 'label' must be a non-empty string"),
    ({"waveform": {"amp": 1}}, "scene 1 (waveform): unknown parameter 'amp'; valid: bars, seconds, color, label"),
    ({"orbit": None}, "scene 1 (orbit): missing required parameter 'text'"),
    ({"orbit": ""}, "scene 1 (orbit): parameter 'text' must be a non-empty string of at most 24 characters on one line"),
    ({"orbit": "x" * 25},
     "scene 1 (orbit): parameter 'text' must be a non-empty string of at most 24 characters on one line"),
    ({"orbit": "a\nb"}, "scene 1 (orbit): parameter 'text' must be a non-empty string of at most 24 characters on one line"),
    ({"orbit": {"text": "A", "nodes": []}}, "scene 1 (orbit): parameter 'nodes' must be a list of 1 to 6 icon names"),
    ({"orbit": {"text": "A", "nodes": ["sun"] * 7}},
     "scene 1 (orbit): parameter 'nodes' must be a list of 1 to 6 icon names"),
    ({"orbit": {"text": "A", "nodes": [3]}}, "scene 1 (orbit): parameter 'nodes' must be a list of 1 to 6 icon names"),
    ({"orbit": {"text": "A", "nodes": ["sun", "rocket"]}},
     f"scene 1 (orbit): parameter 'nodes' has unknown icon 'rocket'; valid: {ICON_NAMES}"),
    ({"orbit": {"text": "A", "pill": "y" * 13}},
     "scene 1 (orbit): parameter 'pill' must be a non-empty string of at most 12 characters on one line"),
    ({"orbit": {"text": "A", "pill": ""}},
     "scene 1 (orbit): parameter 'pill' must be a non-empty string of at most 12 characters on one line"),
    ({"orbit": {"text": "A", "seconds": 0}}, "scene 1 (orbit): parameter 'seconds' must be a number between 1 and 20"),
    ({"orbit": {"text": "A", "center": 1}},
     "scene 1 (orbit): unknown parameter 'center'; valid: text, nodes, pill, seconds"),
])
def test_invalid_parameters_name_the_scene(raw, message):
    with pytest.raises(ScriptError) as exc:
        normalize_scene(0, raw)
    assert str(exc.value) == message


# -- Video methods and YAML round trip ------------------------------------------------------------
def test_video_methods_build_the_scenes():
    v = Video(theme="fruit")
    v.waveform(16, label="Voz")
    v.orbit("Agente", nodes=["sun", "moon"], pill="24/7")
    assert v.to_dict()["scenes"] == [
        {"waveform": {"bars": 16, "label": "Voz"}},
        {"orbit": {"text": "Agente", "pill": "24/7"}},
    ]
    with pytest.raises(ScriptError) as exc:
        v.waveform(3)
    assert str(exc.value) == "scene 3 (waveform): parameter 'bars' must be an integer between 8 and 64"


@pytest.mark.parametrize(("kind", "raw"), CASES)
def test_scenes_round_trip_through_yaml(kind, raw):
    script = normalize_script({"theme": "fruit", "scenes": [{kind: raw}]})
    again = normalize_script(yaml.safe_load(dump_script(script)))
    assert again == script
    assert normalize_script(serialize_script(script)) == script


# -- layout: the stage band in every format, with and without a brand -----------------------------
def _run(layout_director, monkeypatch, fmt, kind, raw, brand=None, theme="fruit", probe=True):
    """Run one handler; after every animation (and inside each motion, at several alphas) every
    visible part it added stays inside the stage band (glass cards may reach CARD_MARGIN past it)."""
    from manim import Scene, UpdateFromAlphaFunc, tempconfig
    from manim.animation.animation import prepare_animation

    from colabgram import style
    from colabgram.director import CARD_MARGIN
    from colabgram.handlers import HANDLERS
    from colabgram.render import frame_settings

    data = {"theme": theme, "format": fmt, "scenes": [{kind: raw}]}
    if brand:
        data["brand"] = brand
    script = normalize_script(data)
    scene = script["scenes"][0]
    cards = set()
    glass_card = style.glass_card

    def recorded_card(*args, **kwargs):
        card = glass_card(*args, **kwargs)
        cards.update(id(p) for p in card.get_family())
        return card

    monkeypatch.setattr(style, "glass_card", recorded_card)
    checks = []
    with tempconfig(frame_settings(fmt, "draft")):
        d = layout_director(script)
        backdrop = {id(p) for m in d.scene.mobjects for p in m.get_family()}
        low, high = d.stage_center[1] - d.max_h / 2, d.stage_center[1] + d.max_h / 2
        left, right = d.stage_center[0] - d.max_w / 2, d.stage_center[0] + d.max_w / 2
        eps = 1e-6

        def check(parts):
            for part in parts:
                if id(part) in backdrop or not part.has_points():
                    continue
                if part.get_stroke_opacity() == 0 and part.get_fill_opacity() == 0:
                    continue
                box = (part.get_left()[0], part.get_bottom()[1], part.get_right()[0], part.get_top()[1])
                room = eps + (CARD_MARGIN if id(part) in cards else 0.0)
                inside = (left - room <= box[0] and box[2] <= right + room
                          and low - room <= box[1] and box[3] <= high + room)
                assert inside, (kind, fmt, type(part).__name__, box, (left, low, right, high))
            checks.append(1)

        def play(*anims, run_time=None):
            prepared = [prepare_animation(a) for a in anims]
            for anim in prepared:
                anim._setup_scene(d.scene)
                anim.begin()
                if anim.mobject not in d.scene.mobjects:
                    d.scene.add(anim.mobject)
            motions = [a for a in prepared if isinstance(a, UpdateFromAlphaFunc)]
            for alpha in ((0.13, 0.37, 0.5, 0.71, 0.9) if probe and motions else ()):
                for anim in prepared:
                    anim.interpolate(alpha)
                check([p for a in motions for p in a.mobject.get_family()])
            for anim in prepared:
                anim.interpolate(1.0)
                anim.finish()
                anim.clean_up_from_scene(d.scene)
            check(d.scene.get_mobject_family_members())

        def remove(*mobs):  # like manim's Cairo scene: a removed part leaves its groups too
            d.scene.mobjects = Scene.get_restructured_mobject_list(d.scene, d.scene.mobjects, mobs)

        d.play = play
        d.scene.remove = remove
        d.backdrop = backdrop
        HANDLERS[kind](d, **scene["params"])
        check(d.scene.get_mobject_family_members())
    assert len(checks) >= 3
    return d


@pytest.mark.parametrize("brand", [None, COMPACT_BRAND], ids=["no-brand", "brand"])
@pytest.mark.parametrize("fmt", FORMATS)
@pytest.mark.parametrize(("kind", "raw"), CASES)
def test_scene_stays_inside_the_stage_band(kind, raw, fmt, brand, layout_director, monkeypatch):
    d = _run(layout_director, monkeypatch, fmt, kind, raw, brand=brand)
    assert d.stage is not None


def _band_use(d):
    """(width / max_w, height / max_h) of the visible stage parts' bounding box."""
    parts = [p for p in d.stage.get_family() if p.has_points()
             and (p.get_stroke_opacity() > 0 or p.get_fill_opacity() > 0)]
    left = min(p.get_left()[0] for p in parts)
    right = max(p.get_right()[0] for p in parts)
    low = min(p.get_bottom()[1] for p in parts)
    high = max(p.get_top()[1] for p in parts)
    return (right - left) / d.max_w, (high - low) / d.max_h


@pytest.mark.parametrize("brand", [None, COMPACT_BRAND], ids=["no-brand", "brand"])
@pytest.mark.parametrize("fmt", FORMATS)
@pytest.mark.parametrize(("kind", "raw"), CASES)
def test_scene_uses_the_stage_band(kind, raw, fmt, brand, layout_director, monkeypatch):
    """L33 P4: the content grows into the band too, not only shrinks: it takes at least 70% of
    the band width or of the band height, whichever binds first."""
    d = _run(layout_director, monkeypatch, fmt, kind, raw, brand=brand, probe=False)
    w, h = _band_use(d)
    assert w >= 0.7 or h >= 0.7, (kind, fmt, round(w, 3), round(h, 3))


@pytest.mark.parametrize("fmt", FORMATS)
@pytest.mark.parametrize(("kind", "raw", "natural"), [
    ("waveform", {"bars": 8, "label": "Voz"}, 28),
    ("orbit", {"text": "A", "nodes": ["sun"]}, 40),
])
def test_short_texts_and_icons_do_not_grow_past_their_cap(kind, raw, natural, fmt, layout_director,
                                                           monkeypatch):
    """A single short item fills the band with its shapes, not with huge text or icons."""
    from colabgram.motionfx.handlers import NODE_RADIUS, TEXT_GROW

    d = _run(layout_director, monkeypatch, fmt, kind, raw, probe=False)
    word = d.stage.label
    plain = d.text(word.text, natural, d.theme.text)
    assert word.height <= plain.height * TEXT_GROW + 1e-6
    for node in getattr(d.stage, "nodes", []):
        assert node.width <= 2 * NODE_RADIUS * TEXT_GROW * 1.3  # disc plus its halo


@pytest.mark.parametrize(("kind", "raw"), CASES[::3] + CASES[1::3])
def test_everything_left_on_the_scene_belongs_to_the_stage(kind, raw, layout_director, monkeypatch):
    d = _run(layout_director, monkeypatch, "landscape", kind, raw, probe=False)
    live = {id(p) for p in d.stage.get_family()}
    drawn = {id(p) for m in d.scene.mobjects for p in m.get_family() if p.has_points()}
    assert not (drawn - live - d.backdrop)


@pytest.mark.parametrize("theme", ["fruit", "aurora"])
@pytest.mark.parametrize(("kind", "raw"), CASES[::3] + CASES[1::3])
def test_colors_come_from_the_theme(kind, raw, theme, layout_director, monkeypatch):
    from colabgram.themes import get_theme

    colors = {c.lower() for c in vars(get_theme(theme)).values() if isinstance(c, str) and c.startswith("#")}
    d = _run(layout_director, monkeypatch, "square", kind, raw, theme=theme, probe=False)
    for part in d.stage.get_family():
        if not part.has_points():
            continue
        if part.get_stroke_width() > 0 and part.get_stroke_opacity() > 0:
            for color in part.get_stroke_colors():
                assert color.to_hex().lower() in colors | {"#ffffff"}, (kind, part)
        if part.get_fill_opacity() > 0:
            for color in part.get_fill_colors():
                assert color.to_hex().lower() in colors | {"#ffffff"}, (kind, part)


def test_waveform_draws_one_rounded_bar_per_count_in_the_role_color(layout_director, monkeypatch):
    from colabgram.themes import get_theme

    d = _run(layout_director, monkeypatch, "landscape", "waveform", {"bars": 20, "color": "secondary"},
             probe=False)
    bars = d.stage.bars
    assert len(bars) == 20
    secondary = get_theme("fruit").secondary
    xs = [bar.get_x() for bar in bars]
    assert xs == sorted(xs)
    for bar in bars:
        assert bar.get_fill_color().to_hex().lower() == secondary
        assert bar.height >= bar.width  # vertical pill


def test_orbit_nodes_ride_the_ellipse_around_the_card(layout_director, monkeypatch):
    d = _run(layout_director, monkeypatch, "landscape", "orbit",
             {"text": "Agente", "nodes": ["sun", "moon", "cpu"], "pill": "24/7"}, probe=False)
    ellipse, card, nodes = d.stage.ellipse, d.stage.card, d.stage.nodes
    assert len(nodes) == 3
    c = ellipse.get_center()
    a, b = ellipse.width / 2, ellipse.height / 2
    for node in nodes:
        x, y = node.get_center()[:2] - c[:2]
        assert abs((x / a) ** 2 + (y / b) ** 2 - 1) < 1e-3
        # no node covers the central card
        assert (node.get_left()[0] > card.get_right()[0] or node.get_right()[0] < card.get_left()[0]
                or node.get_bottom()[1] > card.get_top()[1] or node.get_top()[1] < card.get_bottom()[1])
    assert d.stage.pill is not None


# -- progress: the script option --------------------------------------------------------------------
@pytest.mark.parametrize(("raw", "normalized", "serialized"), [
    (True, {"color_from": None, "color_to": None}, True),
    ({}, {"color_from": None, "color_to": None}, True),
    ({"color_from": "#8B7CF6"}, {"color_from": "#8b7cf6", "color_to": None}, {"color_from": "#8b7cf6"}),
    ({"color_from": "#8b7cf6", "color_to": "#67d4e8"}, {"color_from": "#8b7cf6", "color_to": "#67d4e8"},
     {"color_from": "#8b7cf6", "color_to": "#67d4e8"}),
])
def test_progress_normalizes_and_serializes(raw, normalized, serialized):
    script = normalize_script({"progress": raw, "scenes": [{"wait": 1}]})
    assert script["progress"] == normalized
    out = serialize_script(script)
    assert out["progress"] == serialized
    assert list(out)[-2:] == ["progress", "scenes"]
    assert normalize_script(yaml.safe_load(dump_script(script))) == script


@pytest.mark.parametrize("raw", [None, False])
def test_progress_absent_or_false_leaves_the_script_as_before(raw):
    data = {"theme": "fruit", "brand": COMPACT_BRAND, "scenes": [{"wait": 1}]}
    before = normalize_script(data)
    script = normalize_script({**data, "progress": raw})
    assert "progress" not in script and script == before
    assert "progress" not in serialize_script(script)
    assert dump_script(script) == dump_script(before)


@pytest.mark.parametrize(("raw", "message"), [
    ("yes", "'progress' must be true or a mapping with: color_from, color_to"),
    (1, "'progress' must be true or a mapping with: color_from, color_to"),
    ([True], "'progress' must be true or a mapping with: color_from, color_to"),
    ({"color": "#ffffff"}, "'progress' has unknown key 'color'; valid: color_from, color_to"),
    ({"color_from": "red"}, "'progress.color_from' must be a hex color like '#ff2e93', got 'red'"),
    ({"color_to": 3}, "'progress.color_to' must be a hex color like '#ff2e93', got 3"),
])
def test_progress_errors(raw, message):
    with pytest.raises(ScriptError) as exc:
        normalize_script({"progress": raw, "scenes": [{"wait": 1}]})
    assert str(exc.value) == message


def test_unknown_top_level_key_lists_progress():
    with pytest.raises(ScriptError) as exc:
        normalize_script({"bar": 1, "scenes": [{"wait": 1}]})
    assert str(exc.value) == (
        "unknown top-level key 'bar'; valid: theme, pace, palette, font, background, music, voice, "
        "subtitles, format, export, transition, brand, progress, shorts, scenes"
    )


def test_video_progress_round_trips():
    v = Video(theme="fruit", progress={"color_to": "#67d4e8"})
    v.wait(1)
    assert v.progress == {"color_from": None, "color_to": "#67d4e8"}
    assert v.to_dict()["progress"] == {"color_to": "#67d4e8"}
    again = Video.from_dict(yaml.safe_load(v.to_yaml()))
    assert again.progress == v.progress and again.to_dict() == v.to_dict()
    plain = Video()
    plain.wait(1)
    assert plain.progress is None and "progress" not in plain.to_dict()
    with pytest.raises(ScriptError) as exc:
        Video(progress="on")
    assert str(exc.value) == "'progress' must be true or a mapping with: color_from, color_to"


def _director(layout_director, fmt, **keys):
    from manim import tempconfig

    from colabgram.render import frame_settings

    script = normalize_script({"theme": "fruit", "format": fmt, "scenes": [{"wait": 1}], **keys})
    with tempconfig(frame_settings(fmt, "draft")):
        return layout_director(script)


def _layout(d):
    return (d.max_w, d.max_h, tuple(d.stage_center), d.stage_top, d.stage_bottom)


@pytest.mark.parametrize("brand", [None, COMPACT_BRAND, {**COMPACT_BRAND, "top_right": "sistemas",
                                                          "size": "normal"}],
                         ids=["no-brand", "compact", "normal"])
@pytest.mark.parametrize("fmt", FORMATS)
def test_progress_bar_sits_on_the_top_edge_without_moving_the_layout(fmt, brand, layout_director):
    from manim import config, tempconfig

    from colabgram.render import frame_settings
    from colabgram.themes import get_theme

    keys = {"brand": brand} if brand else {}
    plain = _director(layout_director, fmt, **keys)
    assert plain.progress_bar is None
    with tempconfig(frame_settings(fmt, "draft")):
        d = _director(layout_director, fmt, progress=True, **keys)
        hw, hh = config.frame_width / 2, config.frame_height / 2
        bar = d.progress_bar
        assert _layout(d) == _layout(plain)
        assert bar in d.scene.mobjects and len(d.scene.mobjects) == len(plain.scene.mobjects) + 1
        assert abs(bar.get_top()[1] - hh) < 1e-6 and bar.height <= 0.05
        assert abs(bar.get_left()[0] + hw) < 1e-6 and bar.width < 0.05
        colors = [c.to_hex().lower() for c in bar.get_fill_colors()]
        theme = get_theme("fruit")
        assert colors[0] == theme.secondary and colors[-1] == theme.primary
        if d.frame is not None:  # above the header band: every header part is below the bar
            for part in d.frame.get_family():
                if part.has_points() and part.get_y() > 0:
                    assert part.get_top()[1] <= bar.get_bottom()[1] - 0.02, part
        bar.goal = 1.0
        bar.update(60.0)
        assert abs(bar.width - config.frame_width) < 1e-6 and abs(bar.get_left()[0] + hw) < 1e-6
        assert abs(bar.get_top()[1] - hh) < 1e-6


def test_progress_bar_custom_colors(layout_director):
    d = _director(layout_director, "landscape", progress={"color_from": "#8b7cf6", "color_to": "#67d4e8"})
    colors = [c.to_hex().lower() for c in d.progress_bar.get_fill_colors()]
    assert colors[0] == "#8b7cf6" and colors[-1] == "#67d4e8"


def test_progress_bar_grows_scene_by_scene_and_survives_the_exits(layout_director):
    from manim import tempconfig

    from colabgram.render import frame_settings

    script = normalize_script({"theme": "fruit", "progress": True, "brand": COMPACT_BRAND, "scenes": [
        {"title": "Hola"}, {"waveform": {"bars": 12, "seconds": 1}}, {"orbit": "Agente"}]})
    with tempconfig(frame_settings("landscape", "draft")):
        d = layout_director(script)
        goals, widths = [], []

        def on_scene(index, item):
            goals.append(d.progress_bar.goal)
            d.progress_bar.update(0.5)
            widths.append(d.progress_bar.width)

        d.on_scene = on_scene
        d.run(script["scenes"])
        assert goals == pytest.approx([1 / 3, 2 / 3, 1.0])
        assert widths == sorted(widths) and widths[0] > 0.05
        assert d.progress_bar in d.scene.mobjects and d.frame in d.scene.mobjects


@pytest.mark.parametrize("quality", ["draft", "medium", "high"])
@pytest.mark.parametrize("pace", [0.5, 1.0, 2.0])
@pytest.mark.parametrize("waits", [[0], [1, 0.1], [0.5, 0.5, 0.05]])
def test_progress_bar_is_full_on_the_last_frame_with_manim_frame_timing(quality, pace, waits,
                                                                       layout_director):
    """Verify T5 item 4: Manim draws frames at arange(0, run_time, 1/fps) and the first frame
    of each wait advances 0 s, so a short closing wait at 15 fps gives the glide too little time."""
    import numpy as np
    from manim import config, tempconfig

    from colabgram.render import frame_settings

    script = normalize_script({"theme": "fruit", "pace": pace, "progress": True,
                               "scenes": [{"wait": w} for w in waits]})
    with tempconfig(frame_settings("landscape", quality)):
        d = layout_director(script)

        def wait(duration=1.0, **_):  # Manim's frame timing for a wait
            last = 0.0
            for t in np.arange(0, duration, 1 / config.frame_rate):
                d.progress_bar.update(t - last)
                last = t

        d.scene.wait = wait
        d.run(script["scenes"])
        assert d.progress_bar.fraction == 1.0
        assert d.progress_bar.width == pytest.approx(config.frame_width)


# -- CLI template, docs and example ---------------------------------------------------------------
def test_cli_template_documents_progress_and_its_example_validates():
    text = TEMPLATE.format(name="x.yaml")
    line = next(l for l in text.splitlines() if l.startswith("# progress:"))
    data = yaml.safe_load(text.replace(line, line[2:]))
    assert "color_from" in line and "color_to" in line
    assert data["progress"] is True
    assert normalize_script(data)["progress"] == {"color_from": None, "color_to": None}


def test_engine_doc_covers_every_primitive_param_and_its_example_validates():
    doc = (ROOT / "docs/engines/motionfx.md").read_text(encoding="utf-8")
    for name in (*NAMES, "progress"):
        assert f"`{name}`" in doc, name
    for name in NAMES:
        assert f"### `{name}`" in doc, name
        for param in PRIMITIVES[name].param_map:
            assert f"| `{param}` |" in doc, (name, param)
    blocks = re.findall(r"```yaml\n(.*?)```", doc, re.S)
    assert blocks
    for block in blocks:
        script = normalize_script(yaml.safe_load(block))
        assert script["scenes"]
    assert {s["type"] for b in blocks for s in normalize_script(yaml.safe_load(b))["scenes"]} >= set(NAMES)


def test_style_doc_has_a_progress_section():
    doc = (ROOT / "docs/style.md").read_text(encoding="utf-8")
    section = doc.split("## `progress`", 1)[1].split("\n## ", 1)[0]
    for name in ("color_from", "color_to", "secondary", "primary", "brand"):
        assert f"`{name}`" in section, name
    for message in ("'progress' must be true or a mapping with: color_from, color_to",
                    "'progress' has unknown key 'x'; valid: color_from, color_to",
                    "'progress.color_from' must be a hex color like '#ff2e93', got 'red'"):
        assert message in section, message
    blocks = re.findall(r"```yaml\n(.*?)```", section, re.S)
    assert normalize_script(yaml.safe_load(blocks[0]))["progress"]


def test_showcase_example_uses_every_primitive_with_fruit_and_progress():
    script = load_script(ROOT / "examples/motionfx_showcase.yaml")
    assert script["theme"] == "fruit"
    assert script["progress"] is not None
    assert {s["type"] for s in script["scenes"]} >= set(NAMES)


@pytest.mark.parametrize("fmt", FORMATS)
def test_showcase_example_builds_in_every_format(fmt, layout_director):
    from manim import tempconfig

    from colabgram.render import frame_settings

    data = yaml.safe_load((ROOT / "examples/motionfx_showcase.yaml").read_text(encoding="utf-8"))
    script = normalize_script({**data, "format": fmt})
    with tempconfig(frame_settings(fmt, "draft")):
        d = layout_director(script)
        d.run(script["scenes"])
        assert d.progress_bar in d.scene.mobjects


@pytest.mark.parametrize("seconds", [0.5, 1.0, 3.0])
def test_progress_bar_is_exactly_full_soon_after_the_last_goal(seconds):
    """Review R3: an exponential glide never reaches 1.0; the bar must be full at the end."""
    from manim import config

    from colabgram.motionfx.bar import progress_bar

    bar = progress_bar("#5fb3d9", "#d9b85c")
    bar.goal = 2 / 3
    for _ in range(int(2 * 15)):  # two seconds of the previous scene at 15 fps
        bar.update(1 / 15)
    bar.goal = 1.0
    for _ in range(int(seconds * 15)):
        bar.update(1 / 15)
    assert bar.fraction == 1.0
    assert bar.width == pytest.approx(config.frame_width)


@pytest.mark.parametrize("pace", [0.5, 1.0, 2.0])
def test_progress_bar_glide_follows_the_pace_and_ends_inside_the_closing_wait(pace, layout_director):
    """Verify L35: the glide must scale with pace and finish within the closing wait t(0.4)."""
    script = normalize_script({"theme": "fruit", "pace": pace, "progress": True, "scenes": [{"wait": 1}]})
    d = layout_director(script)
    bar = d.progress_bar
    assert bar.glide_time == pytest.approx(d.t(0.3))
    assert bar.glide_time < d.t(0.4)
    bar.goal = 1.0
    for _ in range(round(d.t(0.4) * 15)):  # the closing wait at 15 fps
        bar.update(1 / 15)
    assert bar.fraction == 1.0
