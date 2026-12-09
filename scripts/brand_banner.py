#!/usr/bin/env python3
"""Render the ColabGram README banner (artboard 03 "wordmark stage") with Manim.

    .venv/bin/python scripts/brand_banner.py docs/assets/brand

Writes ``<out>/colabgram-banner.gif`` (900x506, 15 fps, 6 s loop, palettegen) and
``<out>/colabgram-banner.png`` (the frame at 4.2 s, all elements visible). This is a real
render: run it like any other render, one at a time (on Linux, ideally inside a memory-capped
scope, e.g. ``systemd-run --user --scope -p MemoryMax=4000M -p MemorySwapMax=0 -- <command>``).

The layout reproduces design/colabgram-readme-banner/03-wordmark-stage.html: its 780x300 SVG
stage sits inside a 900x506 banner with 4%/6% padding and a terminal strip at the bottom.
"""

from __future__ import annotations

import argparse
import math
import tempfile
from pathlib import Path

import numpy as np
from manim import (
    BOLD,
    ITALIC,
    SEMIBOLD,
    Circle,
    ImageMobject,
    Line,
    Polygon,
    RoundedRectangle,
    Scene,
    Text,
    ValueTracker,
    VGroup,
    VMobject,
    linear,
    rate_functions,
    tempconfig,
)
from manim.constants import RESAMPLING_ALGORITHMS, CapStyleType

from colabgram.export import _run, write_thumbnail
from colabgram.fonts import register_fonts
from colabgram.style import _full_frame, _rgb, halo
from colabgram.themes import Theme

# Pi dark palette, approximated from the artboard
BRAND = Theme(
    name="colabgram-brand",
    description="Pi dark palette of the README banner.",
    background="#07080f",
    background_light="#171233",  # center of the radial violet glow
    text="#dfe0e6",
    primary="#c08cf0",  # violet
    secondary="#8ea0f2",  # blue
    accent="#63d6a8",  # green
    muted="#a2a6b4",
    card="#11152a",  # terminal panel
    glow=True,
    font="Poppins",
)
PANEL_BORDER = "#1f2b55"

WIDTH, HEIGHT, FPS, LOOP = 900, 506, 15, 6.0
FRAME_HEIGHT = 8.0
UNIT = FRAME_HEIGHT / HEIGHT  # scene units per banner pixel
PAD_X, PAD_Y = 0.06 * WIDTH, 0.04 * WIDTH  # CSS percentage padding follows the width
STRIP_H = 44.0
STAGE_SCALE = (WIDTH - 2 * PAD_X) / 780  # SVG user unit -> banner pixel
STAGE_TOP = PAD_Y + (HEIGHT - 2 * PAD_Y - STRIP_H - 300 * STAGE_SCALE) / 2

# The two waves of the artboard as explicit cubic Beziers (the SVG "S" control points resolved)
VIOLET = [
    ((40, 230), (120, 160), (200, 160), (270, 230)),
    ((270, 230), (340, 300), (420, 300), (500, 230)),
    ((500, 230), (580, 160), (660, 160), (740, 230)),
]
BLUE = [
    ((40, 230), (140, 290), (220, 290), (300, 230)),
    ((300, 230), (380, 170), (460, 170), (540, 230)),
    ((540, 230), (620, 290), (680, 290), (740, 230)),
]
COMMAND = "colabgram render clase.yaml"
DONE = "✓ clase.mp4 · clase.srt · clase.gif"


def px(x: float, y: float) -> np.ndarray:
    """Banner pixel (y down) -> scene point."""
    return np.array([(x - WIDTH / 2) * UNIT, (HEIGHT / 2 - y) * UNIT, 0.0])


def svg(x: float, y: float) -> np.ndarray:
    """Stage SVG user unit -> scene point."""
    return px(PAD_X + x * STAGE_SCALE, STAGE_TOP + y * STAGE_SCALE)


def stroke(width_svg: float) -> float:
    """Manim stroke width for an SVG stroke width (Cairo draws 0.01 scene units per unit)."""
    return width_svg * STAGE_SCALE * UNIT / 0.01


