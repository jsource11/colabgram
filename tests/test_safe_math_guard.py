"""Guard for plot expressions coming from untrusted scripts (Risk: item 2)."""

from __future__ import annotations

import multiprocessing as mp

import pytest

from colabgram.primitives import ScriptError, normalize_scene
from colabgram.safe_math import ExpressionError, compile_expression


def _run(expr, q):
    try:
        compile_expression(expr)(2.0)
        q.put("ok")
    except Exception as e:  # noqa: BLE001
        q.put(type(e).__name__)


@pytest.mark.parametrize(
    "expr",
    [
        "floor(9.0)**floor(9.0)**floor(9.0)**floor(9.0)",
        "ceil(x+10)**ceil(x+10)**ceil(x+10)**ceil(x+10)",
        "floor(1e300)**floor(1e300)",
    ],
)
def test_int_returning_funcs_cannot_hang(expr):
    ctx = mp.get_context("spawn")
    q = ctx.Queue()
    p = ctx.Process(target=_run, args=(expr, q))
    p.start()
    p.join(15)  # spawn start-up included; the hang it guards against never returns
    hung = p.is_alive()
    p.kill()
    assert not hung, f"{expr} did not finish in 15s"


@pytest.mark.parametrize("expr", ["-" * 3000 + "x", "x" + "+x" * 5000, "x" + "**x" * 3000])
def test_deep_expressions_are_script_errors(expr):
    with pytest.raises(ScriptError, match=r"^scene 1 \(plot\): parameter 'fn'"):
        normalize_scene(0, {"plot": expr})


def test_short_but_deep_expression_hits_depth_limit():
    with pytest.raises(ScriptError, match=r"nested deeper than 40 levels"):
        normalize_scene(0, {"plot": "-" * 60 + "x"})


@pytest.mark.parametrize("expr", ["sin()", "sin(x, x)", "log(x, 2, 3)"])
def test_wrong_arity_rejected_at_validation(expr):
    with pytest.raises(ExpressionError, match="argument"):
        compile_expression(expr)


def test_log_with_base_is_allowed():
    assert compile_expression("log(x, 2)")(8.0) == pytest.approx(3.0)


@pytest.mark.parametrize(
    ("scene", "message"),
    [
        ({"plot": {"fn": "log(x)", "range": [-3, 3]}}, "is undefined at x=-3"),
        ({"plot": {"fn": "1/x", "range": [-1, 1]}}, "is undefined at x="),
    ],
)
def test_domain_checked_before_rendering(scene, message):
    with pytest.raises(ScriptError, match=r"^scene 1 \(plot\): parameter 'fn' '.*' " + message):
        normalize_scene(0, scene)


@pytest.mark.parametrize(
    "expr",
    [
        "__import__('os').system('id')", "x.__class__", "(lambda: 1)()",
        "[i for i in range(3)]", "x[0]", "f'{x}'", "(y:=1)", "open('f')",
        "sin(x=1)", "sin(*[x])", "__builtins__",
    ],
)
def test_escape_attempts_rejected(expr):
    with pytest.raises(ScriptError, match=r"^scene 1 \(plot\): parameter 'fn'"):
        normalize_scene(0, {"plot": expr})


@pytest.mark.parametrize("expr", ["x**0.5", "(-8)**(1/3)", "sin((x-5)**0.5)", "((x-5)**0.5)%2"])
def test_complex_results_are_script_errors(expr):
    with pytest.raises(ScriptError, match=r"^scene 1 \(plot\): parameter 'fn' .*undefined"):
        normalize_scene(0, {"plot": {"fn": expr, "range": [-3, 3]}})


def test_sqrt_power_on_positive_range_still_ok():
    normalize_scene(0, {"plot": {"fn": "x**0.5", "range": [0, 4]}})


@pytest.mark.parametrize("rng", [[0.0, 1e-300], [-1e308, 1e308], [0, 1e7]])
def test_degenerate_or_huge_ranges_rejected(rng):
    with pytest.raises(
        ScriptError, match=r"parameter 'range' must be \[min, max\] with min < max"
    ):
        normalize_scene(0, {"plot": {"fn": "x", "range": rng}})


@pytest.mark.parametrize("ys", [[0.0, 3e-12], [5.0, 5.0], [-1e-308, 1e-308]])
def test_tiny_value_spans_get_a_drawable_axis(ys):
    import math

    from colabgram.director import _nice_step, _y_bounds

    lo, hi = _y_bounds(ys)
    assert hi - lo >= 1.0
    step = _nice_step(hi - lo)
    assert math.isfinite(step) and (hi - lo) / step <= 12


@pytest.mark.parametrize("expr", ["1e17", "exp(40)", "1e308*sin(x)"])
def test_huge_magnitudes_fail_before_rendering(expr):
    with pytest.raises(ScriptError, match=r"^scene 1 \(plot\): parameter 'fn' .* exceeds 1e\+12"):
        normalize_scene(0, {"plot": expr})


def test_large_but_drawable_magnitude_still_ok():
    normalize_scene(0, {"plot": "1e11*sin(x)"})
