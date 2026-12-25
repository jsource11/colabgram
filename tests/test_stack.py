"""colabgram.stack: call stack, Fibonacci call tree / memoization, bottom-up DP table + the CS
templates recursion and dynamic_programming — v0.5.1 T5."""

from __future__ import annotations

import numpy as np
import pytest
from typer.testing import CliRunner

from colabgram import ScriptError, Video
from colabgram.cli import app
from colabgram.library import get_topic
from colabgram.primitives import PRIMITIVES, normalize_scene
from colabgram.script import normalize_script, serialize_script

runner = CliRunner()
NAMES = ("stack_calls", "stack_fib", "stack_dp")
TOPICS = ("recursion", "dynamic_programming")


# -- registration ----------------------------------------------------------------------
def test_stack_primitives_are_registered_and_listed():
    assert set(NAMES) <= set(PRIMITIVES)
    assert all(name.startswith("stack") for name in NAMES)
    result = runner.invoke(app, ["primitives"])
    assert result.exit_code == 0
    for name in NAMES:
        assert f"\n{name} " in "\n" + result.output


# -- shorthand and defaults --------------------------------------------------------------
def test_shorthands_and_defaults():
    assert normalize_scene(0, {"stack_calls": 4}) == {
        "type": "stack_calls", "params": {"n": 4, "caption": None},
    }
    assert normalize_scene(0, {"stack_fib": 5}) == {
        "type": "stack_fib", "params": {"n": 5, "memo": False, "caption": None},
    }
    assert normalize_scene(0, {"stack_dp": 10}) == {
        "type": "stack_dp", "params": {"n": 10, "caption": None},
    }


def test_bounds_are_accepted():
    for kind, low, high in (("stack_calls", 2, 6), ("stack_fib", 2, 5), ("stack_dp", 2, 12)):
        assert normalize_scene(0, {kind: low})["params"]["n"] == low
        assert normalize_scene(0, {kind: high})["params"]["n"] == high


# -- validation: every invalid parameter names the scene ---------------------------------------
SC, SF, SD = "scene 1 (stack_calls): ", "scene 1 (stack_fib): ", "scene 1 (stack_dp): "


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ({"stack_calls": None}, SC + "missing required parameter 'n'"),
        ({"stack_calls": 1}, SC + "parameter 'n' must be an integer between 2 and 6"),
        ({"stack_calls": 7}, SC + "parameter 'n' must be an integer between 2 and 6"),
        ({"stack_calls": 4.0}, SC + "parameter 'n' must be an integer between 2 and 6"),
        ({"stack_calls": True}, SC + "parameter 'n' must be an integer between 2 and 6"),
        ({"stack_calls": "4"}, SC + "parameter 'n' must be an integer between 2 and 6"),
        ({"stack_calls": {"n": 4, "caption": ""}}, SC + "parameter 'caption' must be a non-empty string"),
        ({"stack_calls": {"n": 4, "base": 0}}, SC + "unknown parameter 'base'; valid: n, caption"),
        ({"stack_fib": None}, SF + "missing required parameter 'n'"),
        ({"stack_fib": 1}, SF + "parameter 'n' must be an integer between 2 and 5"),
        ({"stack_fib": 6}, SF + "parameter 'n' must be an integer between 2 and 5"),
        ({"stack_fib": {"n": 5, "memo": "yes"}}, SF + "parameter 'memo' must be true or false"),
        ({"stack_fib": {"n": 5, "cache": True}}, SF + "unknown parameter 'cache'; valid: n, memo, caption"),
        ({"stack_dp": None}, SD + "missing required parameter 'n'"),
        ({"stack_dp": 1}, SD + "parameter 'n' must be an integer between 2 and 12"),
        ({"stack_dp": 13}, SD + "parameter 'n' must be an integer between 2 and 12"),
        ({"stack_dp": [5]}, SD + "parameter 'n' must be an integer between 2 and 12"),
        ({"stack_dp": {"n": 5, "caption": 3}}, SD + "parameter 'caption' must be a non-empty string"),
    ],
)
def test_invalid_stack_params(raw, message):
    with pytest.raises(ScriptError) as exc:
        normalize_scene(0, raw)
    assert str(exc.value) == message


