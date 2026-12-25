"""colabgram.array: boxes, sorting bars, binary search, quicksort, merge sort, hash tables
+ their CS templates — v0.5.1 T1 (S1, S2)."""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pytest
import yaml
from typer.testing import CliRunner

from colabgram import ScriptError, Video
from colabgram.cli import app
from colabgram.library import get_topic
from colabgram.primitives import PRIMITIVES, normalize_scene
from colabgram.script import normalize_script, serialize_script

ROOT = Path(__file__).resolve().parents[1]
runner = CliRunner()
NAMES = ("array", "array_bubble", "array_binary_search", "array_quicksort", "array_merge_sort", "array_hash")
TOPICS = {
    "arrays": ("middle", "cs_middle_arrays_arrays"),
    "bubble_sort": ("high_school", "cs_high_school_bubble_sort_bubble_sort"),
    "binary_search": ("high_school", "cs_high_school_binary_search_binary_search"),
    "hash_tables": ("high_school", "cs_high_school_hash_tables_hash_tables"),
    "quicksort": ("software_engineer", "cs_software_engineer_quicksort_quicksort_pivot_partitioning"),
    "merge_sort": ("software_engineer", "cs_software_engineer_merge_sort_merge_sort_divide_conquer_merge"),
}
SEARCH = [3, 8, 12, 17, 21, 25, 30, 34, 38, 42, 47, 53, 58, 64, 71, 80]


# -- registration ------------------------------------------------------------------------
def test_array_primitives_are_registered_listed_and_prefixed():
    from colabgram.array.spec import PRIMITIVES as OWN

    assert {p.name for p in OWN} == set(NAMES)
    assert all(p.name == "array" or p.name.startswith("array_") for p in OWN)
    assert set(NAMES) <= set(PRIMITIVES)
    result = runner.invoke(app, ["primitives"])
    assert result.exit_code == 0
    for name in NAMES:
        assert f"\n{name} " in "\n" + result.output


# -- shorthand and defaults -----------------------------------------------------------------
@pytest.mark.parametrize(
    ("raw", "params"),
    [
        ({"array": [7, 3, 9]},
         {"values": [7, 3, 9], "access": None, "iterate": False, "append": None, "caption": None}),
        ({"array_bubble": [5, 2, 8]}, {"values": [5, 2, 8], "complexity": True, "caption": None}),
        ({"array_binary_search": {"values": [1, 4, 9], "target": 4}},
         {"values": [1, 4, 9], "target": 4, "caption": None}),
        ({"array_quicksort": [3, 1, 2]}, {"values": [3, 1, 2], "complexity": True, "caption": None}),
        ({"array_merge_sort": [3, 1, 2]}, {"values": [3, 1, 2], "complexity": True, "caption": None}),
        ({"array_hash": {"items": {"ana": 25, "sol": 19}}},
         {"items": {"ana": 25, "sol": 19}, "buckets": 5, "lookup": None, "caption": None}),
    ],
)
def test_shorthand_and_defaults(raw, params):
    (kind,) = raw
    assert normalize_scene(0, raw) == {"type": kind, "params": params}


def test_accepts_bounds():
    assert normalize_scene(0, {"array": ["gato", 1234, -999]})["params"]["values"] == ["gato", 1234, -999]
    assert len(normalize_scene(0, {"array": {"values": list(range(9)), "append": 9}})["params"]["values"]) == 9
    assert normalize_scene(0, {"array": {"values": [1, 2], "access": 1}})["params"]["access"] == 1
    assert normalize_scene(0, {"array_bubble": [1, 99]})["params"]["values"] == [1, 99]
    assert len(normalize_scene(0, {"array_quicksort": [5] * 8})["params"]["values"]) == 8
    params = normalize_scene(0, {"array_binary_search": {"values": [0, 999], "target": 999}})["params"]
    assert params["target"] == 999
    assert len(normalize_scene(0, {"array_binary_search": {"values": SEARCH, "target": 42}})["params"]["values"]) == 16
    params = normalize_scene(0, {"array_hash": {"items": {"a": 1, "B9cdef": "xy"}, "buckets": 7, "lookup": "a"}})
    assert params["params"]["buckets"] == 7


