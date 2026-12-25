"""colabgram.neural: network, backprop and conv primitives (S3, S4, S5)."""

from __future__ import annotations

import subprocess

import pytest

from colabgram import ScriptError, Video
from colabgram.primitives import PRIMITIVES, normalize_scene, serialize_scene
from colabgram.script import normalize_script


# -- registration ----------------------------------------------------------------
def test_neural_primitives_are_registered():
    assert {"network", "backprop", "conv"} <= set(PRIMITIVES)


def test_neural_primitives_listed_by_cli():
    from typer.testing import CliRunner

    from colabgram.cli import app

    result = CliRunner().invoke(app, ["primitives"])
    assert result.exit_code == 0
    for name in ("network", "backprop", "conv"):
        assert f"\n{name:<9} " in "\n" + result.output


# -- shorthand and defaults --------------------------------------------------------
def test_network_shorthand_and_defaults():
    assert normalize_scene(0, {"network": [3, 5, 2]}) == {
        "type": "network",
        "params": {"layers": [3, 5, 2], "labels": [], "caption": None, "forward": True},
    }


def test_backprop_shorthand_and_defaults():
    assert normalize_scene(0, {"backprop": [4, 4]}) == {
        "type": "backprop",
        "params": {"layers": [4, 4], "labels": [], "caption": None, "seed": 0},
    }


def test_conv_shorthand_and_defaults():
    assert normalize_scene(0, {"conv": 7}) == {
        "type": "conv",
        "params": {"size": 7, "kernel": 3, "numbers": False, "caption": None, "seed": 0},
    }
    assert normalize_scene(0, {"conv": None})["params"]["size"] == 6


def test_layer_bounds_are_inclusive():
    assert normalize_scene(0, {"network": [1]})["params"]["layers"] == [1]
    assert normalize_scene(0, {"network": [12] * 8})["params"]["layers"] == [12] * 8
    assert normalize_scene(0, {"network": (2, 3)})["params"]["layers"] == [2, 3]


def test_labels_match_layers():
    params = normalize_scene(0, {"network": {"layers": [3, 2], "labels": ["in", "out"]}})["params"]
    assert params["labels"] == ["in", "out"]


