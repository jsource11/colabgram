"""colabgram.tree: factor trees and choice trees + their Math templates — v0.5 T7."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from typer.testing import CliRunner

from colabgram import ScriptError, Video
from colabgram.cli import app
from colabgram.library import get_topic
from colabgram.primitives import PRIMITIVES, normalize_scene
from colabgram.mathtext import latex_available
from colabgram.script import normalize_script, serialize_script

runner = CliRunner()
NAMES = ("tree_factor", "tree_choice")
TOPICS = ("prime_factorization", "permutations_combinations", "introduction_to_variables")


# -- registration ----------------------------------------------------------------------
def test_tree_primitives_are_registered_and_listed():
    assert set(NAMES) <= set(PRIMITIVES)
    result = runner.invoke(app, ["primitives"])
    assert result.exit_code == 0
    for name in NAMES:
        assert f"\n{name} " in "\n" + result.output


# -- shorthand and defaults --------------------------------------------------------------
def test_tree_factor_shorthand_and_defaults():
    assert normalize_scene(0, {"tree_factor": 60}) == {
        "type": "tree_factor",
        "params": {"number": 60, "split": "balanced", "product": True, "caption": None},
    }


def test_tree_choice_shorthand_and_defaults():
    assert normalize_scene(0, {"tree_choice": ["A", "B", "C"]}) == {
        "type": "tree_choice",
        "params": {"items": ["A", "B", "C"], "pick": 2, "combine": False, "caption": None},
    }


def test_tree_accepts_bounds():
    assert normalize_scene(0, {"tree_factor": 4})["params"]["number"] == 4
    assert normalize_scene(0, {"tree_factor": 10000})["params"]["number"] == 10000
    assert normalize_scene(0, {"tree_factor": 256})["params"]["number"] == 256  # 8 factors
    params = normalize_scene(0, {"tree_choice": {"items": ["A", "B", "C", "D"], "pick": 2}})["params"]
    assert params["pick"] == 2  # 12 outcomes
    params = normalize_scene(0, {"tree_choice": {"items": ["ABCDEF", "x"], "pick": 1}})["params"]
    assert params["items"] == ["ABCDEF", "x"]
    params = normalize_scene(0, {"tree_choice": {"items": list("ABCDE"), "pick": 1}})["params"]
    assert params["pick"] == 1
    params = normalize_scene(0, {"tree_choice": {"items": list("ABC"), "pick": 3, "combine": True}})
    assert params["params"]["combine"] is True


# -- validation: every invalid parameter names the scene ---------------------------------------
NUMBER = "parameter 'number' must be an integer between 4 and 10000"
ITEMS = "parameter 'items' must be a list of 2 to 5 distinct labels of at most 6 characters"
PICK = "parameter 'pick' must be an integer between 1 and 3"
TF = "scene 1 (tree_factor): "
TC = "scene 1 (tree_choice): "


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ({"tree_factor": None}, TF + "missing required parameter 'number'"),
        ({"tree_factor": 3}, TF + NUMBER),
        ({"tree_factor": 10001}, TF + NUMBER),
        ({"tree_factor": 6.5}, TF + NUMBER),
        ({"tree_factor": True}, TF + NUMBER),
        ({"tree_factor": "60"}, TF + NUMBER),
        ({"tree_factor": 97}, TF + "97 is prime; a factor tree needs a composite number"),
        ({"tree_factor": 512}, TF + "512 has 9 prime factors; at most 8 fit in a factor tree"),
        ({"tree_factor": {"number": 60, "split": "random"}},
         TF + "parameter 'split' must be one of: balanced, smallest"),
        ({"tree_factor": {"number": 60, "product": "yes"}},
         TF + "parameter 'product' must be true or false"),
        ({"tree_factor": {"number": 60, "caption": ""}},
         TF + "parameter 'caption' must be a non-empty string"),
        ({"tree_factor": {"number": 60, "depth": 2}},
         TF + "unknown parameter 'depth'; valid: number, split, product, caption"),
        ({"tree_choice": None}, TC + "missing required parameter 'items'"),
        ({"tree_choice": ["A"]}, TC + ITEMS),
        ({"tree_choice": list("ABCDEF")}, TC + ITEMS),
        ({"tree_choice": ["A", "A"]}, TC + ITEMS),
        ({"tree_choice": ["A", "SEVENCH"]}, TC + ITEMS),
        ({"tree_choice": ["A", ""]}, TC + ITEMS),
        ({"tree_choice": ["A", 2]}, TC + ITEMS),
        ({"tree_choice": "ABC"}, TC + ITEMS),
        ({"tree_choice": {"items": ["A", "B"], "pick": 0}}, TC + PICK),
        ({"tree_choice": {"items": ["A", "B"], "pick": 4}}, TC + PICK),
        ({"tree_choice": {"items": ["A", "B"], "pick": 1.5}}, TC + PICK),
        ({"tree_choice": {"items": ["A", "B"], "pick": 3}},
         TC + "'pick' 3 is more than the 2 items"),
        ({"tree_choice": {"items": list("ABCD"), "pick": 3}},
         TC + "4 items taken 3 at a time give 24 outcomes; at most 12 fit in a choice tree"),
        ({"tree_choice": {"items": ["A", "B"], "pick": 1, "combine": True}},
         TC + "'combine' needs 'pick' of at least 2"),
        ({"tree_choice": {"items": ["A", "B"], "combine": 1}},
         TC + "parameter 'combine' must be true or false"),
        ({"tree_choice": {"items": ["A", "B"], "order": True}},
         TC + "unknown parameter 'order'; valid: items, pick, combine, caption"),
    ],
)
def test_invalid_tree_params(raw, message):
    with pytest.raises(ScriptError) as exc:
        normalize_scene(0, raw)
    assert str(exc.value) == message


def test_invalid_scene_index_in_script():
    with pytest.raises(ScriptError, match=r"^scene 2 \(tree_choice\): parameter 'items'"):
        normalize_script({"scenes": [{"tree_factor": 60}, {"tree_choice": ["A"]}]})


def test_clg_check_reports_tree_error(tmp_path):
    path = tmp_path / "bad.yaml"
    path.write_text("scenes:\n  - tree_factor: 13\n", encoding="utf-8")
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 1
    assert result.stdout == ""
    assert result.stderr == "error: scene 1 (tree_factor): 13 is prime; a factor tree needs a composite number\n"


def test_rejected_api_call_leaves_video_unchanged():
    v = Video()
    v.tree_factor(60)
    with pytest.raises(ScriptError, match=r"^scene 2 \(tree_choice\): 'pick' 3 is more than the 2 items$"):
        v.tree_choice(["A", "B"], pick=3)
    assert v.to_dict()["scenes"] == [{"tree_factor": {"number": 60}}]


# -- round trips -------------------------------------------------------------------------
SCRIPT = {
    "theme": "ink",
    "format": "vertical",
    "scenes": [
        {"tree_factor": {"number": 60}},
        {"tree_factor": {"number": 84, "split": "smallest", "product": False, "caption": "84"},
         "say": "Ochenta y cuatro."},
        {"tree_choice": {"items": ["A", "B", "C"]}},
        {"tree_choice": {"items": ["A", "B", "C", "D"], "pick": 1, "caption": "c"}},
        {"tree_choice": {"items": ["A", "B", "C"], "pick": 3, "combine": True}},
    ],
}


def test_round_trip_to_dict_from_dict_and_yaml(tmp_path):
    v = Video.from_dict(SCRIPT)
    assert v.to_dict() == SCRIPT
    assert Video.from_dict(v.to_dict()).to_dict() == SCRIPT
    path = tmp_path / "t.yaml"
    path.write_text(v.to_yaml(), encoding="utf-8")
    assert Video.from_yaml(path).to_dict() == SCRIPT


def test_generic_video_methods():
    v = Video()
    v.tree_factor(84, split="smallest")
    v.tree_choice(["A", "B", "C"], combine=True)
    assert v.to_dict()["scenes"] == [
        {"tree_factor": {"number": 84, "split": "smallest"}},
        {"tree_choice": {"items": ["A", "B", "C"], "combine": True}},
    ]


# -- manim-free helpers the renderer draws ---------------------------------------------------
def test_factor_tree_splits():
    from colabgram.tree.spec import factor_tree

    # nodes in reveal order: (value, parent index, depth)
    assert factor_tree(60, "balanced") == [
        (60, None, 0), (6, 0, 1), (10, 0, 1), (2, 1, 2), (3, 1, 2), (2, 2, 2), (5, 2, 2),
    ]
    assert factor_tree(60, "smallest") == [
        (60, None, 0), (2, 0, 1), (30, 0, 1), (2, 2, 2), (15, 2, 2), (3, 4, 3), (5, 4, 3),
    ]
    assert factor_tree(84, "balanced") == [
        (84, None, 0), (7, 0, 1), (12, 0, 1), (3, 2, 2), (4, 2, 2), (2, 4, 3), (2, 4, 3),
    ]


def test_tree_x_positions_center_parents_over_children():
    from colabgram.tree.spec import factor_tree, tree_x

    nodes = factor_tree(60, "balanced")
    assert tree_x(nodes) == [1.5, 0.5, 2.5, 0.0, 1.0, 2.0, 3.0]


def test_prime_powers_and_product_tex():
    from colabgram.tree.spec import prime_powers, product_terms

    assert prime_powers(60) == [(2, 2), (3, 1), (5, 1)]
    assert prime_powers(84) == [(2, 2), (3, 1), (7, 1)]
    assert product_terms(60) == ["{{2}}^{2}", "{{3}}", "{{5}}"]
    assert product_terms(26) == ["{{2}}", "{{13}}"]


def test_choice_outcomes_and_equations():
    from colabgram.tree.spec import choice_equations, choice_groups, choice_outcomes

    assert choice_outcomes(["A", "B", "C"], 2) == [
        ("A", "B"), ("A", "C"), ("B", "A"), ("B", "C"), ("C", "A"), ("C", "B"),
    ]
    assert choice_groups(["A", "B", "C"], 2) == [0, 1, 0, 2, 1, 2]
    assert choice_equations(3, 2) == ("3 \\times 2 = 6", "6 \\div 2! = 3")
    assert choice_equations(4, 1) == ("4", "4 \\div 1! = 4")
    assert choice_equations(3, 3) == ("3 \\times 2 \\times 1 = 6", "6 \\div 3! = 1")


# -- templates (S1, S4): reference content, Spanish narration on every scene -----------------------
@pytest.mark.parametrize("topic_id", TOPICS)
def test_template_is_narrated_math_and_checks(topic_id, tmp_path):
    topic = get_topic(topic_id)
    assert topic.category == "math"
    script = topic.script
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
    assert get_topic("prime_factorization").level == "middle"
    assert get_topic("permutations_combinations").level == "high_school"
    assert get_topic("introduction_to_variables").level == "middle"
    numbers = {p["number"] for p in _scenes("prime_factorization", "tree_factor")}
    assert {60, 84} <= numbers
    choices = _scenes("permutations_combinations", "tree_choice")
    assert any(p["items"] == ["A", "B", "C"] and p["pick"] == 2 and not p["combine"] for p in choices)
    assert any(p["items"] == ["A", "B", "C"] and p["pick"] == 2 and p["combine"] for p in choices)
    steps = [s for p in _scenes("introduction_to_variables", "morph") for s in p["steps"]]
    assert {"x + 2", "3 + 2", "7 + 2"} <= set(steps)


def test_template_equations_parse_with_mathtext():
    from matplotlib.mathtext import MathTextParser

    from colabgram.tree.spec import choice_equations, product_terms

    parser = MathTextParser("path")
    texts = []
    for topic_id in TOPICS:
        for scene in get_topic(topic_id).script["scenes"]:
            p = scene["params"]
            if scene["type"] == "equation":
                texts.append(p["tex"])
            elif scene["type"] == "morph" and p["mode"] == "math":
                texts.extend(p["steps"])
            elif scene["type"] == "tree_factor":
                texts.extend(product_terms(p["number"]))
            elif scene["type"] == "tree_choice":
                texts.extend(choice_equations(len(p["items"]), p["pick"]))
    assert texts
    for tex in texts:
        parser.parse(f"${tex}$")


# -- handlers: they import and build their choreography without rendering ------------------------
class _FakeScene:
    def __init__(self):
        self.mobjects = []
        self.renderer = SimpleNamespace(time=0.0)

    def add(self, *mobs):
        self.mobjects.extend(mobs)

    def remove(self, *mobs):
        self.mobjects = [m for m in self.mobjects if m not in mobs]

    def wait(self, *_args, **_kwargs):
        pass

    def replace(self, old, new):
        self.remove(old)
        self.add(new)

    def get_mobject_family_members(self):
        return [part for mob in self.mobjects for part in mob.get_family()]


def _fake_director(theme, frame_width, frame_height):
    """A Director whose play() finishes animations instantly (no frames, no video)."""
    from manim.animation.animation import prepare_animation

    from colabgram.director import Director
    from colabgram.themes import get_theme

    d = Director.__new__(Director)
    d.scene = _FakeScene()
    d.theme = get_theme(theme)
    d.pace = 1.0
    d.text_scale = 1.0  # Director.__init__ sets both (shorts changes them)
    d.title_drop = 0.0
    d.header_rule = d.footer_rule = None  # no brand frame
    d.brand_gap = 0.0
    d.title = None
    d.stage = None
    d.max_w = frame_width - 1.6
    d.max_h = frame_height - 2.9
    d.stage_center = [0.0, -0.55, 0.0]
    d.played = 0

    def play(*anims, run_time=None):
        for anim in anims:
            anim = prepare_animation(anim)
            anim._setup_scene(d.scene)
            anim.begin()
            anim.interpolate(1.0)
            anim.finish()
            anim.clean_up_from_scene(d.scene)
            d.played += 1

    d.play = play
    return d


CASES = [
    ("tree_factor", {"number": 60, "caption": "sesenta"}),
    ("tree_factor", {"number": 84, "split": "smallest", "product": False}),
    ("tree_factor", {"number": 256}),
    ("tree_factor", {"number": 2310}),  # 2 x 3 x 5 x 7 x 11: five distinct primes
    ("tree_choice", {"items": ["A", "B", "C"], "caption": "orden"}),
    ("tree_choice", {"items": ["A", "B", "C"], "combine": True}),
    ("tree_choice", {"items": ["A", "B", "C", "D"], "pick": 2, "combine": True}),
    ("tree_choice", {"items": ["rojo", "verde", "azul"], "pick": 3, "combine": True}),
    ("tree_choice", {"items": ["ABCDEF", "x"], "pick": 1}),
]
FRAMES = [("aurora", (8 * 16 / 9, 8.0)), ("ink", (8.0, 8 * 16 / 9)), ("candy", (8.0, 8.0))]


@pytest.mark.parametrize(("theme", "frame"), FRAMES)
@pytest.mark.parametrize(("kind", "raw"), CASES)
def test_handler_builds_and_fits_the_stage(kind, raw, theme, frame):
    from manim import tempconfig

    from colabgram.handlers import HANDLERS, load_extensions

    load_extensions()
    params = normalize_scene(0, {kind: raw})["params"]
    with tempconfig({"frame_width": frame[0], "frame_height": frame[1]}):
        d = _fake_director(theme, *frame)
        HANDLERS[kind](d, **params)
    assert d.played > 0
    assert d.stage is not None
    # auto layout: the stage stays inside the frame in every format
    assert d.stage.width <= frame[0] + 1e-6
    assert d.stage.height <= frame[1] + 1e-6


@pytest.mark.parametrize("topic_id", TOPICS[:2])
def test_template_tree_scenes_build(topic_id):
    from manim import tempconfig

    from colabgram.handlers import HANDLERS, load_extensions

    load_extensions()
    scenes = [s for s in get_topic(topic_id).script["scenes"] if s["type"] in NAMES]
    assert scenes
    with tempconfig({"frame_width": 8.0, "frame_height": 8 * 16 / 9}):  # vertical: the tightest
        for scene in scenes:
            d = _fake_director("aurora", 8.0, 8 * 16 / 9)
            HANDLERS[scene["type"]](d, **scene["params"])
            assert d.stage.width <= 8.0


# -- layout on a real title (T8b, L18): the stage keeps clear of the title and stays readable ----
TITLE = ("Permutaciones y combinaciones", "¿Importa el orden?")
TEMPLATE_CASES = [
    ("tree_factor", {"number": 84, "caption": "84 = 7 × 12, y 12 = 3 × 4"}),
    ("tree_factor", {"number": 60, "split": "smallest", "caption": "Otro camino, los mismos primos"}),
    ("tree_choice", {"items": ["A", "B", "C"],
                     "caption": "3 opciones para la primera, 2 para la segunda: 6 permutaciones"}),
    ("tree_choice", {"items": ["A", "B", "C"], "combine": True,
                     "caption": "AB y BA son la misma combinación: cada grupo aparece 2! veces"}),
]


def _titled(kind, raw, frame, theme="aurora"):
    """Run the real title primitive, then ``kind``, on the fake director."""
    from manim import tempconfig

    from colabgram.director import Director
    from colabgram.handlers import HANDLERS, load_extensions

    load_extensions()
    params = normalize_scene(0, {kind: raw})["params"]
    with tempconfig({"frame_width": frame[0], "frame_height": frame[1]}):
        d = _fake_director(theme, *frame)
        d.stage_bottom = -frame[1] / 2 + 0.9
        Director._title(d, *TITLE)
        HANDLERS[kind](d, **params)
    return d


def _size(d, mob):
    """Font size ``mob`` (a Text) shows at after the stage fit, from its first glyph."""
    return 100 * mob[0].height / d.text(mob.text[0], 100).height


@pytest.mark.parametrize("frame", [f for _, f in FRAMES], ids=["landscape", "vertical", "square"])
@pytest.mark.parametrize(("kind", "raw"), TEMPLATE_CASES)
def test_stage_card_stays_below_the_title_and_subtitle(kind, raw, frame):
    d = _titled(kind, raw, frame)
    assert d.stage.get_top()[1] <= d.title.get_bottom()[1] - 0.1


READABLE = 26  # font size floor at the 854x480 landscape draft (the subtitle is 24)


@pytest.mark.parametrize(("kind", "raw"), TEMPLATE_CASES)
def test_labels_and_caption_stay_readable_in_landscape(kind, raw):
    from manim import Text

    d = _titled(kind, raw, FRAMES[0][1])
    texts = [m for m in d.stage.get_family() if isinstance(m, Text)]
    assert any("\n" in t.text or len(t.text) > 10 for t in texts)  # the caption is measured
    for text in texts:
        assert _size(d, text) >= READABLE, text.text


@pytest.mark.skipif(latex_available(), reason="MathTex spaces '=' itself")
def test_product_equation_spaces_the_equals_sign_like_the_times_signs():
    from colabgram.tree.handlers import product_equation

    eq, found = product_equation(84, "#000000", "#ff0000")
    assert len(found) == 3
    lhs, first, times = eq[0], eq[1], eq[2]  # '84 =', '2^2', 'x'
    after_equals = first.get_left()[0] - lhs.get_right()[0]
    before_times = times.get_left()[0] - first.get_right()[0]
    assert after_equals >= before_times - 1e-6
    # the single-digit primes share baseline and size (the 7 is not smaller or lower)
    three, seven = found[1], found[2]
    assert abs(three.get_bottom()[1] - seven.get_bottom()[1]) < 0.05
    assert abs(three.height - seven.height) < 0.05 * three.height


def test_engine_doc_covers_primitives_and_its_example_validates():
    import re
    from pathlib import Path

    import yaml

    doc = (Path(__file__).resolve().parents[1] / "docs/engines/tree.md").read_text(encoding="utf-8")
    for name in (*NAMES, *TOPICS):
        assert f"`{name}`" in doc, name
    for name in NAMES:
        for param in PRIMITIVES[name].param_map:
            assert f"| `{param}` |" in doc, (name, param)
    blocks = re.findall(r"```yaml\n(.*?)```", doc, re.S)
    assert blocks
    for block in blocks:
        normalize_script(yaml.safe_load(block))


# =============================================================================================
# v0.5.1 T6: binary search trees, AVL rotations, B-tree nodes with a range scan, LSM-tree sketch
# =============================================================================================
import numpy as np  # noqa: E402

CS_NAMES = ("tree_bst", "tree_avl", "tree_btree", "tree_lsm")
CS_TOPICS = ("binary_trees", "b_trees_lsm")
CS_FRAMES = {"landscape": (8 * 16 / 9, 8.0), "vertical": (8.0, 8 * 16 / 9), "square": (8.0, 8.0)}


def test_cs_tree_primitives_are_registered_and_listed():
    assert set(CS_NAMES) <= set(PRIMITIVES)
    result = runner.invoke(app, ["primitives"])
    assert result.exit_code == 0
    for name in CS_NAMES:
        assert f"\n{name} " in "\n" + result.output


def test_cs_tree_shorthands_and_defaults():
    assert normalize_scene(0, {"tree_bst": [50, 30, 70]}) == {
        "type": "tree_bst", "params": {"values": [50, 30, 70], "search": None, "caption": None},
    }
    assert normalize_scene(0, {"tree_avl": [10, 20, 30]}) == {
        "type": "tree_avl", "params": {"values": [10, 20, 30], "caption": None},
    }
    assert normalize_scene(0, {"tree_btree": [30, 10, 20, 40]}) == {
        "type": "tree_btree",
        "params": {"keys": [10, 20, 30, 40], "order": 3, "scan": None, "caption": None},
    }
    assert normalize_scene(0, {"tree_lsm": [5, 3, 9]}) == {
        "type": "tree_lsm",
        "params": {"writes": [5, 3, 9], "memtable": 3, "read": None, "caption": None},
    }


def test_cs_tree_accepts_bounds():
    assert normalize_scene(0, {"tree_bst": {"values": [0, 99], "search": 0}})["params"]["search"] == 0
    assert len(normalize_scene(0, {"tree_avl": list(range(9))})["params"]["values"]) == 9
    p = normalize_scene(0, {"tree_btree": {"keys": list(range(16)), "order": 4, "scan": [3, 3]}})
    assert p["params"]["scan"] == [3, 3]
    p = normalize_scene(0, {"tree_lsm": {"writes": list(range(12)), "memtable": 4, "read": 99}})
    assert p["params"]["memtable"] == 4


VALUES = "parameter 'values' must be a list of 2 to 9 distinct integers between 0 and 99"
KEYS = "parameter 'keys' must be a list of 3 to 16 distinct integers between 0 and 99"
WRITES = "parameter 'writes' must be a list of 3 to 12 distinct integers between 0 and 99"
TB, TA, TBT, TL = (f"scene 1 ({n}): " for n in CS_NAMES)


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ({"tree_bst": None}, TB + "missing required parameter 'values'"),
        ({"tree_bst": [5]}, TB + VALUES),
        ({"tree_bst": list(range(10))}, TB + VALUES),
        ({"tree_bst": [5, 5]}, TB + VALUES),
        ({"tree_bst": [5, 100]}, TB + VALUES),
        ({"tree_bst": [5, 2.5]}, TB + VALUES),
        ({"tree_bst": [5, True]}, TB + VALUES),
        ({"tree_bst": {"values": [5, 6], "search": 100}},
         TB + "parameter 'search' must be an integer between 0 and 99"),
        ({"tree_bst": {"values": [5, 6], "search": "6"}},
         TB + "parameter 'search' must be an integer between 0 and 99"),
        ({"tree_bst": [1, 2, 3, 4, 5, 6]},
         TB + "the values build a tree 6 levels deep; at most 5 fit (insert a middle value first)"),
        ({"tree_bst": {"values": [5, 6], "speed": 1}},
         TB + "unknown parameter 'speed'; valid: values, search, caption"),
        ({"tree_avl": [1]}, TA + VALUES),
        ({"tree_avl": {"values": [1, 2], "caption": ""}},
         TA + "parameter 'caption' must be a non-empty string"),
        ({"tree_btree": [1, 2]}, TBT + KEYS),
        ({"tree_btree": list(range(17))}, TBT + KEYS),
        ({"tree_btree": {"keys": [1, 2, 3], "order": 1}},
         TBT + "parameter 'order' must be an integer between 2 and 4"),
        ({"tree_btree": {"keys": [1, 2, 3], "order": 5}},
         TBT + "parameter 'order' must be an integer between 2 and 4"),
        ({"tree_btree": {"keys": [1, 2, 3], "scan": [5, 2]}},
         TBT + "parameter 'scan' must be [low, high]: integers between 0 and 99 with low <= high"),
        ({"tree_btree": {"keys": [1, 2, 3], "scan": [5]}},
         TBT + "parameter 'scan' must be [low, high]: integers between 0 and 99 with low <= high"),
        ({"tree_btree": {"keys": list(range(12)), "order": 2}},
         TBT + "12 keys with order 2 need 6 leaves; at most 5 fit"),
        ({"tree_lsm": [1, 2]}, TL + WRITES),
        ({"tree_lsm": list(range(13))}, TL + WRITES),
        ({"tree_lsm": {"writes": [1, 2, 3], "memtable": 5}},
         TL + "parameter 'memtable' must be an integer between 2 and 4"),
        ({"tree_lsm": {"writes": [1, 2, 3], "read": -1}},
         TL + "parameter 'read' must be an integer between 0 and 99"),
        ({"tree_lsm": {"writes": [1, 2, 3], "memtable": 4}},
         TL + "'writes' has 3 keys; at least 4 fill the memtable once"),
    ],
)
def test_invalid_cs_tree_params(raw, message):
    with pytest.raises(ScriptError) as exc:
        normalize_scene(0, raw)
    assert str(exc.value) == message


def test_rejected_cs_tree_call_leaves_video_unchanged():
    v = Video()
    v.tree_bst([50, 30, 70], search=30)
    with pytest.raises(ScriptError, match=r"^scene 2 \(tree_btree\): parameter 'keys'"):
        v.tree_btree([1, 1, 2])
    assert v.to_dict()["scenes"] == [{"tree_bst": {"values": [50, 30, 70], "search": 30}}]


def test_cs_tree_round_trip():
    script = {
        "theme": "cyber",
        "scenes": [
            {"tree_bst": {"values": [50, 30, 70], "search": 45, "caption": "c"}},
            {"tree_avl": {"values": [10, 20, 30]}},
            {"tree_btree": {"keys": [5, 10, 15, 20], "order": 2, "scan": [6, 15]}},
            {"tree_lsm": {"writes": [5, 3, 9, 1], "memtable": 2, "read": 3}},
        ],
    }
    v = Video.from_dict(script)
    assert v.to_dict() == script
    assert Video.from_dict(v.to_dict()).to_dict() == script


# -- manim-free structures -------------------------------------------------------------------------
def test_bst_build_search_and_inserts():
    from colabgram.tree.spec import bst_build, bst_inserts, bst_search

    root, kids = bst_build([50, 30, 70, 20, 40, 60, 80])
    assert root == 50
    assert kids[50] == [30, 70] and kids[30] == [20, 40] and kids[20] == [None, None]
    assert bst_search(root, kids, 60) == [(50, ">"), (70, "<"), (60, "=")]
    assert bst_search(root, kids, 45) == [(50, "<"), (30, ">"), (40, ">")]
    assert bst_inserts([50, 30, 40]) == [
        (50, None, []), (30, 50, [(50, "<")]), (40, 30, [(50, "<"), (30, ">")]),
    ]


def test_bst_heights_and_balance_factors():
    from colabgram.tree.spec import bst_balances, bst_build, bst_depths, bst_heights

    root, kids = bst_build([10, 20, 30])
    assert bst_heights(root, kids) == {10: 3, 20: 2, 30: 1}
    assert bst_balances(root, kids) == {10: -2, 20: -1, 30: 0}
    assert bst_depths(root, kids) == {10: 0, 20: 1, 30: 2}


def test_avl_steps_rotate_left_right_and_double():
    from colabgram.tree.spec import avl_steps

    steps = avl_steps([10, 20, 30])
    assert [s["unbalanced"] for s in steps] == [None, None, 10]
    (direction, pivot, (root, kids)), = steps[2]["rotations"]
    assert (direction, pivot, root) == ("left", 10, 20)
    assert kids[20] == [10, 30]
    (direction, pivot, (root, _)), = avl_steps([30, 20, 10])[2]["rotations"]
    assert (direction, pivot, root) == ("right", 30, 20)
    rotations = avl_steps([30, 10, 20])[2]["rotations"]
    assert [(r[0], r[1]) for r in rotations] == [("left", 10), ("right", 30)]
    assert rotations[-1][2][0] == 20
    # deeper tree: the rotated subtree hangs from its old parent
    last = avl_steps([10, 20, 30, 40, 50])[-1]
    assert last["unbalanced"] == 30
    root, kids = last["rotations"][-1][2]
    assert root == 20 and kids[20] == [10, 40] and kids[40] == [30, 50]
    assert all(abs(b) <= 1 for b in __import__("colabgram.tree.spec", fromlist=["x"])
               .bst_balances(root, kids).values())


def test_btree_levels_and_range_scan():
    from colabgram.tree.spec import btree_levels, btree_scan

    keys = list(range(5, 61, 5))
    levels = btree_levels(keys, 3)
    assert levels == [
        [([20, 35, 50], [0, 1, 2, 3])],
        [([5, 10, 15], []), ([20, 25, 30], []), ([35, 40, 45], []), ([50, 55, 60], [])],
    ]
    path, hits, stop = btree_scan(levels, 15, 35)
    assert path == [0, 0]
    assert hits == [(0, 2), (1, 0), (1, 1), (1, 2), (2, 0)]
    assert stop == (2, 1)
    assert btree_scan(levels, 61, 70) == ([0, 3], [], None)
    small = btree_levels([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 2)  # 5 leaves, fan-out 3
    assert [len(level) for level in small] == [1, 2, 5]
    assert small[0] == [([7], [0, 1])]


def test_lsm_steps_flush_compact_and_read_path():
    from colabgram.tree.spec import lsm_read, lsm_steps

    events = lsm_steps([42, 7, 19, 3, 88, 51, 26], 3)
    kinds = [e[0] for e in events]
    assert kinds == ["put", "put", "put", "flush", "put", "put", "put", "flush", "compact", "put"]
    assert events[2][2] == ((7, 19, 42), (), ())
    assert events[3][2] == ((), ((7, 19, 42),), ())
    assert events[7][2] == ((), ((7, 19, 42), (3, 51, 88)), ())
    final = events[-1][2]
    assert final == ((26,), (), (3, 7, 19, 42, 51, 88))
    assert lsm_read(final, 19) == [("mem", 0, False), ("L1", 0, True)]
    assert lsm_read(final, 26) == [("mem", 0, True)]
    assert lsm_read(events[7][2], 3) == [("mem", 0, False), ("L0", 1, True)]
    assert lsm_read(final, 50) == [("mem", 0, False), ("L1", 0, False)]


# -- handlers: they build, fit every frame and keep labels readable and apart ------------------------
CS_CASES = [
    ("tree_bst", {"values": [50, 30, 70, 20, 40, 60, 80], "search": 60, "caption": "Buscar 60"}),
    ("tree_bst", {"values": [50, 30, 70, 20, 40], "search": 45}),
    ("tree_bst", {"values": [1, 2, 3, 4, 5]}),
    ("tree_avl", {"values": [10, 20, 30, 40, 50], "caption": "Rotación a la izquierda"}),
    ("tree_avl", {"values": [30, 10, 20, 5, 1, 7, 8, 9, 2]}),
    ("tree_btree", {"keys": list(range(5, 61, 5)), "scan": [15, 35], "caption": "Rango 15-35"}),
    ("tree_btree", {"keys": list(range(10)), "order": 2, "scan": [0, 99]}),
    ("tree_lsm", {"writes": [42, 7, 19, 3, 88, 51, 26], "read": 19, "caption": "Lectura de 19"}),
    ("tree_lsm", {"writes": list(range(12)), "memtable": 4, "read": 50}),
]


def _cs_run(kind, params, fmt, make, theme="aurora"):
    from manim import tempconfig

    from colabgram.handlers import HANDLERS

    w, h = CS_FRAMES[fmt]
    with tempconfig({"frame_width": w, "frame_height": h}):
        d = make({**normalize_script({"theme": theme, "scenes": [{"wait": 1}]}), "format": fmt})
        HANDLERS[kind](d, **params)
    return d


@pytest.mark.parametrize("theme", ["aurora", "cyber", "ink", "candy"])
@pytest.mark.parametrize("fmt", list(CS_FRAMES))
@pytest.mark.parametrize(("kind", "raw"), CS_CASES)
def test_cs_tree_handlers_fit_every_frame(kind, raw, fmt, theme, layout_director):
    params = normalize_scene(0, {kind: raw})["params"]
    d = _cs_run(kind, params, fmt, layout_director, theme)
    w, h = CS_FRAMES[fmt]
    s = d.stage
    assert s.get_left()[0] >= -w / 2 - 1e-6 and s.get_right()[0] <= w / 2 + 1e-6
    assert s.get_bottom()[1] >= -h / 2 - 1e-6 and s.get_top()[1] <= h / 2 + 1e-6


def _texts_of(stage):
    from manim import Text

    return [m for m in stage.get_family() if isinstance(m, Text) and m.get_fill_opacity() > 0.05]


def _bbox(m):
    return (m.get_left()[0], m.get_bottom()[1], m.get_right()[0], m.get_top()[1])


def _overlap(a, b):
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


def _named_parts(stage, name):
    return [m for m in stage.get_family() if getattr(m, "name", "") == name]


@pytest.mark.parametrize(("kind", "raw"), CS_CASES)
def test_cs_tree_text_readable_at_480p(kind, raw, layout_director):
    params = normalize_scene(0, {kind: raw})["params"]
    d = _cs_run(kind, params, "landscape", layout_director)
    texts = _texts_of(d.stage)
    assert texts
    assert not [(t.text, round(t.font_size, 1)) for t in texts if t.font_size < 23.9]
    if params["caption"]:
        cap = [t for t in texts if t.text.replace("\n", "") == "".join(params["caption"].split())]
        assert cap and cap[0].font_size >= 27.9


@pytest.mark.parametrize("fmt", ["landscape", "vertical"])
@pytest.mark.parametrize(("kind", "raw"), CS_CASES)
def test_cs_tree_labels_overlap_no_label_node_or_edge(kind, raw, fmt, layout_director):
    params = normalize_scene(0, {kind: raw})["params"]
    d = _cs_run(kind, params, fmt, layout_director)
    texts = _texts_of(d.stage)
    boxes = [_bbox(t) for t in texts]
    clashes = [(texts[i].text, texts[j].text) for i in range(len(texts))
               for j in range(i + 1, len(texts)) if _overlap(boxes[i], boxes[j])]
    assert not clashes
    nodes = _named_parts(d.stage, "tree_node")
    for t, box in zip(texts, boxes):
        for n in nodes:
            if t not in n.get_family():
                assert not _overlap(box, _bbox(n)), (t.text, "node")
    for e in _named_parts(d.stage, "tree_edge"):
        samples = [e.point_from_proportion(a) for a in np.linspace(0, 1, 60)]
        for t, box in zip(texts, boxes):
            assert not any(box[0] < p[0] < box[2] and box[1] < p[1] < box[3] for p in samples), \
                (t.text, "edge")


# -- live updates: nothing replaced stays drawn (v0.5.0 L22-L23) -------------------------------------
class _ProbeScene:
    """Every play is interpolated at alpha 0.5: the family the renderer captured at begin() may
    only hold parts still live on stage or animating (and is recorded for the edge count)."""

    def __init__(self):
        self.mobjects = []
        self.renderer = SimpleNamespace(time=0.0)
        self.camera = SimpleNamespace(background_color=None)
        self.ghosts = []
        self.mid = []  # drawn family at alpha 0.5 of every play
        self.texts = []  # visible Text containers at alpha 0.5 (a Text has no points itself)

    def add(self, *mobs):
        for m in mobs:
            if m in self.mobjects:
                self.mobjects.remove(m)
            self.mobjects.append(m)

    def remove(self, *mobs):
        self.mobjects = [m for m in self.mobjects if m not in mobs]

    def bring_to_front(self, *mobs):
        self.add(*mobs)

    def wait(self, *_a, **_k):
        pass

    def get_mobject_family_members(self):
        return [p for m in self.mobjects for p in m.get_family()]

    def play(self, *anims, run_time=None, **_):
        from manim import Text
        from manim.animation.animation import prepare_animation
        from manim.utils.family import extract_mobject_family_members as family

        prepared = [prepare_animation(a) for a in anims]
        for anim in prepared:
            anim._setup_scene(self)
            anim.begin()
            if anim.mobject not in self.get_mobject_family_members():
                self.add(anim.mobject)
        moving = family(self.mobjects)
        for anim in prepared:
            anim.interpolate(0.5)
        drawn = family(moving, only_those_with_points=True)
        live = {id(m) for m in family(self.mobjects + [a.mobject for a in prepared],
                                      only_those_with_points=True)}
        self.ghosts.extend(m for m in drawn if id(m) not in live)
        self.mid.append([m for m in drawn if m.get_stroke_opacity() > 0.05 or m.get_fill_opacity() > 0.05])
        self.texts.append([m for m in family(moving) if isinstance(m, Text)
                           and any(g.get_fill_opacity() > 0.05 for g in m.submobjects)])
        for anim in prepared:
            anim.interpolate(1.0)
            anim.finish()
            anim.clean_up_from_scene(self)


def _probe(kind, raw):
    from manim import tempconfig

    from colabgram.director import Director
    from colabgram.fonts import register_fonts
    from colabgram.handlers import HANDLERS

    register_fonts()
    params = normalize_scene(0, {kind: raw})["params"]
    w, h = CS_FRAMES["landscape"]
    with tempconfig({"frame_width": w, "frame_height": h}):
        probe = _ProbeScene()
        d = Director(probe, normalize_script({"theme": "aurora", "scenes": [{"wait": 1}]}))
        HANDLERS[kind](d, **params)
    return probe, d


@pytest.mark.parametrize(("kind", "raw"), CS_CASES)
def test_cs_tree_mid_animation_draws_only_live_parts(kind, raw):
    probe, _ = _probe(kind, raw)
    assert len(probe.mid) > 2
    assert not probe.ghosts


def test_avl_rotation_leaves_one_edge_per_child_on_screen():
    """After a rotation re-hooks the edges, every later frame shows exactly n - 1 edges."""
    from manim import Text

    probe, d = _probe("tree_avl", {"values": [10, 20, 30, 40, 50]})
    counts = []
    for drawn in probe.mid:
        nodes = {id(m) for m in drawn if getattr(m, "name", "") == "tree_ring"}  # drawn: leaves only
        edges = [m for m in drawn if getattr(m, "name", "") == "tree_edge"]
        counts.append((len(nodes), len(edges)))
    assert counts[-1] == (5, 4)
    assert all(e <= max(n - 1, 0) + 1 for n, e in counts)  # +1: an edge fading during a rotation
    final = [m for m in d.stage.get_family() if getattr(m, "name", "") == "tree_edge"]
    assert len(final) == 4
    tags = [t.text for t in d.stage.get_family() if isinstance(t, Text) and t.get_fill_opacity() > 0.05]
    assert sorted(tags).count("0") >= 3  # balance factors updated after the rotation, not stale


def test_bst_search_shows_one_comparison_at_a_time():
    from manim import Text

    probe, d = _probe("tree_bst", {"values": [50, 30, 70, 20, 40, 60, 80], "search": 60})
    assert any(probe.texts)
    for texts in probe.texts:
        shown = [m for m in texts if any(c in m.text for c in "<>=")]
        assert len(shown) <= 2  # the old one dissolving while the new one arrives
    shown = [t.text for t in d.stage.get_family() if isinstance(t, Text)
             and any(c in t.text for c in "<>=") and t.get_fill_opacity() > 0.05]
    assert shown == ["60=60"]  # Text.text drops spaces


# -- templates (S1, S2, S3): reference content, Spanish narration on every scene ----------------------------
CS_LEVELS = {"binary_trees": "software_engineer", "b_trees_lsm": "software_engineer"}


@pytest.mark.parametrize("topic_id", CS_TOPICS)
def test_cs_tree_template_is_narrated_and_checks(topic_id, tmp_path):
    topic = get_topic(topic_id)
    assert (topic.category, topic.level) == ("cs", CS_LEVELS[topic_id])
    assert topic.source.startswith("cs_")
    script = topic.script
    assert script["theme"] in ("aurora", "cyber")
    assert script["voice"]["engine"] == "edge"
    assert script["music"] is not None
    assert all(scene.get("say") for scene in script["scenes"])
    path = tmp_path / f"{topic_id}.yaml"
    assert runner.invoke(app, ["library", "new", topic_id, str(path)]).exit_code == 0
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 0, result.output


def test_cs_tree_templates_show_the_reference_content():
    from colabgram.tree.spec import avl_steps, bst_build, bst_search

    bst = _scenes("binary_trees", "tree_bst")
    assert any(p["search"] is not None for p in bst)
    p = next(p for p in bst if p["search"] is not None)
    root, kids = bst_build(p["values"])
    assert {">", "<"} <= {c for _, c in bst_search(root, kids, p["search"])}  # left and right turns
    avl = _scenes("binary_trees", "tree_avl")
    assert any(r[0] == "left" for p in avl for s in avl_steps(p["values"]) for r in s["rotations"])
    assert any(p["scan"] for p in _scenes("b_trees_lsm", "tree_btree"))
    lsm = _scenes("b_trees_lsm", "tree_lsm")
    assert any(p["read"] is not None for p in lsm)


def test_big_o_template_plots_six_classes_with_parseable_labels():
    from matplotlib.mathtext import MathTextParser

    topic = get_topic("big_o")
    assert (topic.category, topic.level, topic.source) == (
        "cs", "high_school", "cs_high_school_big_o_complexity_big_o_complexity")
    assert topic.script["theme"] in ("aurora", "cyber")
    plots = _scenes("big_o", "axes")
    assert any(len(p["curves"]) == 6 for p in plots)
    parser = MathTextParser("path")
    for scene in topic.script["scenes"]:
        p = scene["params"]
        for tex in p.get("labels", []) if scene["type"] == "axes" else \
                [p["tex"]] if scene["type"] == "equation" else []:
            parser.parse(f"${tex}$")


def _lab(hex_color):
    """CIE L*a*b* (D65) of a #rrggbb color."""
    c = np.array([int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    xyz = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]]) @ c
    f = np.cbrt(np.maximum(xyz / np.array([0.9505, 1.0, 1.089]), 0.008856))
    return np.array([116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])])


