"""colabgram's signature motion language.

Deliberately different from the classic math-video vocabulary (Write / Create /
plain FadeIn on flat black):

* ``materialize``  – parts converge from a scattered cloud and snap into place.
* ``light_trace``  – a glowing pen tip draws strokes, leaving a fading halo.
* ``glass_card``   – content sits on translucent rounded cards that unfold.
* ``dissolve``     – parts drift upward and evaporate when leaving.
* ``light_sweep``  – a soft band of light crosses the stage; content evaporates behind it.
* ``soft_fade``    – the whole stage eases back a little and fades out together.
* ``evaporate``    – content breaks into glowing particles that drift apart and fade.
* ``stage_exit``   – the script's ``transition`` (sweep, dissolve, fade, particles, dissolve_particles).
* ``constellation``– a living background of drifting, linked dots over radial light.
* ``spotlight``    – a breathing rounded halo marks what matters.
* ``snap``         – back-out easing with a small overshoot, used everywhere.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from manim import (
    DOWN,
    LEFT,
    ORIGIN,
    RIGHT,
    UP,
    Animation,
    AnimationGroup,
    Circle,
    Dot,
    ImageMobject,
    LaggedStart,
    ManimColor,
    Line,
    Mobject,
    MoveAlongPath,
    Rectangle,
    ReplacementTransform,
    Restore,
    RoundedRectangle,
    Succession,
    TransformMatchingShapes,
    VGroup,
    VMobject,
    config,
    rate_functions,
)

from .themes import Theme


# -- easing -------------------------------------------------------------------
def snap(t: float) -> float:
    """Back-out easing: fast arrival, ~6% overshoot, settle."""
    c1 = 1.4
    c3 = c1 + 1
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


def glide(t: float) -> float:
    """Exponential ease-out: decisive start, long soft landing."""
    return 1.0 if t >= 1 else 1 - 2 ** (-10 * t)


# -- helpers ------------------------------------------------------------------
def leaves(mob: Mobject) -> list[Mobject]:
    """Drawable leaf parts (glyphs, strokes) of a mobject tree."""
    return [m for m in mob.get_family() if not m.submobjects and m.has_points()]


def morph(source: Mobject, target: Mobject) -> Animation:
    """``source`` turns into ``target``: matching shapes travel, the rest fades across.

    One part on either side has nothing to match, so it is reshaped whole instead, and so are
    parts Manim cannot pair (two plots on different axes fail inside its matching).
    """
    if len(leaves(source)) > 1 and len(leaves(target)) > 1:
        try:  # probe on copies: the failure only shows when the animation begins
            TransformMatchingShapes(source.copy(), target.copy()).begin()
        except ValueError:
            pass
        else:
            return TransformMatchingShapes(source, target, path_arc=0.9, rate_func=snap)
    return ReplacementTransform(source, target, path_arc=0.6, rate_func=snap)


def halo(mob: VMobject, color: str, layers: int = 5, width: float = 3.0) -> VGroup:
    """Soft glow: widening, fading stroke copies placed behind ``mob``."""
    group = VGroup()
    for i in range(layers, 0, -1):
        copy = mob.copy()
        copy.set_fill(opacity=0)
        copy.set_stroke(color, width=width + i * 4.0, opacity=0.06 + 0.02 * (layers - i))
        group.add(copy)
    return group


def glow_dot(color: str, radius: float = 0.06) -> VGroup:
    core = Dot(radius=radius, color="#ffffff")
    rings = VGroup(
        *[
            Circle(radius=radius * k, stroke_width=0)
            .set_fill(color, opacity=0.5 / k)
            for k in (1.8, 3.0, 4.5)
        ]
    )
    return VGroup(rings, core)


# -- entrances ----------------------------------------------------------------
def materialize(mob: Mobject, run_time: float = 1.2, seed: int = 7) -> Animation:
    """Scatter the parts of ``mob`` and let them converge with a snap.

    The mobject must be added to the scene by the caller *after* this call
    (its parts start invisible).
    """
    rng = np.random.default_rng(seed)
    parts = leaves(mob)
    anims = []
    for part in parts:
        part.save_state()
        offset = np.array([*rng.normal(0, 0.45, 2), 0.0]) + DOWN * 0.25
        part.shift(offset).scale(0.35).rotate(rng.uniform(-0.9, 0.9)).set_opacity(0)
        anims.append(Restore(part, rate_func=snap))
    lag = min(0.08, 1.5 / max(len(anims), 1))
    return LaggedStart(*anims, group=mob, lag_ratio=lag, run_time=run_time)


def light_trace(path: VMobject, theme: Theme, color: str, run_time: float = 1.6) -> Animation:
    """Draw ``path`` with a glowing pen tip riding the stroke's leading edge."""
    tip = glow_dot(color)
    tip.move_to(path.get_start())

    class _Trace(Animation):
        def __init__(self) -> None:
            self.target_path = path
            self.full = path.copy()
            super().__init__(VGroup(path, tip), run_time=run_time, rate_func=glide)

        def interpolate_mobject(self, alpha: float) -> None:
            self.target_path.pointwise_become_partial(self.full, 0, alpha)
            tip.move_to(self.full.point_from_proportion(min(alpha, 0.999)))
            tip.set_opacity(1 - max(0.0, alpha - 0.85) / 0.15)

        def clean_up_from_scene(self, scene) -> None:  # noqa: ANN001
            super().clean_up_from_scene(scene)
            scene.remove(tip)

    return _Trace()