# -- S4 every invalid parameter names the scene -------------------------------------
LAYERS_MSG = "parameter 'layers' must be a list of 1 to 8 integers, each between 1 and 12"
SEED_MSG = "parameter 'seed' must be an integer between 0 and 1000000"


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ({"network": None}, "scene 1 (network): missing required parameter 'layers'"),
        ({"network": []}, f"scene 1 (network): {LAYERS_MSG}"),
        ({"network": [3] * 9}, f"scene 1 (network): {LAYERS_MSG}"),
        ({"network": [3, 0]}, f"scene 1 (network): {LAYERS_MSG}"),
        ({"network": [3, 13]}, f"scene 1 (network): {LAYERS_MSG}"),
        ({"network": [3, 2.5]}, f"scene 1 (network): {LAYERS_MSG}"),
        ({"network": [3, True]}, f"scene 1 (network): {LAYERS_MSG}"),
        ({"network": "3,5,2"}, f"scene 1 (network): {LAYERS_MSG}"),
        ({"network": {"layers": [3, 2], "labels": [""]}},
         "scene 1 (network): parameter 'labels' must be a list of non-empty strings"),
        ({"network": {"layers": [3, 2], "labels": ["a", "b", "c"]}},
         "scene 1 (network): 'labels' has 3 names but 'layers' has 2 layers"),
        ({"network": {"layers": [3, 2], "forward": "yes"}},
         "scene 1 (network): parameter 'forward' must be true or false"),
        ({"network": {"layers": [3, 2], "caption": ""}},
         "scene 1 (network): parameter 'caption' must be a non-empty string"),
        ({"network": {"layers": [3, 2], "speed": 2}},
         "scene 1 (network): unknown parameter 'speed'; valid: layers, labels, caption, forward"),
        ({"backprop": None}, "scene 1 (backprop): missing required parameter 'layers'"),
        ({"backprop": [3, 99]}, f"scene 1 (backprop): {LAYERS_MSG}"),
        ({"backprop": {"layers": [3, 2], "labels": ["x"]}},
         "scene 1 (backprop): 'labels' has 1 names but 'layers' has 2 layers"),
        ({"backprop": {"layers": [3, 2], "seed": -1}}, f"scene 1 (backprop): {SEED_MSG}"),
        ({"backprop": {"layers": [3, 2], "seed": 1.5}}, f"scene 1 (backprop): {SEED_MSG}"),
        ({"backprop": {"layers": [3, 2], "caption": 3}},
         "scene 1 (backprop): parameter 'caption' must be a non-empty string"),
        ({"conv": 4}, "scene 1 (conv): parameter 'size' must be an integer between 5 and 9"),
        ({"conv": 10}, "scene 1 (conv): parameter 'size' must be an integer between 5 and 9"),
        ({"conv": "7"}, "scene 1 (conv): parameter 'size' must be an integer between 5 and 9"),
        ({"conv": {"kernel": 1}}, "scene 1 (conv): parameter 'kernel' must be an integer between 2 and 4"),
        ({"conv": {"kernel": 5}}, "scene 1 (conv): parameter 'kernel' must be an integer between 2 and 4"),
        ({"conv": {"numbers": 1}}, "scene 1 (conv): parameter 'numbers' must be true or false"),
        ({"conv": {"seed": "a"}}, f"scene 1 (conv): {SEED_MSG}"),
        ({"conv": {"caption": ""}}, "scene 1 (conv): parameter 'caption' must be a non-empty string"),
        ({"conv": {"stride": 2}},
         "scene 1 (conv): unknown parameter 'stride'; valid: size, kernel, numbers, caption, seed"),
    ],
)
def test_invalid_neural_params(raw, message):
    with pytest.raises(ScriptError) as exc:
        normalize_scene(0, raw)
    assert str(exc.value) == message


def test_invalid_scene_index_in_script():
    with pytest.raises(ScriptError, match=r"^scene 2 \(conv\): parameter 'kernel'"):
        normalize_script({"scenes": [{"network": [2, 2]}, {"conv": {"kernel": 9}}]})


def test_rejected_api_call_leaves_video_unchanged():
    v = Video()
    v.network([3, 5, 2])
    with pytest.raises(ScriptError, match=r"scene 2 \(network\)"):
        v.network([3, 50])
    assert v.to_dict()["scenes"] == [{"network": {"layers": [3, 5, 2]}}]


# -- S4 round trips ----------------------------------------------------------------
SCRIPT = {
    "theme": "ink",
    "scenes": [
        {"network": {"layers": [3, 5, 2]}},
        {"network": {"layers": [2, 12, 1], "labels": ["x", "h", "y"], "caption": "c", "forward": False}},
        {"backprop": {"layers": [3, 5, 2], "seed": 4}},
        {"conv": {"size": 7}},
        {"conv": {"size": 5, "kernel": 2, "numbers": True, "caption": "edges", "seed": 9}},
    ],
}


def test_round_trip_to_dict_from_dict():
    v = Video.from_dict(SCRIPT)
    assert v.to_dict() == SCRIPT
    assert Video.from_dict(v.to_dict()).to_dict() == SCRIPT


def test_round_trip_yaml(tmp_path):
    v = Video.from_dict(SCRIPT)
    path = tmp_path / "n.yaml"
    path.write_text(v.to_yaml(), encoding="utf-8")
    assert Video.from_yaml(path).to_dict() == SCRIPT


def test_generic_video_methods():
    v = Video(theme="synth")
    v.network([3, 5, 2])
    v.backprop([3, 5, 2], seed=2)
    v.conv(6, kernel=2, numbers=True)
    assert v.to_dict()["scenes"] == [
        {"network": {"layers": [3, 5, 2]}},
        {"backprop": {"layers": [3, 5, 2], "seed": 2}},
        {"conv": {"kernel": 2, "numbers": True}},
    ]
    assert serialize_scene(normalize_scene(0, {"conv": 6})) == {"conv": {}}


