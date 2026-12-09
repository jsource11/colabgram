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


class ExpressionError(ValueError):
    pass


def _check(node: ast.AST) -> None:
    if isinstance(node, ast.Expression):
        _check(node.body)
    elif isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
        _check(node.left)
        _check(node.right)
    elif isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
        _check(node.operand)
    elif isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        pass
    elif isinstance(node, ast.Name) and (node.id == "x" or node.id in _CONSTS):
        pass
    elif (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in _FUNCS
        and not node.keywords
    ):
        for arg in node.args:
            _check(arg)
    else:
        allowed = ", ".join(sorted([*_FUNCS, *_CONSTS]))
        raise ExpressionError(
            f"unsupported element '{ast.unparse(node)}'; use x, numbers, + - * / ** %, and: {allowed}"
        )


def _eval(node: ast.AST, x: float) -> float:
    if isinstance(node, ast.Expression):
        return _eval(node.body, x)
    if isinstance(node, ast.BinOp):
        return _BINOPS[type(node.op)](_eval(node.left, x), _eval(node.right, x))
    if isinstance(node, ast.UnaryOp):
        return _UNARY[type(node.op)](_eval(node.operand, x))
    if isinstance(node, ast.Constant):
        # Floats only: integer ** would run unbounded arbitrary-precision math.
        return float(node.value)
    if isinstance(node, ast.Name):
        return x if node.id == "x" else _CONSTS[node.id]
    assert isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    return _FUNCS[node.func.id](*(_eval(a, x) for a in node.args))


def compile_expression(source: str) -> Callable[[float], float]:
    """Return ``f(x)`` for a whitelisted math expression, or raise ExpressionError."""
    try:
        tree = ast.parse(source, mode="eval")
    except SyntaxError as exc:
        raise ExpressionError(f"invalid expression '{source}': {exc.msg}") from None
    _check(tree)
    return lambda x: float(_eval(tree, x))
