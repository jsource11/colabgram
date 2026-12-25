"""v0.8.0 T5: 'say' as a list, one phrase per step, synced with the voice (S2, S6, S6a)."""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from colabgram import ScriptError, Video
from colabgram.cli import app
from colabgram.script import dump_script, load_script, normalize_script, serialize_script
from colabgram.voice.subtitles import Cue, build_cues, write_srt

runner = CliRunner()
STEPS = "bullets, flow_steps, flow_sequence, flow_pipeline, graph_traversal, graph_dijkstra"
BAD_LIST = "scene 1 (bullets): 'say' as a list must hold one non-empty text per step"
# Every step primitive and its step count (one per Director.step_pause call).
STEP_SCENES = [
    ({"bullets": ["Leer", "Pensar", "Hacer"]}, 3),
    ({"flow_steps": ["leer", "pensar", "hacer"]}, 4),  # each step and the end pill
    ({"flow_sequence": ["-> SYN", "<- ACK"]}, 2),
    ({"flow_pipeline": [["2 + 3", "Sumar", "5"], ["4 + 1", "Sumar", "5"]]}, 2),
    ({"graph_traversal": ["A-B", "B-C"]}, 3),
    ({"graph_traversal": {"edges": ["A-B", "B-C"], "mode": "dfs"}}, 6),
    ({"graph_dijkstra": ["A-B:4", "A-C:2", "C-B:1", "B-D:5"]}, 4),
]


def norm(*scenes, **top):
    return normalize_script({**top, "scenes": list(scenes)})


def phrases(n):
    return [f"frase {i + 1}" for i in range(n)]


# -- contract: validation and round-trip ----------------------------------------------------
def test_say_list_is_kept_and_round_trips(tmp_path):
    scene = {"bullets": ["Leer", "Pensar", "Hacer"],
             "say": [" Primero leemos ", "Después pensamos", "Y al final actuamos"]}
    script = norm({"title": "Hola"}, scene)
    assert script["scenes"][1]["say"] == ["Primero leemos", "Después pensamos", "Y al final actuamos"]
    out = serialize_script(script)["scenes"][1]
    assert out == {"bullets": {"items": ["Leer", "Pensar", "Hacer"]},
                   "say": ["Primero leemos", "Después pensamos", "Y al final actuamos"]}
    path = tmp_path / "v.yaml"
    path.write_text(dump_script(script), encoding="utf-8")
    assert load_script(path) == script


def test_plain_say_is_unchanged():
    script = norm({"bullets": ["a", "b"], "say": "  Hola  "})
    assert script["scenes"][0]["say"] == "Hola"
    assert serialize_script(script)["scenes"][0]["say"] == "Hola"


@pytest.mark.parametrize(("scene", "count"), STEP_SCENES)
def test_every_step_primitive_counts_its_steps(scene, count):
    assert norm({**scene, "say": phrases(count)})["scenes"][0]["say"] == phrases(count)
    kind = next(iter(scene))
    noun = "phrase" if count + 1 == 1 else "phrases"
    with pytest.raises(ScriptError) as exc:
        norm({**scene, "say": phrases(count + 1)})
    assert str(exc.value) == f"scene 1 ({kind}): 'say' has {count + 1} {noun} but the scene has {count} steps"


@pytest.mark.parametrize(("say", "message"), [
    (["uno", "dos"], "scene 2 (bullets): 'say' has 2 phrases but the scene has 3 steps"),
    (["uno"], "scene 2 (bullets): 'say' has 1 phrase but the scene has 3 steps"),
])
def test_count_mismatch_names_both_counts(say, message):
    with pytest.raises(ScriptError) as exc:
        norm({"title": "Hola"}, {"bullets": ["a", "b", "c"], "say": say})
    assert str(exc.value) == message


def test_one_step_scene_says_step_singular():
    with pytest.raises(ScriptError) as exc:
        norm({"bullets": ["a"], "say": ["uno", "dos"]})
    assert str(exc.value) == "scene 1 (bullets): 'say' has 2 phrases but the scene has 1 step"


