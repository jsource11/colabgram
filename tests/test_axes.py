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
            "x_range": [-5.0, 5.0], "y_range": None, "caption": None}),
        ({"axes": "x**2"}, {
            "curves": ["x**2"], "labels": [], "points": [], "guides": True, "grid": True,
            "quadrants": False, "mirror": False, "inverse_label": None,
            "x_range": [-5.0, 5.0], "y_range": None, "caption": None}),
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
         "quadrants, mirror, inverse_label, x_range, y_range, caption"),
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
                  "x_range": [-3.0, 3.0], "y_range": [-3.0, 8.0], "caption": "inversas"}},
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
