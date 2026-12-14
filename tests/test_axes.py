"""colabgram.axes engine and its Math templates (v0.5.0 T4: S1, S3, S4, S6). Fast, no video."""

from __future__ import annotations

import math
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from matplotlib.mathtext import MathTextParser
from typer.testing import CliRunner

from colabgram import ScriptError, Video
from colabgram.cli import app
from colabgram.library import get_topic
from colabgram.primitives import PRIMITIVES, normalize_scene, serialize_scene
from colabgram.script import normalize_script

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ("axes", "axes_sweep", "axes_tangent", "axes_area", "axes_series", "axes_dist", "axes_sampling")
TEMPLATES = {
    "cartesian_coordinates": "math_middle_cartesian_coordinates_the_cartesian_coordinate_system",
    "linear_functions": "math_high_school_linear_functions_linear_functions_slope_y_intercept",
    "quadratic_parabola": "math_high_school_quadratic_parabola_the_quadratic_parabola",
    "logarithms": "math_high_school_logarithms_logarithms_inverse_of_exponential",
    "derivatives": "math_university_derivatives_derivatives_the_tangent_line",
    "riemann_sums": "math_university_riemann_sums_riemann_sums_definite_integral",
    "taylor_series": "math_university_taylor_series_taylor_series_approximation",
    "fourier_series": "math_university_fourier_series_fourier_series",
    "probability_distributions": "math_university_probability_distributions_probability_distributions",
    "central_limit_theorem": "math_university_central_limit_theorem_central_limit_theorem",
}


def error(raw) -> str:
    with pytest.raises(ScriptError) as exc:
        normalize_scene(0, raw)
    return str(exc.value)


# -- registration (S3) ---------------------------------------------------------------
def test_engine_primitives_are_registered_with_axes_prefix():
    from colabgram.axes.spec import PRIMITIVES as ENGINE_PRIMS

    assert tuple(p.name for p in ENGINE_PRIMS) == ENGINE
    assert set(ENGINE) <= set(PRIMITIVES)


def test_engine_primitives_listed_by_cli():
    out = CliRunner().invoke(app, ["primitives"]).output
    for name in ENGINE:
        assert f"\n{name} " in "\n" + out


def test_handlers_registered():
    from colabgram.handlers import HANDLERS, load_extensions

    load_extensions()
    assert set(ENGINE) <= set(HANDLERS)


# -- defaults and shorthands -----------------------------------------------------------
@pytest.mark.parametrize(
    ("raw", "params"),
    [
        ({"axes": None}, {
            "curves": [], "labels": [], "points": [], "guides": True, "grid": True,
            "quadrants": False, "mirror": False, "inverse_label": None,
            "x_range": [-5.0, 5.0], "y_range": None, "x_label": None, "y_label": None,
            "caption": None}),
        ({"axes": "x**2"}, {
            "curves": ["x**2"], "labels": [], "points": [], "guides": True, "grid": True,
            "quadrants": False, "mirror": False, "inverse_label": None,
            "x_range": [-5.0, 5.0], "y_range": None, "x_label": None, "y_label": None,
            "caption": None}),
        ({"axes_sweep": {"fn": "m*x", "start": {"m": 1}, "steps": [{"m": 2}]}}, {
            "fn": "m*x", "start": {"m": 1.0}, "steps": [{"m": 2.0}], "tex": None,
            "marker": "none", "x_range": [-5.0, 5.0], "y_range": None, "caption": None}),
        ({"axes_tangent": {"fn": "x**2", "at": 1}}, {
            "fn": "x**2", "at": 1.0, "h": 1.5, "x_range": [-3.0, 3.0], "y_range": None,
            "caption": None}),
        ({"axes_area": "x**2"}, {
            "fn": "x**2", "interval": [0.0, 1.0], "n": [4, 8, 16, 32], "rule": "right",
            "x_range": None, "y_range": None, "caption": None}),
        ({"axes_series": ["1", "-x**2/2"]}, {
            "terms": ["1", "-x**2/2"], "labels": [], "target": None, "show_terms": True,
            "x_range": [-6.0, 6.0], "y_range": None, "caption": None}),
        ({"axes_dist": "normal"}, {
            "kind": "normal", "mean": 0.0, "sd": 1.0, "n": 10, "p": 0.5, "rate": 3.0,
            "shade": [], "formula": True, "caption": None}),
        ({"axes_sampling": None}, {
            "population": "uniform", "n": 30, "samples": 200, "bins": 15, "seed": 0,
            "caption": None}),
    ],
)
def test_defaults(raw, params):
    scene = normalize_scene(0, raw)
    assert scene == {"type": next(iter(raw)), "params": params}
    explicit = serialize_scene(scene)[scene["type"]]
    assert all(params[k] != PRIMITIVES[scene["type"]].param_map[k].default for k in explicit)


# -- every invalid parameter names the scene and the parameter ---------------------------
SWEEP = {"fn": "m*x + b", "start": {"m": 1, "b": 0}, "steps": [{"m": 2}]}
START_MSG = ("parameter 'start' must be a mapping of 1 to 4 parameter names to numbers "
             "between -1000 and 1000")
