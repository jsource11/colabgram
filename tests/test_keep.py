"""v0.8.0 T3: ``keep: true`` carries a scene's stage into the next one (S1, S3)."""

from __future__ import annotations

import pytest
from typer.testing import CliRunner

from colabgram import Video
from colabgram import director as director_mod
from colabgram.cli import app
from colabgram.primitives import ScriptError, normalize_scene, serialize_scene
from colabgram.script import dump_script, keep_warnings, normalize_script, serialize_script

runner = CliRunner()
KEEP = "scene 1 (equation): 'keep' must be true or false"
ONLY = "'keep' carries only equation, shape, plot and text into the next one"
STAGE_EXIT = director_mod.style.stage_exit


def norm(*scenes, **top):
    return normalize_script({**top, "scenes": list(scenes)})


# -- contract ---------------------------------------------------------------------------
def test_keep_round_trips_and_false_is_dropped():
    script = norm({"equation": {"tex": "a^2+b^2"}, "keep": True},
                  {"equation": {"tex": "c^2"}, "keep": False})
    first, second = script["scenes"]
    assert first["keep"] is True and "keep" not in second
    assert normalize_script(serialize_script(script)) == script
    assert "keep: true" in dump_script(script)
    assert serialize_scene(normalize_scene(0, {"text": "hola", "keep": False})) == {
        "text": {"text": "hola"}}


@pytest.mark.parametrize("value", [1, 0, "true", "yes", [True], 1.0])
def test_bad_keep_fails_before_rendering(value):
    with pytest.raises(ScriptError) as exc:
        norm({"equation": {"tex": "x"}, "keep": value})
    assert str(exc.value) == KEEP


def test_check_reports_bad_keep(tmp_path):
    p = tmp_path / "k.yaml"
    p.write_text("scenes:\n  - equation: {tex: x}\n    keep: 1\n", encoding="utf-8")
    res = runner.invoke(app, ["check", str(p)])
    assert res.exit_code == 1
    assert res.stderr == f"error: {KEEP}\n"


def test_video_api_keep_round_trips():
    v = Video()
    v.equation("a^2+b^2").keep().pace(2).set(tex="a^2")
    v.equation("c^2").keep(True).keep(False)
    scenes = v.to_dict()["scenes"]
    assert scenes[0] == {"equation": {"tex": "a^2"}, "pace": 2.0, "keep": True}
    assert scenes[1] == {"equation": {"tex": "c^2"}}
    assert Video.from_dict(v.to_dict()).to_dict() == v.to_dict()


@pytest.mark.parametrize("value", [None, 1, "true"])
def test_video_api_bad_keep_fails_and_keeps_the_scene(value):
    v = Video()
    ref = v.equation("x").keep()
    before = v.to_dict()
    with pytest.raises(ScriptError) as exc:
        ref.keep(value)
    assert str(exc.value) == KEEP
    assert v.to_dict() == before


# -- warnings ----------------------------------------------------------------------------
def test_supported_pairs_have_no_warning():
    script = norm({"equation": {"tex": "x"}, "keep": True}, {"shape": "circle", "keep": True},
                  {"plot": "x"}, {"text": "a", "keep": True}, {"text": "b"})
    assert keep_warnings(script) == []


def test_unsupported_pairs_and_last_scene_warn():
    script = norm({"title": "Hola"}, {"bullets": ["a"], "keep": True}, {"text": "b", "keep": True},
                  {"title": "Otra"}, {"shape": "circle", "keep": True})
    assert keep_warnings(script) == [
        f"scene 2 (bullets): {ONLY}; scene 3 (text) starts fresh",
        f"scene 3 (text): {ONLY}; scene 4 (title) starts fresh",
        "scene 5 (shape): 'keep' has no next scene",
    ]


def test_check_prints_keep_warnings_and_passes(tmp_path):
    p = tmp_path / "k.yaml"
    p.write_text(
        "scenes:\n  - equation: {tex: x}\n    keep: true\n  - title: Hola\n"
        "  - bullets: [a]\n    keep: true\n  - text: b\n    keep: true\n",
        encoding="utf-8",
    )
    res = runner.invoke(app, ["check", str(p)])
    assert res.exit_code == 0
    assert res.stdout == "ok: 4 scenes, theme aurora\n"
    assert res.stderr == (
        f"warning: scene 1 (equation): {ONLY}; scene 2 (title) starts fresh\n"
        f"warning: scene 3 (bullets): {ONLY}; scene 4 (text) starts fresh\n"
        "warning: scene 4 (text): 'keep' has no next scene\n"
    )


def test_check_without_keep_prints_no_warning(tmp_path):
    p = tmp_path / "k.yaml"
    p.write_text("scenes:\n  - equation: {tex: x}\n  - text: b\n", encoding="utf-8")
    res = runner.invoke(app, ["check", str(p)])
    assert res.exit_code == 0 and res.stderr == ""


