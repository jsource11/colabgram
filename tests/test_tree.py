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


# -- templates (S1, S4): AnimG content, Spanish narration on every scene -----------------------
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


def test_templates_show_the_animg_worked_examples():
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