@pytest.mark.parametrize("theme", ["aurora", "cyber"])  # the two library themes
def test_big_o_curves_have_distinct_colors_that_follow_their_class(theme, layout_director):
    """Every complexity class gets its own clearly different color (no tint of another curve's
    color), and keeps that color from one plot to the next."""
    from manim import ManimColor, VMobject

    color_of: dict[str, str] = {}
    for p in _scenes("big_o", "axes"):
        d = _cs_run("axes", p, "landscape", layout_director, theme)
        curves = [ManimColor(m.get_stroke_color()).to_hex().lower() for m in d.stage.get_family()
                  if isinstance(m, VMobject) and m.get_stroke_width() == 4.0 and len(m.points) > 40]
        assert len(curves) == len(p["curves"])
        for label, color in zip(p["labels"], curves):
            assert color_of.setdefault(label, color) == color, (label, color_of[label], color)
    colors = list(color_of.values())
    assert len(colors) == 6
    near = [(a, b, round(float(np.linalg.norm(_lab(a) - _lab(b))), 1)) for i, a in enumerate(colors)
            for b in colors[i + 1:] if np.linalg.norm(_lab(a) - _lab(b)) < 38]
    assert not near


@pytest.mark.parametrize("fmt", list(CS_FRAMES))
def test_big_o_curve_labels_never_overlap(fmt, layout_director):
    """The six class names (flat curves crowd near the x axis) keep apart from each other."""
    from manim import VGroup

    for p in _scenes("big_o", "axes"):
        d = _cs_run("axes", p, fmt, layout_director, "cyber")
        names = [m for m in d.stage.submobjects if isinstance(m, VGroup) and m.submobjects
                 and all(type(g).__name__ == "VMobject" and g.get_stroke_width() == 0 for g in m.submobjects)]
        assert len(names) == len(p["labels"])
        boxes = [_bbox(m) for m in names]
        clashes = [(p["labels"][i], p["labels"][j]) for i in range(len(boxes)) for j in range(i + 1, len(boxes))
                   if not (boxes[i][2] <= boxes[j][0] or boxes[j][2] <= boxes[i][0]
                           or boxes[i][3] <= boxes[j][1] or boxes[j][3] <= boxes[i][1])]
        assert not clashes, (p["x_range"], clashes)


