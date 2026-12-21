"""Primitive specs of the v0.6.0 `icons` effects (must not import manim).

``hero``, ``tiles``, ``bignum``, ``stamp`` and ``highlight``; each entry is a
:class:`colabgram.primitives.Primitive`. Parameters the built-in kinds cannot express use a
``check`` hook (errors read ``scene N (<type>): parameter '<name>' <message>``).
"""

from __future__ import annotations

from typing import Any, Callable

from ..fx.spec import integer_between, number_between
from ..primitives import COLOR_ROLES, Param, Primitive

# The names of colabgram.icons.ICONS (that module imports manim; a test keeps both equal).
ICON_NAMES = (
    "cpu", "database", "bolt", "mail", "inbox", "send", "pencil", "check", "user", "shield",
    "cloud", "sun", "moon", "mic", "laptop", "layers", "calendar", "server",
)
MAX_TILES = 8


def one_line(limit: int) -> Callable[[Any], str]:
    """A non-empty string of at most ``limit`` characters without line breaks."""

    def check(value: Any) -> str:
        if not isinstance(value, str) or not value.strip() or len(value) > limit or "\n" in value:
            raise ValueError(f"must be a non-empty string of at most {limit} characters on one line")
        return value

    return check


_label = one_line(24)


def _tiles(value: Any) -> list[Any]:
    """Icon names or ``{icon, label}`` mappings; an unlabeled tile normalizes to its name."""
    if not isinstance(value, (list, tuple)) or not 1 <= len(value) <= MAX_TILES:
        raise ValueError(f"must be a list of 1 to {MAX_TILES} tiles")
    out: list[Any] = []
    for i, item in enumerate(value, 1):
        if isinstance(item, dict) and "icon" in item and set(item) <= {"icon", "label"}:
            name, label = item["icon"], item.get("label")
        elif isinstance(item, str):
            name, label = item, None
        else:
            raise ValueError(f"tile {i} must be an icon name or a mapping with: icon, label")
        if name not in ICON_NAMES:
            raise ValueError(f"tile {i} has unknown icon '{name}'; valid: {', '.join(ICON_NAMES)}")
        if label is None:
            out.append(name)
            continue
        try:
            _label(label)
        except ValueError as exc:
            raise ValueError(f"tile {i} label {exc}") from None
        out.append({"icon": name, "label": label})
    return out


PRIMITIVES: tuple[Primitive, ...] = (
    Primitive(
        "hero",
        "icon",
        (
            Param("icon", "choice", required=True, choices=ICON_NAMES),
            Param("label", "str", doc="Letter-spaced caps line under the disc."),
            Param("color", "choice", default="primary", choices=COLOR_ROLES,
                  doc="Disc and ring color."),
            Param("orbit", "bool", default=False, doc="Small dots ride the ring."),
            Param("seconds", "custom", default=3.0, check=number_between(0.5, 20),
                  doc="How long the ring turns."),
        ),
        "A big icon in a filled glowing disc inside a turning dashed ring.",
    ),
    Primitive(
        "tiles",
        "items",
        (
            Param("items", "custom", required=True, check=_tiles,
                  doc="1-8 icon names or {icon, label} mappings."),
            Param("columns", "custom", check=integer_between(1, MAX_TILES),
                  doc="Tiles per row (default: fits the frame)."),
            Param("color", "choice", default="primary", choices=COLOR_ROLES),
        ),
        "A row or grid of rounded glowing icon tiles with labels.",
    ),
    Primitive(
        "bignum",
        "text",
        (
            Param("text", "custom", required=True, check=one_line(12), doc="At most 12 characters."),
            Param("prefix", "custom", check=one_line(6), doc="Dimmer lead-in, e.g. 'v'."),
            Param("label", "str", doc="Letter-spaced caps line underneath."),
            Param("swoosh", "bool", default=False, doc="Curved underline ending in an arrow."),
            Param("color", "choice", default="primary", choices=COLOR_ROLES),
        ),
        "A giant glowing number or word, with a dimmer prefix and an optional swoosh.",
    ),
    Primitive(
        "stamp",
        "text",
        (
            Param("text", "custom", required=True, check=one_line(24), doc="At most 24 characters."),
            Param("angle", "custom", default=-12.0, check=number_between(-30, 30),
                  doc="Tilt in degrees."),
            Param("color", "choice", default="accent", choices=COLOR_ROLES),
        ),
        "A tilted bordered stamp slams in over the current stage.",
    ),
    Primitive(
        "highlight",
        "text",
        (
            Param("text", "custom", required=True, check=one_line(60), doc="At most 60 characters."),
            Param("color", "choice", default="primary", choices=COLOR_ROLES,
                  doc="Highlighter band color."),
        ),
        "Dark heavy italic text on a highlighter band that sweeps in.",
    ),
)
