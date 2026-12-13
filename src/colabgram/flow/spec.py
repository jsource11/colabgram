"""Primitive specs of the flow engine (must not import manim).

Flowcharts (steps, an if/else decision, a while loop), an input → process → output
pipeline, a function "machine" and a client/server sequence diagram. Also hosts the
manim-free helpers the renderer draws (node texts, number formatting, message parsing),
so they can be tested without rendering.
"""

from __future__ import annotations

import math
from typing import Any

from ..primitives import Param, Primitive
from ..safe_math import compile_expression

YES, NO = "Sí", "No"  # branch labels of decisions and loops
END = "Fin"  # the exit node of a loop
MAX_STEPS, MAX_STEP_TEXT = 5, 32
MAX_NAME = 16  # start/end nodes, lifeline headers, pipeline stage labels
MAX_BRANCH_TEXT = 30
MAX_VAR = 10
MAX_TURNS, MAX_COUNT = 6, 99
MAX_EXAMPLES, MAX_EXAMPLE_TEXT = 3, 24
MAX_INPUTS, MAX_INPUT, MAX_OUTPUT = 4, 1000, 1e6
MAX_MESSAGES, MAX_MESSAGE_TEXT = 4, 28
ARROWS = {"->": "right", "<-": "left"}  # message direction: left lifeline -> right one


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _short(value: Any, limit: int) -> bool:
    return isinstance(value, str) and bool(value.strip()) and len(value) <= limit


def _text(limit: int):
    def check(value: Any) -> str:
        if not _short(value, limit):
            raise ValueError(f"must be a non-empty text of at most {limit} characters")
        return value

    return check


def _steps(value: Any) -> list[str]:
    if (
        not isinstance(value, (list, tuple))
        or not 2 <= len(value) <= MAX_STEPS
        or not all(_short(v, MAX_STEP_TEXT) for v in value)
    ):
        raise ValueError(
            f"must be a list of 2 to {MAX_STEPS} non-empty texts of at most {MAX_STEP_TEXT} characters"
        )
    return list(value)


def _var(value: Any) -> str:
    if not isinstance(value, str) or not value.isidentifier() or len(value) > MAX_VAR:
        raise ValueError(f"must be a name of at most {MAX_VAR} characters (letters, digits, _)")
    return value


def _count(value: Any) -> int:
    if not _is_int(value) or not 0 <= value <= MAX_COUNT:
        raise ValueError(f"must be an integer between 0 and {MAX_COUNT}")
    return value


def _examples(value: Any) -> list[list[str]]:
    if (
        not isinstance(value, (list, tuple))
        or not 1 <= len(value) <= MAX_EXAMPLES
        or not all(
            isinstance(ex, (list, tuple)) and len(ex) == 3 and all(_short(v, MAX_EXAMPLE_TEXT) for v in ex)
            for ex in value
        )
    ):
        raise ValueError(
            f"must be a list of 1 to {MAX_EXAMPLES} examples, each [input, process, output] "
            f"with texts of at most {MAX_EXAMPLE_TEXT} characters"
        )
    return [list(ex) for ex in value]


def _labels(value: Any) -> list[str]:
    if not isinstance(value, (list, tuple)) or len(value) != 3 or not all(_short(v, MAX_NAME) for v in value):
        raise ValueError(f"must be 3 non-empty texts of at most {MAX_NAME} characters")
    return list(value)


def _inputs(value: Any) -> list[int | float]:
    if (
        not isinstance(value, (list, tuple))
        or not 1 <= len(value) <= MAX_INPUTS
        or not all(_is_number(v) and abs(v) <= MAX_INPUT for v in value)
    ):
        raise ValueError(f"must be a list of 1 to {MAX_INPUTS} numbers between -{MAX_INPUT} and {MAX_INPUT}")
    return [int(v) if _is_int(v) else float(v) for v in value]  # plain Python numbers


def parse_message(text: str) -> tuple[str, str]:
    """``"-> SYN seq=100"`` -> ``("right", "SYN seq=100")``."""
    return ARROWS[text[:2]], text[2:].strip()


def _messages(value: Any) -> list[str]:
    if (
        not isinstance(value, (list, tuple))
        or not 1 <= len(value) <= MAX_MESSAGES
        or not all(
            isinstance(v, str) and v[:2] in ARROWS and _short(v[2:].strip(), MAX_MESSAGE_TEXT) for v in value
        )
    ):
        raise ValueError(
            f"must be a list of 1 to {MAX_MESSAGES} messages like '-> SYN' or '<- ACK' "
            f"(text of at most {MAX_MESSAGE_TEXT} characters)"
        )
    return list(value)


# -- manim-free helpers the renderer draws ------------------------------------------------
def number_text(value: float) -> str:
    """A plain number as text: 6.0 -> '6', 2.5 -> '2.5', 1/3 -> '0.333'."""
    value = float(value)
    if value.is_integer():
        return str(int(value))
    return f"{round(value, 3):g}"