def test_example_script_is_valid():
    from pathlib import Path

    from colabgram.script import load_script

    script = load_script(Path(__file__).parent.parent / "examples" / "neural_demo.yaml")
    assert {s["type"] for s in script["scenes"]} >= {"network", "backprop", "conv"}


# -- pseudo-gradients are deterministic ----------------------------------------------
def test_pseudo_gradients_are_seeded():
    from colabgram.neural.spec import pseudo_gradients

    a = pseudo_gradients([3, 5, 2], seed=1)
    assert a == pseudo_gradients([3, 5, 2], seed=1)
    assert a != pseudo_gradients([3, 5, 2], seed=2)
    assert [len(g) for g in a] == [15, 10]
    assert all(0.0 <= m <= 1.0 for g in a for m in g)


def test_conv_values_are_seeded_and_correct():
    from colabgram.neural.spec import conv_values

    grid, kernel, out = conv_values(5, 2, seed=3)
    assert len(grid) == 5 and len(kernel) == 2 and len(out) == 4 and len(out[0]) == 4
    assert out[0][0] == sum(grid[i][j] * kernel[i][j] for i in range(2) for j in range(2))
    assert conv_values(5, 2, seed=3) == (grid, kernel, out)


# -- S3/S4 real render in every theme --------------------------------------------------
@pytest.mark.render
@pytest.mark.parametrize("theme", ["aurora", "synth", "ink"])
def test_render_neural(tmp_path, theme):
    v = Video(theme=theme, pace=0.4)
    v.title("Neural")
    v.network([3, 9, 4, 2], labels=["in", "hidden", "hidden", "out"], caption="forward")
    v.backprop([3, 9, 4, 2], labels=["in", "hidden", "hidden", "out"])
    v.backprop([2, 3])
    v.conv(5, kernel=2, numbers=True)
    out = v.render(tmp_path / "n.mp4", quality="draft")
    assert out.exists() and out.stat().st_size > 10_000
    duration = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out)],
        capture_output=True, text=True, check=True,
    ).stdout
    assert float(duration) > 4


# =============================================================================================
# v0.5.1 T6: self-attention primitive + neural CS templates
# =============================================================================================
from pathlib import Path  # noqa: E402
from types import SimpleNamespace  # noqa: E402

from colabgram.library import get_topic  # noqa: E402

FRAMES = {"landscape": (8 * 16 / 9, 8.0), "vertical": (8.0, 8 * 16 / 9), "square": (8.0, 8.0)}
NEURAL_TOPICS = ("backpropagation", "neural_network_forward_pass", "transformer_attention")
TOKENS = ["El", "gato", "come", "pescado"]


def test_attention_is_registered_and_listed():
    from typer.testing import CliRunner

    from colabgram.cli import app

    assert "attention" in PRIMITIVES
    result = CliRunner().invoke(app, ["primitives"])
    assert result.exit_code == 0
    assert "\nattention " in "\n" + result.output


def test_attention_shorthand_and_defaults():
    assert normalize_scene(0, {"attention": ["a", "b"]}) == {
        "type": "attention",
        "params": {"tokens": ["a", "b"], "formula": True, "caption": None, "seed": 0},
    }
    params = normalize_scene(0, {"attention": ["abcdefgh", "b", "c", "d", "e"]})["params"]
    assert len(params["tokens"]) == 5


