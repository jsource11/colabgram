"""Safe evaluation of plot expressions such as ``"sin(x) * x**2"``.

Scripts may come from users, AI generators or a future Studio, so expressions are
parsed with ``ast`` against a whitelist instead of being passed to ``eval``.
"""

from __future__ import annotations

import ast
import math
from typing import Callable, Sequence

_FUNCS: dict[str, Callable[..., float]] = {
    name: getattr(math, name)
    for name in (
        "sin", "cos", "tan", "asin", "acos", "atan", "sinh", "cosh", "tanh",
        "exp", "log", "log10", "log2", "sqrt", "floor", "ceil",
    )
}
_FUNCS["abs"] = abs
_ARITY: dict[str, tuple[int, int]] = {name: (1, 1) for name in _FUNCS}
_ARITY["log"] = (1, 2)
_CONSTS = {"pi": math.pi, "e": math.e, "tau": math.tau}

_BINOPS = {
    ast.Add: lambda a, b: a + b,
    ast.Sub: lambda a, b: a - b,
    ast.Mult: lambda a, b: a * b,
    ast.Div: lambda a, b: a / b,
    ast.Pow: lambda a, b: a**b,
    ast.Mod: lambda a, b: a % b,
}
_UNARY = {ast.USub: lambda a: -a, ast.UAdd: lambda a: a}


MAX_LENGTH = 400
MAX_DEPTH = 40
MAX_MAGNITUDE = 1e12  # beyond this, axis maths loses precision or overflows
DOMAIN_SAMPLES = 401  # odd, so symmetric ranges sample x = 0
GRID_MIN, GRID_MAX = 2, 60  # z = f(x, y) samples per side


class ExpressionError(ValueError):
    pass


def _check(node: ast.AST, names: tuple[str, ...], depth: int = 0) -> None:
    """Raise ExpressionError unless ``node`` uses only the whitelist and ``names``."""
    if depth > MAX_DEPTH:
        raise ExpressionError(f"expression is nested deeper than {MAX_DEPTH} levels")
    if isinstance(node, ast.Expression):
        _check(node.body, names, depth + 1)
    elif isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
        _check(node.left, names, depth + 1)
        _check(node.right, names, depth + 1)
    elif isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
        _check(node.operand, names, depth + 1)
    elif isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        pass
    elif isinstance(node, ast.Name) and (node.id in names or node.id in _CONSTS):
        pass
    elif (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in _FUNCS
        and not node.keywords
        and not any(isinstance(a, ast.Starred) for a in node.args)
    ):
        low, high = _ARITY[node.func.id]
        if not low <= len(node.args) <= high:
            expected = str(low) if low == high else f"{low} or {high}"
            raise ExpressionError(
                f"{node.func.id}() takes {expected} argument(s), got {len(node.args)}"
            )
        for arg in node.args:
            _check(arg, names, depth + 1)
    else:
        allowed = ", ".join(sorted([*_FUNCS, *_CONSTS]))
        variables = ", ".join(names)
        raise ExpressionError(
            f"unsupported element '{ast.unparse(node)}'; use {variables}, numbers, + - * / ** %, and: {allowed}"
        )


def _eval(node: ast.AST, env: dict[str, float]) -> float:
    if isinstance(node, ast.Expression):
        return _eval(node.body, env)
    if isinstance(node, ast.BinOp):
        result = _BINOPS[type(node.op)](_eval(node.left, env), _eval(node.right, env))
        if isinstance(result, complex):  # e.g. (-8) ** 0.5
            raise ValueError("complex result")
        return result
    if isinstance(node, ast.UnaryOp):
        return _UNARY[type(node.op)](_eval(node.operand, env))
    if isinstance(node, ast.Constant):
        # Floats only: integer ** would run unbounded arbitrary-precision math.
        return float(node.value)
    if isinstance(node, ast.Name):
        return env[node.id] if node.id in env else _CONSTS[node.id]
    assert isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    # float(): floor/ceil return ints, and int ** int is unbounded big-int math.
    return float(_FUNCS[node.func.id](*(_eval(a, env) for a in node.args)))


