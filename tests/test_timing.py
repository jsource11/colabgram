"""v0.8.0 T1: per-scene ``pace`` and ``hold`` (S4)."""

from __future__ import annotations

import pytest
from typer.testing import CliRunner

from colabgram import Video
from colabgram.cli import app
from colabgram.primitives import ScriptError, normalize_scene, serialize_scene
from colabgram.script import dump_script, normalize_script, serialize_script

runner = CliRunner()


def norm(*scenes, **top):
    return normalize_script({**top, "scenes": list(scenes)})


def test_pace_and_hold_are_kept_per_scene_and_round_trip():
    script = norm({"text": "hola", "pace": 2, "hold": 1.5}, {"text": "chau"})
    first, second = script["scenes"]
    assert first["pace"] == 2.0 and first["hold"] == 1.5
    assert "pace" not in second and "hold" not in second
    assert normalize_script(serialize_script(script)) == script
    assert "pace: 2.0" in dump_script(script) and "hold: 1.5" in dump_script(script)


def test_defaults_are_dropped():
    scene = normalize_scene(0, {"text": "hola", "pace": 1, "hold": 0})
    assert "pace" not in scene and "hold" not in scene
    assert serialize_scene(scene) == {"text": {"text": "hola"}}


def test_scene_without_timing_is_unchanged():
    assert set(normalize_scene(0, {"text": "hola"})) == {"type", "params"}


@pytest.mark.parametrize(("extra", "message"), [
    ({"pace": 0}, "scene 1 (text): 'pace' must be a number > 0 (2 = twice as slow)"),
    ({"pace": -1}, "scene 1 (text): 'pace' must be a number > 0 (2 = twice as slow)"),
    ({"pace": float("nan")}, "scene 1 (text): 'pace' must be a number > 0 (2 = twice as slow)"),
    ({"pace": float("inf")}, "scene 1 (text): 'pace' must be a number > 0 (2 = twice as slow)"),
    ({"pace": True}, "scene 1 (text): 'pace' must be a number > 0 (2 = twice as slow)"),
    ({"pace": "2"}, "scene 1 (text): 'pace' must be a number > 0 (2 = twice as slow)"),
    ({"hold": -0.5}, "scene 1 (text): 'hold' must be a number of seconds >= 0"),
    ({"hold": float("inf")}, "scene 1 (text): 'hold' must be a number of seconds >= 0"),
    ({"hold": False}, "scene 1 (text): 'hold' must be a number of seconds >= 0"),
    ({"hold": "1"}, "scene 1 (text): 'hold' must be a number of seconds >= 0"),
])
def test_bad_timing_fails_before_rendering(extra, message):
    with pytest.raises(ScriptError) as exc:
        norm({"text": "hola", **extra})
    assert str(exc.value) == message


def test_check_reports_bad_timing(tmp_path):
    path = tmp_path / "v.yaml"
    path.write_text("scenes:\n  - text: hola\n    hold: -1\n", encoding="utf-8")
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 1
    assert result.stderr == "error: scene 1 (text): 'hold' must be a number of seconds >= 0\n"


def test_unknown_scene_key_still_fails():  # existing rule: exactly one primitive per scene
    with pytest.raises(ScriptError, match="must be a mapping with exactly one primitive"):
        norm({"text": "hola", "speed": 2})


def test_say_still_round_trips_next_to_timing():
    script = norm({"text": "hola", "say": "Hola", "pace": 0.5})
    assert script["scenes"][0]["say"] == "Hola"
    assert normalize_script(serialize_script(script)) == script


def test_video_api_pace_and_hold_round_trip():
    v = Video()
    v.text("hola").pace(2).hold(1).say("Hola").set(text="hola!")
    v.text("chau")
    scene = v.to_dict()["scenes"][0]
    assert scene == {"text": {"text": "hola!"}, "say": "Hola", "pace": 2.0, "hold": 1.0}
    assert Video.from_dict(v.to_dict()).to_dict() == v.to_dict()


def test_video_api_rejects_bad_timing():
    with pytest.raises(ScriptError, match="'hold' must be a number of seconds >= 0"):
        Video().text("hola").hold(-1)


class _Clock:
    """Records every wait the Director asks the scene for."""

    def __init__(self, scene):
        self.waits = []
        scene.wait = lambda seconds=1.0, **_: self.waits.append(round(seconds, 6))


def test_director_scales_the_scene_and_adds_the_hold(layout_director):
    script = norm({"wait": 1, "pace": 2, "hold": 0.5}, {"wait": 1}, pace=1.5)
    d = layout_director(script)
    clock = _Clock(d.scene)
    d.run(script["scenes"])
    # scene 1: wait 1 * 1.5 * 2, then hold 0.5 * 1.5 * 2; scene 2: back to the global pace
    assert clock.waits[:3] == [3.0, 1.5, 1.5]
    assert d.pace == 1.5


@pytest.mark.parametrize(("method", "message"), [
    ("say", "scene 1 (text): 'say' must be a non-empty text"),
    ("pace", "scene 1 (text): 'pace' must be a number > 0 (2 = twice as slow)"),
    ("hold", "scene 1 (text): 'hold' must be a number of seconds >= 0"),
])
def test_video_api_none_fails_and_keeps_the_scene(method, message):
    v = Video()
    ref = v.text("hola").say("Hola").pace(2).hold(1)
    before = v.to_dict()
    with pytest.raises(ScriptError) as exc:
        getattr(ref, method)(None)
    assert str(exc.value) == message
    assert v.to_dict() == before
