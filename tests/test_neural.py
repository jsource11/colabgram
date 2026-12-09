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