TOKENS_MSG = "parameter 'tokens' must be a list of 2 to 5 tokens of at most 8 characters"


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ({"attention": None}, "scene 1 (attention): missing required parameter 'tokens'"),
        ({"attention": ["a"]}, f"scene 1 (attention): {TOKENS_MSG}"),
        ({"attention": list("abcdef")}, f"scene 1 (attention): {TOKENS_MSG}"),
        ({"attention": ["a", "abcdefghi"]}, f"scene 1 (attention): {TOKENS_MSG}"),
        ({"attention": ["a", " "]}, f"scene 1 (attention): {TOKENS_MSG}"),
        ({"attention": ["a", 3]}, f"scene 1 (attention): {TOKENS_MSG}"),
        ({"attention": "a b"}, f"scene 1 (attention): {TOKENS_MSG}"),
        ({"attention": {"tokens": ["a", "b"], "formula": "no"}},
         "scene 1 (attention): parameter 'formula' must be true or false"),
        ({"attention": {"tokens": ["a", "b"], "seed": -2}}, f"scene 1 (attention): {SEED_MSG}"),
        ({"attention": {"tokens": ["a", "b"], "heads": 2}},
         "scene 1 (attention): unknown parameter 'heads'; valid: tokens, formula, caption, seed"),
    ],
)
def test_invalid_attention_params(raw, message):
    with pytest.raises(ScriptError) as exc:
        normalize_scene(0, raw)
    assert str(exc.value) == message


def test_attention_round_trip_and_rejected_call():
    script = {"theme": "cyber", "scenes": [
        {"attention": {"tokens": TOKENS}},
        {"attention": {"tokens": ["a", "b"], "formula": False, "caption": "c", "seed": 3}},
    ]}
    v = Video.from_dict(script)
    assert v.to_dict() == script
    with pytest.raises(ScriptError, match=r"^scene 3 \(attention\)"):
        v.attention(["a"])
    assert v.to_dict() == script


def test_attention_values_are_seeded_plain_and_consistent():
    from colabgram.neural.spec import ATTENTION_DIM, attention_values

    q, k, v, scores, weights, out = attention_values(4, seed=1)
    assert (q, k, v, scores, weights, out) == attention_values(4, seed=1)
    assert attention_values(4, seed=2)[3] != scores
    n, dim = 4, ATTENTION_DIM
    for m in (q, k, v, out):
        assert len(m) == n and all(len(row) == dim for row in m)
    assert len(scores) == n and all(len(row) == n for row in scores)
    every = [x for m in (q, k, v, scores, weights, out) for row in m for x in row]
    assert all(type(x) is float for x in every)  # plain floats, never numpy scalars
    for i in range(n):
        for j in range(n):
            exact = sum(a * b for a, b in zip(q[i], k[j])) / dim ** 0.5
            assert abs(scores[i][j] - exact) <= 0.05 + 1e-9
        assert abs(sum(weights[i]) - 1.0) < 0.03
        assert weights[i].index(max(weights[i])) == scores[i].index(max(scores[i]))
        for c in range(dim):
            exact = sum(weights[i][j] * v[j][c] for j in range(n))
            assert abs(out[i][c] - exact) < 0.03


def test_attention_text_formats():
    from colabgram.neural.spec import fmt_score, fmt_weight

    assert fmt_score(1.2) == "1.2" and fmt_score(-0.4) == "−0.4" and fmt_score(0.0) == "0.0"
    assert fmt_weight(0.4213) == ".42" and fmt_weight(1.0) == "1.0"


# -- handler: fits every frame, readable, labels apart, nothing replaced stays drawn ----------------
ATT_CASES = [
    {"tokens": TOKENS, "caption": "Cada palabra mira a las demás"},
    {"tokens": ["a", "b"], "formula": False},
    {"tokens": ["uno", "dos", "tres", "cuatro", "cinco"], "seed": 7},
]


def _run_attention(raw, fmt, make, theme="aurora"):
    from manim import tempconfig

    from colabgram.handlers import HANDLERS

    params = normalize_scene(0, {"attention": raw})["params"]
    w, h = FRAMES[fmt]
    with tempconfig({"frame_width": w, "frame_height": h}):
        d = make({**normalize_script({"theme": theme, "scenes": [{"wait": 1}]}), "format": fmt})
        HANDLERS["attention"](d, **params)
    return d, params