# -- validation: exact messages ---------------------------------------------------------------
CELLS = "parameter 'values' must be a list of 1 to 10 cells, each a number or label of at most 4 characters"
SORT = "parameter 'values' must be a list of 2 to 8 integers between 1 and 99"
SORTED = ("parameter 'values' must be a list of 2 to 16 integers between 0 and 999 "
          "in strictly increasing order")
ITEMS = ("parameter 'items' must be a mapping of 2 to 6 keys (1 to 6 letters or digits) "
         "to values (a number or label of at most 4 characters)")
A, B, S, Q, M, H = (f"scene 1 ({n}): " for n in NAMES)


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ({"array": None}, A + "missing required parameter 'values'"),
        ({"array": []}, A + CELLS),
        ({"array": list(range(11))}, A + CELLS),
        ({"array": ["perro"]}, A + CELLS),
        ({"array": [12345]}, A + CELLS),
        ({"array": [True]}, A + CELLS),
        ({"array": [1.5]}, A + CELLS),
        ({"array": [""]}, A + CELLS),
        ({"array": "abc"}, A + CELLS),
        ({"array": {"values": [1], "access": -1}}, A + "parameter 'access' must be an integer index >= 0"),
        ({"array": {"values": [1], "access": 1.0}}, A + "parameter 'access' must be an integer index >= 0"),
        ({"array": {"values": [1, 2], "access": 2}}, A + "'access' index 2 is outside the 2 values (0 to 1)"),
        ({"array": {"values": [1], "append": "perro"}},
         A + "parameter 'append' must be a number or label of at most 4 characters"),
        ({"array": {"values": list(range(10)), "append": 1}}, A + "appending makes 11 cells; at most 10 fit"),
        ({"array": {"values": [1], "iterate": "yes"}}, A + "parameter 'iterate' must be true or false"),
        ({"array": {"values": [1], "pointer": 0}},
         A + "unknown parameter 'pointer'; valid: values, access, iterate, append, caption"),
        ({"array_bubble": [5]}, B + SORT),
        ({"array_bubble": [0, 5]}, B + SORT),
        ({"array_bubble": [5, 100]}, B + SORT),
        ({"array_bubble": list(range(1, 10))}, B + SORT),
        ({"array_bubble": [5, "a"]}, B + SORT),
        ({"array_bubble": {"values": [2, 1], "complexity": 1}}, B + "parameter 'complexity' must be true or false"),
        ({"array_bubble": {"values": [2, 1], "caption": ""}}, B + "parameter 'caption' must be a non-empty string"),
        ({"array_binary_search": {"values": [1, 2]}}, S + "missing required parameter 'target'"),
        ({"array_binary_search": {"values": [2, 1], "target": 1}}, S + SORTED),
        ({"array_binary_search": {"values": [1, 1], "target": 1}}, S + SORTED),
        ({"array_binary_search": {"values": [1, 1000], "target": 1}}, S + SORTED),
        ({"array_binary_search": {"values": list(range(17)), "target": 1}}, S + SORTED),
        ({"array_binary_search": {"values": [1, 2], "target": "1"}},
         S + "parameter 'target' must be an integer between 0 and 999"),
        ({"array_binary_search": {"values": [1, 2], "target": 5}}, S + "'target' 5 is not in 'values'"),
        ({"array_quicksort": [1, 2, 3, 4, 5, 6, 7, 8, 9]}, Q + SORT),
        ({"array_merge_sort": [7]}, M + SORT),
        ({"array_hash": None}, H + "missing required parameter 'items'"),
        ({"array_hash": {"items": {"ana": 1}}}, H + ITEMS),
        ({"array_hash": {"items": {"ana": 1, "a-b": 2}}}, H + ITEMS),
        ({"array_hash": {"items": {"ana": 1, "abcdefg": 2}}}, H + ITEMS),
        ({"array_hash": {"items": {"ana": 1, "sol": "largo"}}}, H + ITEMS),
        ({"array_hash": {"items": ["ana", "sol"]}}, H + ITEMS),
        ({"array_hash": {"items": {1: "a", "sol": 2}}}, H + ITEMS),
        ({"array_hash": {"items": {"ana": 1, "sol": 2}, "buckets": 1}},
         H + "parameter 'buckets' must be an integer between 2 and 7"),
        ({"array_hash": {"items": {"ana": 1, "sol": 2}, "buckets": 8}},
         H + "parameter 'buckets' must be an integer between 2 and 7"),
        ({"array_hash": {"items": {"ana": 1, "sol": 2}, "lookup": "a b"}},
         H + "parameter 'lookup' must be a key of 1 to 6 letters or digits"),
        ({"array_hash": {"items": {"ana": 1, "sol": 2}, "lookup": "eva"}},
         H + "'lookup' key 'eva' is not in 'items'"),
    ],
)
def test_invalid_params(raw, message):
    with pytest.raises(ScriptError) as exc:
        normalize_scene(0, raw)
    assert str(exc.value) == message