@pytest.mark.parametrize("scene", [{"title": "Hola"}, {"text": "hola"}, {"graph": ["A-B"]}])
def test_list_on_a_primitive_without_steps_names_the_step_primitives(scene):
    kind = next(iter(scene))
    with pytest.raises(ScriptError) as exc:
        norm({**scene, "say": ["uno", "dos"]})
    assert str(exc.value) == f"scene 1 ({kind}): 'say' as a list needs a primitive with steps: {STEPS}"


@pytest.mark.parametrize("say", [[], ["uno", ""], ["uno", "  "], ["uno", 3], ["uno", None], ["uno", ["dos"]]])
def test_bad_phrase_list_fails(say):
    with pytest.raises(ScriptError) as exc:
        norm({"bullets": ["a", "b"], "say": say})
    assert str(exc.value) == BAD_LIST


def test_check_reports_the_count_before_rendering(tmp_path):
    p = tmp_path / "s.yaml"
    p.write_text("scenes:\n  - title: Hola\n  - bullets: [a, b, c]\n    say: [uno, dos]\n")
    before = p.read_bytes()
    res = runner.invoke(app, ["check", str(p)])
    assert res.exit_code == 1
    assert res.stderr == "error: scene 2 (bullets): 'say' has 2 phrases but the scene has 3 steps\n"
    assert p.read_bytes() == before


# -- Video API ---------------------------------------------------------------------------------
def test_video_api_say_list_round_trips():
    v = Video()
    v.bullets("Leer", "Pensar").say(["Primero leemos", "Después pensamos"]).step_hold(1)
    data = v.to_dict()
    assert data["scenes"][0] == {"bullets": {"items": ["Leer", "Pensar"]},
                                 "say": ["Primero leemos", "Después pensamos"], "step_hold": 1.0}
    assert Video.from_dict(data).to_dict() == data


def test_video_api_rejects_a_mismatch_and_keeps_the_scene():
    v = Video()
    ref = v.bullets("a", "b").say(["uno", "dos"])
    before = v.to_dict()
    with pytest.raises(ScriptError) as exc:
        ref.say(["uno"])
    assert str(exc.value) == "scene 1 (bullets): 'say' has 1 phrase but the scene has 2 steps"
    assert v.to_dict() == before
    with pytest.raises(ScriptError) as exc:
        ref.set(items=["a", "b", "c"])  # the steps change, the phrases do not
    assert str(exc.value) == "scene 1 (bullets): 'say' has 2 phrases but the scene has 3 steps"
    assert v.to_dict() == before
    with pytest.raises(ScriptError) as exc:
        ref.say(["uno", ""])
    assert str(exc.value) == BAD_LIST
    assert v.to_dict() == before


# -- Director: each step lasts until its phrase ends -------------------------------------------
def _run(layout_director, script, seconds):
    """Run the Director on a clock: every play takes 1 s, every wait its seconds."""
    d = layout_director(script)
    d.voice_seconds = seconds
    waits = []
    jump = d.play

    def play(*anims, run_time=None):
        jump(*anims, run_time=run_time)
        d.scene.renderer.time += 1.0

    def wait(seconds=1.0, **_):
        waits.append(round(seconds, 6))
        d.scene.renderer.time += seconds

    d.play, d.scene.wait = play, wait
    d.run(script["scenes"])
    return d, waits


def test_each_bullet_waits_for_its_phrase(layout_director):
    script = norm({"bullets": ["Leer", "Pensar", "Hacer"], "say": phrases(3)})
    d, waits = _run(layout_director, script, [[10.0, 10.0, 10.0]])
    # the card opens (1 s), then each row appears with its phrase: 1 s row + 9 s of the phrase
    assert d.voice_starts == [[1.0, 11.0, 21.0]]
    assert waits == [9.0, 9.0, 9.0, 0.35, 0.4]  # then the voice breath and the closing wait


def test_phrases_replace_step_hold_and_ignore_the_pace(layout_director):
    script = norm({"bullets": ["Leer", "Pensar"], "say": phrases(2), "step_hold": 5, "pace": 2})
    d, waits = _run(layout_director, script, [[4.0, 3.0]])
    assert d.voice_starts == [[1.0, 5.0]]
    assert waits == [3.0, 2.0, 0.35, 0.4]