def _curve_names(stage):
    from manim import VGroup

    return [m for m in stage.submobjects if isinstance(m, VGroup) and m.submobjects
            and all(type(g).__name__ == "VMobject" and g.get_stroke_width() == 0 for g in m.submobjects)]


def _x_tick_band(stage):
    """(left, bottom, right, top) of the strip holding the x tick numbers, across the plot."""
    from manim import Text

    x_axis = stage[1][0]
    y = x_axis.get_center()[1]
    ticks = [t for t in stage[0].get_family() if isinstance(t, Text) and y - 0.15 < t.get_top()[1] < y - 0.05]
    assert ticks
    return (min(x_axis.get_left()[0], *[t.get_left()[0] for t in ticks]), min(t.get_bottom()[1] for t in ticks),
            max(x_axis.get_right()[0], *[t.get_right()[0] for t in ticks]), max(t.get_top()[1] for t in ticks))


@pytest.mark.parametrize("fmt", list(CS_FRAMES))
def test_big_o_curve_labels_stay_out_of_the_x_tick_numbers(fmt, layout_director):
    """L14: labels of flat curves (O(1), O(log n)) never sit on the x axis numbers."""
    for p in _scenes("big_o", "axes"):
        d = _cs_run("axes", p, fmt, layout_director, "cyber")
        names = _curve_names(d.stage)
        assert len(names) == len(p["labels"])
        band = _x_tick_band(d.stage)
        on_band = [label for label, m in zip(p["labels"], names) if _overlap(_bbox(m), band)]
        assert not on_band, (p["x_range"], on_band)