def rule_text(rule: str) -> str:
    """The rule as shown on the machine: '2*x' -> '2 × x', 'x**2' -> 'x^2'."""
    shown = rule.replace(" ", "").replace("**", "^").replace("*", " × ")
    for op in "+-/":
        shown = shown.replace(op, f" {op} ")
    return " ".join(shown.split()).replace("( - ", "(-")


def function_outputs(rule: str, inputs: list[int | float]) -> list[float]:
    """``rule`` at every input, as plain floats; raises ValueError where it has no value."""
    f = compile_expression(rule)
    out = []
    for x in inputs:
        try:
            y = float(f(float(x)))
        except (ValueError, ZeroDivisionError, OverflowError, TypeError):
            y = math.nan
        if not math.isfinite(y) or abs(y) > MAX_OUTPUT:
            raise ValueError(f"'rule' has no value within ±{MAX_OUTPUT:g} at x = {number_text(x)}")
        out.append(y)
    return out


def loop_texts(var: str, initial: int, limit: int) -> tuple[str, str, str]:
    """(initialization, condition, body) of the while loop."""
    return f"{var} = {initial}", f"¿{var} < {limit}?", f"{var} = {var} + 1"


# -- cross-parameter checks -------------------------------------------------------------------
def _loop(params: dict[str, Any]) -> None:
    initial, limit = params["initial"], params["limit"]
    if limit <= initial:
        raise ValueError(f"'limit' {limit} must be greater than 'initial' {initial}")
    if limit - initial > MAX_TURNS:
        raise ValueError(f"{initial} to {limit} is {limit - initial} turns; at most {MAX_TURNS} fit in a loop")


def _function(params: dict[str, Any]) -> None:
    function_outputs(params["rule"], params["inputs"])


_CAPTION = Param("caption", "str", doc="Short line under the diagram.")

PRIMITIVES: tuple[Primitive, ...] = (
    Primitive(
        "flow_steps",
        "steps",
        (
            Param("steps", "custom", required=True, check=_steps,
                  doc=f"2-{MAX_STEPS} instructions in order (at most {MAX_STEP_TEXT} characters each)."),
            Param("start", "custom", default="Inicio", check=_text(MAX_NAME), doc="First (rounded) node."),
            Param("end", "custom", default=END, check=_text(MAX_NAME), doc="Last (rounded) node."),
            _CAPTION,
        ),
        "Flowchart of ordered steps from start to end; a light token then follows them in order.",
    ),
    Primitive(
        "flow_decision",
        "question",
        (
            Param("question", "custom", required=True, check=_text(MAX_BRANCH_TEXT),
                  doc="The yes/no question in the diamond."),
            Param("if_yes", "custom", required=True, check=_text(MAX_BRANCH_TEXT), doc="What happens on yes."),
            Param("if_no", "custom", required=True, check=_text(MAX_BRANCH_TEXT), doc="What happens on no."),
            Param("answer", "bool", default=True, doc="The answer: true takes the yes branch, false the no one."),
            _CAPTION,
        ),
        "IF/ELSE: a decision diamond with two branches; a token takes the answered one.",
    ),
    Primitive(
        "flow_loop",
        "limit",
        (
            Param("limit", "custom", required=True, check=_count,
                  doc=f"The loop runs while var < limit (0-{MAX_COUNT})."),
            Param("var", "custom", default="contador", check=_var, doc="Counter name."),
            Param("initial", "custom", default=0, check=_count, doc=f"Counter start (0-{MAX_COUNT})."),
            _CAPTION,
        ),
        "WHILE loop flowchart with a loop-back arrow; the counter increments on screen each turn.",
        check=_loop,
    ),
    Primitive(
        "flow_pipeline",
        "examples",
        (
            Param("examples", "custom", required=True, check=_examples,
                  doc=f"1-{MAX_EXAMPLES} [input, process, output] triples shown one after another."),
            Param("labels", "custom", default=["Entrada", "Proceso", "Salida"], check=_labels,
                  doc="Names of the three stages."),
            _CAPTION,
        ),
        "Input → process → output pipeline; each example flows through the three stages.",
    ),
    Primitive(
        "flow_function",
        "rule",
        (
            Param("rule", "expression", required=True, doc="Expression in x the machine applies, e.g. '2*x'."),
            Param("name", "custom", default="f", check=_var, doc="Function name shown on the machine."),
            Param("inputs", "custom", default=[1, 2, 3], check=_inputs,
                  doc=f"1-{MAX_INPUTS} numbers fed one after another."),
            _CAPTION,
        ),
        "Function machine: each input goes in, the output comes out and the call is listed.",
        check=_function,
    ),
    Primitive(
        "flow_sequence",
        "messages",
        (
            Param("messages", "custom", required=True, check=_messages,
                  doc=f"1-{MAX_MESSAGES} messages: '-> text' left to right, '<- text' right to left."),
            Param("left", "custom", default="Cliente", check=_text(MAX_NAME), doc="Left lifeline."),
            Param("right", "custom", default="Servidor", check=_text(MAX_NAME), doc="Right lifeline."),
            _CAPTION,
        ),
        "Sequence diagram: two lifelines and labeled messages that travel between them in time order.",
    ),
)