def unfold(card: VMobject, run_time: float = 0.6) -> Animation:
    """A card opens from a thin horizontal line of light."""
    card.save_state()
    card.stretch(0.02, 1).set_opacity(0)
    return Restore(card, rate_func=snap, run_time=run_time)


# -- exits ----------------------------------------------------------------------
def dissolve(mob: Mobject, run_time: float = 0.8, seed: int = 11) -> Animation:
    """Parts drift upward, shrink and evaporate."""
    rng = np.random.default_rng(seed)
    anims = []
    for part in leaves(mob):
        drift = UP * rng.uniform(0.3, 0.9) + RIGHT * rng.normal(0, 0.3)
        anims.append(
            part.animate(rate_func=rate_functions.ease_in_cubic)
            .shift(drift)
            .scale(0.5)
            .set_opacity(0)
        )
    lag = min(0.05, 1.0 / max(len(anims), 1))
    return LaggedStart(*anims, group=mob, lag_ratio=lag, run_time=run_time)


class _SweepOut(Animation):
    """Leaves evaporate (drift up, shrink, fade) as the sweep front passes their x."""

    def __init__(self, mob: Mobject, front, x0: float, x1: float, **kwargs) -> None:  # noqa: ANN001, ANN003
        self.front = front
        self.parts = leaves(mob)
        span = max(x1 - x0, 1e-6)
        rng = np.random.default_rng(5)
        self.plan = [
            (
                part,
                part.copy(),
                (part.get_center()[0] - x0) / span,
                UP * rng.uniform(0.25, 0.7) + RIGHT * rng.uniform(0.1, 0.5),
            )
            for part in self.parts
        ]
        super().__init__(mob, **kwargs)

    def interpolate_mobject(self, alpha: float) -> None:
        front = self.front(alpha)
        for part, original, x, drift in self.plan:
            local = float(np.clip((front - x) / SWEEP_WIDTH, 0.0, 1.0))
            part.become(original)
            if local <= 0:
                continue
            e = rate_functions.ease_in_cubic(local)
            part.shift(drift * e).scale(1 - 0.45 * e)
            if local >= 1:
                part.set_opacity(0)
            else:
                _fade(part, original, 1 - e)


def _fade(part: Mobject, original: Mobject, keep: float) -> None:
    if isinstance(part, VMobject):
        part.set_fill(opacity=original.get_fill_opacity() * keep)
        part.set_stroke(opacity=original.get_stroke_opacity() * keep)
    else:
        part.set_opacity(keep)


SWEEP_WIDTH = 0.35  # fraction of the content width the evaporation front spans
_BAND = ((1.6, 0.05), (0.9, 0.08), (0.45, 0.14), (0.16, 0.35))