# names in the column, per plot: curves within one name height of the x tick numbers, plus
# those with no spot beside their curve free of the others (vertical O(log n) in plot 1) (L14, L16 c)
FLAT = {
    "landscape": [["O(1)", "O(\\log n)"], ["O(1)", "O(\\log n)", "O(n)"]],
    "vertical": [["O(1)", "O(\\log n)"], ["O(1)", "O(\\log n)"]],
    "square": [["O(1)", "O(\\log n)"], ["O(1)", "O(\\log n)", "O(n)"]],
}


@pytest.mark.parametrize("fmt", list(CS_FRAMES))
def test_big_o_flat_curve_names_stack_at_the_right_end(fmt, layout_director):
    """L14/L16 c: names of flat curves stand in a column above the x axis, first curve lowest, in
    their curve's color, on no other curve (2 points of slack), as far right as that allows: at
    the plot's right end unless curves cross it there (square), then slid left until free."""
    from manim import ManimColor, Text, VMobject

    for p, flat in zip(_scenes("big_o", "axes"), FLAT[fmt]):
        d = _cs_run("axes", p, fmt, layout_director, "cyber")
        names = dict(zip(p["labels"], _curve_names(d.stage)))
        curves = dict(zip(p["labels"], [m for m in d.stage.get_family() if isinstance(m, VMobject)
                                        and m.get_stroke_width() == 4.0 and len(m.points) > 40]))
        x_axis, y_axis = d.stage[1]
        stack = [names[label] for label in flat]
        right = stack[0].get_right()[0]
        assert all(abs(m.get_right()[0] - right) < 0.02 for m in stack), p["x_range"]
        assert stack[0].get_bottom()[1] > x_axis.get_center()[1]
        # every column spot further right (any height above the axis) lies on a curve or a scenery
        # label, with the clearance the layout keeps (0.05 from curve points, 0.06 from labels)
        width = max(m.get_right()[0] for m in stack) - min(m.get_left()[0] for m in stack)
        height = stack[-1].get_top()[1] - stack[0].get_bottom()[1]
        points = np.vstack([c.points for c in curves.values()])
        texts = [_bbox(m) for m in d.stage[0].get_family() if isinstance(m, Text)] + [_bbox(m) for m in d.stage[0][-2:]]
        for r in np.arange(right + 0.05, x_axis.get_right()[0] + 1e-6, 0.05):
            for b in np.arange(x_axis.get_center()[1] + 0.15, y_axis.get_top()[1] - height, 0.05):
                spot = (r - width, b, r, b + height)
                on_curve = np.any((points[:, 0] > spot[0] - 0.05) & (points[:, 0] < spot[2] + 0.05)
                                  & (points[:, 1] > spot[1] - 0.05) & (points[:, 1] < spot[3] + 0.05))
                padded = (spot[0] - 0.06, spot[1] - 0.06, spot[2] + 0.06, spot[3] + 0.06)
                assert on_curve or any(_overlap(padded, t) for t in texts), (p["x_range"], round(r, 2), round(b, 2))
        assert all(a.get_top()[1] <= b.get_bottom()[1] for a, b in zip(stack, stack[1:])), p["x_range"]
        for label in flat:
            m = names[label]
            colors = {ManimColor(g.get_fill_color()).to_hex() for g in m.family_members_with_points()}
            assert colors == {ManimColor(curves[label].get_stroke_color()).to_hex()}
            lo, hi = m.get_corner(np.array([-1, -1, 0])), m.get_corner(np.array([1, 1, 0]))
            on = {other: int(np.count_nonzero((c.points[:, 0] > lo[0]) & (c.points[:, 0] < hi[0])
                                              & (c.points[:, 1] > lo[1]) & (c.points[:, 1] < hi[1])))
                  for other, c in curves.items() if other != label}
            assert all(n <= 2 for n in on.values()), (p["x_range"], label, on)