def test_a_short_phrase_does_not_hold_its_step(layout_director):
    script = norm({"bullets": ["Leer", "Pensar"], "say": phrases(2)})
    d, waits = _run(layout_director, script, [[0.5, 0.5]])
    assert d.voice_starts == [[1.0, 2.0]]  # the next phrase starts when its step does
    assert waits == [0.4]


@pytest.mark.parametrize(("scene", "count"), STEP_SCENES)
def test_every_step_primitive_starts_one_phrase_per_step(layout_director, scene, count):
    script = norm({**scene, "say": phrases(count)})
    d, _ = _run(layout_director, script, [[50.0] * count])
    starts = d.voice_starts[0]
    assert len(starts) == count
    assert all(b == a + 50.0 for a, b in zip(starts, starts[1:]))  # each starts as the last ends
    assert d.phrases is None and d.voice_starts == [starts]


def test_plain_say_keeps_its_timing(layout_director):  # the pin: today's step pauses + stretch
    from colabgram.director import reading_time

    script = norm({"bullets": ["uno", "dos"], "say": "hola"}, {"wait": 1})
    d, waits = _run(layout_director, script, [10.0, None])
    pauses = [round(0.3 + reading_time(r) * 0.6, 6) for r in ("uno", "dos")]
    end = 3.0 + sum(pauses)
    assert d.voice_starts == [0.0, None]
    assert waits[:3] == pauses + [round(10.0 + 0.35 - end, 6)]


# -- subtitles and mix: one entry per phrase at its own time ------------------------------------
def test_one_cue_per_phrase(tmp_path):
    texts = ["Hola", ["Primero leemos", "Después pensamos"], None]
    cues = build_cues(texts, [0.0, [3.0, 5.5], None], [2.0, [1.5, 2.0], None])
    assert cues == [Cue(0.0, 2.0, "Hola"), Cue(3.0, 4.5, "Primero leemos"),
                    Cue(5.5, 7.5, "Después pensamos")]
    srt = write_srt(cues, tmp_path / "v.srt").read_text(encoding="utf-8")
    assert srt == (
        "1\n00:00:00,000 --> 00:00:02,000\nHola\n\n"
        "2\n00:00:03,000 --> 00:00:04,500\nPrimero leemos\n\n"
        "3\n00:00:05,500 --> 00:00:07,500\nDespués pensamos\n"
    )


def test_plain_cues_are_unchanged():
    assert build_cues(["Hola", None], [1.0, None], [2.0, None]) == [Cue(1.0, 3.0, "Hola")]


def test_each_phrase_is_mixed_at_its_step():
    from colabgram.render import narration

    a, b0, b1 = Path("a.mp3"), Path("b0.mp3"), Path("b1.mp3")
    assert narration([a, [b0, b1], None], [0.0, [3.0, 5.5], None]) == [(a, 0.0), (b0, 3.0), (b1, 5.5)]
    assert narration([a, None, b0], [1.0, None, 4.0]) == [(a, 1.0), (b0, 4.0)]  # plain: as before


# -- TTS: one clip per phrase; plain scenes speak as before ---------------------------------------
EDGE = {"engine": "edge", "voice": "es-MX-DaliaNeural"}


def _fake_edge(monkeypatch):
    from colabgram.voice import tts

    calls = []
    monkeypatch.setattr(tts, "_edge_save", lambda text, voice, path, rate: calls.append((text, path.name)))
    return tts, calls


def test_edge_speaks_one_clip_per_phrase(monkeypatch, tmp_path):
    tts, calls = _fake_edge(monkeypatch)
    clips = tts.synthesize_all(["Hola", ["Uno", "Dos"], None], EDGE, tmp_path)
    assert clips == [tmp_path / "say-0.mp3", [tmp_path / "say-1-0.mp3", tmp_path / "say-1-1.mp3"], None]
    assert calls == [("Hola", "say-0.mp3"), ("Uno", "say-1-0.mp3"), ("Dos", "say-1-1.mp3")]


def test_plain_texts_speak_as_before(monkeypatch, tmp_path):
    tts, calls = _fake_edge(monkeypatch)
    clips = tts.synthesize_all(["Hola", None, "Adiós"], EDGE, tmp_path)
    assert clips == [tmp_path / "say-0.mp3", None, tmp_path / "say-2.mp3"]
    assert calls == [("Hola", "say-0.mp3"), ("Adiós", "say-2.mp3")]