def test_clg_check_reports_stack_error(tmp_path):
    path = tmp_path / "bad.yaml"
    path.write_text("scenes:\n  - stack_fib: 9\n", encoding="utf-8")
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 1
    assert result.stdout == ""
    assert result.stderr == "error: scene 1 (stack_fib): parameter 'n' must be an integer between 2 and 5\n"


def test_rejected_api_call_leaves_video_unchanged():
    v = Video()
    v.stack_calls(4)
    with pytest.raises(ScriptError, match=r"^scene 2 \(stack_dp\): parameter 'n' must be an integer between 2 and 12$"):
        v.stack_dp(20)
    assert v.to_dict()["scenes"] == [{"stack_calls": {"n": 4}}]


# -- round trips -------------------------------------------------------------------------
SCRIPT = {
    "theme": "cyber",
    "format": "square",
    "scenes": [
        {"stack_calls": {"n": 4}},
        {"stack_calls": {"n": 6, "caption": "seis"}, "say": "Seis marcos."},
        {"stack_fib": {"n": 5}},
        {"stack_fib": {"n": 4, "memo": True, "caption": "caché"}},
        {"stack_dp": {"n": 10, "caption": "tabla"}},
    ],
}


def test_round_trip_to_dict_from_dict_and_yaml(tmp_path):
    v = Video.from_dict(SCRIPT)
    assert v.to_dict() == SCRIPT
    path = tmp_path / "s.yaml"
    path.write_text(v.to_yaml(), encoding="utf-8")
    assert Video.from_yaml(path).to_dict() == SCRIPT


def test_generic_video_methods():
    v = Video()
    v.stack_fib(5, memo=True)
    v.stack_dp(8)
    assert v.to_dict()["scenes"] == [{"stack_fib": {"n": 5, "memo": True}}, {"stack_dp": {"n": 8}}]


# -- manim-free structures the renderer draws ------------------------------------------------
def test_call_frames_push_order_and_values():
    from colabgram.stack.spec import call_frames

    assert call_frames(4) == [(4, 24), (3, 6), (2, 2), (1, 1)]
    assert all(type(v) is int for _, v in call_frames(6))


def test_naive_fib_calls_mark_repeated_subproblems():
    from colabgram.stack.spec import fib_calls

    nodes, returns = fib_calls(5, memo=False)
    assert [k for k, _, _, _ in nodes] == [5, 4, 3, 2, 1, 0, 1, 2, 1, 0, 3, 2, 1, 0, 1]
    assert len(nodes) == 15
    assert [kind for *_, kind in nodes].count("repeat") == 9
    assert nodes[10] == (3, 0, 1, "repeat")  # fib(3) under fib(5) was already computed
    assert sorted(returns) == list(range(15)) and returns[0] == 4  # fib(1) returns first


def test_memo_fib_calls_hit_the_cache():
    from colabgram.stack.spec import fib_calls

    nodes, returns = fib_calls(5, memo=True)
    assert [(k, kind) for k, _, _, kind in nodes] == [
        (5, "new"), (4, "new"), (3, "new"), (2, "new"), (1, "new"), (0, "new"),
        (1, "hit"), (2, "hit"), (3, "hit"),
    ]
    assert returns == [4, 5, 3, 6, 2, 7, 1, 8, 0]


def test_table_values():
    from colabgram.stack.spec import fib, table_values

    assert table_values(10) == [0, 1, 1, 2, 3, 5, 8, 13, 21, 34, 55]
    assert fib(12) == 144 and type(fib(12)) is int


# -- templates (S1, S2, S3): reference content, Spanish narration on every scene ---------------------
@pytest.mark.parametrize("topic_id", TOPICS)
def test_template_is_narrated_cs_and_checks(topic_id, tmp_path):
    topic = get_topic(topic_id)
    assert topic.category == "cs"
    assert topic.source.startswith("cs_")
    script = topic.script
    assert script["theme"] in ("aurora", "cyber")
    assert script["voice"]["engine"] == "edge"
    assert script["music"] is not None
    assert all(scene.get("say") for scene in script["scenes"])
    assert normalize_script(serialize_script(script)) == script
    path = tmp_path / f"{topic_id}.yaml"
    assert runner.invoke(app, ["library", "new", topic_id, str(path)]).exit_code == 0
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 0, result.output