def light_sweep(mob: Mobject, theme: Theme, run_time: float = 0.9) -> tuple[Animation, Animation]:
    """Transition out: a slanted band of light crosses ``mob`` left to right and the
    content evaporates right behind it. Returns ``(content_out, band_pass)``; play both
    together. ``content_out`` animates ``mob`` itself (already on stage).
    """
    x0, x1 = mob.get_left()[0], mob.get_right()[0]
    width = max(x1 - x0, 1e-6)
    y = mob.get_center()[1]
    height = max(mob.height + 1.5, 2.5) * 1.15
    color = theme.primary if theme.glow else theme.accent
    gain = 1.0 if theme.glow else 0.6
    stripes = VGroup(
        *[Rectangle(width=w, height=height, stroke_width=0).set_fill(color, opacity=0) for w, _ in _BAND]
    )
    edge = Line(UP * height / 2, DOWN * height / 2, stroke_width=2.5 if theme.glow else 1.5)
    edge.set_stroke("#ffffff" if theme.glow else color, opacity=0)
    band = VGroup(stripes, edge).rotate(-0.28)
    lead = 0.12

    def front(alpha: float) -> float:
        """Normalized content x (0..1) the band has reached."""
        return -lead + rate_functions.ease_in_out_sine(alpha) * (1 + SWEEP_WIDTH + 2 * lead)

    class _Band(Animation):
        def __init__(self) -> None:
            super().__init__(band, run_time=run_time, rate_func=rate_functions.linear,
                             introducer=True)

        def interpolate_mobject(self, alpha: float) -> None:
            band.move_to([x0 + front(alpha) * width, y, 0])
            fade = max(0.0, min(1.0, alpha / 0.15, (1 - alpha) / 0.15))
            for stripe, (_, opacity) in zip(stripes, _BAND):
                stripe.set_fill(opacity=opacity * fade * gain)
            edge.set_stroke(opacity=0.8 * fade * gain)

        def clean_up_from_scene(self, scene) -> None:  # noqa: ANN001
            super().clean_up_from_scene(scene)
            scene.remove(band)

    out = _SweepOut(mob, front, x0, x1, run_time=run_time, rate_func=rate_functions.linear)
    return out, _Band()


def soft_fade(mob: Mobject, run_time: float = 0.9) -> Animation:
    """The whole of ``mob`` eases back to 95% and fades out, all together."""
    return mob.animate(rate_func=rate_functions.ease_in_out_sine, run_time=run_time).scale(
        0.95
    ).set_opacity(0)


PARTICLES = 260  # about how many particles the content breaks into


class _Dust(Animation):
    """Particles start where the content was, drift apart (mostly upward) and fade."""

    def __init__(self, starts: list[np.ndarray], colors: list, seed: int, **kwargs) -> None:  # noqa: ANN003
        rng = np.random.default_rng(seed)
        self.starts = starts
        angles = rng.uniform(0, 2 * np.pi, len(starts))
        speeds = rng.uniform(0.3, 1.2, len(starts))
        self.drifts = [
            np.array([np.cos(a) * s, np.sin(a) * s + 0.5, 0.0]) for a, s in zip(angles, speeds)
        ]
        self.peaks = rng.uniform(0.5, 1.0, len(starts))
        dots = VGroup(
            *[Dot(p, radius=rng.uniform(0.015, 0.04), color=c).set_opacity(0) for p, c in zip(starts, colors)]
        )
        super().__init__(dots, introducer=True, remover=True, **kwargs)

    def interpolate_mobject(self, alpha: float) -> None:
        travel = glide(alpha)
        shine = min(1.0, alpha / 0.15) * (1 - rate_functions.ease_in_quad(alpha))
        for dot, start, drift, peak in zip(self.mobject, self.starts, self.drifts, self.peaks):
            dot.move_to(start + drift * travel)
            dot.set_opacity(peak * shine)


class _FadeParts(Animation):
    """Every leaf of ``mob`` fades out in place over the first ``span`` of the animation."""

    def __init__(self, mob: Mobject, span: float, **kwargs) -> None:  # noqa: ANN003
        self.span = span
        self.plan = [(part, part.copy()) for part in leaves(mob)]
        super().__init__(mob, **kwargs)

    def interpolate_mobject(self, alpha: float) -> None:
        keep = 1 - rate_functions.ease_out_quad(min(1.0, alpha / self.span))
        for part, original in self.plan:
            _fade(part, original, keep)


def _color(part: Mobject):  # noqa: ANN202
    if isinstance(part, VMobject) and part.get_fill_opacity() > 0.05:
        return part.get_fill_color()
    if isinstance(part, VMobject):
        return part.get_stroke_color()
    return "#ffffff"