@pytest.mark.parametrize("theme", ["aurora", "cyber", "ink", "candy"])
@pytest.mark.parametrize("fmt", list(FRAMES))
@pytest.mark.parametrize("raw", ATT_CASES)
def test_attention_fits_every_frame(raw, fmt, theme, layout_director):
    d, _ = _run_attention(raw, fmt, layout_director, theme)
    w, h = FRAMES[fmt]
    s = d.stage
    assert s.get_left()[0] >= -w / 2 - 1e-6 and s.get_right()[0] <= w / 2 + 1e-6
    assert s.get_bottom()[1] >= -h / 2 - 1e-6 and s.get_top()[1] <= h / 2 + 1e-6


def _texts(stage):
    from manim import Text

    return [m for m in stage.get_family() if isinstance(m, Text) and m.get_fill_opacity() > 0.05]


def _bbox(m):
    return (m.get_left()[0], m.get_bottom()[1], m.get_right()[0], m.get_top()[1])


def _overlap(a, b):
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


@pytest.mark.parametrize("raw", ATT_CASES)
def test_attention_text_readable_at_480p(raw, layout_director):
    d, params = _run_attention(raw, "landscape", layout_director)
    texts = _texts(d.stage)
    assert any(t.text == ".42" or t.text.startswith(".") or t.text == "1.0" for t in texts)
    assert not [(t.text, round(t.font_size, 1)) for t in texts if t.font_size < 23.9]
    if params["caption"]:
        cap = [t for t in texts if t.text.replace("\n", "") == "".join(params["caption"].split())]
        assert cap and cap[0].font_size >= 27.9


@pytest.mark.parametrize("fmt", ["landscape", "vertical"])
@pytest.mark.parametrize("raw", ATT_CASES)
def test_attention_labels_do_not_overlap(raw, fmt, layout_director):
    d, _ = _run_attention(raw, fmt, layout_director)
    texts = _texts(d.stage)
    labels = texts + [m for m in d.stage.get_family() if getattr(m, "name", "") == "attention_formula"]
    boxes = [_bbox(t) for t in labels]
    clashes = [(i, j) for i in range(len(boxes)) for j in range(i + 1, len(boxes))
               if _overlap(boxes[i], boxes[j])]
    assert not clashes
    cells = [m for m in d.stage.get_family() if getattr(m, "name", "") == "attention_cell"]
    assert cells
    for t, box in zip(texts, boxes):  # a number sits inside one cell; nothing else touches a cell
        inside = [c for c in cells if _bbox(c)[0] <= box[0] and box[2] <= _bbox(c)[2]
                  and _bbox(c)[1] <= box[1] and box[3] <= _bbox(c)[3]]
        if not inside:
            assert not any(_overlap(box, _bbox(c)) for c in cells), t.text


@pytest.mark.parametrize("fmt", list(FRAMES))
@pytest.mark.parametrize("raw", [{"tokens": TOKENS}, *ATT_CASES])
def test_attention_score_values_fit_inside_their_cells(raw, fmt, layout_director):
    """Every QK^T/sqrt(d) score (shown before softmax replaces it) and every weight stays
    inside its own cell, with a little room, so neighbouring values never touch."""
    from manim import Text, tempconfig

    from colabgram.handlers import HANDLERS
    from colabgram.neural.spec import attention_values, fmt_score, fmt_weight

    params = normalize_scene(0, {"attention": raw})["params"]
    _, _, _, scores, weights, _ = attention_values(len(params["tokens"]), params["seed"])
    values = {fmt_score(x) for row in scores for x in row} | {fmt_weight(x) for row in weights for x in row}
    seen, outside = set(), []
    w, h = FRAMES[fmt]
    with tempconfig({"frame_width": w, "frame_height": h}):
        d = layout_director({**normalize_script({"theme": "aurora", "scenes": [{"wait": 1}]}), "format": fmt})
        play = d.play

        def check(*anims, **kwargs):
            play(*anims, **kwargs)
            family = d.scene.get_mobject_family_members()
            cells = [_bbox(m) for m in family if getattr(m, "name", "") == "attention_cell"]
            for t in family:
                if not isinstance(t, Text) or t.text not in values:
                    continue
                if not any(g.get_fill_opacity() > 0.05 for g in t.submobjects):  # dissolved
                    continue
                seen.add(t.text)
                b = _bbox(t)
                pad = 0.04 * (cells[0][2] - cells[0][0]) if cells else 0
                if not any(c[0] + pad <= b[0] and b[2] <= c[2] - pad and c[1] <= b[1] and b[3] <= c[3]
                           for c in cells):
                    outside.append(t.text)

        d.play = check
        HANDLERS["attention"](d, **params)
    assert {fmt_score(scores[0][0]), fmt_weight(weights[0][0])} <= seen
    assert not outside, sorted(set(outside))