def _parse(source: str, names: tuple[str, ...]) -> ast.Expression:
    """Parse and whitelist-check ``source`` over the variables ``names``."""
    if len(source) > MAX_LENGTH:
        raise ExpressionError(f"expression is longer than {MAX_LENGTH} characters")
    try:
        tree = ast.parse(source, mode="eval")
    except SyntaxError as exc:
        raise ExpressionError(f"invalid expression '{source}': {exc.msg}") from None
    except (RecursionError, MemoryError):
        raise ExpressionError("expression is too deeply nested") from None
    _check(tree, names)
    return tree


def compile_expression(source: str) -> Callable[[float], float]:
    """Return ``f(x)`` for a whitelisted math expression, or raise ExpressionError."""
    tree = _parse(source, ("x",))
    return lambda x: float(_eval(tree, {"x": x}))


def _validated(source: str, tree: ast.Expression, env: dict[str, float], inside: str) -> float:
    """Evaluate at ``env``; raise ExpressionError if undefined, infinite or too large."""
    try:
        value = float(_eval(tree, env))
    except (ValueError, ZeroDivisionError, OverflowError, TypeError):
        value = math.nan
    point = ", ".join(f"{name}={v:.3g}" for name, v in env.items())
    if not math.isfinite(value):
        raise ExpressionError(f"'{source}' is undefined at {point} inside range {inside}")
    if abs(value) > MAX_MAGNITUDE:
        raise ExpressionError(f"'{source}' exceeds {MAX_MAGNITUDE:g} in magnitude at {point}")
    return value


def _linspace(lo: float, hi: float, n: int) -> list[float]:
    return [lo + (hi - lo) * i / (n - 1) for i in range(n)]


def _check_count(n: object, low: int, high: int, what: str) -> None:
    if isinstance(n, bool) or not isinstance(n, int) or not low <= n <= high:
        raise ExpressionError(f"{what} must be an integer between {low} and {high}, got {n!r}")


def sample_domain(source: str, x_min: float, x_max: float) -> tuple[list[float], list[float]]:
    """Evaluate ``source`` across [x_min, x_max]; raise ExpressionError where undefined."""
    tree = _parse(source, ("x",))
    xs = _linspace(x_min, x_max, DOMAIN_SAMPLES)
    inside = f"[{x_min:g}, {x_max:g}]"
    ys = [_validated(source, tree, {"x": x}, inside) for x in xs]
    return xs, ys


def sample_grid(
    source: str, x_range: tuple[float, float], y_range: tuple[float, float], n: int
) -> tuple[list[float], list[float], list[list[float]]]:
    """Sample z = f(x, y) on an n x n grid: ``(xs, ys, zs)`` with ``zs[i][j] = f(xs[i], ys[j])``."""
    _check_count(n, GRID_MIN, GRID_MAX, "grid size")
    tree = _parse(source, ("x", "y"))
    (x_min, x_max), (y_min, y_max) = x_range, y_range
    xs, ys = _linspace(x_min, x_max, n), _linspace(y_min, y_max, n)
    inside = f"x [{x_min:g}, {x_max:g}], y [{y_min:g}, {y_max:g}]"
    zs = [[_validated(source, tree, {"x": x, "y": y}, inside) for y in ys] for x in xs]
    return xs, ys, zs


def sample_curve(
    sources: Sequence[str], t_range: tuple[float, float], n: int
) -> tuple[list[float], list[tuple[float, float, float]]]:
    """Sample the 3D curve (x(t), y(t), z(t)) at n values of t: ``(ts, points)``."""
    if isinstance(sources, str) or not isinstance(sources, Sequence) or len(sources) != 3 or not all(isinstance(s, str) for s in sources):
        raise ExpressionError("a 3D curve needs three expressions x(t), y(t), z(t)")
    _check_count(n, 2, DOMAIN_SAMPLES, "curve samples")
    t_min, t_max = t_range
    ts = _linspace(t_min, t_max, n)
    inside = f"[{t_min:g}, {t_max:g}]"
    columns = []
    for component, source in zip("xyz", sources):
        try:
            tree = _parse(source, ("t",))
            columns.append([_validated(source, tree, {"t": t}, inside) for t in ts])
        except ExpressionError as exc:
            raise ExpressionError(f"{component}(t): {exc}") from None
    return ts, list(zip(*columns))