STEPS_MSG = "parameter 'steps' must be a list of 1 to 8 mappings, e.g. [{m: -2}, {m: 2}]"


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        # axes
        ({"axes": {"curves": 3}}, "scene 1 (axes): parameter 'curves' must be a list of 0 to 8 expressions in x"),
        ({"axes": {"curves": ["x"] * 9}}, "scene 1 (axes): parameter 'curves' must be a list of 0 to 8 expressions in x"),
        ({"axes": {"curves": ["x"], "labels": ["a", "b"]}},
         "scene 1 (axes): 'labels' has 2 labels but 'curves' has 1 curves"),
        ({"axes": {"points": [[1]]}}, "scene 1 (axes): parameter 'points' must be a list of up to 8 [x, y] number pairs"),
        ({"axes": {"points": [[1, 2]] * 9}}, "scene 1 (axes): parameter 'points' must be a list of up to 8 [x, y] number pairs"),
        ({"axes": {"points": [[1, True]]}}, "scene 1 (axes): parameter 'points' must be a list of up to 8 [x, y] number pairs"),
        ({"axes": {"points": [[9, 1]]}}, "scene 1 (axes): point (9, 1) is outside the x window [-5, 5]"),
        ({"axes": {"points": [[1, 9]], "y_range": [-5, 5]}},
         "scene 1 (axes): point (1, 9) is outside the y window [-5, 5]"),
        ({"axes": {"curves": ["2**x"], "mirror": True, "x_range": [-3, 3], "points": [[10, 3]]}},
         "scene 1 (axes): point (10, 3) is outside the x window [-3, 8.8]"),
        ({"axes": {"mirror": True}}, "scene 1 (axes): 'mirror' needs at least one curve to reflect"),
        ({"axes": {"curves": ["x"], "inverse_label": "y"}},
         "scene 1 (axes): 'inverse_label' needs 'mirror: true'"),
        ({"axes": "log(x)"},
         "scene 1 (axes): parameter 'curves' 'log(x)' is undefined at x=-5 inside range [-5, 5]"),
        ({"axes": {"grid": "yes"}}, "scene 1 (axes): parameter 'grid' must be true or false"),
        ({"axes": {"zoom": 2}},
         "scene 1 (axes): unknown parameter 'zoom'; valid: curves, labels, points, guides, grid, "
         "quadrants, mirror, inverse_label, x_range, y_range, x_label, y_label, caption"),
        ({"axes": {"x_label": ""}},
         "scene 1 (axes): parameter 'x_label' must be a non-empty text of at most 12 characters"),
        ({"axes": {"y_label": "   "}},
         "scene 1 (axes): parameter 'y_label' must be a non-empty text of at most 12 characters"),
        ({"axes": {"x_label": 3}},
         "scene 1 (axes): parameter 'x_label' must be a non-empty text of at most 12 characters"),
        ({"axes": {"y_label": ["V"]}},
         "scene 1 (axes): parameter 'y_label' must be a non-empty text of at most 12 characters"),
        ({"axes": {"x_label": "a" * 13}},
         "scene 1 (axes): parameter 'x_label' must be a non-empty text of at most 12 characters"),
        ({"axes": {"y_label": "\\frac{1"}},
         "scene 1 (axes): parameter 'y_label' must be valid mathtext, e.g. 'v/c' or '\\gamma'"),
        # axes_sweep
        ({"axes_sweep": "m*x"}, "scene 1 (axes_sweep): missing required parameter 'start'"),
        ({"axes_sweep": {**SWEEP, "start": "m"}}, f"scene 1 (axes_sweep): {START_MSG}"),
        ({"axes_sweep": {**SWEEP, "start": {"m": 5000}}}, f"scene 1 (axes_sweep): {START_MSG}"),
        ({"axes_sweep": {**SWEEP, "start": {"m": 1, "1b": 0}}}, f"scene 1 (axes_sweep): {START_MSG}"),
        ({"axes_sweep": {**SWEEP, "start": {"x": 1}}},
         "scene 1 (axes_sweep): parameter 'start' cannot use the reserved name 'x'"),
        ({"axes_sweep": {**SWEEP, "start": {"pi": 1}}},
         "scene 1 (axes_sweep): parameter 'start' cannot use the reserved name 'pi'"),
        ({"axes_sweep": {**SWEEP, "steps": []}}, f"scene 1 (axes_sweep): {STEPS_MSG}"),
        ({"axes_sweep": {**SWEEP, "steps": [{"m": "a"}]}}, f"scene 1 (axes_sweep): {STEPS_MSG}"),
        ({"axes_sweep": {**SWEEP, "steps": [{"m": 1}] * 9}}, f"scene 1 (axes_sweep): {STEPS_MSG}"),
        ({"axes_sweep": {**SWEEP, "steps": [{"m": 2}, {"q": 1}]}},
         "scene 1 (axes_sweep): step 2 sets 'q', which is not in 'start'"),
        ({"axes_sweep": {**SWEEP, "fn": ""}}, "scene 1 (axes_sweep): parameter 'fn' must be a non-empty string"),
        ({"axes_sweep": {"fn": "log(a*x)", "start": {"a": 1}, "steps": [{"a": -1}],
                         "x_range": [0.5, 2]}},
         "scene 1 (axes_sweep): parameter 'fn' is undefined or too large inside x_range [0.5, 2] "
         "when a=0"),
        ({"axes_sweep": {**SWEEP, "marker": "dot"}},
         "scene 1 (axes_sweep): parameter 'marker' must be one of: none, slope, vertex"),
        ({"axes_sweep": {**SWEEP, "tex": ""}}, "scene 1 (axes_sweep): parameter 'tex' must be a non-empty string"),
        # axes_tangent
        ({"axes_tangent": "x**2"}, "scene 1 (axes_tangent): missing required parameter 'at'"),
        ({"axes_tangent": {"fn": "x**2", "at": "1"}},
         "scene 1 (axes_tangent): parameter 'at' must be a number between -1e+06 and 1e+06"),
        ({"axes_tangent": {"fn": "x**2", "at": 1, "h": 0}},
         "scene 1 (axes_tangent): parameter 'h' must be a non-zero number between -1e+06 and 1e+06"),
        ({"axes_tangent": {"fn": "x**2", "at": 5}},
         "scene 1 (axes_tangent): 'at' must lie inside x_range [-3, 3]"),
        ({"axes_tangent": {"fn": "x**2", "at": 2}},
         "scene 1 (axes_tangent): 'at' + 'h' must lie inside x_range [-3, 3]"),
        ({"axes_tangent": {"fn": "1/x", "at": 1}},
         "scene 1 (axes_tangent): parameter 'fn' '1/x' is undefined at x=0 inside range [-3, 3]"),
        # axes_area
        ({"axes_area": {"fn": "x", "n": [8, 4]}},
         "scene 1 (axes_area): parameter 'n' must be a list of 1 to 6 increasing integers between 1 and 64"),
        ({"axes_area": {"fn": "x", "n": [65]}},
         "scene 1 (axes_area): parameter 'n' must be a list of 1 to 6 increasing integers between 1 and 64"),
        ({"axes_area": {"fn": "x", "rule": "trapezoid"}},
         "scene 1 (axes_area): parameter 'rule' must be one of: left, right, midpoint"),
        ({"axes_area": {"fn": "x", "interval": [0, 3], "x_range": [1, 4]}},
         "scene 1 (axes_area): 'interval' must lie inside x_range [1, 4]"),
        ({"axes_area": "sqrt(x)"},
         "scene 1 (axes_area): parameter 'fn' 'sqrt(x)' is undefined at x=-0.15 inside range [-0.15, 1.15]"),
        # axes_series
        ({"axes_series": {"terms": []}},
         "scene 1 (axes_series): parameter 'terms' must be a list of 1 to 8 expressions in x"),
        ({"axes_series": {"terms": ["1", "x"], "labels": ["1"]}},
         "scene 1 (axes_series): 'labels' has 1 labels but 'terms' has 2 terms"),
        ({"axes_series": ["1", "log(x)"]},
         "scene 1 (axes_series): parameter 'terms' item 2: 'log(x)' is undefined at x=-6 inside range [-6, 6]"),
        ({"axes_series": {"terms": ["1"], "target": "sqrt(x)"}},
         "scene 1 (axes_series): parameter 'target' 'sqrt(x)' is undefined at x=-6 inside range [-6, 6]"),
        ({"axes_series": {"terms": ["1"], "show_terms": 1}},
         "scene 1 (axes_series): parameter 'show_terms' must be true or false"),
        # axes_dist
        ({"axes_dist": None}, "scene 1 (axes_dist): missing required parameter 'kind'"),
        ({"axes_dist": "gamma"},
         "scene 1 (axes_dist): parameter 'kind' must be one of: normal, binomial, poisson"),
        ({"axes_dist": {"kind": "normal", "sd": 0}},
         "scene 1 (axes_dist): parameter 'sd' must be a number greater than 0 and at most 1000"),
        ({"axes_dist": {"kind": "binomial", "n": 41}},
         "scene 1 (axes_dist): parameter 'n' must be an integer between 1 and 40"),
        ({"axes_dist": {"kind": "binomial", "p": 1.5}},
         "scene 1 (axes_dist): parameter 'p' must be a number between 0 and 1"),
        ({"axes_dist": {"kind": "poisson", "rate": 0}},
         "scene 1 (axes_dist): parameter 'rate' must be a number between 0.1 and 30"),
        ({"axes_dist": {"kind": "normal", "shade": [5]}},
         "scene 1 (axes_dist): parameter 'shade' must be a list of up to 3 numbers between 0.1 and 4 "
         "(standard deviations)"),
        ({"axes_dist": {"kind": "binomial", "shade": [1]}},
         "scene 1 (axes_dist): 'shade' only applies to kind 'normal'"),
        # axes_sampling
        ({"axes_sampling": "normal"},
         "scene 1 (axes_sampling): parameter 'population' must be one of: uniform, exponential, bimodal"),
        ({"axes_sampling": {"n": 1}}, "scene 1 (axes_sampling): parameter 'n' must be an integer between 2 and 100"),
        ({"axes_sampling": {"samples": 10}},
         "scene 1 (axes_sampling): parameter 'samples' must be an integer between 20 and 500"),
        ({"axes_sampling": {"bins": 40}}, "scene 1 (axes_sampling): parameter 'bins' must be an integer between 6 and 30"),
        ({"axes_sampling": {"seed": -1}},
         "scene 1 (axes_sampling): parameter 'seed' must be an integer between 0 and 1000000"),
    ],
)
def test_invalid_params(raw, message):
    assert error(raw) == message


