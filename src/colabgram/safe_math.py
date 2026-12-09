"""Safe evaluation of plot expressions such as ``"sin(x) * x**2"``.

Scripts may come from users, AI generators or a future Studio, so expressions are
parsed with ``ast`` against a whitelist instead of being passed to ``eval``.
"""

from __future__ import annotations

import ast
import math
from typing import Callable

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


class ExpressionError(ValueError):
    pass


def _check(node: ast.AST, depth: int = 0) -> None:
    if depth > MAX_DEPTH:
        raise ExpressionError(f"expression is nested deeper than {MAX_DEPTH} levels")
    if isinstance(node, ast.Expression):
        _check(node.body, depth + 1)
    elif isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
        _check(node.left, depth + 1)
        _check(node.right, depth + 1)
    elif isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
        _check(node.operand, depth + 1)
    elif isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        pass
    elif isinstance(node, ast.Name) and (node.id == "x" or node.id in _CONSTS):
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
            _check(arg, depth + 1)
    else:
        allowed = ", ".join(sorted([*_FUNCS, *_CONSTS]))
        raise ExpressionError(
            f"unsupported element '{ast.unparse(node)}'; use x, numbers, + - * / ** %, and: {allowed}"
        )


def _eval(node: ast.AST, x: float) -> float:
    if isinstance(node, ast.Expression):
        return _eval(node.body, x)
    if isinstance(node, ast.BinOp):
        result = _BINOPS[type(node.op)](_eval(node.left, x), _eval(node.right, x))
        if isinstance(result, complex):  # e.g. (-8) ** 0.5
            raise ValueError("complex result")
        return result
    if isinstance(node, ast.UnaryOp):
        return _UNARY[type(node.op)](_eval(node.operand, x))
    if isinstance(node, ast.Constant):
        # Floats only: integer ** would run unbounded arbitrary-precision math.
        return float(node.value)
    if isinstance(node, ast.Name):
        return x if node.id == "x" else _CONSTS[node.id]
    assert isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    # float(): floor/ceil return ints, and int ** int is unbounded big-int math.
    return float(_FUNCS[node.func.id](*(_eval(a, x) for a in node.args)))


def compile_expression(source: str) -> Callable[[float], float]:
    """Return ``f(x)`` for a whitelisted math expression, or raise ExpressionError."""
    if len(source) > MAX_LENGTH:
        raise ExpressionError(f"expression is longer than {MAX_LENGTH} characters")
    try:
        tree = ast.parse(source, mode="eval")
    except SyntaxError as exc:
        raise ExpressionError(f"invalid expression '{source}': {exc.msg}") from None
    except (RecursionError, MemoryError):
        raise ExpressionError("expression is too deeply nested") from None
    _check(tree)
    return lambda x: float(_eval(tree, x))


def sample_domain(source: str, x_min: float, x_max: float) -> tuple[list[float], list[float]]:
    """Evaluate ``source`` across [x_min, x_max]; raise ExpressionError where undefined."""
    f = compile_expression(source)
    xs = [x_min + (x_max - x_min) * i / (DOMAIN_SAMPLES - 1) for i in range(DOMAIN_SAMPLES)]
    ys = []
    for x in xs:
        try:
            y = f(x)
        except (ValueError, ZeroDivisionError, OverflowError, TypeError):
            y = math.nan
        if not math.isfinite(y):
            raise ExpressionError(
                f"'{source}' is undefined at x={x:.3g} inside range [{x_min:g}, {x_max:g}]"
            )
        if abs(y) > MAX_MAGNITUDE:
            raise ExpressionError(
                f"'{source}' exceeds {MAX_MAGNITUDE:g} in magnitude at x={x:.3g}"
            )
        ys.append(y)
    return xs, ys