def test_clg_check_reports_array_error(tmp_path):
    path = tmp_path / "bad.yaml"
    path.write_text("scenes:\n  - array_binary_search: { values: [1, 2], target: 7 }\n", encoding="utf-8")
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 1
    assert result.stdout == ""
    assert result.stderr == "error: scene 1 (array_binary_search): 'target' 7 is not in 'values'\n"


def test_rejected_api_call_leaves_video_unchanged():
    v = Video()
    v.array([1, 2])
    with pytest.raises(ScriptError, match=r"^scene 2 \(array_hash\): 'lookup' key 'x' is not in 'items'$"):
        v.array_hash({"a": 1, "b": 2}, lookup="x")
    assert v.to_dict()["scenes"] == [{"array": {"values": [1, 2]}}]


# -- round trips --------------------------------------------------------------------------------
SCRIPT = {
    "theme": "cyber",
    "format": "square",
    "scenes": [
        {"array": {"values": [7, "x", 9], "access": 1, "iterate": True, "append": 4, "caption": "c"},
         "say": "Una fila."},
        {"array_bubble": {"values": [5, 2, 8], "complexity": False}},
        {"array_binary_search": {"values": [1, 4, 9], "target": 9}},
        {"array_quicksort": {"values": [3, 1, 2], "caption": "q"}},
        {"array_merge_sort": {"values": [5, 3, 8, 1]}},
        {"array_hash": {"items": {"ana": 25, "sol": "x"}, "buckets": 3, "lookup": "sol"}},
    ],
}


def test_round_trip_to_dict_from_dict_and_yaml(tmp_path):
    v = Video.from_dict(SCRIPT)
    assert v.to_dict() == SCRIPT
    path = tmp_path / "a.yaml"
    path.write_text(v.to_yaml(), encoding="utf-8")
    assert Video.from_yaml(path).to_dict() == SCRIPT


# -- manim-free algorithms the renderer replays -------------------------------------------------------
def test_bubble_steps():
    from colabgram.array.spec import bubble_steps

    assert bubble_steps([3, 1, 2]) == [
        ("compare", 1, 0, True), ("compare", 1, 1, True), ("sorted", 2),
        ("compare", 2, 0, False), ("sorted", 1), ("sorted", 0),
    ]
    events = bubble_steps([5, 2, 8, 1, 9, 3, 7, 4])
    assert sum(1 for e in events if e[0] == "compare" and e[3]) == 13  # inversions
    assert sorted(e[1] for e in events if e[0] == "sorted") == list(range(8))


def test_binary_search_steps_halve_the_range():
    from colabgram.array.spec import binary_search_steps

    assert binary_search_steps(SEARCH, 42) == [(0, 15, 7), (8, 15, 11), (8, 10, 9)]
    assert binary_search_steps([1, 4, 9], 1) == [(0, 2, 1), (0, 0, 0)]


def test_quicksort_steps_partition_and_sort():
    import random

    from colabgram.array.spec import quicksort_steps

    events, result = quicksort_steps([5, 3, 8, 1, 9, 2, 7, 4])
    assert result == [1, 2, 3, 4, 5, 7, 8, 9]
    assert events[:6] == [("range", 0, 7), ("i", 0), ("j", 6), ("high", 6), ("j", 5), ("swap", 0, 5)]
    assert events[events.index(("swap", 3, 7)) + 1] == ("place", 3)  # the pivot 4 lands at index 3
    assert sorted(e[1] for e in events if e[0] == "place") == list(range(8))
    rng = random.Random(1)
    for _ in range(300):
        values = [rng.randint(1, 9) for _ in range(rng.randint(2, 8))]
        assert quicksort_steps(values)[1] == sorted(values)