@pytest.mark.parametrize("fmt", list(CS_FRAMES))
def test_big_o_no_curve_name_crosses_another_curve(fmt, layout_director):
    """L16 c: no big_o curve name, in the column or not, has another curve running through it."""
    from manim import VMobject
    for p in _scenes("big_o", "axes"):
        d = _cs_run("axes", p, fmt, layout_director, "cyber")
        names = _curve_names(d.stage)
        curves = [m for m in d.stage.get_family() if isinstance(m, VMobject)
                  and m.get_stroke_width() == 4.0 and len(m.points) > 40]
        for i, n in enumerate(names):
            lo, hi = n.get_corner(np.array([-1, -1, 0])), n.get_corner(np.array([1, 1, 0]))
            for j, c in enumerate(curves):
                if j == i:
                    continue
                inside = c.points[(c.points[:, 0] > lo[0]) & (c.points[:, 0] < hi[0])
                                  & (c.points[:, 1] > lo[1]) & (c.points[:, 1] < hi[1])]
                assert len(inside) == 0 or np.ptp(inside[:, 0]) < 0.1 * n.width, (fmt, p["x_range"], i, j)


# centers of y = 2^x, y = x and y = log_2 x before L14 (labels clear of the tick band stay put)
LOG_LABELS = {
    "landscape": [(-1.927, -0.409), (3.742, 2.444), (4.157, -0.14)],
    "vertical": [(1.189, 2.457), (2.196, 3.193), (1.609, -0.842)],
    "square": [(-1.927, -0.409), (1.71, 2.707), (0.394, -2.046)],
}


