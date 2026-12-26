"""safe_math for 3D: z = f(x, y) grids and x(t), y(t), z(t) curves (S3, Risk: item 2)."""

from __future__ import annotations

import math
import re

import pytest

from colabgram.safe_math import (
    MAX_DEPTH,
    MAX_LENGTH,
    ExpressionError,
    compile_expression,
    sample_curve,
    sample_domain,
    sample_grid,
)


# -- plot path unchanged -----------------------------------------------------------
@pytest.mark.parametrize("name", ["y", "t"])
def test_compile_expression_still_rejects_other_variables(name):
    with pytest.raises(
        ExpressionError, match=rf"^unsupported element '{name}'; use x, numbers, \+ - \* / \*\* %, and: abs, "
    ):
        compile_expression(f"{name} + 1")


def test_plot_expressions_behave_as_before():
    xs, ys = sample_domain("x**2", -1, 1)
    assert len(xs) == 401 and xs[0] == -1 and xs[200] == 0 and xs[-1] == 1
    assert ys[0] == 1 and ys[200] == 0
    with pytest.raises(ExpressionError, match=r"^'1/x' is undefined at x=0 inside range \[-1, 1\]$"):
        sample_domain("1/x", -1, 1)
    with pytest.raises(ExpressionError, match=r"^'exp\(x\)' exceeds 1e\+12 in magnitude at x=27.7$"):
        sample_domain("exp(x)", 0, 30)


# -- sample_grid ---------------------------------------------------------------------
def test_sample_grid_values():
    xs, ys, zs = sample_grid("x - 2*y", (0, 1), (0, 2), 3)
    assert xs == [0.0, 0.5, 1.0]
    assert ys == [0.0, 1.0, 2.0]
    # zs[i][j] = f(xs[i], ys[j])
    assert zs == [[0.0, -2.0, -4.0], [0.5, -1.5, -3.5], [1.0, -1.0, -3.0]]


def test_sample_grid_uses_functions_and_constants():
    _, _, zs = sample_grid("sin(pi*x) + y**2", (0, 1), (-1, 1), 2)
    assert zs[0] == [1.0, 1.0]
    assert zs[1] == pytest.approx([1.0, 1.0])


@pytest.mark.parametrize("n", [1, 61, 0, 2.5, True, "3"])
def test_sample_grid_size_is_bounded(n):
    with pytest.raises(ExpressionError, match=r"^grid size must be an integer between 2 and 60, got "):
        sample_grid("x + y", (0, 1), (0, 1), n)


def test_sample_grid_size_bounds_inclusive():
    assert len(sample_grid("x + y", (0, 1), (0, 1), 2)[2]) == 2
    assert len(sample_grid("x + y", (0, 1), (0, 1), 60)[2]) == 60


def test_sample_grid_syntax_error():
    with pytest.raises(ExpressionError, match=r"^invalid expression 'x \+': "):
        sample_grid("x +", (0, 1), (0, 1), 3)


@pytest.mark.parametrize("src, bad", [("t + x", "t"), ("x.real", "x.real"), ("max(x, y)", "max(x, y)")])
def test_sample_grid_unknown_names_list_x_and_y(src, bad):
    with pytest.raises(
        ExpressionError,
        match=rf"^unsupported element '{re.escape(bad)}'; use x, y, numbers, \+ - \* / \*\* %, and: abs, ",
    ):
        sample_grid(src, (0, 1), (0, 1), 3)


def test_sample_grid_undefined_point_is_named():
    with pytest.raises(
        ExpressionError,
        match=r"^'1/\(x\*y\)' is undefined at x=-1, y=0 inside range x \[-1, 1\], y \[-2, 2\]$",
    ):
        sample_grid("1/(x*y)", (-1, 1), (-2, 2), 3)


def test_sample_grid_complex_result_is_undefined():
    with pytest.raises(ExpressionError, match=r"^'\(x - y\)\*\*0\.5' is undefined at x=0, y=1 "):
        sample_grid("(x - y)**0.5", (0, 1), (0, 1), 2)