def test_merge_sort_plan_on_the_reference_array():
    from colabgram.array.spec import merge_sort_plan

    rows, merged, picks = merge_sort_plan([5, 3, 8, 1, 9, 2, 7, 4])
    assert rows[1] == [(0, 4), (4, 8)] and len(rows) == 4 and len(rows[3]) == 8
    assert merged == [[1, 2, 3, 4, 5, 7, 8, 9], [1, 3, 5, 8, 2, 4, 7, 9], [3, 5, 1, 8, 2, 9, 4, 7],
                      [5, 3, 8, 1, 9, 2, 7, 4]]
    assert picks[2] == [[1, 0], [3, 2], [5, 4], [7, 6]]
    rows, merged, _ = merge_sort_plan([3, 1, 2])  # odd: a group of one is carried down
    assert rows == [[(0, 3)], [(0, 2), (2, 3)], [(0, 1), (1, 2), (2, 3)]]
    assert merged[0] == [1, 2, 3]


def test_hash_function_and_chains():
    from colabgram.array.spec import hash_chains, hash_code, hash_index, hash_tex

    assert (hash_code("ana"), hash_index("ana", 5)) == (304, 4)
    assert hash_tex("ana", 5) == "h = 304\\ \\mathrm{mod}\\ 5 = 4"
    assert hash_chains({"ana": 1, "luis": 2, "eva": 3, "sol": 4}, 5) == [["luis"], ["eva"], [], [], ["ana", "sol"]]
    assert all(isinstance(hash_index(k, 5), int) for k in ("ana", "sol"))


# -- templates (S1, S2, S3) ----------------------------------------------------------------------
@pytest.mark.parametrize("topic_id", sorted(TOPICS))
def test_template_is_a_narrated_cs_topic_that_checks(topic_id, tmp_path):
    topic = get_topic(topic_id)
    level, source = TOPICS[topic_id]
    assert (topic.category, topic.level, topic.source) == ("cs", level, source)
    script = topic.script
    assert script["theme"] in ("aurora", "cyber")
    assert script["voice"]["engine"] == "edge" and script["music"] is not None
    assert all(scene.get("say") for scene in script["scenes"])
    assert any(scene["type"] in NAMES for scene in script["scenes"])
    assert normalize_script(serialize_script(script)) == script
    path = tmp_path / f"{topic_id}.yaml"
    assert runner.invoke(app, ["library", "new", topic_id, str(path)]).exit_code == 0
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 0, result.output


def test_templates_alternate_aurora_and_cyber():
    themes = {get_topic(t).script["theme"] for t in TOPICS}
    assert themes == {"aurora", "cyber"}


def _scenes(topic_id, kind):
    return [s["params"] for s in get_topic(topic_id).script["scenes"] if s["type"] == kind]


def test_templates_show_the_reference_worked_examples():
    arrays = _scenes("arrays", "array")
    assert any(p["access"] is not None for p in arrays)
    assert any(p["iterate"] for p in arrays)
    assert any(p["append"] is not None for p in arrays)
    assert any(len(p["values"]) == 8 and p["complexity"] for p in _scenes("bubble_sort", "array_bubble"))
    assert any(p["values"] == SEARCH and p["target"] == 42 for p in _scenes("binary_search", "array_binary_search"))
    assert any(p["complexity"] for p in _scenes("quicksort", "array_quicksort"))
    assert any(p["values"] == [5, 3, 8, 1, 9, 2, 7, 4] and p["complexity"]
               for p in _scenes("merge_sort", "array_merge_sort"))
    from colabgram.array.spec import hash_chains

    tables = _scenes("hash_tables", "array_hash")
    assert any(p["lookup"] and max(len(c) for c in hash_chains(p["items"], p["buckets"])) >= 2 for p in tables)


def test_template_equations_parse_with_mathtext():
    from matplotlib.mathtext import MathTextParser

    from colabgram.array.spec import hash_tex

    parser = MathTextParser("path")
    texts = ["O(n^{2})", "O(n \\log n)"]
    for topic_id in TOPICS:
        for scene in get_topic(topic_id).script["scenes"]:
            p = scene["params"]
            if scene["type"] == "equation":
                texts.append(p["tex"])
            elif scene["type"] == "array_hash":
                texts += [hash_tex(k, p["buckets"]) for k in p["items"]]
    for tex in texts:
        parser.parse(f"${tex}$")