def test_edge_phrase_failure_names_its_scene(monkeypatch, tmp_path):
    from colabgram.voice import tts

    def broken(text, voice, path, rate):
        if text == "Dos":
            raise OSError("offline")

    monkeypatch.setattr(tts, "_edge_save", broken)
    with pytest.raises(ScriptError) as exc:
        tts.synthesize_all([None, ["Uno", "Dos"]], EDGE, tmp_path)
    assert str(exc.value).startswith("edge-tts could not speak scene 2: offline;")


def test_piper_speaks_one_clip_per_phrase_with_one_model(monkeypatch, tmp_path):
    import piper_tts

    from colabgram.voice import tts

    spoken, loads = [], []

    class FakeVoice:
        config = type("Config", (), {"length_scale": 1.0})()

        def synthesize_wav(self, text, wav_file, syn_config=None):
            spoken.append(text)
            wav_file.setnchannels(1), wav_file.setsampwidth(2), wav_file.setframerate(22050)
            wav_file.writeframes(b"\0\0")

    monkeypatch.setattr(piper_tts.PiperVoice, "load", staticmethod(lambda path: loads.append(path) or FakeVoice()))
    voice = {"engine": "piper", "voice": str(tmp_path / "voz.onnx")}
    clips = tts.synthesize_all([["Uno", "Dos"], "Tres"], voice, tmp_path)
    assert clips == [[tmp_path / "say-0-0.wav", tmp_path / "say-0-1.wav"], tmp_path / "say-1.wav"]
    assert spoken == ["Uno", "Dos", "Tres"] and len(loads) == 1


def test_omnivoice_speaks_one_clip_per_phrase_with_one_model(monkeypatch, tmp_path):
    import numpy as np

    import sys
    import types

    from colabgram.voice import tts

    monkeypatch.setitem(sys.modules, "omnivoice", types.ModuleType("omnivoice"))
    loads, spoken = [], []
    model = type("Model", (), {"sampling_rate": 1000})()
    monkeypatch.setattr(tts, "_omnivoice_load", lambda: loads.append(1) or (model, "cpu"))
    monkeypatch.setattr(tts, "_omnivoice_prompt", lambda path: "P")
    monkeypatch.setattr(tts, "_omnivoice_generate",
                        lambda m, text, prompt, speed: spoken.append(text) or np.zeros(10, dtype=np.float32))
    monkeypatch.setattr(tts, "_omnivoice_release", lambda device: None)
    clips = tts.synthesize_all([["Uno. Dos.", "Tres"]], {"engine": "omnivoice", "voice": "colabgram"}, tmp_path)
    assert clips == [[tmp_path / "say-0-0.wav", tmp_path / "say-0-1.wav"]]
    assert spoken == ["Uno.", "Dos.", "Tres"] and loads == [1]


# -- render wiring: per-phrase durations reach the Director (no Manim render) ---------------------
class _Stop(Exception):
    pass


def _render_until_scene(monkeypatch, tmp_path, script, clips):
    from colabgram import render as rendering
    from colabgram.voice import tts

    seen = {}

    class FakeScene:
        def __init__(self, script, seconds, on_scene=None):
            seen["seconds"] = seconds
            raise _Stop

    monkeypatch.setattr(tts, "synthesize_all", lambda texts, voice, workdir: seen.setdefault("texts", texts) and clips)
    monkeypatch.setattr(rendering, "media_duration", lambda clip: {"a": 2.0, "b0": 1.5, "b1": 2.5}[clip.stem])
    monkeypatch.setattr(rendering, "ColabgramScene", FakeScene)
    with pytest.raises(_Stop):
        rendering.render_script(script, tmp_path / "v.mp4", "draft")
    return seen


def test_render_measures_each_phrase(monkeypatch, tmp_path, capsys):
    script = norm({"title": "Hola", "say": "Hola"}, {"bullets": ["a", "b"], "say": ["Uno", "Dos"]},
                  {"wait": 1})
    clips = [Path("a.mp3"), [Path("b0.mp3"), Path("b1.mp3")], None]
    seen = _render_until_scene(monkeypatch, tmp_path, script, clips)
    assert seen["texts"] == ["Hola", ["Uno", "Dos"], None]
    assert seen["seconds"] == [2.0, [1.5, 2.5], None]
    assert "voz (edge) 3 clips" in capsys.readouterr().err