def evaporate(mob: Mobject, run_time: float = 0.9, seed: int = 13) -> tuple[Animation, Animation]:
    """Transition out: the content breaks into particles that drift apart and fade.

    Returns ``(content_out, dust)``; play both together. ``content_out`` animates ``mob``
    itself (already on stage); the particles are added and removed by ``dust``.
    """
    rng = np.random.default_rng(seed)
    parts = leaves(mob)
    weights = np.array([p.width + p.height + 0.1 for p in parts]) if parts else np.ones(0)
    counts = np.maximum(1, np.round(PARTICLES * weights / max(weights.sum(), 1e-6))).astype(int)
    starts, colors = [], []
    for part, count in zip(parts, counts):
        points = part.points if isinstance(part, VMobject) else np.zeros((0, 3))
        if len(points):
            picks = points[rng.integers(0, len(points), count)]
        else:
            picks = [part.get_center()] * count
        starts.extend(np.array(p, dtype=float) for p in picks)
        colors.extend([_color(part)] * count)
    out = _FadeParts(mob, span=0.45, run_time=run_time, rate_func=rate_functions.linear)
    dust = _Dust(starts, colors, seed, run_time=run_time, rate_func=rate_functions.linear)
    return out, dust


def stage_exit(name: str, mob: Mobject, theme: Theme) -> tuple[Animation, ...]:
    """Animations that take ``mob`` (on stage) out with the script ``transition`` ``name``."""
    exits = {
        "sweep": lambda: light_sweep(mob, theme),
        "dissolve": lambda: (dissolve(mob),),
        "fade": lambda: (soft_fade(mob),),
        "particles": lambda: evaporate(mob),
        "dissolve_particles": lambda: (dissolve(mob), evaporate(mob)[1]),
    }
    return exits[name]()


# -- surfaces ---------------------------------------------------------------------
def glass_card(content: Mobject, theme: Theme, buff: float = 0.45) -> VGroup:
    """Translucent rounded card sized to ``content`` (not included)."""
    card = RoundedRectangle(
        corner_radius=0.22,
        width=content.width + 2 * buff,
        height=content.height + 2 * buff,
    )
    card.set_fill(theme.card, opacity=0.55 if theme.glow else 0.9)
    card.set_stroke(theme.primary, width=1.2, opacity=0.45)
    card.move_to(content)
    group = VGroup(card)
    if theme.glow:
        group.add_to_back(halo(card, theme.primary, layers=3, width=1.0))
    return group


def spotlight(target: Mobject, theme: Theme) -> tuple[VGroup, Animation]:
    """Rounded halo around ``target`` that breathes twice."""
    ring = RoundedRectangle(
        corner_radius=0.12, width=target.width + 0.25, height=target.height + 0.25
    ).move_to(target)
    ring.set_stroke(theme.accent, width=2.5).set_fill(theme.accent, opacity=0.12)
    group = VGroup(halo(ring, theme.accent, layers=3), ring) if theme.glow else VGroup(ring)
    group.save_state()
    group.scale(1.6).set_opacity(0)
    breathe = Succession(
        Restore(group, rate_func=snap, run_time=0.6),
        group.animate(rate_func=rate_functions.there_and_back, run_time=0.8).scale(1.08),
    )
    return group, breathe


def constellation(theme: Theme, count: int = 70, seed: int = 3) -> VGroup:
    """Radial light + slowly rotating field of linked dots (the living backdrop)."""
    rng = np.random.default_rng(seed)
    w, h = config.frame_width, config.frame_height
    light = radial_light(theme)

    span = max(w, h) * 0.75
    points = [np.array([*rng.uniform(-span, span, 2), 0.0]) for _ in range(count)]
    dots = VGroup(
        *[
            Dot(p, radius=rng.uniform(0.01, 0.035), color=theme.muted).set_opacity(
                rng.uniform(0.25, 0.8)
            )
            for p in points
        ]
    )
    links = VGroup()
    for i, a in enumerate(points):
        for b in points[i + 1 :]:
            d = np.linalg.norm(a - b)
            if d < 1.6:
                links.add(
                    Line(a, b, stroke_width=0.6, color=theme.muted).set_opacity(
                        0.35 * (1 - d / 1.6)
                    )
                )
    field = VGroup(links, dots)
    field.add_updater(lambda m, dt: m.rotate(dt * 0.025, about_point=ORIGIN))
    return VGroup(light, field)


# -- backgrounds and overlays (script ``background``) -------------------------------
BEHIND, IN_FRONT = -100, 100


def _rgb(color: str) -> np.ndarray:
    return np.array(ManimColor(color).to_rgb())