def _scenes(topic_id, kind):
    return [s["params"] for s in get_topic(topic_id).script["scenes"] if s["type"] == kind]


def test_templates_show_the_reference_worked_examples():
    rec, dp = get_topic("recursion"), get_topic("dynamic_programming")
    assert (rec.level, rec.source) == ("high_school", "cs_high_school_recursion_recursion_the_call_stack")
    assert (dp.level, dp.source) == (
        "software_engineer",
        "cs_software_engineer_dynamic_programming_dynamic_programming_fibonacci_memoization",
    )
    assert {rec.script["theme"], dp.script["theme"]} == {"aurora", "cyber"}  # S3: alternate
    assert [p["n"] for p in _scenes("recursion", "stack_calls")] == [4]  # factorial(4)
    fibs = _scenes("dynamic_programming", "stack_fib")
    assert [(p["n"], p["memo"]) for p in fibs] == [(5, False), (5, True)]
    assert _scenes("dynamic_programming", "stack_dp")


def test_template_equations_parse_with_mathtext():
    from matplotlib.mathtext import MathTextParser

    from colabgram.stack.spec import LINEAR_COST, NAIVE_COST

    parser = MathTextParser("path")
    texts = [NAIVE_COST, LINEAR_COST]
    for topic_id in TOPICS:
        texts += [p["tex"] for p in _scenes(topic_id, "equation")]
    assert len(texts) > 2
    for tex in texts:
        parser.parse(f"${tex}$")


# -- rendering without frames: layout, readability and live parts ------------------------------
FORMATS = ("landscape", "vertical", "square")
CASES = [
    ("stack_calls", {"n": 4, "caption": "Cada llamada espera el resultado de la siguiente"}),
    ("stack_calls", {"n": 6}),
    ("stack_calls", {"n": 2}),
    ("stack_fib", {"n": 5, "caption": "Recursión ingenua: 15 llamadas"}),
    ("stack_fib", {"n": 5, "memo": True, "caption": "Memoización: 9 llamadas"}),
    ("stack_fib", {"n": 3}),
    ("stack_fib", {"n": 2, "memo": True}),
    ("stack_dp", {"n": 10, "caption": "Cada celda suma las dos anteriores"}),
    ("stack_dp", {"n": 12}),
    ("stack_dp", {"n": 2}),
]


def _labels(mobs):
    """Text objects and mathtext glyph pieces that are drawn."""
    from manim import Text, VMobject

    found = []
    for part in mobs:
        if isinstance(part, Text):
            if any(c.has_points() and c.get_fill_opacity() > 0.05 for c in part.family_members_with_points()):
                found.append(part)
        elif type(part) is VMobject and part.has_points() and part.get_fill_opacity() > 0.05 \
                and part.get_stroke_width() == 0:
            found.append(part)
    return found


def _shapes(mobs):
    """Node circles and boxes (frames, cells, cards) that are drawn."""
    from manim import Circle, Rectangle

    return [m for m in mobs if isinstance(m, (Circle, Rectangle)) and m.has_points()
            and m.get_stroke_width() > 0 and m.get_stroke_opacity() > 0.05]


def _box(m):
    return (m.get_left()[0], m.get_bottom()[1], m.get_right()[0], m.get_top()[1])


def _overlap(a, b, eps=1e-3):
    return not (a[2] <= b[0] + eps or b[2] <= a[0] + eps or a[3] <= b[1] + eps or b[3] <= a[1] + eps)


def _inside(a, b, eps=1e-3):
    return a[0] >= b[0] - eps and a[1] >= b[1] - eps and a[2] <= b[2] + eps and a[3] <= b[3] + eps


def _freeze(mobs):
    """What a checkpoint shows, recorded now (later animations change the same objects)."""
    from types import SimpleNamespace

    from manim import Line, Text

    labels = _labels(mobs)
    return SimpleNamespace(
        boxes=[_box(m) for m in mobs if m.has_points()],
        labels=[(getattr(m, "text", "<math>"), _box(m)) for m in labels],
        fonts=[(m.text, float(m.font_size)) for m in labels if isinstance(m, Text)],
        shapes=[_box(m) for m in _shapes(mobs)],
        lines=[(m.get_start(), m.get_end()) for m in mobs if isinstance(m, Line) and m.has_points()],
    )