@pytest.mark.parametrize(
    ("raw", "prefix"),
    [
        ({"axes": ["x", "y"]}, "scene 1 (axes): parameter 'curves' item 2: unsupported element 'y'"),
        ({"axes_sweep": {**SWEEP, "fn": "m*x + q"}}, "scene 1 (axes_sweep): parameter 'fn' unsupported element 'q'"),
        ({"axes_sweep": {**SWEEP, "fn": "m*x +"}}, "scene 1 (axes_sweep): parameter 'fn' invalid expression 'm*x +'"),
        ({"axes_tangent": {"fn": "y", "at": 1}}, "scene 1 (axes_tangent): parameter 'fn' unsupported element 'y'"),
        ({"axes": {"x_range": [2, 1]}}, "scene 1 (axes): parameter 'x_range' must be [min, max]"),
    ],
)
def test_invalid_expressions_and_ranges(raw, prefix):
    assert error(raw).startswith(prefix)


@pytest.mark.parametrize("name", ["V", "v/c", "\\gamma", "γ", "I (A)", "a" * 12])
def test_axis_names_accepted(name):
    scene = normalize_scene(0, {"axes": {"x_label": name, "y_label": name}})
    assert scene["params"]["x_label"] == name and scene["params"]["y_label"] == name
    assert serialize_scene(scene) == {"axes": {"x_label": name, "y_label": name}}

def test_invalid_scene_index_in_script_and_api_unchanged():
    with pytest.raises(ScriptError, match=r"^scene 2 \(axes_dist\): parameter 'sd'"):
        normalize_script({"scenes": [{"axes": None}, {"axes_dist": {"kind": "normal", "sd": -1}}]})
    v = Video()
    v.axes(["x**2"])
    with pytest.raises(ScriptError, match=r"^scene 2 \(axes_area\)"):
        v.axes_area("x", n=[0])
    assert v.to_dict()["scenes"] == [{"axes": {"curves": ["x**2"]}}]