@pytest.mark.parametrize("fmt", list(CS_FRAMES))
def test_math_axes_curve_labels_off_the_tick_band_keep_their_place(fmt, layout_director):
    (scene,) = [s for s in get_topic("logarithms").script["scenes"] if s["type"] == "axes"]
    d = _cs_run("axes", scene["params"], fmt, layout_director)
    centers = [tuple(m.get_center()[:2]) for m in _curve_names(d.stage)]
    assert np.allclose(centers, LOG_LABELS[fmt], atol=2e-3), centers


# curve-name centers before eda5efb of a plot whose x axis shows no numbers (L16 a); h(x)
# lies over the middle of the frame, where a zero-sized "band" used to push it away
BARE_AXIS_LABELS = {
    "landscape": [(3.105, 2.392), (3.329, -2.107), (-0.433, 0.057)],
    "vertical": [(1.932, 5.363), (2.056, -5.781), (-0.232, 0.471)],
    "square": [(1.93, 2.414), (2.056, -2.857), (-0.232, 0.125)],
}


@pytest.mark.parametrize("fmt", list(CS_FRAMES))
def test_axes_without_x_tick_numbers_place_curve_names_as_before(fmt, layout_director, monkeypatch):
    from manim import Text

    import colabgram.axes.handlers as axes_handlers

    frame = axes_handlers._frame

    def bare(d, plane, grid=True, names=True, **axis_names):  # the same frame without its x axis numbers
        scenery, lines = frame(d, plane, grid, names, **axis_names)
        y = plane.p(plane.ax, plane.ay)[1]
        for t in [m for m in scenery.get_family() if isinstance(m, Text) and y - 0.15 < m.get_top()[1] < y - 0.05]:
            for group in scenery.get_family():
                if t in group.submobjects:
                    group.remove(t)
        return scenery, lines

    monkeypatch.setattr(axes_handlers, "_frame", bare)
    params = normalize_scene(0, {"axes": {"curves": ["x**2", "-x", "x"], "labels": ["f(x)", "g(x)", "h(x)"],
                                           "x_range": [-3, 2.6], "y_range": [-1, 0.8]}})["params"]
    d = _cs_run("axes", params, fmt, layout_director)
    centers = [tuple(m.get_center()[:2]) for m in _curve_names(d.stage)]
    assert np.allclose(centers, BARE_AXIS_LABELS[fmt], atol=2e-3), centers