class _Probe:
    """Runs a stack handler on the frameless LayoutScene the way manim's Cairo renderer draws:
    the family collected at begin() is drawn every frame; each animation is sampled at alpha 0.5.
    A snapshot after every animation (and at the end) records what is on screen."""

    def __init__(self, d):
        self.d = d
        self.pending = []  # parts drawn still (not animated) during the last play
        self.ghosts = []
        self.snapshots = []
        self.plays = 0
        self.backdrop = {id(m) for m in d.scene.get_mobject_family_members()}

    def on_screen(self):
        seen = {}  # a part inside a top-level group and added on its own counts once
        for mob in self.d.scene.mobjects:
            for m in mob.get_family():
                seen.setdefault(id(m), m)
        return list(seen.values())

    def checkpoint(self):
        live = {id(m) for m in self.on_screen()}
        self.ghosts += [m for m in self.pending if id(m) not in live]
        self.pending = []

    def snapshot(self):
        self.snapshots.append(_freeze([m for m in self.on_screen() if id(m) not in self.backdrop]))

    def play(self, *anims, run_time=None):
        from manim.animation.animation import prepare_animation
        from manim.utils.family import extract_mobject_family_members

        self.checkpoint()
        scene = self.d.scene
        anims = [prepare_animation(a) for a in anims]
        for anim in anims:
            anim._setup_scene(scene)
            if not anim.is_introducer() and anim.mobject is not None \
                    and anim.mobject not in scene.get_mobject_family_members():
                scene.add(anim.mobject)
        for anim in anims:
            anim.begin()
        captured = extract_mobject_family_members(scene.mobjects)  # kept for the whole play()
        for anim in anims:
            anim.interpolate(0.5)
        drawn = extract_mobject_family_members(captured, only_those_with_points=True)
        animated = {id(m) for anim in anims for m in anim.mobject.get_family()}
        self.pending = [m for m in drawn if id(m) not in animated]
        for anim in anims:
            anim.interpolate(1.0)
            anim.finish()
            anim.clean_up_from_scene(scene)
        self.plays += 1
        self.snapshot()


def _run(layout_director, kind, raw, fmt, theme="aurora"):
    from manim import tempconfig

    from colabgram.handlers import HANDLERS
    from colabgram.render import frame_settings

    scene = normalize_scene(0, {kind: raw})
    with tempconfig(frame_settings(fmt, "draft")):
        from manim import config

        d = layout_director(normalize_script({"theme": theme, "scenes": [{kind: raw}]}))
        probe = _Probe(d)
        d.play = probe.play
        HANDLERS[kind](d, **scene["params"])
        probe.checkpoint()
        probe.snapshot()
        frame = (config.frame_width, config.frame_height)
    return d, probe, probe.snapshots, frame, scene["params"]


@pytest.mark.parametrize("fmt", FORMATS)
@pytest.mark.parametrize(("kind", "raw"), CASES)
def test_layout_fits_reads_and_never_collides(layout_director, kind, raw, fmt):
    _check_layout(*_run(layout_director, kind, raw, fmt), fmt)


TEMPLATE_SCENES = [
    (scene["type"], scene["params"])
    for topic_id in TOPICS
    for scene in get_topic(topic_id).script["scenes"]
    if scene["type"] in NAMES
]


@pytest.mark.parametrize("fmt", FORMATS)
@pytest.mark.parametrize(("kind", "params"), TEMPLATE_SCENES)
def test_template_scenes_fit_read_and_never_collide(layout_director, kind, params, fmt):
    raw = {k: v for k, v in params.items() if v is not None}
    _check_layout(*_run(layout_director, kind, raw, fmt), fmt)