class _ProbeScene:
    def __init__(self):
        self.mobjects = []
        self.renderer = SimpleNamespace(time=0.0)
        self.camera = SimpleNamespace(background_color=None)
        self.ghosts = []
        self.mid = []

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
        from manim import Text  # a Text has no points itself: its glyphs do

        self.mid.append([m.text for m in family(moving) if isinstance(m, Text)
                         and any(g.get_fill_opacity() > 0.05 for g in m.submobjects)])
        for anim in prepared:
            anim.interpolate(1.0)
            anim.finish()
            anim.clean_up_from_scene(self)


def test_attention_softmax_replaces_scores_and_leaves_no_ghost():
    """At alpha 0.5 of every play only live parts are drawn; once softmax has replaced the
    scores, no later frame draws a score number again."""
    from manim import Text, tempconfig

    from colabgram.director import Director
    from colabgram.fonts import register_fonts
    from colabgram.handlers import HANDLERS
    from colabgram.neural.spec import attention_values, fmt_score

    register_fonts()
    params = normalize_scene(0, {"attention": ATT_CASES[0]})["params"]
    w, h = FRAMES["landscape"]
    with tempconfig({"frame_width": w, "frame_height": h}):
        probe = _ProbeScene()
        d = Director(probe, normalize_script({"theme": "aurora", "scenes": [{"wait": 1}]}))
        HANDLERS["attention"](d, **params)
    assert not probe.ghosts
    scores = {fmt_score(x) for row in attention_values(4, 0)[3] for x in row}

    def shown(drawn):
        return [text for text in drawn if text in scores]

    with_scores = [i for i, drawn in enumerate(probe.mid) if shown(drawn)]
    assert with_scores
    last = with_scores[-1]
    assert last < len(probe.mid) - 2  # later steps (softmax done, weighted sum) draw no score
    assert not [m for m in d.stage.get_family() if isinstance(m, Text) and m.text in scores]


def _template_backprop():
    return next(s for s in get_topic("backpropagation").script["scenes"] if s["type"] == "backprop")["params"]


@pytest.mark.parametrize("fmt", list(FRAMES))
@pytest.mark.parametrize("after_network", [False, True])
def test_backprop_network_stays_above_its_caption(after_network, fmt, layout_director):
    """Every neuron and edge lies above the caption, also when it wraps to two lines and when
    backprop reuses the network a previous scene drew."""
    from manim import Circle, Line, tempconfig

    from colabgram.handlers import HANDLERS

    params = _template_backprop()
    w, h = FRAMES[fmt]
    with tempconfig({"frame_width": w, "frame_height": h}):
        d = layout_director({**normalize_script({"theme": "aurora", "scenes": [{"wait": 1}]}), "format": fmt})
        if after_network:
            HANDLERS["network"](d, **normalize_scene(0, {"network": {"layers": params["layers"]}})["params"])
        HANDLERS["backprop"](d, **params)
    cap = [t for t in _texts(d.stage) if t.text.replace("\n", "") == "".join(params["caption"].split())]
    assert len(cap) == 1
    assert cap[0].font_size == pytest.approx(24) or fmt != "landscape"
    top = cap[0].get_top()[1]
    parts = [m for m in d.stage.get_family() if isinstance(m, (Circle, Line)) and m.has_points()]
    assert len([m for m in parts if isinstance(m, Line)]) == 3 * 4 + 4 * 2
    assert min(m.get_bottom()[1] for m in parts) > top


