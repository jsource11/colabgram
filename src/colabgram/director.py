"""Director: turns normalized scenes into choreography on a Manim scene.

Layout is automatic: a title shows at the top during its own scene, with the single *stage*
below it; when the next scene starts the title leaves and the stage takes the whole frame.
Each content primitive replaces the stage (the old content dissolves).
"""

from __future__ import annotations

import math
import textwrap
from html import escape
from typing import Any, Callable

import numpy as np
from manim import (
    BOLD,
    DL,
    DOWN,
    DR,
    LEFT,
    RIGHT,
    UP,
    UL,
    UR,
    AnimationGroup,
    Axes,
    Circle,
    GrowFromCenter,
    MarkupText,
    Mobject,
    RegularPolygon,
    Restore,
    Scene,
    Square,
    Star,
    Text,
    Triangle,
    VGroup,
    VMobject,
    config,
)

from . import style
from .handlers import HANDLERS, load_extensions
from .mathtext import build_equation
from .primitives import ScriptError
from .safe_math import ExpressionError, sample_domain
from .script import DEFAULT_TRANSITION, keep_carries
from .themes import DEFAULT_BACKGROUND, resolve_theme
from .voice.subtitles import burn_band

FONT_SIZES = {"small": 28, "medium": 34, "large": 44}
VOICE_GAP = 0.7  # seconds of silence after a scene's voice before the next scene
STAGE_EXIT = 1.1  # seconds at pace 1 the stage takes to leave
TITLE_EXIT = 0.7  # seconds at pace 1 a title takes to evaporate
SCENE_BREATH = 0.4  # seconds at pace 1 of empty stage between an exit and the next entrance
LANDSCAPE_FRAME_WIDTH = 8 * 16 / 9  # scene units across a 16:9 frame
TITLE_GAP = 0.6  # between a title and the stage fit area: the glass card's margin + air
CARD_MARGIN = 0.45  # a glass card reaches this far outside the stage fit area
SAFE_MARGIN = 0.9  # frame edge to the stage fit area (top and bottom): a card's margin + air
TITLE_BAND = 2.0  # frame top to the stage fit area while a title shows (landscape, at most)
TITLE_BUFF = 0.45  # frame top to the title
CLOSING_WAIT = 0.4  # seconds at pace 1 the last frame holds after the stage clears
SIDE_MARGIN = 1.6  # frame width - stage width
KEEP_MORPH = 1.2  # seconds at pace 1 a kept stage takes to morph into the next scene's
# shorts: true (vertical only): the short look
SHORTS_TEXT_SCALE = 1.3  # title and Director text helper sizes grow this much
SHORTS_SIDE_MARGIN = 1.0  # narrower side margins: a wider stage
SHORTS_TITLE_DROP = 0.35  # the title sits this much lower, with more air above it


def wrap_width(width: int, frame_width: float) -> int:
    """Characters per line: ``width`` is for a 16:9 frame; narrower frames wrap sooner."""
    if frame_width >= LANDSCAPE_FRAME_WIDTH - 1e-6:
        return width
    return max(1, round(width * frame_width / LANDSCAPE_FRAME_WIDTH))


LABEL_INSET = 0.2  # a plot label's distance inside the plot area's corner


def _clear_corner(label: Mobject, area: Mobject, curve: np.ndarray) -> bool:
    """Move ``label`` to the inner corner of ``area`` farthest from the ``curve`` points,
    or above ``area`` when the curve comes close to every corner (then True: the caller refits)."""
    pts = curve[:, :2]
    best, best_gap = None, -1.0
    for corner in (UR, UL, DR, DL):  # ties keep the first: top right reads first
        label.move_to(area.get_corner(corner) - corner * (LABEL_INSET + np.array([label.width, label.height, 0]) / 2))
        (x0, y0), (x1, y1) = label.get_corner(DL)[:2], label.get_corner(UR)[:2]
        dx = np.maximum(np.maximum(x0 - pts[:, 0], pts[:, 0] - x1), 0)
        dy = np.maximum(np.maximum(y0 - pts[:, 1], pts[:, 1] - y1), 0)
        gap = float(np.hypot(dx, dy).min())
        if gap > best_gap:
            best, best_gap = label.get_center(), gap
    label.move_to(best)
    if best_gap >= LABEL_INSET:
        return False
    label.next_to(area, UP, buff=LABEL_INSET).align_to(area, RIGHT)  # every corner is taken
    return True


