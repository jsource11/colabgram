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


def test_director_restores_pace_after_script_error(layout_director):  # S4
    script = norm({"wait": 1, "pace": 2, "hold": 1}, pace=1.5)
    d = layout_director(script)
    clock = _Clock(d.scene)

    def boom(**_):
        raise ScriptError("bad thing")

    d._wait = boom
    with pytest.raises(ScriptError, match=r"^scene 1 \(wait\): bad thing$"):
        d.run(script["scenes"])
    assert d.pace == 1.5 and clock.waits == []


def test_voice_stretch_counts_the_hold(layout_director):  # S4
    script = norm({"wait": 1, "pace": 2, "hold": 1, "say": "hola"}, {"wait": 1})
    d = layout_director(script)
    d.voice_seconds = [10.0, None]
    waits = []

    def wait(seconds=1.0, **_):
        waits.append(round(seconds, 6))
        d.scene.renderer.time += seconds

    d.scene.wait = wait
    d.run(script["scenes"])
    assert waits[:3] == [2.0, 2.0, 6.7] and d.voice_starts == [0.0, None]  # 10 s voice + 0.7 gap - 4 s


# -- v0.8.0 T2: step_hold, the pause between steps (S5) ------------------------------------
STEP_HOLD = "scene 1 (text): 'step_hold' must be a number of seconds >= 0"


def test_step_hold_is_kept_per_scene_and_round_trips():
    script = norm({"bullets": ["a", "b"], "step_hold": 1.5}, {"bullets": ["c"], "step_hold": 0},
                  {"text": "chau"})
    first, second, third = script["scenes"]
    assert first["step_hold"] == 1.5
    assert second["step_hold"] == 0.0  # 0 is "no pause", not the default
    assert "step_hold" not in third
    assert normalize_script(serialize_script(script)) == script
    assert "step_hold: 1.5" in dump_script(script) and "step_hold: 0.0" in dump_script(script)


@pytest.mark.parametrize("value", [-0.5, float("nan"), float("inf"), True, "1", [1]])
def test_bad_step_hold_fails_before_rendering(value):
    with pytest.raises(ScriptError) as exc:
        norm({"text": "hola", "step_hold": value})
    assert str(exc.value) == STEP_HOLD


def test_video_api_step_hold_round_trips():
    v = Video()
    v.bullets("a", "b").step_hold(0.5).pace(2).set(items=["a", "c"])
    v.bullets("c").step_hold(0)
    scenes = v.to_dict()["scenes"]
    assert scenes[0] == {"bullets": {"items": ["a", "c"]}, "pace": 2.0, "step_hold": 0.5}
    assert scenes[1] == {"bullets": {"items": ["c"]}, "step_hold": 0.0}
    assert Video.from_dict(v.to_dict()).to_dict() == v.to_dict()


@pytest.mark.parametrize("value", [None, -1, float("nan"), "1"])
def test_video_api_bad_step_hold_fails_and_keeps_the_scene(value):
    v = Video()
    ref = v.text("hola").step_hold(1)
    before = v.to_dict()
    with pytest.raises(ScriptError) as exc:
        ref.step_hold(value)
    assert str(exc.value) == STEP_HOLD
    assert v.to_dict() == before


def _waits(layout_director, scene, **top):
    script = norm(scene, **top)
    d = layout_director(script)
    clock = _Clock(d.scene)
    d.run(script["scenes"])
    return clock.waits


def test_bullets_step_hold_is_the_pause_between_rows(layout_director):
    waits = _waits(layout_director, {"bullets": ["uno", "dos tres", "cuatro"], "step_hold": 1}, pace=2)
    assert waits == [2.0, 2.0, 2.0, 0.8]  # three rows, then the closing wait 0.4 * 2


def test_bullets_step_hold_zero_means_no_pause(layout_director):
    assert _waits(layout_director, {"bullets": ["uno", "dos"], "step_hold": 0}) == [0.4]


