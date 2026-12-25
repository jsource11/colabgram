"""Script contract, validation and fluent API (no rendering)."""

from __future__ import annotations

import math

import pytest

from colabgram import THEMES, ScriptError, Video, get_theme, normalize_script
from colabgram.primitives import normalize_scene
from colabgram.safe_math import ExpressionError, compile_expression
from colabgram.script import load_script
from colabgram.themes import UnknownThemeError


# -- S5 themes -----------------------------------------------------------------
def test_builtin_themes_none_named_classic():
    assert set(THEMES) == {"aurora", "synth", "ink", "neon", "cyber", "candy", "fruit"}


def test_unknown_theme_lists_valid_names():
    with pytest.raises(UnknownThemeError) as exc:
        get_theme("plasma")
    assert str(exc.value) == "unknown theme 'plasma'; valid themes: aurora, candy, cyber, fruit, ink, neon, synth"


def test_video_rejects_unknown_theme():
    with pytest.raises(ScriptError, match="unknown theme 'matrix'"):
        Video(theme="matrix")


# -- S4 fluent API -------------------------------------------------------------
def test_spec_example_builds_script():
    v = Video(theme="aurora")
    v.title("¿Qué es una red neuronal?")
    v.equation(r"y = \sigma(Wx + b)").highlight("W")
    assert v.to_dict() == {
        "theme": "aurora",
        "scenes": [
            {"title": {"text": "¿Qué es una red neuronal?"}},
            {"equation": {"tex": r"y = \sigma(Wx + b)", "highlight": ["W"]}},
        ],
    }


def test_highlight_accumulates_and_set_revalidates():
    v = Video()
    ref = v.equation("a+b").highlight("a").highlight("b")
    assert ref.scene["params"]["highlight"] == ["a", "b"]
    with pytest.raises(ScriptError, match="parameter 'caption' must be a non-empty string"):
        ref.set(caption="")
    assert ref.scene["params"]["caption"] is None  # rejected input left the scene unchanged


def test_render_rejects_unknown_quality_and_empty_video():
    v = Video()
    with pytest.raises(ScriptError, match="the video has no scenes yet"):
        v.to_dict()
    v.wait(1)
    with pytest.raises(ScriptError, match="unknown quality 'ultra'; valid: draft, medium, high, 4k"):
        v.render("x.mp4", quality="ultra")


# -- S6 validation -------------------------------------------------------------
@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ("hola", "scene 1: must be a mapping with exactly one primitive"),
        ({"titel": "x"}, "scene 1: unknown primitive 'titel'; valid primitives: title, text"),
        ({"plot": {"fn": "x", "rnge": [0, 1]}}, "scene 1 (plot): unknown parameter 'rnge'; valid: fn, range"),
        ({"equation": {"caption": "c"}}, "scene 1 (equation): missing required parameter 'tex'"),
        ({"plot": {"fn": "x", "range": [3, 1]}}, "scene 1 (plot): parameter 'range' must be [min, max] with min < max"),
        ({"shape": "cube"}, "scene 1 (shape): parameter 'kind' must be one of: circle, square, triangle, hexagon, star"),
        ({"wait": -1}, "scene 1 (wait): parameter 'seconds' must be a number >= 0"),
        ({"plot": "__import__('os').system('ls')"}, "scene 1 (plot): parameter 'fn' unsupported element"),
    ],
)
def test_invalid_scene_messages(raw, message):
    with pytest.raises(ScriptError) as exc:
        normalize_scene(0, raw)
    assert str(exc.value).startswith(message)


def test_scalar_shorthand_fills_primary_and_defaults():
    assert normalize_scene(0, {"plot": "x**2"}) == {
        "type": "plot",
        "params": {"fn": "x**2", "range": [-3.0, 3.0], "label": None, "color": "primary"},
    }


def test_error_names_scene_index():
    with pytest.raises(ScriptError, match=r"^scene 3 \(shape\)"):
        normalize_script({"scenes": [{"title": "a"}, {"wait": 1}, {"shape": "blob"}]})


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ([], "script must be a mapping with a 'scenes' list"),
        ({"scenes": []}, "'scenes' must be a non-empty list"),
        ({"scenes": [{"wait": 1}], "fps": 60}, "unknown top-level key 'fps'; valid: theme, pace, palette, font, background, music, voice, subtitles, format, export, transition, brand, progress, shorts, scenes"),
        ({"scenes": [{"wait": 1}], "pace": 0}, "'pace' must be a number > 0"),
    ],
)
def test_invalid_script_messages(data, message):
    with pytest.raises(ScriptError) as exc:
        normalize_script(data)
    assert str(exc.value).startswith(message)