# -- handlers on a frameless scene: fit, readability, no overlap, no ghost --------------------------
FRAMES = {"landscape": (8 * 16 / 9, 8.0), "vertical": (8.0, 8 * 16 / 9), "square": (8.0, 8.0)}
CASES = [
    ("array", {"values": [7, 3, 9, 4, 1], "access": 2, "iterate": True, "append": 6, "caption": "Índices desde 0"}),
    ("array", {"values": ["gato", 12, "x", 1, 2, 3, 4, 5, 6], "append": "fin"}),
    ("array_bubble", {"values": [5, 2, 8, 1, 9, 3, 7, 4], "caption": "Los grandes suben al final"}),
    ("array_bubble", {"values": [1, 2], "complexity": False}),
    ("array_binary_search", {"values": SEARCH, "target": 42, "caption": "Cada paso descarta la mitad"}),
    ("array_binary_search", {"values": [1, 4, 9], "target": 1}),
    ("array_quicksort", {"values": [5, 3, 8, 1, 9, 2, 7, 4], "caption": "El pivote queda en su lugar"}),
    ("array_quicksort", {"values": [2, 2, 1], "complexity": False}),
    ("array_merge_sort", {"values": [5, 3, 8, 1, 9, 2, 7, 4], "caption": "Dividir y mezclar"}),
    ("array_merge_sort", {"values": [3, 1, 2]}),
    ("array_hash", {"items": {"ana": 25, "luis": 31, "eva": 28, "sol": 19}, "lookup": "sol",
                    "caption": "Colisión: la cubeta 4 encadena dos claves"}),
    ("array_hash", {"items": {"a": 1, "b": 2, "c": 3, "d": 4, "e": 5, "f": 6}, "buckets": 2, "lookup": "e"}),
]


def _texts(mobs):
    from manim import Text

    found = {id(m): m for m in mobs if isinstance(m, Text) and any(
        p.has_points() and p.get_fill_opacity() > 0.05 for p in m.family_members_with_points())}
    return list(found.values())


def _box(m):
    return m.get_left()[0], m.get_bottom()[1], m.get_right()[0], m.get_top()[1]


def _overlap(a, b, tol=0.02):
    return a[0] < b[2] - tol and b[0] < a[2] - tol and a[1] < b[3] - tol and b[1] < a[3] - tol


def _contains(outer, inner, tol=0.02):
    return outer[0] <= inner[0] + tol and outer[1] <= inner[1] + tol and inner[2] <= outer[2] + tol \
        and inner[3] <= outer[3] + tol


def _collisions(scene):
    """Visible labels that overlap each other, or a box/bar without lying inside it."""
    from manim import Rectangle, RoundedRectangle

    family = scene.get_mobject_family_members()
    texts = [_box(t) for t in _texts(family)]
    rects = [_box(r) for r in family if isinstance(r, (Rectangle, RoundedRectangle)) and r.has_points()
             and max(r.get_stroke_opacity(), r.get_fill_opacity()) > 0.05]
    bad = [("text", a, b) for i, a in enumerate(texts) for b in texts[i + 1:] if _overlap(a, b)]
    bad += [("rect", t, r) for t in texts for r in rects if _overlap(t, r) and not _contains(r, t)]
    return bad


def _run(kind, raw, fmt, theme, layout_director, probe=None):
    """Run one handler; ``probe(scene, moving)`` sees each play at alpha 0.5. Returns the director
    and the label collisions found after each play."""
    from manim import tempconfig
    from manim.animation.animation import prepare_animation
    from manim.utils.family import extract_mobject_family_members

    from colabgram.handlers import HANDLERS

    script = normalize_script({"theme": theme, "scenes": [{kind: raw}]})
    collisions = []
    width, height = FRAMES[fmt]
    with tempconfig({"frame_width": width, "frame_height": height}):
        d = layout_director(script)

        def play(*anims, run_time=None):
            prepared = [prepare_animation(a) for a in anims]
            for anim in prepared:
                anim._setup_scene(d.scene)
                anim.begin()
                if anim.mobject not in d.scene.get_mobject_family_members():  # as Scene.play does
                    d.scene.add(anim.mobject)
            moving = extract_mobject_family_members(d.scene.mobjects)  # kept for the whole play()
            for anim in prepared:
                anim.interpolate(0.5)
            if probe is not None:
                probe(d.scene, moving)
            for anim in prepared:
                anim.interpolate(1.0)
                anim.finish()
                anim.clean_up_from_scene(d.scene)
            collisions.extend(_collisions(d.scene))

        d.play = play
        HANDLERS[kind](d, **normalize_scene(0, {kind: raw})["params"])
    return d, collisions