# -- the curve and its true derivative ---------------------------------------------------
def bezier(seg, t: float) -> np.ndarray:  # noqa: ANN001
    p0, p1, p2, p3 = (np.array(p, float) for p in seg)
    u = 1 - t
    return u**3 * p0 + 3 * u * u * t * p1 + 3 * u * t * t * p2 + t**3 * p3


def bezier_slope(seg, t: float) -> np.ndarray:  # noqa: ANN001
    """B'(t): the derivative of the plotted cubic, i.e. the tangent direction (SVG units)."""
    p0, p1, p2, p3 = (np.array(p, float) for p in seg)
    u = 1 - t
    return 3 * u * u * (p1 - p0) + 6 * u * t * (p2 - p1) + 3 * t * t * (p3 - p2)


class Curve:
    """A chain of cubics with an arc-length table: draw it by length, ride it at constant speed."""

    def __init__(self, segments, samples: int = 400) -> None:  # noqa: ANN001
        self.segments = segments
        g = np.linspace(0, len(segments), samples * len(segments) + 1)
        pts = np.array([self.point_svg(v) for v in g])
        self.g = g
        self.s = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
        self.length = float(self.s[-1])

    def _seg(self, g: float):  # noqa: ANN202
        i = min(int(g), len(self.segments) - 1)
        return self.segments[i], g - i

    def point_svg(self, g: float) -> np.ndarray:
        seg, t = self._seg(g)
        return bezier(seg, t)

    def at_length(self, s: float) -> float:
        """Global parameter g (curve index + t) at arc length ``s``."""
        return float(np.interp(s, self.s, self.g))

    def mobject(self, color: str, width_svg: float, opacity: float = 1.0) -> VMobject:
        mob = VMobject(stroke_color=color, stroke_width=stroke(width_svg), stroke_opacity=opacity)
        mob.set_cap_style(CapStyleType.ROUND)
        mob.start_new_path(svg(*self.segments[0][0]))
        for _, c1, c2, end in self.segments:
            mob.add_cubic_bezier_curve_to(svg(*c1), svg(*c2), svg(*end))
        return mob


# -- timeline (the artboard's CSS/SMIL keyframes, 6 s loop) -------------------------------
def drawn_length(phase: float) -> float:
    """stroke-dasharray 900: 900 SVG units appear between 0% and 50% (ease-in-out), then hold."""
    return 900 * rate_functions.ease_in_out_sine(min(phase / (LOOP / 2), 1.0))


def ramp(t: float, start: float, end: float) -> float:
    return float(np.clip((t - start) / (end - start), 0.0, 1.0))


def typed_chars(t: float) -> int:
    """Typing runs from 10% to 40% of the loop in one step per character."""
    p = ramp(t, 0.1 * LOOP, 0.4 * LOOP)
    return len(COMMAND) if p >= 1 else int(p * len(COMMAND))


# -- static pieces ----------------------------------------------------------------------------
def backdrop() -> ImageMobject:
    """Radial violet glow (70% x 60% at 50% 40%) plus a very soft 56 px grid, pixel exact."""
    y, x = np.mgrid[0:HEIGHT, 0:WIDTH] + 0.5
    r = np.hypot((x - 0.5 * WIDTH) / (0.7 * WIDTH), (y - 0.4 * HEIGHT) / (0.6 * HEIGHT))
    t = np.clip(r / 0.7, 0, 1)[..., None]
    rgb = (1 - t) * _rgb(BRAND.background_light) + t * _rgb(BRAND.background)
    lines = np.zeros((HEIGHT, WIDTH), bool)
    lines[:, 0::56] = True  # 90deg gradient: from the left edge
    lines[HEIGHT - 1 :: -56, :] = True  # 0deg gradient: from the bottom edge
    rgb = np.where(lines[..., None], rgb * 0.95 + _rgb(BRAND.secondary) * 0.05, rgb)
    rgba = np.dstack([rgb * 255, np.full((HEIGHT, WIDTH), 255)]).astype(np.uint8)
    image = _full_frame(rgba)
    image.set_resampling_algorithm(RESAMPLING_ALGORITHMS["nearest"])
    return image