def test_first_three_curves_keep_the_theme_colors(layout_director):
    from manim import ManimColor, VMobject

    from colabgram.themes import THEMES

    d = _cs_run("axes", normalize_scene(0, {"axes": {"curves": ["x", "x**2", "2**x"]}})["params"],
                "landscape", layout_director)
    curves = [ManimColor(m.get_stroke_color()).to_hex().lower() for m in d.stage.get_family()
              if isinstance(m, VMobject) and m.get_stroke_width() == 4.0 and len(m.points) > 40]
    theme = THEMES["aurora"]
    assert curves == [theme.primary, theme.secondary, theme.accent]


# harmonics 4-6 of fourier_series before caa6610 (L16 d: big_o's distinct colors stay in axes)
FOURIER_COLORS = {"aurora": ["#4bc1cd", "#bc98c4", "#c7c44a"], "cyber": ["#3fe7c1", "#fcb216", "#bf396c"]}


@pytest.mark.parametrize("theme", list(FOURIER_COLORS))
def test_fourier_series_harmonics_keep_their_colors(theme, layout_director):
    from manim import ManimColor, VMobject

    (p,) = [s["params"] for s in get_topic("fourier_series").script["scenes"] if s["type"] == "axes_series"]
    d = _cs_run("axes_series", p, "landscape", layout_director, theme)
    formula = d.stage[3]  # scenery, axes, target, formula: the newest three terms in their colors
    terms = [{ManimColor(m.get_fill_color()).to_hex().lower() for m in t.family_members_with_points()}
             for t in formula[-3:]]
    assert terms == [{c} for c in FOURIER_COLORS[theme]]
    (total,) = [m for m in d.stage.get_family() if isinstance(m, VMobject) and m.get_stroke_width() == 4.0
                and len(m.points) > 40]
    assert ManimColor(total.get_stroke_color()).to_hex().lower() == FOURIER_COLORS[theme][-1]