def test_bullets_default_pause_reads_each_row(layout_director):
    from colabgram.director import reading_time

    rows = ["uno", "una frase bastante mas larga que la primera para leer"]
    waits = _waits(layout_director, {"bullets": rows})
    assert waits == [round(0.3 + reading_time(r) * 0.6, 6) for r in rows] + [0.4]


def test_flow_sequence_step_hold(layout_director):
    waits = _waits(layout_director, {"flow_sequence": ["-> SYN", "<- ACK"], "step_hold": 1.5})
    assert waits == [1.5, 1.5, 1.0, 0.4]


def test_graph_traversal_step_hold(layout_director):
    waits = _waits(layout_director, {"graph_traversal": {"edges": ["A-B", "B-C"], "mode": "dfs"},
                                     "step_hold": 0.5})
    assert waits == [0.5] * 6 + [1.2, 0.4]


def test_step_primitives_without_step_hold_keep_their_timing(layout_director):
    # the literals at 5f16d97: flow_sequence 0.3 per message + 1.0; graph_traversal
    # bfs 0.2 / dfs 0.15 per step + 1.2; then the closing wait 0.4
    assert _waits(layout_director, {"flow_sequence": ["-> SYN", "<- ACK"]}) == [0.3, 0.3, 1.0, 0.4]
    bfs = {"graph_traversal": ["A-B", "B-C"]}
    assert _waits(layout_director, bfs) == [0.2] * 3 + [1.2, 0.4]
    dfs = {"graph_traversal": {"edges": ["A-B", "B-C"], "mode": "dfs"}}
    assert _waits(layout_director, dfs) == [0.15] * 6 + [1.2, 0.4]


def test_dijkstra_pipeline_steps_step_hold_and_defaults(layout_director):  # S5
    dj = {"graph_dijkstra": ["A-B:4", "A-C:2", "C-B:1", "B-D:5"]}
    assert _waits(layout_director, dj) == [0.2] * 4 + [1.2, 0.4]
    assert _waits(layout_director, {**dj, "step_hold": 0.7, "pace": 2}, pace=1.5) == [2.1] * 4 + [3.6, 0.6]
    pipe = {"flow_pipeline": [["2 + 3", "Sumar", "5"], ["4 + 1", "Sumar", "5"], ["1+1", "Sumar", "2"]]}
    assert _waits(layout_director, pipe) == [0.6] * 3 + [1.0, 0.4]
    assert _waits(layout_director, {**pipe, "step_hold": 0}) == [1.0, 0.4]
    steps = {"flow_steps": ["leer", "pensar", "hacer"]}
    assert _waits(layout_director, steps) == [0.4, 1.0, 0.4]
    assert _waits(layout_director, {**steps, "step_hold": 0.7}) == [0.4] + [0.7] * 4 + [1.0, 0.4]


def test_step_hold_resets_after_a_failing_scene(layout_director):  # S5
    script = norm({"bullets": ["a"], "step_hold": 2, "pace": 2}, pace=1.5)
    d = layout_director(script)
    seen = []

    def boom(*_a, **_k):
        seen.append((d.step_hold, d.pace))
        raise ScriptError("bad")

    d._bullets = boom
    with pytest.raises(ScriptError, match=r"^scene 1 \(bullets\): bad$"):
        d.run(script["scenes"])
    assert seen == [(2.0, 3.0)] and d.step_hold is None and d.pace == 1.5


def test_check_reports_bad_step_hold(tmp_path):  # S5
    p = tmp_path / "s.yaml"
    p.write_text("scenes:\n  - title: Hola\n  - bullets: [a, b]\n    step_hold: -1\n")
    before = p.read_bytes()
    res = runner.invoke(app, ["check", str(p)])
    assert res.exit_code == 1
    assert res.stderr == "error: scene 2 (bullets): 'step_hold' must be a number of seconds >= 0\n"
    assert p.read_bytes() == before