def test_yaml_spec_example_and_round_trip(tmp_path):
    path = tmp_path / "guion.yaml"
    path.write_text(
        'theme: ink\nscenes:\n  - title: "Gradiente descendente"\n'
        "  - plot: { fn: \"x**2\", range: [-3, 3] }\n",
        encoding="utf-8",
    )
    video = Video.from_yaml(path)
    assert video.to_dict() == {
        "theme": "ink",
        "scenes": [{"title": {"text": "Gradiente descendente"}}, {"plot": {"fn": "x**2"}}],
    }
    # S9: dict -> Video -> dict is lossless
    assert Video.from_dict(video.to_dict()).to_dict() == video.to_dict()


def test_yaml_errors(tmp_path):
    with pytest.raises(ScriptError, match="cannot read script"):
        load_script(tmp_path / "missing.yaml")
    bad = tmp_path / "bad.yaml"
    bad.write_text("scenes: [\n", encoding="utf-8")
    with pytest.raises(ScriptError, match="invalid YAML"):
        load_script(bad)


# -- safe expressions ------------------------------------------------------------
def test_safe_expression_evaluates_math():
    f = compile_expression("sin(x) * x**2 + pi")
    assert math.isclose(f(2.0), math.sin(2) * 4 + math.pi)


@pytest.mark.parametrize("src", ["x.__class__", "open('f')", "lambda: 1", "y + 1", "x +"])
def test_safe_expression_rejects(src):
    with pytest.raises(ExpressionError):
        compile_expression(src)


def test_every_api_method_builds_its_scene():
    v = Video()
    v.title("t", subtitle="s")
    v.text("hello", size="large")
    v.bullets("a", "b")
    v.equation("a=b", caption="c")
    v.plot("x", range=(0, 1), label="f", color="accent")
    v.shape("star", label="end", color="primary")
    v.wait(2)
    assert [next(iter(s)) for s in v.to_dict()["scenes"]] == [
        "title", "text", "bullets", "equation", "plot", "shape", "wait"
    ]
    assert v.to_dict()["scenes"][5] == {"shape": {"kind": "star", "label": "end", "color": "primary"}}


def test_huge_power_fails_fast_instead_of_hanging():
    """Integer powers must not run arbitrary-precision math on untrusted scripts."""
    import time

    f = compile_expression("9**9**9**9 + x")
    start = time.monotonic()
    with pytest.raises(OverflowError):
        f(1.0)
    assert time.monotonic() - start < 1.0


def test_generic_add_and_unknown_attribute():
    v = Video()
    v.add("shape", "circle", label="x")
    assert v.to_dict()["scenes"] == [{"shape": {"kind": "circle", "label": "x"}}]
    with pytest.raises(ScriptError, match="unknown primitive 'nope'"):
        v.add("nope")
    with pytest.raises(AttributeError):
        v.not_a_primitive  # noqa: B018


def test_param_check_hook_normalizes_and_reports():
    from colabgram.primitives import Param, Primitive, PRIMITIVES

    def positive_int(v):
        if isinstance(v, bool) or not isinstance(v, int) or v < 1:
            raise ValueError("must be an integer >= 1")
        return v

    PRIMITIVES["_probe"] = Primitive("_probe", "n", (Param("n", "custom", required=True, check=positive_int),), "")
    try:
        assert normalize_scene(0, {"_probe": 3})["params"] == {"n": 3}
        with pytest.raises(ScriptError, match=r"^scene 1 \(_probe\): parameter 'n' must be an integer >= 1$"):
            normalize_scene(0, {"_probe": 0})
    finally:
        del PRIMITIVES["_probe"]


def test_primitive_cross_param_check():
    from colabgram.primitives import Param, Primitive, PRIMITIVES

    def same_len(params):
        if len(params["a"]) != len(params["b"]):
            raise ValueError("'a' and 'b' must have the same length")

    PRIMITIVES["_pair"] = Primitive(
        "_pair", None, (Param("a", "str_list", True), Param("b", "str_list", True)), "", check=same_len
    )
    try:
        assert normalize_scene(0, {"_pair": {"a": ["x"], "b": ["y"]}})["params"] == {"a": ["x"], "b": ["y"]}
        with pytest.raises(ScriptError, match=r"^scene 1 \(_pair\): 'a' and 'b' must have the same length$"):
            normalize_scene(0, {"_pair": {"a": ["x"], "b": ["y", "z"]}})
    finally:
        del PRIMITIVES["_pair"]
