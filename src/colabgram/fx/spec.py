"""Primitive specs for colabgram.fx (must not import manim).

Every parameter the built-in kinds cannot express uses a ``check`` hook that returns the
normalized value or raises ``ValueError`` (reported as
``scene N (<type>): parameter '<name>' <message>``).
"""

from __future__ import annotations

import re
from typing import Any, Callable

from ..primitives import COLOR_ROLES, Param, Primitive

COUNTER_LIMIT = 1e9
FIELD_KINDS = ("vortex", "source", "sink", "saddle", "wave", "dipole")
ZOOM_FOCUS = ("center", "left", "right", "top", "bottom")


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value == value


def number_between(lo: float, hi: float, exclude: float | None = None) -> Callable[[Any], float]:
    message = f"must be a number between {lo:g} and {hi:g}"
    if exclude is not None:
        message += f", other than {exclude:g}"

    def check(value: Any) -> float:
        if not _is_number(value) or not lo <= value <= hi or value == exclude:
            raise ValueError(message)
        return float(value)

    return check


def integer_between(lo: int, hi: int) -> Callable[[Any], int]:
    def check(value: Any) -> int:
        if not _is_number(value) or int(value) != value or not lo <= value <= hi:
            raise ValueError(f"must be an integer between {lo} and {hi}")
        return int(value)

    return check


def _steps(value: Any) -> list[str]:
    if (
        not isinstance(value, (list, tuple))
        or not 2 <= len(value) <= 6
        or not all(isinstance(v, str) and v.strip() and len(v) <= 200 for v in value)
    ):
        raise ValueError("must be a list of 2 to 6 non-empty strings (max 200 characters each)")
    return list(value)


def _word(value: Any) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 24 or "\n" in value:
        raise ValueError("must be a non-empty string of at most 24 characters on one line")
    return value


def _kinetic_text(value: Any) -> str:
    if not isinstance(value, str) or not 1 <= len(value.split()) <= 40:
        raise ValueError("must be a non-empty string of at most 40 words")
    return value


def word_key(word: str) -> str:
    """Case- and punctuation-insensitive form used to match ``emphasis`` words."""
    return re.sub(r"[^\w]", "", word, flags=re.UNICODE).casefold()


def _counter_differs(params: dict[str, Any]) -> None:
    if params["from"] == params["to"]:
        raise ValueError("'from' and 'to' must differ")


def _emphasis_in_text(params: dict[str, Any]) -> None:
    words = {word_key(w) for w in params["text"].split()}
    for item in params["emphasis"]:
        if word_key(item) not in words:
            raise ValueError(f"emphasis '{item}' is not a word of the text")


_signed = number_between(-COUNTER_LIMIT, COUNTER_LIMIT)

PRIMITIVES: tuple[Primitive, ...] = (
    Primitive(
        "morph",
        "steps",
        (
            Param("steps", "custom", required=True, check=_steps,
                  doc="2-6 equations (or texts) that morph one into the next."),
            Param("mode", "choice", default="math", choices=("math", "text")),
            Param("caption", "str", doc="Short explanation under the card."),
        ),
        "One equation or text liquid-morphs into the next on a glass card.",
    ),
    Primitive(
        "counter",
        "to",
        (
            Param("to", "custom", required=True, check=_signed, doc="Final value (±1e9)."),
            Param("from", "custom", default=0.0, check=_signed, doc="Start value."),
            Param("decimals", "custom", default=0, check=integer_between(0, 6)),
            Param("prefix", "str", doc="e.g. '$'."),
            Param("suffix", "str", doc="e.g. '%'."),
            Param("label", "str", doc="Caption under the number."),
            Param("seconds", "custom", default=2.5, check=number_between(0.5, 20)),
        ),
        "A big glowing number that counts up (or down) inside a progress ring.",
        check=_counter_differs,
    ),
    Primitive(
        "particles",
        "word",
        (
            Param("word", "custom", required=True, check=_word, doc="At most 24 characters."),
            Param("count", "custom", default=300, check=integer_between(40, 800)),
            Param("burst", "bool", default=True, doc="Explode the word at the end."),
            Param("color", "choice", default="primary", choices=COLOR_ROLES),
        ),
        "A swirling particle swarm assembles into a word, then bursts.",
    ),
    Primitive(
        "kinetic",
        "text",
        (
            Param("text", "custom", required=True, check=_kinetic_text, doc="At most 40 words."),
            Param("emphasis", "str_list", default=[], doc="Words that slam in bigger."),
            Param("color", "choice", default="accent", choices=COLOR_ROLES,
                  doc="Color of the emphasized words."),
        ),
        "Kinetic typography: words fly in one by one, emphasized words slam in.",
        check=_emphasis_in_text,
    ),
    Primitive(
        "field",
        "kind",
        (
            Param("kind", "choice", required=True, choices=FIELD_KINDS),
            Param("label", "str", doc="Caption under the field."),
            Param("seconds", "custom", default=4.0, check=number_between(1, 20),
                  doc="How long the flow runs."),
        ),
        "Flowing vector-field streamlines colored by speed.",
    ),
    Primitive(
        "zoom",
        "factor",
        (
            Param("factor", "custom", default=1.6, check=number_between(0.25, 4, exclude=1),
                  doc=">1 pushes in, <1 pulls out."),
            Param("hold", "custom", default=1.0, check=number_between(0, 10),
                  doc="Seconds held at the zoomed framing."),
            Param("focus", "choice", default="center", choices=ZOOM_FOCUS),
        ),
        "Camera push-in/out on the current stage, then it settles back.",
    ),
)