@pytest.mark.parametrize("fmt", list(FRAMES))
@pytest.mark.parametrize(("kind", "raw"), CASES)
def test_handler_fits_the_band_and_keeps_labels_apart(kind, raw, fmt, layout_director):
    theme = {"landscape": "aurora", "vertical": "cyber", "square": "ink"}[fmt]
    d, collisions = _run(kind, raw, fmt, theme, layout_director)
    assert d.stage is not None
    width, height = FRAMES[fmt]
    left, bottom, right, top = _box(d.stage)
    assert -width / 2 - 1e-6 <= left and right <= width / 2 + 1e-6
    assert -height / 2 - 1e-6 <= bottom and top <= height / 2 + 1e-6
    assert collisions == []


def test_nothing_drawn_is_left_outside_the_stage(layout_director):
    """Every visible label on the scene at the end belongs to the stage the next scene removes."""
    for kind, raw in CASES[::2]:
        d, _ = _run(kind, raw, "landscape", "aurora", layout_director)
        stage = set(map(id, d.stage.get_family()))
        assert all(id(t) in stage for t in _texts(d.scene.get_mobject_family_members())), kind


def _glyphs(text):
    """Text.text as manim keeps it: without spaces or line breaks."""
    return re.sub(r"\s", "", text) if text else None


def _size(d, mob):
    """Font size ``mob`` (a Text) shows at after the fit, from its first glyph."""
    return 100 * mob[0].height / d.text(mob.text[0], 100).height


@pytest.mark.parametrize(("kind", "raw"), CASES[::2])
def test_labels_and_caption_stay_readable_in_landscape(kind, raw, layout_director):
    d, _ = _run(kind, raw, "landscape", "aurora", layout_director)
    texts = _texts(d.stage.get_family())
    assert texts
    for text in texts:
        floor = 28 if text.text == _glyphs(raw.get("caption")) else 24
        assert _size(d, text) >= floor - 0.5, (text.text, _size(d, text))
    if raw.get("caption"):
        assert any(t.text == _glyphs(raw["caption"]) for t in texts)


LIVE = {
    "array": ("a[",),
    "array_bubble": ("pasada", "intercambios"),
    "array_binary_search": ("a[", "pasos"),
    "array_quicksort": ("pivote",),
    "array_hash": ("cubeta",),
}


@pytest.mark.parametrize("kind", list(LIVE))
def test_live_text_updates_leave_no_ghost_mid_animation(kind, layout_director):
    """L22/L23: manim draws the family captured at begin() for the whole play(); a counter or
    readout must change in place, so at alpha 0.5 only one copy of it is drawn."""
    from manim.utils.family import extract_mobject_family_members

    raw = next(r for k, r in CASES if k == kind)
    drawn_counts = []

    def probe(scene, moving):
        family = extract_mobject_family_members(moving)
        for prefix in LIVE[kind]:
            drawn = [t for t in _texts(family) if t.text.startswith(prefix)]
            drawn_counts.append((prefix, len(drawn)))

    d, _ = _run(kind, raw, "landscape", "aurora", layout_director, probe)
    seen = {p for p, n in drawn_counts if n}
    assert seen == set(LIVE[kind])  # every live text was on screen during some play
    assert all(n <= 1 for _, n in drawn_counts), drawn_counts


