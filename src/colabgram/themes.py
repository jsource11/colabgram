"""Built-in visual themes.

A theme is the single source of global style: palette, background and effects.
Primitives never hardcode colors; they ask the theme. The *motion* language
(how things appear, move and leave) lives in ``style.py`` and is shared by all themes.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any


@dataclass(frozen=True)
class Theme:
    name: str
    description: str
    background: str
    background_light: str  # radial light behind the stage
    text: str
    primary: str
    secondary: str
    accent: str
    muted: str
    card: str  # glass card fill
    glow: bool  # light halo around strokes and the light-pen tip
    font: str = ""  # empty: let Pango pick the system default


# Color roles a script ``palette`` may override (everything except glow/font).
PALETTE_ROLES = (
    "background",
    "background_light",
    "text",
    "primary",
    "secondary",
    "accent",
    "muted",
    "card",
)


THEMES: dict[str, Theme] = {
    "aurora": Theme(
        name="aurora",
        description="Deep night background with teal/violet aurora light and glowing strokes.",
        background="#05070f",
        background_light="#1b1446",
        text="#eef2ff",
        primary="#2dd4bf",
        secondary="#a78bfa",
        accent="#fbbf24",
        muted="#475569",
        card="#111a33",
        glow=True,
        font="Noto Sans",
    ),
    "synth": Theme(
        name="synth",
        description="Retro-futurist sunset: magenta, orange and electric blue on plum.",
        background="#12051c",
        background_light="#4a0d43",
        text="#fff1f7",
        primary="#ff4fa3",
        secondary="#38bdf8",
        accent="#ff9f1c",
        muted="#6b4a7a",
        card="#2a0f3a",
        glow=True,
        font="Nimbus Sans",
    ),
    "ink": Theme(
        name="ink",
        description="Editorial paper with ink strokes and a warm vermilion accent.",
        background="#f4efe6",
        background_light="#fffaf2",
        text="#1c1917",
        primary="#1e3a8a",
        secondary="#0f766e",
        accent="#e4572e",
        muted="#a8a29e",
        card="#ffffff",
        glow=False,
        font="URW Bookman",
    ),
    "neon": Theme(
        name="neon",
        description="Night club neon: acid green, hot pink and cyan tubes on black.",
        background="#050008",
        background_light="#2b0057",
        text="#f5f5ff",
        primary="#39ff14",
        secondary="#ff2bd6",
        accent="#00f0ff",
        muted="#5b4a78",
        card="#140a24",
        glow=True,
        font="Space Grotesk",
    ),
    "cyber": Theme(
        name="cyber",
        description="Cyberpunk HUD: electric cyan, signal yellow and red alerts on deep blue.",
        background="#020b1a",
        background_light="#00345c",
        text="#e6fbff",
        primary="#00e5ff",
        secondary="#fcee0a",
        accent="#ff003c",
        muted="#3d5a73",
        card="#06192e",
        glow=True,
        font="JetBrains Mono",
    ),
    "candy": Theme(
        name="candy",
        description="Bright pop: hot pink, violet and mint on a light blush background.",
        background="#fff4fb",
        background_light="#ffffff",
        text="#2a1035",
        primary="#ff2e93",
        secondary="#7b2ff7",
        accent="#00c2a8",
        muted="#c9a7d6",
        card="#ffffff",
        glow=False,
        font="Poppins",
    ),
}

DEFAULT_THEME = "aurora"

# Script ``background`` styles (drawn in style.py), in listing order.
BACKGROUNDS: dict[str, str] = {
    "constellation": "Radial light + slowly rotating field of linked dots (default).",
    "gradient": "Static diagonal gradient from the background to its light, with a primary glow.",
    "aurora": "Soft colored lights in the theme colors drifting behind the stage.",
    "grid": "Subtle blueprint grid that slowly scrolls, over a radial light.",
    "plain": "Solid theme background, nothing else.",
}
DEFAULT_BACKGROUND = {"style": "constellation", "grain": 0.0, "vignette": 0.0}


class UnknownThemeError(ValueError):
    pass


def get_theme(name: str) -> Theme:
    try:
        return THEMES[name]
    except KeyError:
        valid = ", ".join(sorted(THEMES))
        raise UnknownThemeError(f"unknown theme '{name}'; valid themes: {valid}") from None


def resolve_theme(script: dict[str, Any]) -> Theme:
    """The effective theme of a normalized script: its theme with ``palette`` and ``font``."""
    overrides: dict[str, Any] = dict(script.get("palette") or {})
    if script.get("font"):
        overrides["font"] = script["font"]
    return replace(get_theme(script["theme"]), **overrides)