def test_render_plain_say_is_measured_as_before(monkeypatch, tmp_path, capsys):
    script = norm({"title": "Hola", "say": "Hola"}, {"wait": 1})
    seen = _render_until_scene(monkeypatch, tmp_path, script, [Path("a.mp3"), None])
    assert seen["texts"] == ["Hola", None] and seen["seconds"] == [2.0, None]
    assert "voz (edge) 1 clip " in capsys.readouterr().err


# -- docs ------------------------------------------------------------------------------------
def test_docs_cover_say_lists_and_quote_the_errors():
    root = Path(__file__).resolve().parents[1]
    doc = (root / "docs/voice.md").read_text(encoding="utf-8")
    for scenes in ([{"title": "Hola"}, {"bullets": ["a", "b", "c"], "say": ["uno", "dos"]}],
                   [{"title": "Hola", "say": ["uno", "dos"]}]):
        with pytest.raises(ScriptError) as exc:
            norm(*scenes)
        assert str(exc.value) in doc
    assert "step_hold" in doc
    readme = (root / "README.md").read_text(encoding="utf-8")
    assert "one phrase per step" in readme
    from colabgram.generate.catalog import describe_top_level

    assert "one phrase per step" in describe_top_level()


@pytest.mark.parametrize("first", [1.005, 1.016, 2.0001])
def test_next_phrase_never_starts_before_the_previous_ends(layout_director, first):  # S6a
    script = norm({"bullets": ["a", "b"], "say": phrases(2)})
    d, _ = _run(layout_director, script, [[first, 1.0]])
    starts = d.voice_starts[0]
    assert starts[1] >= starts[0] + first


def test_step_pause_without_begin_steps_fails_clearly(layout_director):  # S6a contract
    script = norm({"bullets": ["a", "b"], "say": phrases(2)})
    d = layout_director(script)
    d.phrases, d.phrase_starts = [1.0, 1.0], []
    with pytest.raises(RuntimeError, match=r"must call Director.begin_steps\(\) first"):
        d.step_pause(0.3)


def test_set_mode_revalidates_phrase_count():  # S6a
    from colabgram.video import SceneRef

    v = Video.from_dict({"scenes": [{"graph_traversal": ["A-B", "B-C"], "say": ["1", "2", "3"]}]})
    before = v.to_dict()
    with pytest.raises(ScriptError) as exc:
        SceneRef(v, 0).set(mode="dfs")
    assert str(exc.value) == "scene 1 (graph_traversal): 'say' has 3 phrases but the scene has 6 steps"
    assert v.to_dict() == before


@pytest.mark.parametrize(("scene", "count"), STEP_SCENES + [
    ({"graph_traversal": {"edges": ["A-B", "C-D"], "nodes": list("ABCDE"), "start": "C", "mode": "dfs"}}, 4),
    ({"graph_dijkstra": {"edges": ["A-B:1", "B-C:1", "C-A:5"], "directed": True, "start": "C"}}, 3)])
def test_step_count_equals_step_pause_calls(layout_director, scene, count):  # S6a
    from colabgram.primitives import STEP_COUNTS

    script = norm(scene)
    item = script["scenes"][0]
    d = layout_director(script)
    calls = []
    orig = d.step_pause
    d.step_pause = lambda default: (calls.append(default), orig(default))
    d.run(script["scenes"])
    assert STEP_COUNTS[item["type"]](item["params"]) == len(calls) == count


@pytest.mark.parametrize("extra", [{}, {"step_hold": 5}, {"step_hold": 0}, {"pace": 3},
                                   {"pace": 0.5, "step_hold": 2}])
def test_phrase_gaps_ignore_step_hold_and_pace(layout_director, extra):  # S6, S2
    script = norm({"bullets": ["a", "b", "c"], "say": phrases(3), **extra})
    d, _ = _run(layout_director, script, [[4.0, 2.5, 6.0]])
    s = d.voice_starts[0]
    assert [b - a for a, b in zip(s, s[1:])] == pytest.approx([4.0, 2.5])
    assert d.scene_ends[0] == pytest.approx(s[-1] + 6.0 + 0.35)