def test_cs_tree_template_equations_parse_with_mathtext():
    from matplotlib.mathtext import MathTextParser

    parser = MathTextParser("path")
    texts = [s["params"]["tex"] for t in CS_TOPICS for s in get_topic(t).script["scenes"]
             if s["type"] == "equation"]
    for tex in texts:
        parser.parse(f"${tex}$")


def test_cs_tree_doc_covers_new_primitives_and_templates():
    from pathlib import Path

    doc = (Path(__file__).resolve().parents[1] / "docs/engines/tree.md").read_text(encoding="utf-8")
    for name in (*CS_NAMES, *CS_TOPICS):
        assert f"`{name}`" in doc, name
    for name in CS_NAMES:
        for param in PRIMITIVES[name].param_map:
            assert f"| `{param}` |" in doc, (name, param)


CS_TEMPLATE_SCENES = [
    (s["type"], s["params"]) for t in CS_TOPICS for s in get_topic(t).script["scenes"] if s["type"] in CS_NAMES
]


@pytest.mark.parametrize("fmt", list(CS_FRAMES))
@pytest.mark.parametrize(("kind", "params"), CS_TEMPLATE_SCENES)
def test_cs_template_tree_scenes_fit_and_stay_readable(kind, params, fmt, layout_director):
    """The shipped captions (longer than the cases above) keep labels 24+ and captions 28+."""
    d = _cs_run(kind, params, fmt, layout_director, "cyber")
    w, h = CS_FRAMES[fmt]
    s = d.stage
    assert s.get_left()[0] >= -w / 2 - 1e-6 and s.get_right()[0] <= w / 2 + 1e-6
    assert s.get_bottom()[1] >= -h / 2 - 1e-6 and s.get_top()[1] <= h / 2 + 1e-6
    if fmt == "landscape":
        texts = _texts_of(s)
        assert not [(t.text, round(t.font_size, 1)) for t in texts if t.font_size < 23.9]
        cap = [t for t in texts if t.text.replace("\n", "") == "".join(params["caption"].split())]
        assert cap and cap[0].font_size >= 27.9
