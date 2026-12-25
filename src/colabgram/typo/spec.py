"""Primitive specs of the v0.6.0 `typo` effects (must not import manim).

``headline`` (big title lines with accent words, a ``// kicker`` and a letter-spaced caps
subtitle), ``section`` (dot + ``// LABEL`` in letter-spaced mono caps) and ``typewriter``
(mono text typed character by character with a block cursor). Checks return the normalized
value or raise ``ValueError`` (reported as ``scene N (<type>): parameter '<name>' <message>``).
"""

from __future__ import annotations

from typing import Any, Callable

from ..fx.spec import word_key
from ..primitives import COLOR_ROLES, Param, Primitive

MAX_LINES = 3
LINE_LIMIT = 60  # characters per headline line (and subtitle)
LABEL_LIMIT = 40  # characters of a section label or headline kicker
TEXT_LIMIT = 200  # characters typed by a typewriter


def one_line(limit: int) -> Callable[[Any], str]:
    def check(value: Any) -> str:
        if not isinstance(value, str) or not value.strip() or len(value) > limit or "\n" in value:
            raise ValueError(f"must be a non-empty string of at most {limit} characters on one line")
        return value

    return check


def _lines(value: Any) -> list[str]:
    items = [value] if isinstance(value, str) else value
    if (
        not isinstance(items, (list, tuple))
        or not 1 <= len(items) <= MAX_LINES
        or not all(isinstance(v, str) and v.strip() and len(v) <= LINE_LIMIT and "\n" not in v
                   for v in items)
    ):
        raise ValueError(
            f"must be a text or a list of 1 to {MAX_LINES} lines "
            f"(non-empty, one line, at most {LINE_LIMIT} characters each)"
        )
    return list(items)


def _typed_text(value: Any) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > TEXT_LIMIT:
        raise ValueError(f"must be a non-empty string of at most {TEXT_LIMIT} characters")
    return value


def _words_in(param: str, source: str, what: str) -> Callable[[dict[str, Any]], None]:
    def check(params: dict[str, Any]) -> None:
        text = params[source] if isinstance(params[source], str) else " ".join(params[source])
        words = {word_key(w) for w in text.split()}
        for item in params[param]:
            if word_key(item) not in words:
                raise ValueError(f"{param} '{item}' is not a word of the {what}")

    return check


def _headline_check(params: dict[str, Any]) -> None:
    _words_in("accent", "lines", "lines")(params)
    if params["two_tone"] and len(params["lines"]) < 2:
        raise ValueError("'two_tone' needs at least 2 lines")


PRIMITIVES: tuple[Primitive, ...] = (
    Primitive(
        "headline",
        "lines",
        (
            Param("lines", "custom", required=True, check=_lines,
                  doc="1-3 lines of big heavy text (a text is one line), 60 characters each."),
            Param("accent", "str_list", default=[], doc="Words of the lines drawn in `color`."),
            Param("kicker", "custom", check=one_line(LABEL_LIMIT),
                  doc="Small mono line above, drawn as `// kicker`."),
            Param("subtitle", "custom", check=one_line(LINE_LIMIT),
                  doc="Letter-spaced muted caps under the lines."),
            Param("two_tone", "bool", default=False, doc="Last line in `color` (needs 2+ lines)."),
            Param("color", "choice", default="primary", choices=COLOR_ROLES,
                  doc="Color of the accent words, the two-tone line and the kicker."),
            Param("gradient", "bool", default=False,
                  doc="Accent line(s) (the two-tone line, else every line) run from text white "
                      "to `color`, left to right."),
        ),
        "Big headline: accent words, optional // kicker and letter-spaced caps subtitle.",
        check=_headline_check,
    ),
    Primitive(
        "section",
        "label",
        (
            Param("label", "custom", required=True, check=one_line(LABEL_LIMIT),
                  doc="Section name, drawn as `// LABEL` in letter-spaced mono caps."),
            Param("color", "choice", default="primary", choices=COLOR_ROLES),
        ),
        "Section label: a glowing dot and // LABEL in letter-spaced mono caps.",
    ),
    Primitive(
        "typewriter",
        "text",
        (
            Param("text", "custom", required=True, check=_typed_text,
                  doc="Mono text typed character by character (200 characters at most)."),
            Param("highlight", "str_list", default=[], doc="Words of the text drawn in `color`."),
            Param("color", "choice", default="secondary", choices=COLOR_ROLES,
                  doc="Color of the highlighted words."),
        ),
        "Mono text typed character by character with a blinking block cursor.",
        check=_words_in("highlight", "text", "text"),
    ),
)