def test_sample_grid_infinite_and_too_large():
    with pytest.raises(ExpressionError, match=r"^'exp\(x\*y\)' is undefined at x=1e\+03, y=1e\+03 "):
        sample_grid("exp(x*y)", (0, 1000), (0, 1000), 2)
    with pytest.raises(ExpressionError, match=r"^'exp\(x \+ y\)' exceeds 1e\+12 in magnitude at x=20, y=20$"):
        sample_grid("exp(x + y)", (0, 20), (0, 20), 2)


def test_sample_grid_length_and_depth_limits():
    with pytest.raises(ExpressionError, match=rf"^expression is longer than {MAX_LENGTH} characters$"):
        sample_grid("x" + "+y" * 200, (0, 1), (0, 1), 2)
    with pytest.raises(ExpressionError, match=rf"^expression is nested deeper than {MAX_DEPTH} levels$"):
        sample_grid("-" * 45 + "y", (0, 1), (0, 1), 2)


def test_sample_grid_huge_power_fails_fast():
    with pytest.raises(ExpressionError, match=r"^'9\*\*9\*\*9\*\*9 \+ x' is undefined at x=0, y=0 "):
        sample_grid("9**9**9**9 + x", (0, 1), (0, 1), 2)


# -- sample_curve --------------------------------------------------------------------
def test_sample_curve_values():
    ts, points = sample_curve(["2*t", "1 - t", "t**2"], (0, 2), 3)
    assert ts == [0.0, 1.0, 2.0]
    assert points == [(0.0, 1.0, 0.0), (2.0, 0.0, 1.0), (4.0, -1.0, 4.0)]


def test_sample_curve_helix():
    ts, points = sample_curve(("cos(t)", "sin(t)", "t / tau"), (0, math.pi), 3)
    assert ts == [0.0, math.pi / 2, math.pi]
    assert points[2] == pytest.approx((-1.0, 0.0, 0.5))


@pytest.mark.parametrize("srcs", [["t", "t"], ["t", "t", "t", "t"], "t", None, ["t", None, "t"]])
def test_sample_curve_needs_three_expressions(srcs):
    with pytest.raises(ExpressionError, match=r"^a 3D curve needs three expressions x\(t\), y\(t\), z\(t\)$"):
        sample_curve(srcs, (0, 1), 3)


@pytest.mark.parametrize("n", [1, 402, 2.0, False])
def test_sample_curve_size_is_bounded(n):
    with pytest.raises(ExpressionError, match=r"^curve samples must be an integer between 2 and 401, got "):
        sample_curve(["t", "t", "t"], (0, 1), n)


def test_sample_curve_names_failing_component():
    with pytest.raises(ExpressionError, match=r"^y\(t\): invalid expression 't \*': "):
        sample_curve(["t", "t *", "t"], (0, 1), 3)
    with pytest.raises(
        ExpressionError,
        match=r"^z\(t\): unsupported element 'x'; use t, numbers, \+ - \* / \*\* %, and: abs, ",
    ):
        sample_curve(["t", "t", "x"], (0, 1), 3)
    with pytest.raises(
        ExpressionError, match=r"^x\(t\): 'log\(t\)' is undefined at t=0 inside range \[0, 1\]$"
    ):
        sample_curve(["log(t)", "t", "t"], (0, 1), 3)
    with pytest.raises(
        ExpressionError, match=r"^z\(t\): 'exp\(t\)' exceeds 1e\+12 in magnitude at t=30$"
    ):
        sample_curve(["t", "t", "exp(t)"], (0, 30), 2)


def test_sample_curve_limits():
    with pytest.raises(ExpressionError, match=rf"^x\(t\): expression is longer than {MAX_LENGTH} characters$"):
        sample_curve(["t" + "+t" * 200, "t", "t"], (0, 1), 2)
    with pytest.raises(ExpressionError, match=rf"^y\(t\): expression is nested deeper than {MAX_DEPTH} levels$"):
        sample_curve(["t", "-" * 45 + "t", "t"], (0, 1), 2)
    with pytest.raises(ExpressionError, match=r"^z\(t\): '\(-t\)\*\*0\.5' is undefined at t=1 "):
        sample_curve(["t", "t", "(-t)**0.5"], (0, 1), 2)