def _full_frame(rgba: np.ndarray) -> ImageMobject:
    """Stretch a small RGBA array over the whole frame (bicubic upsampling)."""
    image = ImageMobject(rgba)
    image.stretch_to_fit_width(config.frame_width)
    image.stretch_to_fit_height(config.frame_height)
    return image


def _frame_pixels(long: int) -> tuple[int, int]:
    """(width, height) of an overlay array with ``long`` cells on the frame's long side."""
    w, h = config.frame_width, config.frame_height
    return (long, round(long * h / w)) if w >= h else (round(long * w / h), long)


def radial_light(theme: Theme) -> VGroup:
    w = max(config.frame_width, config.frame_height)  # the long side, in every format
    return VGroup(
        *[
            Circle(radius=r, stroke_width=0).set_fill(theme.background_light, opacity=0.07)
            for r in np.linspace(w * 0.55, w * 0.08, 12)
        ]
    ).move_to(ORIGIN + UP * 0.3)


def gradient(theme: Theme, size: tuple[int, int] = (320, 180)) -> ImageMobject:
    """Static diagonal gradient background -> background_light, with a soft primary glow."""
    w, h = size
    x, y = np.meshgrid(np.linspace(0, 1, w), np.linspace(0, 1, h))
    t = np.clip(0.6 * x + 0.4 * (1 - y), 0, 1)[..., None] ** 1.2
    rgb = (1 - t) * _rgb(theme.background) + t * _rgb(theme.background_light)
    glow = np.exp(-(((x - 0.78) / 0.35) ** 2 + ((y - 0.25) / 0.3) ** 2))[..., None]
    rgb = rgb * (1 - 0.3 * glow) + _rgb(theme.primary) * 0.3 * glow
    rgba = np.dstack([rgb * 255, np.full((h, w), 255)]).astype(np.uint8)
    return _full_frame(rgba)


def aurora(theme: Theme, seed: int = 5) -> VGroup:
    """Soft lights in the theme colors drifting on slow Lissajous paths."""
    rng = np.random.default_rng(seed)
    w, h = config.frame_width, config.frame_height
    size = max(w, h)  # blob size follows the long side, in every format
    blobs = VGroup()
    for color in (theme.primary, theme.secondary, theme.accent, theme.primary):
        blob = VGroup(
            *[
                Circle(radius=r, stroke_width=0).set_fill(color, opacity=0.03)
                for r in np.linspace(size * 0.28, size * 0.04, 10)
            ]
        )
        ax, ay = rng.uniform(0.2, 0.38) * w, rng.uniform(0.18, 0.32) * h
        f1, f2 = rng.uniform(0.05, 0.12, 2)
        p1, p2 = rng.uniform(0, 2 * np.pi, 2)

        def drift(m, dt, ax=ax, ay=ay, f1=f1, f2=f2, p1=p1, p2=p2):  # noqa: ANN001
            m.clock = getattr(m, "clock", 0.0) + dt
            t = m.clock * 2 * np.pi
            m.move_to(np.array([ax * np.sin(f1 * t + p1), ay * np.sin(f2 * t + p2), 0.0]))

        drift(blob, 0.0)
        blob.add_updater(drift)
        blobs.add(blob)
    return blobs


def grid(theme: Theme, spacing: float = 0.8) -> VGroup:
    """Blueprint grid that scrolls diagonally and wraps seamlessly, over a radial light."""
    w, h = config.frame_width + 2 * spacing, config.frame_height + 2 * spacing
    lines = VGroup(
        *[Line([x, -h / 2, 0], [x, h / 2, 0]) for x in np.arange(-w / 2, w / 2 + 1e-6, spacing)],
        *[Line([-w / 2, y, 0], [w / 2, y, 0]) for y in np.arange(-h / 2, h / 2 + 1e-6, spacing)],
    ).set_stroke(theme.primary, width=1.4, opacity=0.16)
    lines.offset = 0.0

    def scroll(m, dt):  # noqa: ANN001
        m.offset = (m.offset + dt * 0.12) % spacing
        m.move_to((RIGHT + UP) * m.offset)

    lines.add_updater(scroll)
    return VGroup(radial_light(theme), lines)


def _side_glow(color: str, point: list[float], radius: float = 3.2) -> VGroup:
    """Ten concentric faint discs: a soft round glow centered on ``point``."""
    return VGroup(
        *[
            Circle(radius=radius * k / 10, stroke_width=0).set_fill(color, opacity=0.009).move_to(point)
            for k in range(10, 0, -1)
        ]
    )