# -- round trips --------------------------------------------------------------------------
SCRIPT = {
    "theme": "ink",
    "scenes": [
        {"axes": {}},
        {"axes": {"curves": ["2**x"], "labels": ["y = 2^x"], "points": [[3.0, 8.0]], "guides": False,
                  "grid": False, "quadrants": True, "mirror": True, "inverse_label": "y = \\log_2 x",
                  "x_range": [-3.0, 3.0], "y_range": [-3.0, 8.0], "x_label": "t", "y_label": "N(t)",
                  "caption": "inversas"}},
        {"axes_sweep": {"fn": "a*x**2 + c", "start": {"a": 1.0, "c": 0.0}, "steps": [{"a": -1.0}, {"c": 2.0}],
                        "tex": "y = {a}x^2 + {c}", "marker": "vertex", "x_range": [-4.0, 4.0],
                        "y_range": [-5.0, 5.0], "caption": "c"}},
        {"axes_tangent": {"fn": "x**2", "at": 1.0, "h": -1.0, "x_range": [-2.0, 3.0], "y_range": [-1.0, 9.0],
                          "caption": "c"}},
        {"axes_area": {"fn": "x**2", "interval": [0.0, 3.0], "n": [2, 64], "rule": "midpoint",
                       "x_range": [-1.0, 4.0], "y_range": [0.0, 10.0], "caption": "c"}},
        {"axes_series": {"terms": ["1", "-x**2/2"], "labels": ["1", "-x^2/2"], "target": "cos(x)",
                         "show_terms": False, "x_range": [-3.0, 3.0], "y_range": [-2.0, 2.0], "caption": "c"}},
        {"axes_dist": {"kind": "normal", "mean": 100.0, "sd": 15.0, "shade": [1.0, 2.0], "formula": False,
                       "caption": "c"}},
        {"axes_dist": {"kind": "binomial", "n": 20, "p": 0.3}},
        {"axes_dist": {"kind": "poisson", "rate": 4.5}},
        {"axes_sampling": {"population": "exponential", "n": 10, "samples": 300, "bins": 20, "seed": 7,
                           "caption": "c"}},
    ],
}


def test_round_trip_to_dict_from_dict_and_yaml(tmp_path):
    v = Video.from_dict(SCRIPT)
    assert v.to_dict() == SCRIPT
    assert Video.from_dict(v.to_dict()).to_dict() == SCRIPT
    path = tmp_path / "a.yaml"
    path.write_text(v.to_yaml(), encoding="utf-8")
    assert Video.from_yaml(path).to_dict() == SCRIPT
    result = CliRunner().invoke(app, ["check", str(path)])
    assert result.exit_code == 0
    assert result.stdout == f"ok: {len(SCRIPT['scenes'])} scenes, theme ink\n"


def test_cli_check_reports_axes_error(tmp_path):
    path = tmp_path / "bad.yaml"
    path.write_text("scenes:\n  - axes_dist: {kind: binomial, shade: [1]}\n", encoding="utf-8")
    result = CliRunner().invoke(app, ["check", str(path)])
    assert result.exit_code == 1
    assert result.stderr == "error: scene 1 (axes_dist): 'shade' only applies to kind 'normal'\n"


# -- the numbers the renderer draws ----------------------------------------------------------
def test_riemann_sums_converge_to_the_integral():
    from colabgram.axes.spec import integral, riemann

    rects, right = riemann("x**2", 0, 3, 4, "right")
    assert [r[0] for r in rects] == [0.0, 0.75, 1.5, 2.25]
    assert right == pytest.approx(12.65625)
    assert riemann("x**2", 0, 3, 4, "left")[1] == pytest.approx(5.90625)
    assert riemann("x**2", 0, 3, 4, "midpoint")[1] == pytest.approx(8.859375)
    errors = [abs(riemann("x**2", 0, 3, n, "right")[1] - 9) for n in (4, 8, 16, 32)]
    assert errors == sorted(errors, reverse=True)
    assert integral("x**2", 0, 3) == pytest.approx(9, abs=1e-9)


def test_tangent_slopes():
    from colabgram.axes.spec import derivative, slope

    assert slope("x**2", 1, 1.5) == pytest.approx(3.5)
    assert derivative("x**2", 1) == pytest.approx(2, abs=1e-6)


def test_distributions():
    from colabgram.axes.spec import normal_pdf, pmf, within

    assert [round(within(k), 3) for k in (1, 2, 3)] == [0.683, 0.954, 0.997]
    assert normal_pdf(0, 0, 1) == pytest.approx(1 / math.sqrt(2 * math.pi))
    binomial = pmf("binomial", 10, 0.5, 3)
    assert [k for k, _ in binomial] == list(range(11))
    assert sum(p for _, p in binomial) == pytest.approx(1)
    poisson = pmf("poisson", 10, 0.5, 3)
    assert poisson[0] == (0, pytest.approx(math.exp(-3)))
    assert sum(p for _, p in poisson) > 0.99


def test_sample_means_are_seeded_and_normal_like():
    from colabgram.axes.spec import POPULATION_STATS, histogram, sample_means

    means = sample_means("uniform", 30, 400, seed=1)
    assert means == sample_means("uniform", 30, 400, seed=1)
    assert means != sample_means("uniform", 30, 400, seed=2)
    mu, sd, _ = POPULATION_STATS["uniform"]
    assert sum(means) / len(means) == pytest.approx(mu, abs=0.01)
    spread = math.sqrt(sum((m - mu) ** 2 for m in means) / len(means))
    assert spread == pytest.approx(sd / math.sqrt(30), rel=0.2)
    counts = histogram(means, 10, 0.3, 0.7)
    assert sum(counts) == 400 and counts.index(max(counts)) in (4, 5)