def text(content: str, font: str, em_px: float, cap: float, **kwargs) -> Text:  # noqa: ANN003
    """Text whose capital letters are ``cap * em_px`` banner pixels tall."""
    style = {k: v for k, v in kwargs.items() if k in ("weight", "slant")}
    ref = Text("H", font=font, **style)
    return Text(content, font=font, **kwargs).scale(cap * em_px * UNIT / ref.height)


def sit(mob: Text, glyph: int, baseline: float) -> Text:
    """Shift ``mob`` vertically so glyph number ``glyph`` rests on ``baseline`` (scene y)."""
    return mob.shift([0, baseline - mob[glyph].get_bottom()[1], 0])


def wordmark() -> Text:
    mark = Text("ColabGram", font=BRAND.font, weight=BOLD, color=BRAND.text, t2c={"Gram": BRAND.primary})
    mark.scale_to_fit_width(600 * STAGE_SCALE * UNIT)
    mark.move_to(svg(390, 0)[0] * np.array([1, 0, 0]))
    return sit(mark, 2, svg(0, 150)[1])  # the "l" sits on the SVG baseline y=150


def axis() -> VGroup:
    opacity = 0.75
    line = Line(svg(30, 230), svg(760, 230), stroke_color=BRAND.muted, stroke_width=stroke(2.5))
    # marker: 10x10 triangle drawn at 7 x stroke width, tip 2 marker units past the line end
    size = 0.7 * 2.5 * 10
    tip = 760 + 0.2 * size
    head = Polygon(svg(tip - size, 230 - size / 2), svg(tip, 230), svg(tip - size, 230 + size / 2))
    head.set_stroke(width=0).set_fill(BRAND.muted, opacity=1)
    ticks = VGroup(
        *[Line(svg(x, 224), svg(x, 236), stroke_color=BRAND.muted, stroke_width=stroke(2)) for x in range(110, 671, 70)]
    ).set_stroke(opacity=0.6)
    return VGroup(VGroup(line, head).set_opacity(opacity), ticks)


def slope_label() -> Text:
    label = text("m = f′(x)", "serif", 17 * STAGE_SCALE, 0.7, slant=ITALIC, weight=SEMIBOLD, color=BRAND.accent)
    label.shift(svg(640, 0)[0] * np.array([1, 0, 0]) - label.get_left() * np.array([1, 0, 0]))
    return sit(label, 0, svg(0, 290)[1])


def strip() -> tuple[RoundedRectangle, Text, Text]:
    top = HEIGHT - PAD_Y - STRIP_H
    panel = RoundedRectangle(
        width=(WIDTH - 2 * PAD_X) * UNIT, height=STRIP_H * UNIT, corner_radius=8 * UNIT
    ).move_to(px(WIDTH / 2, top + STRIP_H / 2))
    panel.set_fill(BRAND.card, opacity=1).set_stroke(PANEL_BORDER, width=1 * UNIT / 0.01)
    mono = "JetBrains Mono"
    baseline = px(0, top + 28)[1]
    line = text(f"~ › {COMMAND}", mono, 16, 0.73, color=BRAND.text, t2c={"~": BRAND.primary, "›": BRAND.primary})
    line.shift(px(PAD_X + 15, 0)[0] * np.array([1, 0, 0]) - line.get_left() * np.array([1, 0, 0]))
    sit(line, 2, baseline)  # "c" of colabgram
    done = text(DONE, mono, 16, 0.73, color=BRAND.accent)
    done.shift(px(WIDTH - PAD_X - 15, 0)[0] * np.array([1, 0, 0]) - done.get_right() * np.array([1, 0, 0]))
    sit(done, 1, baseline)  # "c" of clase
    return panel, line, done


# -- moving pieces ----------------------------------------------------------------------------
def partial(curve: Curve, full: VMobject, length: float) -> VMobject:
    if length <= 0:
        return VMobject()  # nothing drawn yet (and no halo around an invisible path)
    piece = full.copy()
    g = curve.at_length(min(length, curve.length))
    return piece.pointwise_become_partial(full, 0, g / len(curve.segments))