def _check_layout(d, probe, shown, frame, params, fmt):
    fw, fh = frame
    assert probe.plays > 0 and d.stage is not None
    caption = (params.get("caption") or "").replace(" ", "")
    assert sum(len(snap.labels) for snap in shown) > 0
    for snap in shown:
        for box in snap.boxes:  # nothing outside the frame
            assert _inside(box, (-fw / 2, -fh / 2, fw / 2, fh / 2)), box
        for text, size in snap.fonts if fmt != "square" else []:  # square: fits, may shrink
            floor = 28 if caption and text.replace(" ", "") == caption else 24
            assert size >= floor - 1e-6, (text, size)
        for i, (na, a) in enumerate(snap.labels):  # no label over another label
            for nb, b in snap.labels[i + 1:]:
                assert not _overlap(a, b), (na, nb)
        for name, la in snap.labels:  # a label lies inside a node/box or clear of it, never across its edge
            for sh in snap.shapes:
                assert _inside(la, sh) or not _overlap(la, sh), (name, sh)
        for start, end in snap.lines:
            pts = [start + (end - start) * t for t in np.linspace(0, 1, 40)]
            for name, (x0, y0, x1, y1) in snap.labels:
                assert not any(x0 < p[0] < x1 and y0 < p[1] < y1 for p in pts), name


@pytest.mark.parametrize(("kind", "raw"), CASES[:1] + CASES[3:5] + CASES[7:8])
@pytest.mark.parametrize("theme", ["aurora", "cyber", "ink", "candy"])
def test_only_live_parts_are_drawn_mid_animation(layout_director, kind, raw, theme):
    """v0.5.0 L22/L23: manim draws the family captured at begin(); at alpha 0.5 every part
    drawn without being animated must still be on screen afterwards (a part that leaves without
    its own animation would be a ghost)."""
    _, probe, _, _, _ = _run(layout_director, kind, raw, "landscape", theme)
    assert probe.plays > 3
    assert probe.ghosts == []


def test_call_stack_grows_then_unwinds_to_the_result(layout_director):
    from manim import Text

    d, _, shown, _, _ = _run(layout_director, "stack_calls", {"n": 4}, "landscape")
    texts = [{t for t, _ in snap.fonts} for snap in shown]
    names = {"factorial(4)", "factorial(3)", "factorial(2)", "factorial(1)"}
    peak = max(range(len(texts)), key=lambda i: sum(t.startswith("factorial(") for t in texts[i]))
    assert names <= texts[peak]
    assert "?" in texts[peak]  # pending calls wait for their child's value
    final = texts[-1]
    assert {"factorial(4)=", "24"} <= final  # the result under the stack
    # unwound, not erased: every returned frame stays readable with its value, none still waits
    assert names <= final and {"1", "2", "6"} <= final and "?" not in final
    opacity = {t.text: t.get_fill_opacity() for t in d.stage.get_family() if isinstance(t, Text)}
    assert opacity["factorial(1)"] == pytest.approx(1.0)  # the base case stays highlighted
    assert all(0.5 <= opacity[n] < 0.9 for n in names - {"factorial(1)"})  # popped frames dim


def test_memo_tree_fills_the_cache(layout_director):
    _, _, shown, _, _ = _run(layout_director, "stack_fib", {"n": 5, "memo": True}, "landscape")
    final = [t for t, _ in shown[-1].fonts]
    for value in ("0", "1", "2", "3", "5"):
        assert value in final
    assert "memo" in final


def test_naive_tree_highlights_every_repeated_subproblem(layout_director):
    """Repeated calls keep a visible accent ring once their entrance and pulse are over."""
    from manim import Circle

    from colabgram.stack.spec import REPEAT, fib_calls
    from colabgram.themes import get_theme

    d, _, _, _, _ = _run(layout_director, "stack_fib", {"n": 5}, "landscape")
    nodes, _ = fib_calls(5, False)
    rings = [m for m in d.stage.get_family() if isinstance(m, Circle)]
    assert len(rings) == len(nodes)
    accent = get_theme("aurora").accent.lower()
    repeats = [ring for ring, (*_, kind) in zip(rings, nodes) if kind == REPEAT]
    assert len(repeats) == 9
    for ring in repeats:
        assert ring.get_stroke_opacity() > 0.5
        assert ring.get_stroke_color().to_hex().lower() == accent


def test_dp_table_ends_with_every_value(layout_director):
    _, _, shown, _, _ = _run(layout_director, "stack_dp", {"n": 10}, "landscape")
    final = [t for t, _ in shown[-1].fonts]
    for value in (0, 1, 2, 3, 5, 8, 13, 21, 34, 55):
        assert str(value) in final