def test_windows_and_live_formulas():
    from colabgram.axes.spec import axes_window, bind, live_tex

    plane = normalize_scene(0, {"axes": {"points": [[3, 7]]}})["params"]
    assert axes_window(plane) == ([-5.0, 5.0], [-5.0, 7.0])
    inverse = normalize_scene(0, {"axes": {"curves": ["2**x"], "mirror": True, "x_range": [-3, 3]}})
    xr, yr = axes_window(inverse["params"])
    assert xr == yr and xr[0] == -3.0 and xr[1] > 8
    assert bind("m*x + b", {"m": -2.0, "b": 0.5}) == "-2.0 * x + 0.5"
    assert live_tex("y = {m}x + {b}", {"m": -2.0, "b": -3.0}) == "y = -2x - 3"
    assert live_tex("y = {a}x^2", {"a": 0.456}) == "y = 0.46x^2"


# -- templates (S1, S4, S5) -------------------------------------------------------------------
def _math_strings(script):
    for scene in script["scenes"]:
        kind, p = scene["type"], scene["params"]
        if kind == "equation":
            yield p["tex"]
        elif kind == "morph" and p["mode"] == "math":
            yield from p["steps"]
        elif kind in ("axes", "axes_series"):
            yield from p["labels"]
            if p.get("inverse_label"):
                yield p["inverse_label"]
        elif kind == "axes_sweep" and p["tex"]:
            from colabgram.axes.spec import live_tex

            yield live_tex(p["tex"], p["start"])


@pytest.mark.parametrize(("topic_id", "source"), sorted(TEMPLATES.items()))
def test_template(topic_id, source, tmp_path):
    topic = get_topic(topic_id)
    assert topic.category == "math" and topic.source == source
    assert source.startswith(f"math_{topic.level}_")
    script = topic.script
    assert script["voice"] and script["voice"]["engine"] == "edge"
    assert script["music"]
    assert all(scene.get("say") for scene in script["scenes"])
    assert any(scene["type"].startswith("axes") for scene in script["scenes"])
    parser = MathTextParser("path")
    for tex in _math_strings(script):
        parser.parse(f"${tex}$")
    path = tmp_path / f"{topic_id}.yaml"
    assert CliRunner().invoke(app, ["library", "new", topic_id, str(path)]).exit_code == 0
    result = CliRunner().invoke(app, ["check", str(path)])
    assert result.exit_code == 0, result.output


# -- handlers build their choreography (no frames, no video) ------------------------------------
class _Stub:
    """A scene that runs every animation at a few alphas instead of rendering frames."""

    def __init__(self) -> None:
        self.renderer = SimpleNamespace(time=0.0)
        self.camera = SimpleNamespace(background_color=None)

    def add(self, *mobs):  # noqa: ANN002
        pass

    remove = bring_to_front = add_foreground_mobjects = add

    def get_mobject_family_members(self):
        return []

    def replace(self, old, new):  # noqa: ANN001
        pass

    def wait(self, duration=1.0, **_):  # noqa: ANN001
        self.renderer.time += duration

    def play(self, *anims, run_time=None, **_):  # noqa: ANN001, ANN002
        from manim.animation.animation import prepare_animation

        prepared = [prepare_animation(a) for a in anims]
        for anim in prepared:
            anim._setup_scene(self)
            anim.begin()
        for alpha in (0.3, 1.0):
            for anim in prepared:
                anim.interpolate(alpha)
        for anim in prepared:
            anim.finish()
            anim.clean_up_from_scene(self)
        self.renderer.time += run_time or 1.0


FRAMES = {"landscape": (8 * 16 / 9, 8.0), "vertical": (8.0, 8 * 16 / 9), "square": (8.0, 8.0)}


@pytest.fixture(scope="module")
def media(tmp_path_factory):
    return tmp_path_factory.mktemp("media")  # shared text cache, removed by pytest


def _direct(data: dict, fmt: str, tmp_path) -> None:
    from manim import tempconfig

    from colabgram.director import Director
    from colabgram.fonts import register_fonts

    register_fonts()  # as render does: Pango must see the bundled fonts before any Text
    script = normalize_script({**data, "format": fmt})
    width, height = FRAMES[fmt]
    with tempconfig({"frame_width": width, "frame_height": height, "media_dir": str(tmp_path)}):
        Director(_Stub(), script).run(script["scenes"])


@pytest.mark.parametrize(("fmt", "theme"), [("landscape", "aurora"), ("vertical", "ink"), ("square", "candy")])
def test_every_primitive_builds_in_every_format(fmt, theme, media):
    _direct({**SCRIPT, "theme": theme}, fmt, media)


@pytest.mark.parametrize("index", range(len(TEMPLATES)))
def test_template_axes_scenes_build(index, media):
    topic_id = sorted(TEMPLATES)[index]
    data = yaml.safe_load((ROOT / "src/colabgram/library/math" / f"{topic_id}.yaml").read_text("utf-8"))
    data.pop("topic")
    data.pop("voice", None)  # no TTS here
    data.pop("music", None)
    data["scenes"] = [s for s in data["scenes"] if next(iter(s)).startswith("axes")]
    themes = ("aurora", "synth", "ink", "neon", "cyber", "candy")
    data["theme"] = themes[index % len(themes)]
    _direct(data, tuple(FRAMES)[index % 3], media)


# -- L18 render defects (T8b): sweeps move, live formulas read well, nothing tiny or overlapping ---
def test_blend_returns_plain_floats_that_bind_into_a_valid_expression():
    from manim import rate_functions

    from colabgram.axes.spec import bind, blend
    from colabgram.safe_math import compile_expression

    values = blend({"m": 1.0, "b": 0.0}, {"m": -2.0, "b": 0.0}, rate_functions.ease_in_out_sine(0.5))
    assert all(type(v) is float for v in values.values())
    assert compile_expression(bind("m*x + b", values))(2.0) == pytest.approx(-1.0)


