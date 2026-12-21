"""Primitive specs of the v0.6.0 `panels` effects (must not import manim).

Stacked neon cards (``cardlist``), a ``01 •`` list (``numbered``), boxed mono chips and status
pills (``chips``) and a dashed call-to-action box (``cta``). Every check hook returns the
normalized value or raises ``ValueError`` (reported as
``scene N (<type>): parameter '<name>' <message>``).
"""

from __future__ import annotations

from typing import Any

from ..primitives import COLOR_ROLES, Param, Primitive

# The line-icon set of ``colabgram.icons`` (that module imports manim; a test keeps both equal).
ICON_NAMES = (
    "cpu", "database", "bolt", "mail", "inbox", "send", "pencil", "check", "user", "shield",
    "cloud", "sun", "moon", "mic", "laptop", "layers", "calendar", "server",
)
STATUS_ICONS = ("check", "user")
ROLE_CYCLE = ("primary", "secondary", "accent")  # default color of item i: ROLE_CYCLE[i % 3]
MAX_CARDS, MAX_TITLE, MAX_SUBTITLE, MAX_STATUS = 4, 32, 40, 14
MIN_ROWS, MAX_ROWS, MAX_ROW = 2, 6, 48
MAX_CHIPS, MAX_CHIP = 6, 20
MAX_CTA = 32
CARD_KEYS = ("title", "subtitle", "icon", "color", "status", "status_icon")
CHIP_KEYS = ("text", "icon", "color")


def status_color(icon: str | None) -> str:
    """Default color role of a chip or status pill: a ``user`` pill asks for attention."""
    return "accent" if icon == "user" else "secondary"


def _short(value: Any, limit: int) -> bool:
    return isinstance(value, str) and bool(value.strip()) and len(value) <= limit


def _text(limit: int):
    def check(value: Any) -> str:
        if not _short(value, limit):
            raise ValueError(f"must be a non-empty text of at most {limit} characters")
        return value

    return check


def _one_of(choices: tuple[str, ...]):
    def check(value: Any) -> str:
        if value not in choices:
            raise ValueError(f"must be one of: {', '.join(choices)}")
        return value

    return check


def _entry(where: str, value: Any, keys: tuple[str, ...], checks: dict[str, Any]) -> dict[str, Any]:
    """One list entry: a text (its first key) or a mapping of ``keys``; only set keys are kept."""
    if isinstance(value, str):
        value = {keys[0]: value}
    out: dict[str, Any] = {}
    for key, raw in value.items():
        if key not in keys:
            raise ValueError(f"{where}: unknown key '{key}'; valid: {', '.join(keys)}")
        if raw is None:
            continue
        try:
            out[key] = checks[key](raw)
        except ValueError as exc:
            raise ValueError(f"{where}: '{key}' {exc}") from None
    if keys[0] not in out:
        raise ValueError(f"{where}: missing '{keys[0]}'")
    return {key: out[key] for key in keys if key in out}


def _entries(value: Any, limit: int, noun: str, form: str, keys: tuple[str, ...]) -> None:
    if (
        not isinstance(value, (list, tuple))
        or not 1 <= len(value) <= limit
        or not all(isinstance(v, (str, dict)) for v in value)
    ):
        raise ValueError(
            f"must be a list of 1 to {limit} {noun}s; each {noun} is {form} or a mapping with keys: "
            f"{', '.join(keys)}"
        )


_CARD_CHECKS = {
    "title": _text(MAX_TITLE),
    "subtitle": _text(MAX_SUBTITLE),
    "icon": _one_of(ICON_NAMES),
    "color": _one_of(COLOR_ROLES),
    "status": _text(MAX_STATUS),
    "status_icon": _one_of(STATUS_ICONS),
}
_CHIP_CHECKS = {"text": _text(MAX_CHIP), "icon": _one_of(STATUS_ICONS), "color": _one_of(COLOR_ROLES)}


def _cards(value: Any) -> list[dict[str, Any]]:
    _entries(value, MAX_CARDS, "card", "a title", CARD_KEYS)
    cards = []
    for i, raw in enumerate(value):
        card = _entry(f"card {i + 1}", raw, CARD_KEYS, _CARD_CHECKS)
        if "status_icon" in card and "status" not in card:
            raise ValueError(f"card {i + 1}: 'status_icon' needs a 'status'")
        cards.append(card)
    return cards


def _chips(value: Any) -> list[dict[str, Any]]:
    _entries(value, MAX_CHIPS, "chip", "a text", CHIP_KEYS)
    return [_entry(f"chip {i + 1}", raw, CHIP_KEYS, _CHIP_CHECKS) for i, raw in enumerate(value)]


def _rows(value: Any) -> list[str]:
    if (
        not isinstance(value, (list, tuple))
        or not MIN_ROWS <= len(value) <= MAX_ROWS
        or not all(_short(v, MAX_ROW) for v in value)
    ):
        raise ValueError(
            f"must be a list of {MIN_ROWS} to {MAX_ROWS} non-empty texts of at most {MAX_ROW} characters"
        )
    return list(value)


def _colors(value: Any) -> list[str]:
    if (
        not isinstance(value, (list, tuple))
        or not 1 <= len(value) <= MAX_ROWS
        or not all(v in COLOR_ROLES for v in value)
    ):
        raise ValueError(f"must be a list of 1 to {MAX_ROWS} colors from: {', '.join(COLOR_ROLES)}")
    return list(value)


PRIMITIVES: tuple[Primitive, ...] = (
    Primitive(
        "cardlist",
        "items",
        (
            Param("items", "custom", required=True, check=_cards,
                  doc=f"1-{MAX_CARDS} cards: a title or a mapping with {', '.join(CARD_KEYS)}."),
            Param("pulse", "bool", default=False, doc="The cards' glow breathes at the end."),
        ),
        "Stacked neon cards: colored left bar, icon, title, caps subtitle, optional status pill.",
    ),
    Primitive(
        "numbered",
        "items",
        (
            Param("items", "custom", required=True, check=_rows,
                  doc=f"{MIN_ROWS}-{MAX_ROWS} points (at most {MAX_ROW} characters each)."),
            Param("colors", "custom", default=list(ROLE_CYCLE), check=_colors,
                  doc="Color roles of the numbers, cycled over the items."),
        ),
        "A `01 •` list: mono two-digit numbers, one color per item.",
    ),
    Primitive(
        "chips",
        "items",
        (
            Param("items", "custom", required=True, check=_chips,
                  doc=f"1-{MAX_CHIPS} chips: a text or a mapping with {', '.join(CHIP_KEYS)}."),
        ),
        "A row of boxed mono chips; with an icon (check/user) a chip is a status pill.",
    ),
    Primitive(
        "cta",
        "text",
        (
            Param("text", "custom", required=True, check=_text(MAX_CTA),
                  doc=f"Shown in bold caps (at most {MAX_CTA} characters)."),
            Param("icon", "choice", choices=ICON_NAMES, doc="Line icon left of the text."),
            Param("color", "choice", default="secondary", choices=COLOR_ROLES),
        ),
        "Call to action: a dashed rounded glowing box with an icon and bold caps text.",
    ),
)