class Director:
    def __init__(
        self,
        scene: Scene,
        script: dict[str, Any],
        voice_seconds: list[float | None] | None = None,
        on_scene: Callable[[int, dict[str, Any]], None] | None = None,
    ) -> None:
        self.scene = scene
        self.on_scene = on_scene  # told each scene's index and item as it starts (progress)
        self.voice_seconds = voice_seconds or []
        self.voice_starts: list[float | None] = []  # when each scene's voice starts, in seconds
        self.scene_ends: list[float] = []  # when each scene ends (next one starts), in seconds
        self.theme = resolve_theme(script)
        self.pace = script["pace"]
        self.step_hold: float | None = None  # the running scene's pause between steps, if set
        self.transition = script.get("transition", DEFAULT_TRANSITION)  # how the stage leaves
        self.carry = False  # the running scene takes over the kept stage of the previous one
        self.kept: Mobject | None = None  # that stage, between clear_stage and the morph
        self.title: VGroup | None = None
        self.stage: Mobject | None = None
        shorts = bool(script.get("shorts"))
        self.text_scale = SHORTS_TEXT_SCALE if shorts else 1.0
        self.title_drop = SHORTS_TITLE_DROP if shorts else 0.0
        self.max_w = config.frame_width - (SHORTS_SIDE_MARGIN if shorts else SIDE_MARGIN)
        half = config.frame_height / 2
        # The optional brand frame: fixed header/footer for the whole video, the stage between.
        # Each band exists only when one of its positions is set; an absent band keeps its space.
        self.frame: VGroup | None = None
        self.header_rule: Mobject | None = None
        self.footer_rule: Mobject | None = None
        self.brand_gap = 0.0  # a brand rule to the title, or to a card's margin
        self.footer_lift = 0.0  # footer height / frame height: burned subtitles sit above it
        self.stage_top = half - SAFE_MARGIN
        self.stage_bottom = -half + SAFE_MARGIN
        floor = -half  # where the burned subtitles start
        if script.get("brand"):
            shape = "landscape" if config.frame_width >= LANDSCAPE_FRAME_WIDTH - 1e-6 else "narrow"
            layout = style.BRAND_LAYOUTS[script["brand"]["size"]][shape]
            self.brand_gap = layout.stage_gap
            self.frame, self.header_rule, self.footer_rule = style.brand_frame(
                script["brand"], self.theme, layout
            )
            if self.header_rule is not None:
                self.stage_top = self.header_rule.get_y() - self.brand_gap - CARD_MARGIN
            if self.footer_rule is not None:
                floor = self.footer_rule.get_y()
                self.stage_bottom = floor + self.brand_gap + CARD_MARGIN
                self.footer_lift = (floor + half) / config.frame_height
        if script.get("subtitles") == "burn":  # keep the burned-subtitle band free
            zone = burn_band(config.frame_width, config.frame_height) + CARD_MARGIN
            self.stage_bottom = max(self.stage_bottom, floor + zone)
        self._stage_area(self.stage_top)  # no title shows: the whole frame

        load_extensions()
        scene.camera.background_color = self.theme.background
        background = script.get("background") or DEFAULT_BACKGROUND
        layers = style.backdrop(self.theme, background)
        if layers:
            scene.add(*layers)
        if self.frame is not None:  # above the backdrop; scene exits never take it
            scene.add(self.frame)
        # The optional progress bar: on the top edge (above any header band), no stage space.
        self.progress_bar: Mobject | None = None
        if script.get("progress"):
            from .motionfx.bar import PROGRESS_GLIDE, progress_bar

            colors = script["progress"]
            self.progress_bar = progress_bar(
                colors["color_from"] or self.theme.secondary,
                colors["color_to"] or self.theme.primary,
                glide=self.t(PROGRESS_GLIDE),
            )
            scene.add(self.progress_bar)

    # -- plumbing ---------------------------------------------------------------
    def t(self, seconds: float) -> float:
        return seconds * self.pace

    def step_pause(self, default: float) -> None:
        """Pause between steps: the scene's step_hold, else the primitive's own default (both paced)."""
        seconds = default if self.step_hold is None else self.step_hold
        if seconds > 0:
            self.scene.wait(self.t(seconds))

    def play(self, *anims, run_time: float | None = None) -> None:  # noqa: ANN002
        kwargs = {"run_time": self.t(run_time)} if run_time else {}
        self.scene.play(*anims, **kwargs)

    def text(self, value: str, size: int, color: str | None = None, width: int = 44) -> Text:
        width = wrap_width(width, config.frame_width)
        if self.text_scale != 1.0:  # shorts: bigger letters, so fewer of them per line
            size *= self.text_scale
            width = max(1, round(width / self.text_scale))
        wrapped = "\n".join(textwrap.fill(line, width) for line in value.splitlines() or [""])
        return Text(
            wrapped,
            font=self.theme.font,
            font_size=size,
            color=color or self.theme.text,
            line_spacing=0.9,
        )

    def fit(self, mob: Mobject, card: bool = False, margin: float = 0.0) -> Mobject:
        """Shrink ``mob`` into the stage area and center it there.

        ``card``: a glass card will wrap ``mob``, so ``mob`` stays ``TITLE_GAP`` under the title
        (the card's margin + air). Vertical/square stages already start there; the fixed
        landscape band does not, and a tall card would cover the subtitle.
        ``margin``: room kept free on every side of ``mob`` inside the stage area, so a glass
        card of ``CARD_MARGIN`` around it, not just the content, stays inside the stage band.
        """
        max_h, ceiling = self._fit_area(card)
        room_w, room_h = self.max_w - 2 * margin, max_h - 2 * margin
        factor = min(1.0, room_w / max(mob.width, 1e-6), room_h / max(mob.height, 1e-6))
        mob.scale(factor).move_to(self.stage_center)
        if ceiling is not None and mob.get_top()[1] > ceiling:
            mob.shift(DOWN * (mob.get_top()[1] - ceiling))
        return mob

    def _fit_area(self, card: bool) -> tuple[float, float | None]:
        """(height ``fit`` may use, top it may not cross or None); see ``fit``."""
        max_h, ceiling = self.max_h, None
        if card and self.title is not None:
            ceiling = self.title.get_bottom()[1] - TITLE_GAP
            max_h = min(max_h, ceiling - (self.stage_center[1] - self.max_h / 2))
        return max_h, ceiling

    def role(self, name: str) -> str:
        return getattr(self.theme, name)

    def _remove(self, mob: Mobject) -> None:
        self.scene.remove(*mob.get_family())

    def clear_stage(self, breathe: bool = True) -> None:
        if self.stage is not None and self.carry:  # keep: it stays until the new content morphs it
            self.kept, self.stage, self.carry = self.stage, None, False
        if self.stage is not None:
            self.play(*style.stage_exit(self.transition, self.stage, self.theme), run_time=STAGE_EXIT)
            self._remove(self.stage)
            self.stage = None
            if breathe:  # the old content is gone before the new one enters
                self.scene.wait(self.t(SCENE_BREATH))

    def retire_title(self, breathe: bool = True) -> None:
        """The title evaporates and the stage takes the whole frame again."""
        if self.title is not None:
            self.play(style.dissolve(self.title), run_time=TITLE_EXIT)
            self._remove(self.title)
            self.title = None
            if breathe and self.stage is None:  # nothing else leaves: breathe here, else clear_stage does
                self.scene.wait(self.t(SCENE_BREATH))
        self._stage_area(self.stage_top)

    def show_on_card(self, content: Mobject, run_time: float = 1.2) -> None:
        """Fit ``content``, unfold a glass card around it, then materialize it.

        Layout and card are computed *before* materialize scatters the parts.
        """
        self.fit(content, card=True)
        card = style.glass_card(content, self.theme)
        if self.morph_kept(VGroup(card, content)):
            return
        opening = style.unfold(card)
        self.scene.add(card)
        self.play(opening, run_time=0.6)
        entrance = style.materialize(content, run_time=self.t(run_time))
        self.scene.add(content)
        self.play(entrance)
        self.stage = VGroup(card, content)

    def morph_kept(self, stage: Mobject) -> bool:
        """Morph the kept stage of the previous scene into ``stage``, laid out and finished.

        False (nothing played) when no stage was kept: the caller plays its own entrance.
        """
        kept, self.kept = self.kept, None
        if kept is None:
            return False
        self._remove(kept)  # its parts were added one by one: one group, so the morph can take it
        self.scene.add(kept)
        self.play(style.morph(kept, stage), run_time=KEEP_MORPH)
        self._remove(kept)
        self._remove(stage)
        self.scene.add(stage)
        self.stage = stage
        return True

    # -- entry point --------------------------------------------------------------
    def run(self, scenes: list[dict[str, Any]]) -> None:
        for index, item in enumerate(scenes):
            if self.progress_bar is not None:  # it glides toward the end of this scene's share
                self.progress_bar.goal = (index + 1) / len(scenes)
            if self.on_scene is not None:
                self.on_scene(index, item)
            start = self.scene.renderer.time
            base_pace = self.pace
            self.pace = base_pace * item.get("pace", 1.0)  # the scene's own speed; the previous content leaves at it too
            self.step_hold = item.get("step_hold")
            self.carry = index > 0 and keep_carries(scenes, index - 1)
            try:
                if item["type"] != "title":
                    self.retire_title()  # a title shows only during its own scene
                enter = getattr(self.scene, "colabgram_enter_scene", None)
                if enter is not None:  # the 3D scene class turns its camera; 2D scenes have none
                    enter(self, item)
                builtin = getattr(self, f"_{item['type']}", None)
                if builtin is not None:
                    builtin(**item["params"])
                else:
                    HANDLERS[item["type"]](self, **item["params"])
                if item.get("hold"):
                    self.scene.wait(self.t(item["hold"]))
            except ScriptError as exc:
                raise ScriptError(f"scene {index + 1} ({item['type']}): {exc}") from None
            finally:
                self.pace = base_pace
                self.step_hold = None
                self.carry, self.kept = False, None
            spoken = self.voice_seconds[index] if index < len(self.voice_seconds) else None
            self.voice_starts.append(start if spoken else None)
            if spoken:  # the scene lasts at least as long as its voice, plus a breath
                remaining = start + spoken + VOICE_GAP - self.scene.renderer.time
                if remaining > 1 / config.frame_rate:
                    self.scene.wait(remaining)
            self.scene_ends.append(self.scene.renderer.time)
        self.clear_stage(breathe=False)  # nothing enters after the last scene: the closing wait holds
        self.retire_title(breathe=False)
        if self.progress_bar is not None:  # full on every frame of the closing wait
            from .motionfx.bar import finish_glide

            finish_glide(self.progress_bar)
        self.scene.wait(self.t(CLOSING_WAIT))

    # -- primitives ---------------------------------------------------------------
    def _title(self, text: str, subtitle: str | None) -> None:
        self.clear_stage()
        head = MarkupText(
            f'<span letter_spacing="4096">{escape(text.upper())}</span>',
            font=self.theme.font,
            font_size=38 * self.text_scale,
            weight=BOLD,
            color=self.theme.text,
        )
        if head.width > self.max_w:
            head.scale_to_fit_width(self.max_w)
        bar = style.accent_bar(min(head.width * 0.5, 3.5), self.theme)
        parts = [head, bar]
        if subtitle:
            parts.append(self.text(subtitle, 24, self.theme.muted, width=70))
        group = VGroup(*parts).arrange(DOWN, buff=0.2)
        if group.width > self.max_w:  # a long subtitle in a narrow frame
            group.scale_to_fit_width(self.max_w)
        group.to_edge(UP, buff=TITLE_BUFF + self.title_drop)
        if self.header_rule is not None:  # under the header rule
            ceiling = self.header_rule.get_y() - self.brand_gap - self.title_drop
            group.shift(UP * (ceiling - group.get_top()[1]))
        self._stage_below(group)

        anims = []
        if self.title is not None:
            old = self.title
            anims.append(style.dissolve(old, run_time=0.7))
        entrance = style.materialize(head, run_time=1.1)
        self.scene.add(head)
        self.play(*anims, entrance, run_time=1.1)
        if self.title is not None:
            self._remove(self.title)
        tail = [GrowFromCenter(bar, rate_func=style.snap)]
        if subtitle:
            tail.append(style.materialize(parts[2], run_time=0.8))
            self.scene.add(parts[2])
        self.play(*tail, run_time=0.8)
        self.title = group

    def _stage_below(self, title: Mobject) -> None:
        """While a title shows the stage starts under it.

        Landscape keeps its fixed title band; vertical/square frames, where the title's lines
        wrap, start under the title's bottom.
        """
        top = config.frame_height / 2 - TITLE_BAND
        if self.header_rule is not None:  # the same band, measured from the title under the header
            top = title.get_top()[1] - (TITLE_BAND - TITLE_BUFF)
        if config.frame_width < LANDSCAPE_FRAME_WIDTH - 1e-6:
            top = min(top, title.get_bottom()[1] - TITLE_GAP)
        self._stage_area(top)

    def _stage_area(self, top: float) -> None:
        """Stage fit area from ``top`` down to ``stage_bottom``."""
        self.max_h = top - self.stage_bottom
        self.stage_center = UP * (top + self.stage_bottom) / 2

    def _text(self, text: str, size: str) -> None:
        self.clear_stage()
        body = self.text(text, FONT_SIZES[size], width={"small": 52, "medium": 44, "large": 32}[size])
        self.show_on_card(body, run_time=1.2)
        self.scene.wait(self.t(reading_time(text)))

    def _bullets(self, items: list[str]) -> None:
        self.clear_stage()
        rows = VGroup()
        for item in items:
            dot = style.glow_dot(self.theme.accent, radius=0.05)
            rows.add(VGroup(dot, self.text(item, 30, width=48)).arrange(RIGHT, buff=0.3, aligned_edge=UP))
        rows.arrange(DOWN, buff=0.35, aligned_edge=LEFT)
        self.fit(rows, card=True)
        card = style.glass_card(rows, self.theme)
        opening = style.unfold(card)
        self.scene.add(card)
        self.play(opening, run_time=0.6)
        for i, row in enumerate(rows):
            entrance = style.materialize(row, run_time=self.t(0.8), seed=i)
            self.scene.add(row)
            self.play(entrance)
            self.step_pause(0.3 + reading_time(items[i]) * 0.6)
        self.stage = VGroup(card, rows)

    def _equation(self, tex: str, highlight: list[str], caption: str | None) -> None:
        self.clear_stage()
        eq, found = build_equation(tex, self.theme.math, highlight, self.theme.accent)
        content = VGroup(eq)
        if caption:  # only the formula shrinks to fit: the caption keeps its readable size
            cap = self.text(caption, 26, self.theme.muted, width=56)
            max_h, _ = self._fit_area(card=True)
            room = max(max_h - cap.height - 0.45, max_h / 2)  # a huge caption: fit shrinks both
            eq.scale(min(1.0, self.max_w / eq.width, room / eq.height))
            content.add(cap).arrange(DOWN, buff=0.45)
        self.show_on_card(content, run_time=1.3)
        spots = []
        for part in found:
            ring, breathe = style.spotlight(part, self.theme)
            self.scene.add(ring)
            self.play(breathe)
            spots.append(ring)
        if spots:
            self.stage = VGroup(self.stage, *spots)
        self.scene.wait(self.t(1.2 + (reading_time(caption) if caption else 0.0)))

    def _plot(self, fn: str, range: list[float], label: str | None, color: str) -> None:  # noqa: A002
        self.clear_stage()
        x_min, x_max = range
        try:
            xs, ys = sample_domain(fn, x_min, x_max)
        except ExpressionError as exc:
            raise ScriptError(str(exc)) from None
        y_lo, y_hi = _y_bounds(ys)
        x_length = self.max_w * 0.8
        axes = Axes(
            x_range=[x_min, x_max, _nice_step(x_max - x_min)],
            y_range=[y_lo, y_hi, _nice_step(y_hi - y_lo)],
            x_length=x_length,
            y_length=min(self.max_h * 0.85, x_length),  # a tall stage: height ≈ width
            tips=False,
            axis_config={"color": self.theme.text, "stroke_width": 2, "include_ticks": True},
        ).move_to(self.stage_center)
        axes.set_stroke(opacity=0.45)
        stroke = self.role(color)
        # Draw from the validated samples only: no new evaluations at render time.
        graph = VMobject().set_points_smoothly([axes.c2p(x, y) for x, y in zip(xs, ys)])
        graph.set_stroke(stroke, width=4)
        glow = style.halo(graph, stroke) if self.theme.glow else VGroup()
        stage = VGroup(axes, glow, graph)
        if label:
            text, _ = build_equation(label, self.theme.math, [], self.theme.math, scale=0.8)
            above = _clear_corner(text, axes, graph.points)
            stage.add(text)
            if above:  # plot + label shrink together into the stage
                self.fit(stage)

        if not self.morph_kept(stage):
            axes_in = style.materialize(axes, run_time=self.t(0.9))
            self.scene.add(axes)
            self.play(axes_in)
            self.play(style.light_trace(graph, self.theme, stroke, run_time=self.t(1.8)))
            glow.save_state()
            glow.set_opacity(0)
            self.scene.add(glow)
            self.play(Restore(glow), run_time=0.5)
            if label:
                entrance = style.materialize(text, run_time=self.t(0.8))
                self.scene.add(text)
                self.play(entrance)
        dot, run = style.comet(graph, self.theme.accent, run_time=self.t(1.6))
        self.scene.add(dot)
        self.play(run)
        stage.add(dot)
        self.stage = stage
        self.scene.wait(self.t(0.4))

    def _shape(self, kind: str, label: str | None, color: str) -> None:
        self.clear_stage()
        builders = {
            "circle": lambda: Circle(radius=1.5),
            "square": lambda: Square(side_length=2.6),
            "triangle": lambda: Triangle().scale(1.7),
            "hexagon": lambda: RegularPolygon(6).scale(1.6),
            "star": lambda: Star(outer_radius=1.7, inner_radius=0.75),
        }
        stroke = self.role(color)
        shape: VMobject = builders[kind]().set_stroke(stroke, width=5).set_fill(stroke, opacity=0)
        content = VGroup(shape)
        if label:
            content.add(self.text(label, 30))
            content.arrange(DOWN, buff=0.4)
        self.fit(content)
        fill = 0.18  # the finished shape's fill opacity
        if self.kept is not None:  # keep: the kept stage morphs into the finished shape
            shape.set_fill(stroke, opacity=fill)
            glow = style.halo(shape, stroke) if self.theme.glow else VGroup()
            self.morph_kept(VGroup(glow, content))
        else:
            self.play(style.light_trace(shape, self.theme, stroke, run_time=self.t(1.6)))
            glow = style.halo(shape, stroke) if self.theme.glow else VGroup()
            glow.save_state()
            glow.set_opacity(0)
            self.scene.add(glow)
            anims = [Restore(glow), shape.animate.set_fill(stroke, opacity=fill)]
            if label:
                anims.append(style.materialize(content[1], run_time=self.t(0.8)))
                self.scene.add(content[1])
            self.play(AnimationGroup(*anims), run_time=0.8)
            self.stage = VGroup(glow, content)
        self.scene.wait(self.t(0.5))

    def _wait(self, seconds: float) -> None:
        self.scene.wait(max(self.t(seconds), 1 / config.frame_rate))


def reading_time(text: str) -> float:
    """Seconds a viewer needs to read ``text`` (~3.3 words/s, min 1.2s)."""
    return max(1.2, 0.8 + len(text.split()) * 0.3)


def _y_bounds(ys: list[float]) -> tuple[float, float]:
    """Padded y-axis bounds; spans too small to draw become a unit window."""
    lo, hi = float(min(ys)), float(max(ys))
    if hi - lo < 1e-6 * max(abs(lo), abs(hi), 1.0):
        mid = (lo + hi) / 2
        return mid - 1.0, mid + 1.0
    pad = (hi - lo) * 0.1
    return lo - pad, hi + pad


def _nice_step(span: float) -> float:
    raw = span / 6
    magnitude = 10 ** math.floor(math.log10(raw))
    for k in (1, 2, 2.5, 5, 10):
        if raw <= k * magnitude:
            return k * magnitude
    return 10 * magnitude