def probe(curve: Curve, length: float, alpha: float) -> VGroup:
    """Green point riding the curve with its tangent line: slope from B'(t), not from the path."""
    g = curve.at_length(length)
    seg, t = curve._seg(g)
    pos = svg(*bezier(seg, t))
    d = bezier_slope(seg, t)
    direction = np.array([d[0], -d[1], 0.0]) / math.hypot(d[0], d[1])  # SVG y points down
    half = 62 * STAGE_SCALE * UNIT
    tangent = Line(pos - half * direction, pos + half * direction, stroke_color=BRAND.accent)
    tangent.set_stroke(width=stroke(3.5), opacity=alpha).set_cap_style(CapStyleType.ROUND)
    radius = 7 * STAGE_SCALE * UNIT
    glow = VGroup(
        *[
            Circle(radius=radius * k, stroke_width=0).set_fill(BRAND.accent, opacity=0.16 * alpha).move_to(pos)
            for k in (2.4, 1.9, 1.5)
        ]
    )
    dot = Circle(radius=radius, stroke_width=0).set_fill(BRAND.accent, opacity=alpha).move_to(pos)
    return VGroup(glow, tangent, dot)


class Banner(Scene):
    def construct(self) -> None:
        violet, blue = Curve(VIOLET), Curve(BLUE)
        violet_full = violet.mobject(BRAND.primary, 4)
        blue_full = blue.mobject(BRAND.secondary, 2, opacity=0.45)
        panel, line, done = strip()
        self.add(backdrop(), wordmark(), axis(), slope_label(), panel, line, done)

        clock = ValueTracker(0.0)
        waves, rider = VGroup(), VGroup()
        self.add(waves, rider)

        def update_waves(m: VGroup) -> None:
            t = clock.get_value() % LOOP
            back = partial(blue, blue_full, drawn_length((t - 0.3) % LOOP))  # animation-delay .3s
            front = partial(violet, violet_full, drawn_length(t))
            glow = halo(front, BRAND.primary, layers=4, width=stroke(4))
            m.become(VGroup(back, glow, front))

        def update_rider(m: VGroup) -> None:
            t = clock.get_value() % LOOP
            moving = ramp(t, LOOP / 2, LOOP)  # keyPoints 0;0;1 at keyTimes 0;.5;1
            m.become(probe(violet, moving * violet.length, ramp(t, 0.48 * LOOP, 0.55 * LOOP)))

        def update_strip(_: VGroup) -> None:
            t = clock.get_value() % LOOP
            shown = 2 + len(COMMAND[: typed_chars(t)].replace(" ", ""))  # glyphs: "~", "›", command
            for i, glyph in enumerate(line):
                glyph.set_fill(opacity=1.0 if i < shown else 0.0)
            done.set_fill(opacity=ramp(t, 0.5 * LOOP, 0.56 * LOOP))

        waves.add_updater(update_waves)
        rider.add_updater(update_rider)
        line.add_updater(update_strip)
        for mob in (waves, rider, line):
            mob.update()
        self.play(clock.animate.set_value(LOOP), run_time=LOOP, rate_func=linear)


def render(out_dir: Path) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    register_fonts()
    with tempfile.TemporaryDirectory(prefix="colabgram-brand-") as media:
        settings = {
            "pixel_width": WIDTH,
            "pixel_height": HEIGHT,
            "frame_rate": FPS,
            "frame_height": FRAME_HEIGHT,
            "frame_width": FRAME_HEIGHT * WIDTH / HEIGHT,
            "background_color": BRAND.background,
            "media_dir": media,
            "output_file": "colabgram-banner",
            "disable_caching": True,
            "write_to_movie": True,
            "preview": False,
            "verbosity": "WARNING",
            "progress_bar": "none",
        }
        with tempconfig(settings):
            scene = Banner()
            scene.render()
            video = Path(scene.renderer.file_writer.movie_file_path)
        graph = (  # the mp4 is already 900x506 at 15 fps; a diff-based palette keeps the GIF small
            "[0:v]split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle"
        )
        gif = _run("gif", ["-i", str(video), "-filter_complex", graph, "-loop", "0"], out_dir / "colabgram-banner.gif")
        png = write_thumbnail(video, 4.2, out_dir / "colabgram-banner.png")
    return gif, png


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out_dir", type=Path, help="directory for colabgram-banner.gif and .png")
    for path in render(ap.parse_args().out_dir):
        print(path)


if __name__ == "__main__":
    main()