@pytest.mark.parametrize(
    ("tex", "values", "expected"),
    [
        ("y = {m}x + {b}", {"m": 1.0, "b": 0.0}, "y = x"),
        ("y = {m}x + {b}", {"m": 2.0, "b": -3.0}, "y = 2x - 3"),
        ("y = {m}x + {b}", {"m": -1.0, "b": 2.0}, "y = -x + 2"),
        ("y = {m}x + {b}", {"m": 0.0, "b": 3.0}, "y = 3"),
        ("y = {m}x + {b}", {"m": 0.0, "b": 0.0}, "y = 0"),
        ("y = {m}x + {b}", {"m": -2.0, "b": -3.0}, "y = -2x - 3"),
        ("y = {m}x + {b}", {"m": 0.5, "b": 0.05}, "y = 0.5x + 0.05"),
        ("y = {a}x^2 - 1", {"a": 1.0}, "y = x^2 - 1"),
        ("y = {a}x^2 - 1", {"a": 0.0}, "y = -1"),
        ("y = {a}x^2 - 1", {"a": 0.456}, "y = 0.46x^2 - 1"),
        ("y = {a}x^2 - 1", {"a": 10.0}, "y = 10x^2 - 1"),
        ("y = x^2 + {c}", {"c": 0.0}, "y = x^2"),
        ("y = x^2 + {c}", {"c": -3.0}, "y = x^2 - 3"),
        ("y = x^2 + {b}x", {"b": -1.0}, "y = x^2 - x"),
        ("y = x^2 + {b}x", {"b": 0.0}, "y = x^2"),
        ("y = x^2 + {b}x", {"b": 2.5}, "y = x^2 + 2.5x"),
    ],
)
def test_live_tex_simplifies_unit_and_zero_coefficients(tex, values, expected):
    from colabgram.axes.spec import live_tex

    assert live_tex(tex, values) == expected
    MathTextParser("path").parse(f"${expected}$")


class _Scene(_Stub):
    """A stub that keeps the scene's mobject list, like manim's Scene does."""

    def __init__(self, probe=None) -> None:  # noqa: ANN001
        super().__init__()
        self.mobjects: list = []
        self.probe = probe

    def add(self, *mobs):  # noqa: ANN002
        for mob in mobs:
            if mob in self.mobjects:
                self.mobjects.remove(mob)
            self.mobjects.append(mob)

    def remove(self, *mobs):  # noqa: ANN002
        for mob in mobs:
            if mob in self.mobjects:
                self.mobjects.remove(mob)

    bring_to_front = add

    def get_mobject_family_members(self):
        return [part for mob in self.mobjects for part in mob.get_family()]

    def play(self, *anims, run_time=None, **_):  # noqa: ANN001, ANN002
        from manim.animation.animation import prepare_animation

        prepared = [prepare_animation(a) for a in anims]
        for anim in prepared:
            anim._setup_scene(self)
            anim.begin()
            if anim.mobject not in self.get_mobject_family_members():  # as Scene.play does
                self.add(anim.mobject)
        if self.probe is not None:
            self.probe(self, prepared)
        for alpha in (0.3, 1.0):
            for anim in prepared:
                anim.interpolate(alpha)
        for anim in prepared:
            anim.finish()
            anim.clean_up_from_scene(self)
        self.renderer.time += run_time or 1.0


def _stages(scenes: list, fmt: str, media, probe=None, theme: str = "aurora") -> list:  # noqa: ANN001
    """Run each scene's handler on a stub scene; return the stage each one leaves."""
    from manim import tempconfig

    from colabgram.director import Director
    from colabgram.fonts import register_fonts
    from colabgram.handlers import HANDLERS

    register_fonts()
    script = normalize_script({"theme": theme, "format": fmt, "scenes": scenes})
    width, height = FRAMES[fmt]
    stages = []
    with tempconfig({"frame_width": width, "frame_height": height, "media_dir": str(media)}):
        d = Director(_Scene(probe), script)
        for item in script["scenes"]:
            HANDLERS[item["type"]](d, **item["params"])
            stages.append((d, d.stage.copy(), item["params"]))  # the next scene sweeps the stage away
    return stages


def _template_scenes(topic_id: str, kind: str) -> list:
    data = yaml.safe_load((ROOT / "src/colabgram/library/math" / f"{topic_id}.yaml").read_text("utf-8"))
    return [{kind: s[kind]} for s in data["scenes"] if kind in s]


def _natural(tex: str):  # noqa: ANN202
    from colabgram.mathtext import build_equation

    return build_equation(tex, "#ffffff", [], "#ffffff", scale=1.0)[0]


@pytest.mark.parametrize("topic_id", ["linear_functions", "quadratic_parabola"])
def test_sweep_moves_the_graph_and_formula_that_are_on_screen(topic_id, media):
    from manim import UpdateFromAlphaFunc

    seen = []

    def probe(scene, anims):  # noqa: ANN001
        sweeps = [a for a in anims if isinstance(a, UpdateFromAlphaFunc)]
        if not sweeps:
            return
        on_screen = scene.get_mobject_family_members()
        live = sweeps[0].mobject
        graph, formula = live[0], live[2]
        assert graph in on_screen and formula in on_screen
        before = graph.points.copy(), [m.points.copy() for m in formula.family_members_with_points()]
        sweeps[0].interpolate(0.5)
        after = graph.points, [m.points for m in formula.family_members_with_points()]
        curve_moved = before[0].shape != after[0].shape or not np.allclose(before[0], after[0])
        formula_changed = len(before[1]) != len(after[1]) or any(
            a.shape != b.shape or not np.allclose(a, b) for a, b in zip(before[1], after[1])
        )
        seen.append((curve_moved, formula_changed))

    import numpy as np

    _stages(_template_scenes(topic_id, "axes_sweep"), "landscape", media, probe)
    assert seen and all(moved for moved, _ in seen), seen
    assert all(changed for _, changed in seen), seen


