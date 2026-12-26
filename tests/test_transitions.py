"""v0.5.1 S4 scene exits: `transition: sweep|dissolve|fade|particles` (fast, no render)."""

from __future__ import annotations

import pytest
import yaml

from colabgram import ScriptError, Video
from colabgram.script import dump_script, load_script, normalize_script, serialize_script

TRANSITIONS = ("sweep", "dissolve", "fade", "particles", "dissolve_particles")
SCENES = [{"title": "Hola"}]


def _error(data) -> str:
    with pytest.raises(ScriptError) as exc:
        normalize_script(data)
    return str(exc.value)


# -- the script key ----------------------------------------------------------------------------
def test_transition_defaults_to_dissolve_and_is_dropped_when_serialized():
    script = normalize_script({"scenes": SCENES})
    assert script["transition"] == "dissolve"
    assert "transition" not in serialize_script(script)
    v = Video()
    v.title("Hola")
    assert v.transition == "dissolve"
    assert "transition" not in v.to_dict()
    # a script that chose the old default explicitly keeps it and writes it out
    swept = normalize_script({"transition": "sweep", "scenes": SCENES})
    assert swept["transition"] == "sweep"
    assert serialize_script(swept)["transition"] == "sweep"


@pytest.mark.parametrize("name", TRANSITIONS)
def test_every_transition_is_accepted_and_round_trips(tmp_path, name):
    script = normalize_script({"transition": name, "scenes": SCENES})
    assert script["transition"] == name
    data = serialize_script(script)
    assert data.get("transition", "dissolve") == name
    assert normalize_script(data) == script
    path = tmp_path / "t.yaml"
    path.write_text(dump_script(script), encoding="utf-8")
    assert load_script(path)["transition"] == name
    assert yaml.safe_load(path.read_text(encoding="utf-8")).get("transition", "dissolve") == name


@pytest.mark.parametrize("name", TRANSITIONS)
def test_video_takes_a_transition_and_round_trips(name):
    v = Video(transition=name)
    v.title("Hola")
    assert v.transition == name
    again = Video.from_dict(v.to_dict())
    assert again.transition == name
    assert again.to_dict() == v.to_dict()
    assert Video.from_dict(yaml.safe_load(v.to_yaml())).transition == name


@pytest.mark.parametrize(
    ("value", "shown"), [("x", "x"), ("Fade", "Fade"), ("", ""), (3, "3"), (None, "None")]
)
def test_unknown_transition_fails_before_rendering(value, shown):
    expected = f"unknown transition '{shown}'; valid: sweep, dissolve, fade, particles, dissolve_particles"
    assert _error({"transition": value, "scenes": SCENES}) == expected
    with pytest.raises(ScriptError) as exc:
        Video(transition=value)
    assert str(exc.value) == expected


def test_unknown_top_level_key_lists_transition():
    assert _error({"scenes": SCENES, "fps": 1}).endswith("format, export, transition, brand, progress, shorts, scenes")


# -- the exits ---------------------------------------------------------------------------------
def _stage():
    from manim import Axes, Circle, VGroup

    from colabgram.mathtext import build_equation

    eq, _ = build_equation("a^2 + b^2 = c^2", "#ffffff", [], "#ffffff")
    axes = Axes(x_range=[-1, 1, 1], y_range=[-1, 1, 1], tips=False)
    return VGroup(Circle().set_fill("#ff0000", opacity=0.5), eq, axes)


def _visible(mob) -> list:
    from colabgram import style

    return [
        part for part in style.leaves(mob)
        if max(part.get_fill_opacity(), part.get_stroke_opacity()) > 1e-6
    ]


@pytest.mark.parametrize("name", TRANSITIONS)
def test_each_exit_leaves_the_stage_empty(name):
    from manim import VGroup
    from manim.animation.animation import prepare_animation

    from colabgram import style
    from colabgram.themes import get_theme
    from conftest import LayoutScene

    scene, stage = LayoutScene(), _stage()
    scene.add(stage)
    anims = [prepare_animation(a) for a in style.stage_exit(name, stage, get_theme("aurora"))]
    for anim in anims:
        anim._setup_scene(scene)
        anim.begin()
    for anim in anims:
        anim.interpolate(0.5)
    assert _visible(VGroup(*scene.mobjects))  # half-way something (content or particles) shows
    for anim in anims:
        anim.interpolate(1.0)
        anim.finish()
        anim.clean_up_from_scene(scene)
    assert _visible(stage) == []
    assert scene.mobjects == [stage]  # nothing (bands, particles) left behind


def test_particles_exit_breaks_the_content_into_particles():
    from manim.animation.animation import prepare_animation

    from colabgram import style
    from colabgram.themes import get_theme
    from conftest import LayoutScene

    scene, stage = LayoutScene(), _stage()
    scene.add(stage)
    anims = [prepare_animation(a) for a in style.stage_exit("particles", stage, get_theme("aurora"))]
    for anim in anims:
        anim._setup_scene(scene)
        anim.begin()
        anim.interpolate(0.4)
    dust = [m for m in scene.get_mobject_family_members() if m not in stage.get_family()]
    assert len(dust) >= 50


@pytest.mark.parametrize("name", TRANSITIONS)
def test_director_clears_with_the_script_transition(name, layout_director, monkeypatch):
    from manim import tempconfig

    from colabgram import style
    from colabgram.render import frame_settings

    used = []
    original = style.stage_exit

    def spy(kind, mob, theme):
        used.append(kind)
        return original(kind, mob, theme)

    monkeypatch.setattr(style, "stage_exit", spy)
    script = normalize_script({
        "transition": name, "background": "plain",
        "scenes": [{"title": "Hola"}, {"equation": "a^2 + b^2 = c^2"}, {"plot": "x**2"}],
    })
    with tempconfig(frame_settings("landscape", "draft")):
        d = layout_director(script)
        d.run(script["scenes"])
    assert used == [name, name]  # equation -> plot, plot -> end
    assert d.stage is None and d.scene.mobjects == []


