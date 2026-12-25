"""colabgram.numberline: number-line engine (hops, marks, mirror, dot groups, chain) — v0.5 T2."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from typer.testing import CliRunner

from colabgram import ScriptError, Video
from colabgram.cli import app
from colabgram.library import get_topic
from colabgram.primitives import PRIMITIVES, normalize_scene
from colabgram.script import normalize_script, serialize_script

runner = CliRunner()
NAMES = ("numberline", "numberline_dots", "numberline_chain")
TOPICS = ("addition_subtraction", "negative_numbers", "counting_with_dots", "chain_rule")


# -- registration ----------------------------------------------------------------------
def test_numberline_primitives_are_registered_and_listed():
    assert set(NAMES) <= set(PRIMITIVES)
    result = runner.invoke(app, ["primitives"])
    assert result.exit_code == 0
    for name in NAMES:
        assert f"\n{name} " in "\n" + result.output


# -- shorthand and defaults --------------------------------------------------------------
def test_numberline_shorthand_and_defaults():
    assert normalize_scene(0, {"numberline": [0, 20]}) == {
        "type": "numberline",
        "params": {
            "range": [0, 20], "start": None, "hops": [], "marks": [], "mirror": [],
            "equation": True, "caption": None,
        },
    }


def test_numberline_dots_shorthand_and_defaults():
    assert normalize_scene(0, {"numberline_dots": [3, 2]}) == {
        "type": "numberline_dots",
        "params": {"groups": [3, 2], "caption": None},
    }


def test_numberline_chain_shorthand_and_defaults():
    assert normalize_scene(0, {"numberline_chain": ["x**2", "sin(x)"]}) == {
        "type": "numberline_chain",
        "params": {
            "functions": ["x**2", "sin(x)"], "x": 1.0, "dx": 0.1, "labels": [], "caption": None,
        },
    }


def test_numberline_accepts_bounds():
    params = normalize_scene(0, {"numberline": {
        "range": [-20, 20], "start": -20, "hops": [40], "marks": [20, -20], "mirror": [20],
    }})["params"]
    assert params["hops"] == [40] and params["mirror"] == [20]
    assert normalize_scene(0, {"numberline": [-1000, -960]})["params"]["range"] == [-1000, -960]
    assert normalize_scene(0, {"numberline_dots": [10, 10]})["params"]["groups"] == [10, 10]
    assert normalize_scene(0, {"numberline_dots": [1] * 6})["params"]["groups"] == [1] * 6
    chain = normalize_scene(0, {"numberline_chain": {
        "functions": ["x+1", "2*x", "x/100"], "x": -1000, "dx": 0.001,
        "labels": ["a", "b", "c", "d"],
    }})["params"]
    assert (chain["x"], chain["dx"]) == (-1000.0, 0.001)


# -- validation: every invalid parameter names the scene ---------------------------------------
RANGE = "parameter 'range' must be [min, max] integers with min < max, at most 40 apart, within ±1000"
INT = "must be an integer between -1000 and 1000"
HOPS = "parameter 'hops' must be a list of at most 12 non-zero integers between -40 and 40"
MARKS = "parameter 'marks' must be a list of at most 12 integers between -1000 and 1000"
MIRROR = "parameter 'mirror' must be a list of at most 6 integers between 1 and 1000"
GROUPS = "parameter 'groups' must be a list of 1 to 6 integers, each between 1 and 10"
FUNCS = "parameter 'functions' must be a list of 1 to 3 expressions in x"
NL = "scene 1 (numberline): "
ND = "scene 1 (numberline_dots): "
NC = "scene 1 (numberline_chain): "


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ({"numberline": None}, NL + "missing required parameter 'range'"),
        ({"numberline": [5, 5]}, NL + RANGE),
        ({"numberline": [5, 1]}, NL + RANGE),
        ({"numberline": [0, 41]}, NL + RANGE),
        ({"numberline": [-1001, -990]}, NL + RANGE),
        ({"numberline": [0, 2.5]}, NL + RANGE),
        ({"numberline": [0, True]}, NL + RANGE),
        ({"numberline": [0]}, NL + RANGE),
        ({"numberline": "0-20"}, NL + RANGE),
        ({"numberline": {"range": [0, 10], "start": 1.5}}, NL + "parameter 'start' " + INT),
        ({"numberline": {"range": [0, 10], "start": "3"}}, NL + "parameter 'start' " + INT),
        ({"numberline": {"range": [0, 10], "start": 2, "hops": [0]}}, NL + HOPS),
        ({"numberline": {"range": [0, 10], "start": 2, "hops": [41]}}, NL + HOPS),
        ({"numberline": {"range": [0, 10], "start": 2, "hops": [1] * 13}}, NL + HOPS),
        ({"numberline": {"range": [0, 10], "start": 2, "hops": 3}}, NL + HOPS),
        ({"numberline": {"range": [0, 10], "marks": [1.5]}}, NL + MARKS),
        ({"numberline": {"range": [0, 10], "marks": list(range(13))}}, NL + MARKS),
        ({"numberline": {"range": [-5, 5], "mirror": [0]}}, NL + MIRROR),
        ({"numberline": {"range": [-5, 5], "mirror": [1] * 7}}, NL + MIRROR),
        ({"numberline": {"range": [0, 10], "equation": "yes"}},
         NL + "parameter 'equation' must be true or false"),
        ({"numberline": {"range": [0, 10], "caption": ""}},
         NL + "parameter 'caption' must be a non-empty string"),
        ({"numberline": {"range": [0, 10], "hops": [1]}}, NL + "'hops' needs a 'start'"),
        ({"numberline": {"range": [0, 10], "start": 11}},
         NL + "'start' 11 is outside 'range' [0, 10]"),
        ({"numberline": {"range": [0, 20], "start": 5, "hops": [10, 10]}},
         NL + "hop 2 lands on 25, outside 'range' [0, 20]"),
        ({"numberline": {"range": [0, 20], "marks": [3, -1]}},
         NL + "mark -1 is outside 'range' [0, 20]"),
        ({"numberline": {"range": [0, 10], "mirror": [3]}},
         NL + "mirror 3 needs -3 and 3 inside 'range' [0, 10]"),
        ({"numberline": {"range": [0, 10], "jump": 2}},
         NL + "unknown parameter 'jump'; valid: range, start, hops, marks, mirror, equation, caption"),
        ({"numberline_dots": None}, ND + "missing required parameter 'groups'"),
        ({"numberline_dots": []}, ND + GROUPS),
        ({"numberline_dots": [0]}, ND + GROUPS),
        ({"numberline_dots": [11]}, ND + GROUPS),
        ({"numberline_dots": [1] * 7}, ND + GROUPS),
        ({"numberline_dots": [2, 1.5]}, ND + GROUPS),
        ({"numberline_dots": [8, 8, 8]}, ND + "the groups add up to 24; at most 20 dots fit on the line"),
        ({"numberline_dots": {"groups": [2], "caption": 3}},
         ND + "parameter 'caption' must be a non-empty string"),
        ({"numberline_chain": None}, NC + "missing required parameter 'functions'"),
        ({"numberline_chain": []}, NC + FUNCS),
        ({"numberline_chain": ["x", "x", "x", "x"]}, NC + FUNCS),
        ({"numberline_chain": [""]}, NC + FUNCS),
        ({"numberline_chain": "x**2"}, NC + FUNCS),
        ({"numberline_chain": ["x**2", "y+1"]},
         NC + "parameter 'functions' item 2: unsupported element 'y'; use x, numbers, + - * / ** %, "
              "and: abs, acos, asin, atan, ceil, cos, cosh, e, exp, floor, log, log10, log2, pi, "
              "sin, sinh, sqrt, tan, tanh, tau"),
        ({"numberline_chain": {"functions": ["x"], "x": 1001}},
         NC + "parameter 'x' must be a number between -1000 and 1000"),
        ({"numberline_chain": {"functions": ["x"], "x": "1"}},
         NC + "parameter 'x' must be a number between -1000 and 1000"),
        ({"numberline_chain": {"functions": ["x"], "dx": 0}},
         NC + "parameter 'dx' must be a number between 0.001 and 1"),
        ({"numberline_chain": {"functions": ["x"], "dx": 2}},
         NC + "parameter 'dx' must be a number between 0.001 and 1"),
        ({"numberline_chain": {"functions": ["x", "x"], "labels": ["a", "b"]}},
         NC + "'labels' has 2 names but the chain has 3 lines"),
        ({"numberline_chain": {"functions": ["x - 2", "sqrt(x)"], "x": 1}},
         NC + "'sqrt(x)' is undefined at -1 (line 3)"),
        ({"numberline_chain": {"functions": ["log(x)"], "x": 0}},
         NC + "'log(x)' is undefined at 0 (line 2)"),
        ({"numberline_chain": {"functions": ["exp(x)"], "x": 20}},
         NC + "'exp(x)' gives a value beyond ±1e+06 at 20 (line 2)"),
        ({"numberline_chain": {"functions": ["x"], "speed": 1}},
         NC + "unknown parameter 'speed'; valid: functions, x, dx, labels, caption"),
    ],
)
def test_invalid_numberline_params(raw, message):
    with pytest.raises(ScriptError) as exc:
        normalize_scene(0, raw)
    assert str(exc.value) == message


def test_invalid_scene_index_in_script():
    with pytest.raises(ScriptError, match=r"^scene 2 \(numberline_dots\): parameter 'groups'"):
        normalize_script({"scenes": [{"numberline": [0, 10]}, {"numberline_dots": [0]}]})


def test_clg_check_reports_numberline_error(tmp_path):
    path = tmp_path / "bad.yaml"
    path.write_text("scenes:\n  - numberline: {range: [0, 10], start: 12}\n", encoding="utf-8")
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 1
    assert result.stderr == "error: scene 1 (numberline): 'start' 12 is outside 'range' [0, 10]\n"


def test_rejected_api_call_leaves_video_unchanged():
    v = Video()
    v.numberline([0, 20], start=5, hops=[1, 1, 1])
    with pytest.raises(ScriptError, match=r"^scene 2 \(numberline\): hop 1 lands on 21"):
        v.numberline([0, 20], start=20, hops=[1])
    assert v.to_dict()["scenes"] == [{"numberline": {"range": [0, 20], "start": 5, "hops": [1, 1, 1]}}]


# -- round trips -------------------------------------------------------------------------
SCRIPT = {
    "theme": "candy",
    "format": "vertical",
    "scenes": [
        {"numberline": {"range": [0, 20]}},
        {"numberline": {"range": [0, 20], "start": 8, "hops": [-1, -1, -1], "equation": False,
                        "caption": "8 - 3"}},
        {"numberline": {"range": [-10, 10], "marks": [0], "mirror": [3, 7]}, "say": "Espejo."},
        {"numberline_dots": {"groups": [3, 2, 4], "caption": "nueve"}},
        {"numberline_chain": {"functions": ["x**2", "sin(x)"]}},
        {"numberline_chain": {"functions": ["x**2"], "x": 2.0, "dx": 0.01,
                              "labels": ["x", "x²"], "caption": "c"}},
    ],
}


def test_round_trip_to_dict_from_dict_and_yaml(tmp_path):
    v = Video.from_dict(SCRIPT)
    assert v.to_dict() == SCRIPT
    assert Video.from_dict(v.to_dict()).to_dict() == SCRIPT
    path = tmp_path / "n.yaml"
    path.write_text(v.to_yaml(), encoding="utf-8")
    assert Video.from_yaml(path).to_dict() == SCRIPT


def test_generic_video_methods():
    v = Video()
    v.numberline([-10, 10], mirror=[3])
    v.numberline_dots([5, 5])
    v.numberline_chain(["x**2", "sin(x)"], dx=0.3)
    assert v.to_dict()["scenes"] == [
        {"numberline": {"range": [-10, 10], "mirror": [3]}},
        {"numberline_dots": {"groups": [5, 5]}},
        {"numberline_chain": {"functions": ["x**2", "sin(x)"], "dx": 0.3}},
    ]


# -- manim-free helpers the renderer draws ---------------------------------------------------
def test_hop_equation():
    from colabgram.numberline.spec import hop_equation

    assert hop_equation(5, 3) == "5 + 3 = 8"
    assert hop_equation(8, -3) == "8 - 3 = 5"
    assert hop_equation(-3, 5) == "-3 + 5 = 2"
    assert hop_equation(2, -6) == "2 - 6 = -4"
    assert hop_equation(-2, -3) == "-2 - 3 = -5"


def test_sum_equation():
    from colabgram.numberline.spec import sum_equation

    assert sum_equation([3]) == "3"
    assert sum_equation([3, 2]) == "3 + 2 = 5"
    assert sum_equation([3, 2, 4]) == "3 + 2 + 4 = 9"


def test_chain_values_and_labels():
    from colabgram.numberline.spec import chain_labels, chain_values

    values = chain_values(["x**2", "3*x"], 1.0, 0.5)
    assert values == [(1.0, 1.5), (1.0, 2.25), (3.0, 6.75)]
    assert chain_labels(1) == ["x", "f(x)"]
    assert chain_labels(2) == ["x", "g(x)", "f(g(x))"]
    assert chain_labels(3) == ["x", "h(x)", "g(h(x))", "f(g(h(x)))"]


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
    add = _scenes("addition_subtraction", "numberline")
    assert any(p["start"] == 5 and p["hops"] == [1, 1, 1] and p["range"] == [0, 20] for p in add)
    assert any(p["start"] == 8 and p["hops"] == [-1, -1, -1] and p["range"] == [0, 20] for p in add)
    neg = _scenes("negative_numbers", "numberline")
    assert all(p["range"] == [-10, 10] for p in neg)
    assert any(p["mirror"] for p in neg)
    assert any(p["hops"] and min(p["hops"]) > 0 for p in neg)
    assert any(p["hops"] and max(p["hops"]) < 0 for p in neg)
    dots = _scenes("counting_with_dots", "numberline_dots")
    assert dots and max(sum(p["groups"]) for p in dots) == 10
    chain = _scenes("chain_rule", "numberline_chain")
    assert chain and all(len(p["functions"]) == 2 for p in chain)


def test_template_equations_parse_with_mathtext():
    from matplotlib.mathtext import MathTextParser

    parser = MathTextParser("path")
    for topic_id in TOPICS:
        for scene in get_topic(topic_id).script["scenes"]:
            texts = []
            if scene["type"] == "equation":
                texts = [scene["params"]["tex"]]
            elif scene["type"] == "morph" and scene["params"]["mode"] == "math":
                texts = scene["params"]["steps"]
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
    ("numberline", {"range": [0, 20], "start": 5, "hops": [1, 1, 1], "caption": "5 + 3"}),
    ("numberline", {"range": [-10, 10], "start": 2, "hops": [-6], "marks": [0, -4], "mirror": [3, 7]}),
    ("numberline", {"range": [-20, 20], "start": 0, "hops": [-20, 40], "equation": False}),
    ("numberline_dots", {"groups": [3, 2, 4], "caption": "nueve"}),
    ("numberline_dots", {"groups": [10, 10]}),
    ("numberline_chain", {"functions": ["x**2", "sin(x)"], "x": 1, "dx": 0.3, "caption": "c"}),
    ("numberline_chain", {"functions": ["x - 1"], "x": 1, "dx": 0.01, "labels": ["a", "b"]}),
]


@pytest.mark.parametrize(("theme", "frame"), [("aurora", (8 * 16 / 9, 8.0)), ("ink", (8.0, 8 * 16 / 9)),
                                              ("candy", (8.0, 8.0))])
@pytest.mark.parametrize(("kind", "raw"), CASES)
def test_handler_builds_and_fits_the_stage(kind, raw, theme, frame, tmp_path):
    from manim import tempconfig

    from colabgram.handlers import HANDLERS, load_extensions

    load_extensions()
    params = normalize_scene(0, {kind: raw})["params"]
    with tempconfig({"frame_width": frame[0], "frame_height": frame[1], "media_dir": str(tmp_path)}):
        d = _fake_director(theme, *frame)
        HANDLERS[kind](d, **params)
    assert d.played > 0
    assert d.stage is not None
    # auto layout: the stage stays inside the frame in every format
    assert d.stage.width <= frame[0] + 1e-6
    assert d.stage.height <= frame[1] + 1e-6


@pytest.mark.parametrize("topic_id", TOPICS)
def test_template_numberline_scenes_build(topic_id, tmp_path):
    from manim import tempconfig

    from colabgram.handlers import HANDLERS, load_extensions

    load_extensions()
    scenes = [s for s in get_topic(topic_id).script["scenes"] if s["type"] in NAMES]
    assert scenes
    vertical = {"frame_width": 8.0, "frame_height": 8 * 16 / 9, "media_dir": str(tmp_path)}
    with tempconfig(vertical):  # the tightest format
        for scene in scenes:
            d = _fake_director("aurora", 8.0, 8 * 16 / 9)
            HANDLERS[scene["type"]](d, **scene["params"])
            assert d.stage.width <= 8.0


# -- layout on a real title (T8b, L18): the stage keeps clear of the title and stays readable ----
TITLE = ("La regla de la cadena", "Cómo se propaga un cambio")
FRAMES = {"landscape": (8 * 16 / 9, 8.0), "vertical": (8.0, 8 * 16 / 9), "square": (8.0, 8.0)}
CHAIN = ("numberline_chain", {"functions": ["x**2", "sin(x)"], "dx": 0.01,
                              "caption": "Con Δx pequeño, cada factor es una derivada: 2 y cos(1)"})
TEMPLATE_CASES = [
    CHAIN,
    ("numberline_chain", {"functions": ["x**2", "sin(x)"], "dx": 0.3,
                          "caption": "Un cambio Δx se estira con g y luego con f"}),
    ("numberline_dots", {"groups": [5, 5], "caption": "Dos grupos de cinco hacen diez"}),
    ("numberline", {"range": [-10, 10], "start": 2, "hops": [-6], "mirror": [3, 7]}),
]


def _titled(kind, raw, frame, tmp_path, theme="aurora"):
    """Run the real title primitive, then ``kind``, on the fake director."""
    from manim import tempconfig

    from colabgram.director import Director
    from colabgram.handlers import HANDLERS, load_extensions

    load_extensions()
    params = normalize_scene(0, {kind: raw})["params"]
    with tempconfig({"frame_width": frame[0], "frame_height": frame[1], "media_dir": str(tmp_path)}):
        d = _fake_director(theme, *frame)
        d.stage_bottom = -frame[1] / 2 + 0.9
        Director._title(d, *TITLE)
        HANDLERS[kind](d, **params)
    return d


@pytest.mark.parametrize("frame", FRAMES.values(), ids=FRAMES.keys())
@pytest.mark.parametrize(("kind", "raw"), TEMPLATE_CASES)
def test_stage_card_stays_below_the_title_and_subtitle(kind, raw, frame, tmp_path):
    d = _titled(kind, raw, frame, tmp_path)
    assert d.stage.get_top()[1] <= d.title.get_bottom()[1] - 0.1


READABLE = 26  # font size floor at the 854x480 landscape draft (the subtitle is 24)


@pytest.mark.parametrize(("kind", "raw"), TEMPLATE_CASES[:3])
def test_ticks_factors_and_caption_stay_readable_in_landscape(kind, raw, tmp_path):
    from manim import Text

    d = _titled(kind, raw, FRAMES["landscape"], tmp_path)
    texts = [m for m in d.stage.get_family() if isinstance(m, Text)]
    assert any(t.text.startswith("×") for t in texts) or kind != "numberline_chain"
    for text in texts:
        size = 100 * text[0].height / d.text(text.text[0], 100).height  # first glyph
        assert size >= READABLE, text.text


@pytest.mark.parametrize("frame", FRAMES.values(), ids=FRAMES.keys())
def test_chain_result_spotlight_stays_inside_the_card(frame, tmp_path):
    d = _titled(*CHAIN, frame, tmp_path)
    card, ring = d.stage[0], d.stage[-2]  # shown: card, ..., result, ring, caption
    # the spotlight enters 1.6 times larger than its final size (style.spotlight)
    assert ring.width * 1.6 <= card.width + 1e-6


@pytest.mark.parametrize("groups", [[1, 1, 1], [3, 2], [4, 3], [5, 5]])
def test_dot_sum_on_screen_always_matches_the_dots_on_screen(groups, tmp_path, monkeypatch):
    from manim import Dot, tempconfig

    from colabgram.handlers import HANDLERS, load_extensions
    from colabgram.numberline import handlers as nl

    load_extensions()
    real = nl.build_equation

    def tagged(tex, *args, **kwargs):
        eq, found = real(tex, *args, **kwargs)
        eq.total = int(tex.split("=")[-1])
        return eq, found

    monkeypatch.setattr(nl, "build_equation", tagged)
    frame = FRAMES["landscape"]
    with tempconfig({"frame_width": frame[0], "frame_height": frame[1], "media_dir": str(tmp_path)}):
        d = _fake_director("candy", *frame)
        play, seen = d.play, []

        def visible(mob):  # entrants are added before their animation, still transparent
            return any(m.get_fill_opacity() > 0.01 for m in mob.family_members_with_points())

        def check():  # between two animations, once each step is complete
            family = d.scene.get_mobject_family_members()
            dots = sum(isinstance(m, Dot) and visible(m) for m in family)
            sums = [m.total for m in d.scene.mobjects if hasattr(m, "total") and visible(m)]
            if dots:
                assert sums == [dots], f"{dots} dots on screen with the sum {sums}"
            seen.append(dots)

        def checked(*anims, run_time=None):
            check()
            play(*anims, run_time=run_time)

        d.play = checked
        HANDLERS["numberline_dots"](d, groups=groups, caption=None)
        check()
    assert max(seen) == sum(groups)


def test_engine_doc_covers_primitives_and_its_example_validates():
    import re
    from pathlib import Path

    import yaml

    doc = (Path(__file__).resolve().parents[1] / "docs/engines/numberline.md").read_text(encoding="utf-8")
    for name in (*NAMES, *TOPICS):
        assert f"`{name}`" in doc, name
    for name in NAMES:
        for param in PRIMITIVES[name].param_map:
            assert f"| `{param}` |" in doc, (name, param)
    blocks = re.findall(r"```yaml\n(.*?)```", doc, re.S)
    assert blocks
    for block in blocks:
        normalize_script(yaml.safe_load(block))