@pytest.mark.parametrize(
    ("topic_id", "kind", "slots"),
    [
        ("linear_functions", "axes_sweep", {"graph": 0, "glow": 1, "formula": 2, "marker": 3}),
        ("quadratic_parabola", "axes_sweep", {"graph": 0, "glow": 1, "formula": 2, "marker": 3}),
        ("derivatives", "axes_tangent", {"secant": 0, "readout": 1}),
    ],
)
def test_live_step_leaves_no_ghost_of_its_start_on_screen(topic_id, kind, slots, media):
    """L22: manim's Cairo renderer keeps the flattened family it collected at begin() as the
    moving mobjects of the whole play() and the camera re-collects their families every frame;
    parts swapped out of a live group must not stay drawn over the live ones."""
    from manim import UpdateFromAlphaFunc
    from manim.utils.family import extract_mobject_family_members

    ghosts = []

    def probe(scene, anims):  # noqa: ANN001
        steps = [a for a in anims if isinstance(a, UpdateFromAlphaFunc)]
        if not steps:
            return
        live = steps[0].mobject
        moving = extract_mobject_family_members(scene.mobjects)  # kept for the whole play()
        start = {name: {id(m) for m in live[i].family_members_with_points()} for name, i in slots.items()}
        steps[0].interpolate(0.5)
        drawn = {id(m) for m in extract_mobject_family_members(moving, only_those_with_points=True)}
        for name, i in slots.items():
            now = {id(m) for m in live[i].family_members_with_points()}
            on_screen = drawn & (start[name] | now)
            ghosts.append((name, len(on_screen - now), now <= drawn))

    _stages(_template_scenes(topic_id, kind), "landscape", media, probe)
    assert ghosts
    assert all(stale == 0 and shown for _, stale, shown in ghosts), ghosts


def _labels(mob) -> list:  # noqa: ANN001
    """Every text-like part: Text objects and formula glyph paths (build_equation leaves)."""
    from manim import Text, VMobject

    found = []
    for part in mob.get_family():
        if isinstance(part, Text):
            found.append(part)
        elif type(part) is VMobject and part.has_points() and part.get_fill_opacity() > 0 \
                and part.get_stroke_width() == 0:
            found.append(part)
    return found


def _overlap(a, b) -> bool:  # noqa: ANN001
    return not (
        a.get_right()[0] <= b.get_left()[0] or b.get_right()[0] <= a.get_left()[0]
        or a.get_top()[1] <= b.get_bottom()[1] or b.get_top()[1] <= a.get_bottom()[1]
    )


def _inside_frame(mob, fmt: str, margin: float = 0.0) -> bool:  # noqa: ANN001
    width, height = FRAMES[fmt]
    return (mob.get_left()[0] >= -width / 2 + margin and mob.get_right()[0] <= width / 2 - margin
            and mob.get_bottom()[1] >= -height / 2 + margin and mob.get_top()[1] <= height / 2 - margin)


@pytest.mark.parametrize("fmt", list(FRAMES))
@pytest.mark.parametrize("topic_id", ["logarithms", "cartesian_coordinates"])
def test_axes_labels_never_overlap_and_stay_in_frame(topic_id, fmt, media):
    for _, stage, _ in _stages(_template_scenes(topic_id, "axes"), fmt, media):
        labels = _labels(stage)
        clashes = [(i, j) for i in range(len(labels)) for j in range(i + 1, len(labels))
                   if _overlap(labels[i], labels[j])]
        assert not clashes, [(getattr(labels[i], "text", "tex"), getattr(labels[j], "text", "tex"))
                             for i, j in clashes]
        assert all(_inside_frame(label, fmt) for label in labels)


# -- optional axis names (v0.5.2 T8 d): physics plots read V/I, v/c and gamma; default stays x/y ---------
def _axis_names(stage):  # noqa: ANN001, ANN202
    """(x name, y name, x axis, y axis) of an ``axes`` stage: the names close the scenery."""
    scenery, lines = stage[0], stage[1]
    return scenery[-2], scenery[-1], lines[0], lines[1]


def _shape(mob):  # noqa: ANN001, ANN202
    """Glyph outline normalized for position and size (compares the drawn text)."""
    import numpy as np

    points = np.vstack([m.points for m in mob.family_members_with_points()])
    return (points - mob.get_center()) / mob.height


def _assert_named(stage, x_tex: str, y_tex: str) -> None:  # noqa: ANN001
    """The axis names show ``x_tex``/``y_tex`` at glyph scale 0.55, the x name just above the
    left of the x axis end, the y name just right of the y axis top (as the plain x/y always sat)."""
    import numpy as np
    from manim import DOWN, LEFT, RIGHT, UP

    x_name, y_name, x_axis, y_axis = _axis_names(stage)
    for mob, tex in ((x_name, x_tex), (y_name, y_tex)):
        natural = _natural(tex)
        assert mob.height == pytest.approx(natural.height * 0.55)
        assert _shape(mob).shape == _shape(natural).shape
        assert np.allclose(_shape(mob), _shape(natural), atol=1e-6)
    assert np.allclose(x_name.get_corner(DOWN + RIGHT), x_axis.get_end() + (UP + LEFT) * 0.08)
    assert np.allclose(y_name.get_left(), y_axis.get_end() + RIGHT * 0.12 + DOWN * 0.1)