def terminal(theme: Theme, spacing: float = 0.5) -> VGroup:
    """Static terminal backdrop: a faint grid and two soft side glows (no updaters)."""
    w, h = config.frame_width, config.frame_height
    nx, ny = int(np.ceil(w / 2 / spacing)), int(np.ceil(h / 2 / spacing))
    xs, ys = np.arange(-nx, nx + 1) * spacing, np.arange(-ny, ny + 1) * spacing
    line_color = ManimColor(theme.background).interpolate(ManimColor(theme.muted), 0.1)
    lines = VGroup(
        *[Line([x, ys[0], 0], [x, ys[-1], 0]) for x in xs],
        *[Line([xs[0], y, 0], [xs[-1], y, 0]) for y in ys],
    ).set_stroke(line_color, width=1, opacity=0.2)
    left = _side_glow(theme.background_light, [-w / 2, h * 0.175, 0])
    right = _side_glow(theme.secondary, [w / 2, -h * 0.2, 0])
    return VGroup(lines, left, right)


def film_grain(amount: float, size: tuple[int, int] | None = None, seed: int = 0) -> ImageMobject:
    """Monochrome noise overlay that changes every frame (square grains in every format)."""
    w, h = size or _frame_pixels(384)
    rng = np.random.default_rng(seed)
    alpha = np.full((h, w), int(round(amount * 48)), dtype=np.uint8)

    def frame() -> np.ndarray:
        gray = rng.integers(0, 256, (h, w), dtype=np.uint8)
        return np.dstack([gray, gray, gray, alpha])

    grain = _full_frame(frame())

    def refresh(m, dt):  # noqa: ANN001, ARG001
        m.pixel_array = frame()

    grain.add_updater(refresh)
    return grain


def vignette(amount: float, size: tuple[int, int] = (320, 180)) -> ImageMobject:
    """Darkened edges: transparent center, shadowed corners."""
    w, h = size
    x, y = np.meshgrid(np.linspace(-1, 1, w), np.linspace(-1, 1, h))
    r = np.sqrt(x**2 + y**2) / np.sqrt(2)
    alpha = amount * 230 * np.clip((r - 0.35) / 0.65, 0, 1) ** 1.6
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    rgba[..., 3] = alpha.astype(np.uint8)
    return _full_frame(rgba)


def backdrop(theme: Theme, background: dict) -> list[Mobject]:
    """Mobjects for a normalized script background: one layer behind, overlays in front."""
    builders = {
        "constellation": constellation,
        "gradient": gradient,
        "aurora": aurora,
        "grid": grid,
        "plain": None,
        "terminal": terminal,
    }
    layers: list[Mobject] = []
    build = builders[background["style"]]
    if build is not None:
        layers.append(build(theme).set_z_index(BEHIND))
    if background["vignette"] > 0:
        layers.append(vignette(background["vignette"]).set_z_index(IN_FRONT))
    if background["grain"] > 0:
        layers.append(film_grain(background["grain"]).set_z_index(IN_FRONT + 1))
    return layers


BRAND_FONT = "JetBrains Mono"  # brand frame font when the theme has no mono font
BRAND_LINE_WIDTH = 1.2  # stroke of the rules and of the top_right box
BRAND_BOX_OPACITY = 0.7  # stroke opacity of the top_right box
BRAND_BOX_CORNER = 0.05  # corner radius of the top_right box


@dataclass(frozen=True)
class BrandLayout:
    """Brand frame sizes for one ``size`` in one frame shape (font points, scene units)."""

    head_size: int  # font size of top_left / top_right
    foot_size: int  # font size of bottom_left / bottom_right
    head_band: float  # frame top to the header rule; the top texts are centered in it
    foot_band: float  # frame bottom to the footer rule; the bottom texts are centered in it
    inset: float  # frame side to the texts (to the box of top_right)
    box_buff: float  # top_right text to its box
    stage_gap: float  # a rule to the title, or to a card's margin