# -- director ----------------------------------------------------------------------------
def _record(layout_director, scenes, monkeypatch, snapshot_at=None):
    """Run ``scenes``; return (played (types, run_time) list, stage_exit calls, snapshot).

    The snapshot is taken as scene ``snapshot_at`` starts: (new top-level mobjects, stage,
    previous stage family)."""
    script = norm(*scenes)
    d = layout_director(script)
    initial = list(d.scene.mobjects)
    played, exits, snap, seen = [], [], {}, {}
    inner = d.play

    def play(*anims, run_time=None):
        played.append((tuple(type(a).__name__ for a in anims), run_time))
        inner(*anims, run_time=run_time)

    def stage_exit(*args):
        exits.append(args[1])
        return STAGE_EXIT(*args)

    def on_scene(index, _item):
        seen[index] = d.stage
        if index == snapshot_at:
            snap["new"] = [m for m in d.scene.mobjects if m not in initial]
            snap["stage"] = d.stage
            snap["kept"] = seen[index - 1]
            snap["family"] = d.scene.get_mobject_family_members()

    monkeypatch.setattr(director_mod.style, "stage_exit", stage_exit)
    d.play = play
    d.on_scene = on_scene
    d.run(script["scenes"])
    return played, exits, snap


def test_scripts_without_keep_play_as_before(layout_director, monkeypatch):
    eq = [{"equation": {"tex": "a^2+b^2"}}, {"equation": {"tex": "c^2"}}]
    played, _, _ = _record(layout_director, eq, monkeypatch)
    card = [(("Restore",), 0.6), (("LaggedStart",), None)]
    exit_ = [(("LaggedStart",), 1.1)]
    assert played == card + exit_ + card + exit_
    tb = [{"text": "hola"}, {"bullets": ["a", "b"]}]
    played, _, _ = _record(layout_director, tb, monkeypatch)
    assert played == card + exit_ + [(("Restore",), 0.6), (("LaggedStart",), None),
                                     (("LaggedStart",), None)] + exit_


def test_kept_equation_morphs_into_the_next(layout_director, monkeypatch):
    scenes = [{"equation": {"tex": "a^2+b^2"}, "keep": True}, {"equation": {"tex": "c^2"}},
              {"wait": 1}]
    played, exits, snap = _record(layout_director, scenes, monkeypatch, snapshot_at=2)
    assert played == [(("Restore",), 0.6), (("LaggedStart",), None),
                      (("TransformMatchingShapes",), 1.2), (("LaggedStart",), 1.1)]
    assert len(exits) == 1  # only the closing exit; the kept stage never left on its own
    assert snap["new"] == [snap["stage"]]  # the new stage alone: no orphan of the kept one
    _assert_no_orphans(snap)


def _assert_no_orphans(snap):
    """Everything added since the start belongs to the new stage; nothing of the kept one stays."""
    stage = set(map(id, snap["stage"].get_family()))
    assert snap["new"] and all(id(m) in stage for m in snap["new"])
    assert not stage & set(map(id, snap["kept"].get_family()))
    assert not set(map(id, snap["family"])) & set(map(id, snap["kept"].get_family()))


@pytest.mark.parametrize(("first", "second"), [
    ({"text": "hola mundo"}, {"equation": {"tex": "x^2", "caption": "una idea"}}),
    ({"equation": {"tex": "x^2", "highlight": ["x"]}}, {"shape": {"kind": "circle", "label": "A"}}),
    ({"shape": "square"}, {"plot": {"fn": "x**2", "label": "x^2"}}),
    ({"plot": "sin(x)"}, {"text": "fin"}),
    ({"shape": "circle"}, {"shape": "star"}),
])
def test_every_safe_pair_morphs_without_orphans(layout_director, monkeypatch, first, second):
    scenes = [{**first, "keep": True}, second, {"wait": 1}]
    played, exits, snap = _record(layout_director, scenes, monkeypatch, snapshot_at=2)
    morphs = [p for p in played if p[0][0] in ("TransformMatchingShapes", "ReplacementTransform")]
    assert morphs and morphs[0][1] == 1.2
    assert len(exits) == 1
    _assert_no_orphans(snap)


@pytest.mark.parametrize("scenes", [
    [{"bullets": ["a"]}, {"equation": {"tex": "x"}}],
    [{"equation": {"tex": "x"}}, {"title": "Hola"}, {"text": "b"}],
    [{"text": "a"}, {"bullets": ["b"]}],
    [{"text": "a"}],
])
def test_unsupported_keep_plays_the_normal_transition(layout_director, monkeypatch, scenes):
    plain, plain_exits, _ = _record(layout_director, scenes, monkeypatch)
    kept = [{**scenes[0], "keep": True}, *scenes[1:]]
    played, exits, _ = _record(layout_director, kept, monkeypatch)
    assert played == plain and len(exits) == len(plain_exits)


@pytest.mark.parametrize(("first", "second"), [("x", "x**2"), ("x**2", "x"), ("sin(x)", "x"),
                                               ("x**2", "x**3")])
def test_keep_plot_into_plot_with_other_axes(layout_director, first, second):  # S3
    script = normalize_script({"scenes": [{"plot": first, "keep": True}, {"plot": second},
                                          {"wait": 1}]})
    layout_director(script).run(script["scenes"])  # crashed: zip() in TransformMatchingShapes


def test_keep_plot_range_change(layout_director):  # S3
    script = normalize_script({"scenes": [
        {"plot": {"fn": "x", "range": [-5, 5]}, "keep": True},
        {"plot": {"fn": "x", "range": [-10, 10]}}]})
    layout_director(script).run(script["scenes"])