NAMED = [
    {"axes": {"curves": ["x/3", "x/6"], "labels": ["R = 3\\ \\Omega", "R = 6\\ \\Omega"],
              "points": [[6, 2], [12, 4]], "x_range": [0, 13], "y_range": [0, 5], "grid": False,
              "x_label": "V", "y_label": "I", "caption": "Corriente frente a voltaje"}},
    {"axes": {"curves": ["1/sqrt(1 - x**2)"], "labels": ["\\gamma"], "points": [[0.8, 1.67], [0.99, 7.09]],
              "x_range": [0, 0.99], "y_range": [0, 8], "x_label": "v/c", "y_label": "\\gamma",
              "caption": "γ crece sin límite"}},
    {"axes": {"curves": ["x**2"], "labels": ["y = x^2"], "points": [[2, 4]],
              "x_label": "tiempo (s)", "y_label": "posición (m)"}},
]


@pytest.mark.parametrize("fmt", list(FRAMES))
def test_axis_names_are_drawn_where_x_and_y_were(fmt, media):
    names = [("V", "I"), ("v/c", "\\gamma"), ("tiempo (s)", "posición (m)")]
    for (_, stage, _), (x_tex, y_tex) in zip(_stages(NAMED, fmt, media), names):
        _assert_named(stage, x_tex, y_tex)


@pytest.mark.parametrize("fmt", list(FRAMES))
def test_axis_names_fit_and_overlap_no_tick_number_or_label(fmt, media):
    for _, stage, _ in _stages(NAMED, fmt, media):
        x_name, y_name, _, _ = _axis_names(stage)
        names = [*x_name.family_members_with_points(), *y_name.family_members_with_points()]
        others = [m for m in _labels(stage) if m not in names]
        assert others
        clashes = [m for n in names for m in others if _overlap(n, m)]
        assert not clashes, [getattr(m, "text", "tex") for m in clashes]
        assert all(_inside_frame(n, fmt) for n in names)


@pytest.mark.parametrize("fmt", list(FRAMES))
@pytest.mark.parametrize("topic_id", ["cartesian_coordinates", "logarithms"])
def test_axes_without_names_still_read_x_and_y(topic_id, fmt, media):
    """Pin: the Math templates set no names; their axes keep the plain x and y in place."""
    scenes = _template_scenes(topic_id, "axes") + [{"axes": None}, {"axes": "x**2"}]
    for _, stage, params in _stages(scenes, fmt, media):
        assert params["x_label"] is None and params["y_label"] is None
        _assert_named(stage, "x", "y")


@pytest.mark.parametrize("topic_id", sorted(TEMPLATES))
def test_axes_text_stays_readable_at_480p(topic_id, media):
    """Tick labels and tags keep font size 24 (~14 px digits at 854x480), captions 28+."""
    from manim import Text

    kinds = {next(iter(s)) for s in yaml.safe_load(
        (ROOT / "src/colabgram/library/math" / f"{topic_id}.yaml").read_text("utf-8"))["scenes"]}
    scenes = [s for kind in sorted(k for k in kinds if k.startswith("axes"))
              for s in _template_scenes(topic_id, kind)]
    for _, stage, params in _stages(scenes, "landscape", media):
        texts = [t for t in stage.get_family() if isinstance(t, Text)]
        assert texts
        small = [(t.text, round(t.font_size, 1)) for t in texts if t.font_size < 23.9]
        assert not small
        if params.get("caption"):
            caption = next(t for t in texts if t.text.replace("\n", "") == "".join(
                params["caption"].split()))  # Text.text drops the spaces
            assert caption.font_size >= 28


def _series_pieces(labels: list) -> list:
    return [p if k == 0 or p.lstrip().startswith(("-", "+")) else "+ " + p for k, p in enumerate(labels)]


@pytest.mark.parametrize("fmt", list(FRAMES))
@pytest.mark.parametrize("topic_id", ["fourier_series", "taylor_series"])
def test_series_header_terms_are_large_centered_and_in_frame(topic_id, fmt, media):
    for d, stage, params in _stages(_template_scenes(topic_id, "axes_series"), fmt, media):
        header = stage[-4]  # formula, glow, curve, caption close the stage
        pieces = _series_pieces(params["labels"])
        shown = list(header.submobjects)
        assert 1 <= len(shown) <= len(pieces)
        terms = shown[1:] if len(shown) < len(pieces) else shown  # a leading \cdots stands for the rest
        assert terms
        for mob, tex in zip(reversed(terms), reversed(pieces)):
            assert mob.height / _natural(tex).height >= 0.6, (tex, mob.height)
        assert _inside_frame(header, fmt, margin=0.5)
        assert abs(header.get_center()[0] - d.stage_center[0]) < 0.05


def test_riemann_result_is_large(media):
    scenes = _template_scenes("riemann_sums", "axes_area")
    (_, stage, params), = _stages(scenes, "landscape", media)
    result = stage[4]
    a, b = params["interval"]
    tex = f"\\int_{{{a:g}}}^{{{b:g}}} f(x)\\,dx = 9"
    assert result.height / _natural(tex).height >= 0.6


def test_normal_density_formula_is_large(media):
    from colabgram.axes.handlers import FORMULAS

    scenes = [s for s in _template_scenes("probability_distributions", "axes_dist")
              if s["axes_dist"]["kind"] == "normal"]
    (_, stage, _), = _stages(scenes, "landscape", media)
    formula = stage[2][0]
    assert formula.height / _natural(FORMULAS["normal"]).height >= 0.6


@pytest.mark.parametrize("fmt", list(FRAMES))
def test_sampling_panel_names_stand_apart_from_their_bars(fmt, media):
    from manim import ManimColor

    for _, stage, _ in _stages(_template_scenes("central_limit_theorem", "axes_sampling"), fmt, media):
        for name, bars in ((stage[3], stage[2]), (stage[6], stage[7])):
            fills = {ManimColor(bar.get_fill_color()).to_hex() for bar in bars}
            assert ManimColor(name.get_fill_color()).to_hex() not in fills
            assert not any(_overlap(name, bar) for bar in bars if bar.get_fill_opacity() > 0)
