"""Built-in visual themes.

A theme is the single source of global style: palette, background and effects.
Primitives never hardcode colors; they ask the theme. The *motion* language
(how things appear, move and leave) lives in ``style.py`` and is shared by all themes.
"""

from __future__ import annotations

from dataclasses import dataclass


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
}

DEFAULT_THEME = "aurora"


class UnknownThemeError(ValueError):
    pass


def get_theme(name: str) -> Theme:
    try:
        return THEMES[name]
    except KeyError:
        valid = ", ".join(sorted(THEMES))
        raise UnknownThemeError(f"unknown theme '{name}'; valid themes: {valid}") from None