# -- examples ----------------------------------------------------------------------------------
@pytest.mark.parametrize("name", ["dissolve", "fade", "particles", "dissolve_particles"])
def test_transition_example_shows_title_equation_and_plot_narrated(name):
    from pathlib import Path

    script = load_script(Path(__file__).resolve().parents[1] / f"examples/transitions_{name}.yaml")
    assert script["transition"] == name
    types = [scene["type"] for scene in script["scenes"]]
    assert {"title", "equation", "plot"} <= set(types) and 3 <= len(types) <= 4
    assert all(scene.get("say") for scene in script["scenes"])


# -- v0.8.1 S2: calmer scene changes ------------------------------------------------------------
def _timeline(layout_director, monkeypatch, script):
    """Run ``script`` and log ("exit"), ("play", run_time) and ("wait", seconds) in order."""
    from manim import tempconfig

    from colabgram import style
    from colabgram.render import frame_settings

    events = []
    original = style.stage_exit

    def spy(kind, mob, theme):
        events.append(("exit",))
        return original(kind, mob, theme)

    monkeypatch.setattr(style, "stage_exit", spy)
    with tempconfig(frame_settings("landscape", "draft")):
        d = layout_director(script)
        play = d.play

        def logged_play(*anims, run_time=None):
            events.append(("play", run_time))
            play(*anims, run_time=run_time)

        d.play = logged_play
        d.scene.wait = lambda seconds=1.0, *a, **k: events.append(("wait", round(seconds, 6)))
        return d, events


def test_a_scene_leaves_slower_and_the_next_waits_a_breath(layout_director, monkeypatch):
    script = normalize_script({
        "pace": 2, "background": "plain",
        "scenes": [{"equation": "a^2 + b^2 = c^2"}, {"plot": "x**2"}],
    })
    d, events = _timeline(layout_director, monkeypatch, script)
    d.run(script["scenes"])
    exit_at = events.index(("exit",))
    assert events[exit_at + 1] == ("play", 1.1)  # paced by Director.play: 2.2 s at pace 2
    assert events[exit_at + 2] == ("wait", 0.8)  # 0.4 s breath, paced, before the plot enters


def test_a_title_leaving_alone_also_gets_the_breath(layout_director, monkeypatch):
    script = normalize_script({
        "background": "plain", "scenes": [{"title": "Hola"}, {"equation": "x"}],
    })
    d, events = _timeline(layout_director, monkeypatch, script)
    d.run(script["scenes"])
    title_out = events.index(("play", 0.7))
    assert events[title_out + 1] == ("wait", 0.4)


def test_a_kept_stage_morphs_with_no_exit_and_no_breath(layout_director, monkeypatch):
    script = normalize_script({
        "background": "plain",
        "scenes": [{"equation": "a^2", "keep": True}, {"equation": "c^2"}],
    })
    d, events = _timeline(layout_director, monkeypatch, script)
    d.run(script["scenes"])
    first_end = events.index(("play", 1.2))  # the keep morph
    assert ("exit",) not in events[:first_end]
    assert ("wait", 0.4) not in events[:first_end]


def test_a_spoken_scene_holds_its_voice_plus_a_longer_gap(layout_director, monkeypatch):
    script = normalize_script({"background": "plain", "scenes": [{"equation": "x", "say": "hola"}]})
    d, events = _timeline(layout_director, monkeypatch, script)
    d.voice_seconds = [20.0]
    d.run(script["scenes"])
    assert ("wait", 20.7) in events  # the fake clock stays at 0: voice + 0.7 s gap


# -- v0.8.1 S3: the plot label stands apart from its curve ---------------------------------------
@pytest.mark.parametrize("fn,rng", [("-log(x)", [0.05, 1]), ("x**2", [-2, 2]), ("sin(x)", [-3, 3])])
def test_plot_label_sits_clear_of_the_curve_in_the_math_color(fn, rng, layout_director):
    import numpy as np
    from manim import tempconfig

    from colabgram.render import frame_settings
    from colabgram.themes import THEMES

    script = normalize_script({
        "background": "plain", "scenes": [{"plot": {"fn": fn, "range": rng, "label": "L(p) = -\\log p"}}],
    })
    with tempconfig(frame_settings("landscape", "draft")):
        d = layout_director(script)
        d._plot(**script["scenes"][0]["params"])
        _axes, _glow, graph, label, _comet = d.stage
        curve = graph.points[:, :2]
        (x0, y0), (x1, y1) = label.get_corner(np.array([-1, -1, 0]))[:2], label.get_corner(np.array([1, 1, 0]))[:2]
        dx = np.maximum(np.maximum(x0 - curve[:, 0], curve[:, 0] - x1), 0)
        dy = np.maximum(np.maximum(y0 - curve[:, 1], curve[:, 1] - y1), 0)
        assert np.hypot(dx, dy).min() >= 0.15  # no point of the curve under or touching the label
        fills = {m.get_fill_color().to_hex().lower() for m in label.family_members_with_points()}
        assert fills == {THEMES["aurora"].math.lower()}
        frame_top = d.stage_center[1] + d.max_h / 2
        assert y1 <= frame_top + 1e-6