# lowest neuron bottom of an unlabelled network with no caption, as before 1ea2bd5 (L16 b)
BARE_NETWORK_BOTTOM = {"landscape": -2.792, "vertical": -5.818, "square": -2.707}


@pytest.mark.parametrize("fmt", list(FRAMES))
def test_network_without_caption_keeps_its_full_height(fmt, layout_director):
    """L16 b: the glow room above a caption is reserved only when a caption is below."""
    from manim import tempconfig

    from colabgram.handlers import HANDLERS

    w, h = FRAMES[fmt]
    with tempconfig({"frame_width": w, "frame_height": h}):
        d = layout_director({**normalize_script({"theme": "aurora", "scenes": [{"wait": 1}]}), "format": fmt})
        HANDLERS["network"](d, **normalize_scene(0, {"network": {"layers": [3, 4, 4, 2]}})["params"])
    bottom = min(n.get_bottom()[1] for layer in d.stage.nodes for n in layer)
    assert bottom == pytest.approx(BARE_NETWORK_BOTTOM[fmt], abs=1e-3)


# -- templates (S1, S2, S3) -----------------------------------------------------------------------
def _scenes(topic_id, kind):
    return [s["params"] for s in get_topic(topic_id).script["scenes"] if s["type"] == kind]


@pytest.mark.parametrize("topic_id", NEURAL_TOPICS)
def test_neural_template_is_narrated_cs_and_checks(topic_id, tmp_path):
    from typer.testing import CliRunner

    from colabgram.cli import app

    topic = get_topic(topic_id)
    assert (topic.category, topic.level) == ("cs", "software_engineer")
    assert topic.source.startswith("cs_software_engineer_")
    script = topic.script
    assert script["theme"] in ("aurora", "cyber")
    assert script["voice"]["engine"] == "edge"
    assert script["music"] is not None
    assert all(scene.get("say") for scene in script["scenes"])
    runner = CliRunner()
    path = tmp_path / f"{topic_id}.yaml"
    assert runner.invoke(app, ["library", "new", topic_id, str(path)]).exit_code == 0
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 0, result.output


def test_neural_templates_show_the_reference_content():
    forward = _scenes("neural_network_forward_pass", "network")
    assert any(p["layers"] == [3, 4, 4, 2] and p["forward"] for p in forward)
    back = _scenes("backpropagation", "backprop")
    assert back and all(len(p["layers"]) == 3 and p["caption"] for p in back)  # Spanish, not default
    assert any(p["forward"] for p in _scenes("backpropagation", "network"))
    attention = _scenes("transformer_attention", "attention")
    assert attention and all(p["formula"] for p in attention)
    texts = [p["tex"] for t in NEURAL_TOPICS for p in _scenes(t, "equation")]
    assert any("partial" in t for t in texts)  # the chain-rule partial derivative
    assert any("softmax" in t for t in texts)


def test_neural_template_equations_parse_with_mathtext():
    from matplotlib.mathtext import MathTextParser

    from colabgram.neural.spec import ATTENTION_FORMULA

    parser = MathTextParser("path")
    texts = [p["tex"] for t in NEURAL_TOPICS for p in _scenes(t, "equation")] + [ATTENTION_FORMULA]
    assert len(texts) > 3
    for tex in texts:
        parser.parse(f"${tex}$")


def test_neural_doc_covers_attention():
    doc = (Path(__file__).resolve().parents[1] / "docs/neural.md").read_text(encoding="utf-8")
    assert "## `attention`" in doc
    for param in PRIMITIVES["attention"].param_map:
        assert f"| `{param}` |" in doc, param
    for topic_id in NEURAL_TOPICS:
        assert f"`{topic_id}`" in doc
