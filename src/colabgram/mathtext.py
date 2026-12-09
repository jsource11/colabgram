"""Equations: LaTeX when installed, matplotlib mathtext otherwise (no LaTeX needed)."""

from __future__ import annotations

import shutil
import warnings
from functools import lru_cache

import numpy as np
from manim import RIGHT, VGroup, VMobject
from matplotlib.path import Path as MplPath
from matplotlib.textpath import TextPath


@lru_cache(maxsize=1)
def latex_available() -> bool:
    return bool(shutil.which("latex") and shutil.which("dvisvgm"))


def _path_to_vmobject(tex: str, size: float) -> VMobject:
    """Convert a mathtext glyph outline into one filled VMobject (baseline at y=0)."""
    tp = TextPath((0, 0), f"${tex}$", size=size)  # raises ValueError on bad mathtext
    mob = VMobject()
    current = None
    for vertices, code in tp.iter_segments(curves=True, simplify=False):
        pts = [np.array([vertices[i], vertices[i + 1], 0.0]) for i in range(0, len(vertices), 2)]
        if code == MplPath.MOVETO:
            mob.start_new_path(pts[0])
            current = pts[0]
        elif code == MplPath.LINETO:
            mob.add_line_to(pts[0])
            current = pts[0]
        elif code == MplPath.CURVE3:
            mob.add_quadratic_bezier_curve_to(pts[0], pts[1])
            current = pts[1]
        elif code == MplPath.CURVE4:
            mob.add_cubic_bezier_curve_to(pts[0], pts[1], pts[2])
            current = pts[2]
        elif code == MplPath.CLOSEPOLY and current is not None:
            mob.close_path()
    return mob


def _split(tex: str, parts: list[str]) -> list[tuple[str, bool]]:
    """Split ``tex`` into (segment, is_highlighted) keeping order."""
    segments: list[tuple[str, bool]] = [(tex, False)]
    for part in parts:
        nxt: list[tuple[str, bool]] = []
        for seg, hl in segments:
            if hl or part not in seg:
                nxt.append((seg, hl))
                continue
            pieces = seg.split(part)
            for i, piece in enumerate(pieces):
                if piece:
                    nxt.append((piece, False))
                if i < len(pieces) - 1:
                    nxt.append((part, True))
        segments = nxt
    return segments


def build_equation(
    tex: str, color: str, highlight: list[str], highlight_color: str, scale: float = 1.8
) -> tuple[VGroup, list[VMobject]]:
    """Return (equation, highlighted_parts). The equation is colored, unpositioned."""
    if latex_available():
        from manim import MathTex

        eq = MathTex(tex, substrings_to_isolate=highlight or None, color=color)
        found = []
        for part in highlight:
            for sub in eq.get_parts_by_tex(part):
                sub.set_color(highlight_color)
                found.append(sub)
        return VGroup(eq).scale(scale), found

    style = {"fill_opacity": 1.0, "stroke_width": 0}
    try:
        segments = _split(tex, highlight)
        x = 0.0
        group = VGroup()
        found = []
        for seg, hl in segments:
            mob = _path_to_vmobject(seg, size=1.0)
            mob.set_style(fill_color=highlight_color if hl else color, **style)
            width = TextPath((0, 0), f"${seg}$", size=1.0).get_extents().x1
            mob.shift(RIGHT * x)
            x += width + 0.06
            group.add(mob)
            if hl:
                found.append(mob)
    except ValueError:
        # A highlight split the expression in an unparsable place: render it whole.
        warnings.warn(
            f"colabgram: cannot isolate {highlight} in '{tex}' without LaTeX; "
            "spotlighting the whole equation instead.",
            stacklevel=2,
        )
        whole = _path_to_vmobject(tex, size=1.0).set_style(fill_color=color, **style)
        group, found = VGroup(whole), ([whole] if highlight else [])
    # Uniform scale keeps the glyph size consistent across equations of any height.
    group.scale(0.8 * scale)
    return group, found
