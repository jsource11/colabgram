"""colabgram's signature motion language.

Deliberately different from the classic math-video vocabulary (Write / Create /
plain FadeIn on flat black):

* ``materialize``  – parts converge from a scattered cloud and snap into place.
* ``light_trace``  – a glowing pen tip draws strokes, leaving a fading halo.
* ``glass_card``   – content sits on translucent rounded cards that unfold.
* ``dissolve``     – parts drift upward and evaporate when leaving.
* ``constellation``– a living background of drifting, linked dots over radial light.
* ``spotlight``    – a breathing rounded halo marks what matters.
* ``snap``         – back-out easing with a small overshoot, used everywhere.
"""

from __future__ import annotations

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
    LaggedStart,
    Line,
    Mobject,
    MoveAlongPath,
    Restore,
    RoundedRectangle,
    Succession,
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
    light = VGroup(
        *[
            Circle(radius=r, stroke_width=0).set_fill(theme.background_light, opacity=0.07)
            for r in np.linspace(w * 0.55, w * 0.08, 12)
        ]
    ).move_to(ORIGIN + UP * 0.3)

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
    "comet",
    "constellation",
    "dissolve",
    "glass_card",
    "glide",
    "glow_dot",
    "halo",
    "leaves",
    "light_trace",
    "materialize",
    "snap",
    "spotlight",
    "unfold",
]