@pytest.mark.parametrize("fmt", list(FRAMES))
def test_binary_search_bracket_stays_above_the_counter_row(fmt, layout_director):
    """The shrinking range bracket lies under the indices, never on the step counters."""
    from manim import Line

    params = next(s["params"] for s in get_topic("binary_search").script["scenes"]
                  if s["type"] == "array_binary_search")
    d, _ = _run("array_binary_search", params, fmt, "aurora", layout_director)
    family = d.stage.get_family()
    brackets = [m for m in family if isinstance(m, Line) and m.get_stroke_width() == 4]
    assert len(brackets) == 1
    bracket = _box(brackets[0])
    counters = [t for t in _texts(family) if t.text.startswith(("pasos:", "lineal:"))]
    assert sorted(t.text[:6] for t in counters) == ["lineal", "pasos:"]  # the counter morphs in place
    assert bracket[1] > max(_box(t)[3] for t in counters)
    lineal = next(_box(t) for t in counters if t.text.startswith("lineal"))
    assert not _overlap(bracket, lineal, tol=0)


@pytest.mark.parametrize("theme", ["aurora", "cyber"])  # the two library themes
def test_merge_sort_merged_digits_contrast_with_their_fill(theme, layout_director):
    """The merged levels (the key result) keep their digits clearly apart from the cell fill."""
    from manim import ManimColor, RoundedRectangle, Text, VGroup
    from test_tree import _lab

    from colabgram.themes import get_theme

    params = next(s["params"] for s in get_topic("merge_sort").script["scenes"] if s["type"] == "array_merge_sort")
    d, _ = _run("array_merge_sort", params, "landscape", theme, layout_director)
    primary = get_theme(theme).primary.lower()
    cells = [m for m in d.stage.get_family() if isinstance(m, VGroup) and len(m.submobjects) == 2
             and isinstance(m[0], RoundedRectangle) and isinstance(m[1], Text)]
    merged = [c for c in cells if ManimColor(c[0].get_fill_color()).to_hex().lower() == primary]
    assert len(merged) == 8 * 3  # three merged levels of eight values
    weak = [(c[1].text, round(float(dist), 1)) for c in merged
            if (dist := np.linalg.norm(_lab(ManimColor(c[1].get_fill_color()).to_hex())
                                       - _lab(ManimColor(c[0].get_fill_color()).to_hex()))) < 38]
    assert not weak


def test_hash_table_uses_the_card_its_caption_makes_wide(layout_director):
    """Landscape, template theme (monospace): the panel and table span the card the caption sets,
    and the bucket numbers and chips keep a readable size."""
    from manim import VGroup

    from colabgram.director import CARD_MARGIN

    params = next(s["params"] for s in get_topic("hash_tables").script["scenes"] if s["type"] == "array_hash")
    d, _ = _run("array_hash", params, "landscape", "cyber", layout_director)
    card, *parts = d.stage.submobjects
    caption = _glyphs(params["caption"])
    content = VGroup(*[p for p in parts if getattr(p, "text", None) != caption])
    table = VGroup(*[p for p in parts if isinstance(p, VGroup) and len(p.submobjects) == 2
                     and (p[1].text.isdigit() or ":" in p[1].text)])  # bucket heads and chained chips
    assert len(table) == params["buckets"] + len(params["items"])
    assert content.width >= 0.95 * (card.width - 2 * CARD_MARGIN)
    small = [(t.text, round(_size(d, t), 1)) for t in _texts(table.get_family()) if _size(d, t) < 24 - 0.5]
    assert not small


@pytest.mark.parametrize("topic_id", sorted(TOPICS))
def test_template_array_scenes_build_in_vertical(topic_id, layout_director):
    scenes = [s for s in get_topic(topic_id).script["scenes"] if s["type"] in NAMES]
    for scene in scenes:
        d, collisions = _run(scene["type"], scene["params"], "vertical", "aurora", layout_director)
        assert d.stage.width <= 8.0 and collisions == []


# -- docs -------------------------------------------------------------------------------------
def test_engine_doc_covers_primitives_and_its_example_validates():
    doc = (ROOT / "docs/engines/array.md").read_text(encoding="utf-8")
    for name in (*NAMES, *TOPICS):
        assert f"`{name}`" in doc, name
    for name in NAMES:
        for param in PRIMITIVES[name].param_map:
            assert f"| `{param}` |" in doc, (name, param)
    blocks = re.findall(r"```yaml\n(.*?)```", doc, re.S)
    assert blocks
    for block in blocks:
        normalize_script(yaml.safe_load(block))