# size -> frame shape ("landscape" 16:9, "narrow" vertical and square) -> layout.
# compact follows the L21 reference frames (rule ~4% of the height in landscape, ~2.3% in
# vertical, ~0.6x the normal text); normal keeps the first frame's sizes (b4ed245).
BRAND_LAYOUTS = {
    "compact": {
        "landscape": BrandLayout(head_size=10, foot_size=9, head_band=0.32, foot_band=0.32,
                                 inset=0.25, box_buff=0.05, stage_gap=0.15),
        "narrow": BrandLayout(head_size=11, foot_size=10, head_band=0.33, foot_band=0.33,
                              inset=0.25, box_buff=0.05, stage_gap=0.15),
    },
    "normal": {
        "landscape": BrandLayout(head_size=16, foot_size=14, head_band=0.78, foot_band=0.54,
                                 inset=0.35, box_buff=0.1, stage_gap=0.3),
        "narrow": BrandLayout(head_size=18, foot_size=16, head_band=0.8, foot_band=0.56,
                              inset=0.35, box_buff=0.1, stage_gap=0.3),
    },
}


def brand_frame(
    brand: dict, theme: Theme, layout: BrandLayout
) -> tuple[VGroup, Line | None, Line | None]:
    """Fixed header/footer of a normalized ``brand``: (frame, header rule, footer rule).

    Each set position is drawn verbatim at its corner (``top_right`` inside a thin box), in
    ``theme.muted`` (the box in ``theme.secondary``). The header (texts + full-width rule) exists
    only when a top position is set, the footer only when a bottom one is: an absent band's rule
    is ``None``. Rules in ``line_color``/``line_opacity``.
    """
    from manim import SurroundingRectangle, Text

    font = theme.mono_font or BRAND_FONT
    hw, hh = config.frame_width / 2, config.frame_height / 2
    left, right = -hw + layout.inset, hw - layout.inset  # x of the texts' outer edges

    def mono(text: str, font_size: int, color: str) -> Text:
        return Text(text, font=font, font_size=font_size, color=color)

    def rule(y: float) -> Line:
        line = Line([-hw, y, 0], [hw, y, 0], stroke_width=BRAND_LINE_WIDTH, color=brand["line_color"])
        return line.set_stroke(opacity=brand["line_opacity"])

    frame = VGroup()
    header_rule = footer_rule = None
    if brand["top_left"] or brand["top_right"]:
        y = hh - layout.head_band / 2
        if brand["top_left"]:
            text = mono(brand["top_left"], layout.head_size, theme.muted)
            frame.add(text.move_to([left + text.width / 2, y, 0]))
        if brand["top_right"]:
            text = mono(brand["top_right"], layout.head_size, theme.secondary)
            box = SurroundingRectangle(
                text, buff=layout.box_buff, corner_radius=BRAND_BOX_CORNER, color=theme.secondary
            )
            box.set_stroke(width=BRAND_LINE_WIDTH, opacity=BRAND_BOX_OPACITY)
            chip = VGroup(box, text)
            frame.add(chip.move_to([right - chip.width / 2, y, 0]))
        header_rule = rule(hh - layout.head_band)
        frame.add(header_rule)
    if brand["bottom_left"] or brand["bottom_right"]:
        y = -hh + layout.foot_band / 2
        if brand["bottom_left"]:
            text = mono(brand["bottom_left"], layout.foot_size, theme.muted)
            frame.add(text.move_to([left + text.width / 2, y, 0]))
        if brand["bottom_right"]:
            text = mono(brand["bottom_right"], layout.foot_size, theme.muted)
            frame.add(text.move_to([right - text.width / 2, y, 0]))
        footer_rule = rule(-hh + layout.foot_band)
        frame.add(footer_rule)
    return frame, header_rule, footer_rule


def accent_bar(width: float, theme: Theme) -> VGroup:
    bar = Line(LEFT * width / 2, RIGHT * width / 2, stroke_width=4, color=theme.accent)
    return VGroup(halo(bar, theme.accent, layers=3), bar) if theme.glow else VGroup(bar)


def comet(path: VMobject, color: str, run_time: float = 1.4) -> tuple[VGroup, Animation]:
    """A glowing dot that runs along ``path`` once."""
    dot = glow_dot(color, radius=0.07).move_to(path.get_start())
    return dot, MoveAlongPath(dot, path, run_time=run_time, rate_func=rate_functions.ease_in_out_sine)


__all__ = [
    "AnimationGroup",
    "accent_bar",
    "brand_frame",
    "comet",
    "constellation",
    "dissolve",
    "evaporate",
    "glass_card",
    "glide",
    "glow_dot",
    "halo",
    "leaves",
    "light_sweep",
    "light_trace",
    "materialize",
    "snap",
    "soft_fade",
    "spotlight",
    "stage_exit",
    "unfold",
]
