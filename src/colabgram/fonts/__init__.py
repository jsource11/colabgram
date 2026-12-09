"""Bundled open fonts (SIL Open Font License 1.1), so videos look the same on any machine.

Fonts are made visible to Pango with :func:`register_fonts` right before rendering;
this module itself stays manim-free so scripts can be validated without Manim.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).parent


@dataclass(frozen=True)
class Font:
    name: str  # family name, as Pango sees it
    description: str
    files: tuple[Path, ...]
    license: Path


def _font(name: str, stem: str, description: str, *files: str) -> Font:
    return Font(
        name=name,
        description=description,
        files=tuple(HERE / f for f in (files or (f"{stem}.ttf",))),
        license=HERE / f"{stem}-OFL.txt",
    )


FONTS: dict[str, Font] = {
    f.name: f
    for f in (
        _font("Inter", "Inter", "Clean neutral sans for UI-like explanations"),
        _font("Montserrat", "Montserrat", "Geometric sans with strong, wide titles"),
        _font("Space Grotesk", "SpaceGrotesk", "Techy grotesk with personality"),
        _font("JetBrains Mono", "JetBrainsMono", "Monospace for code and HUD looks"),
        _font("Poppins", "Poppins", "Rounded geometric sans, friendly and bold",
              "Poppins-Regular.ttf", "Poppins-Bold.ttf"),
        _font("Bebas Neue", "BebasNeue", "Tall all-caps display for punchy titles",
              "BebasNeue-Regular.ttf"),
    )
}

_registered = False


def register_fonts() -> None:
    """Make every bundled font available to Pango for this process (idempotent)."""
    global _registered
    if _registered:
        return
    import manimpango

    for font in FONTS.values():
        for path in font.files:
            if not manimpango.register_font(str(path)):
                raise RuntimeError(f"could not register bundled font '{path.name}'")
    _registered = True
