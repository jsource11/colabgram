"""The script option ``progress`` (catalog E1): a thin full-width bar on the top edge.

The Director adds it once, above the backdrop and the brand frame, and never removes it; it
sets ``bar.goal`` to ``(k + 1) / n`` when scene ``k`` of ``n`` starts, and the bar glides toward
it, so it fills scene by scene and is full at the end. It takes no stage space.
"""

from __future__ import annotations

from manim import RIGHT, Rectangle, VMobject, config, smooth

PROGRESS_HEIGHT = 0.04  # scene units: a few pixels in every format
PROGRESS_GLIDE = 0.3  # seconds at pace 1: the bar reaches each new goal exactly in this time
MIN_FRACTION = 1e-3  # a bar is never zero-wide (stretching a zero width cannot grow back)


def progress_bar(color_from: str, color_to: str, glide: float = PROGRESS_GLIDE) -> Rectangle:
    """Bar flush with the top-left corner, gradient ``color_from`` -> ``color_to`` (left to
    right); its width follows ``bar.fraction`` of the frame width, which glides to ``bar.goal``
    in ``glide`` seconds (the Director scales it by the pace) and then equals it exactly."""
    bar = Rectangle(width=config.frame_width, height=PROGRESS_HEIGHT, stroke_width=0)
    bar.set_fill([color_from, color_to], opacity=1)
    bar.set_sheen_direction(RIGHT)
    bar.fraction = 0.0
    bar.goal = 0.0
    bar.glide_time = glide
    bar.glide = (0.0, 0.0, 0.0)  # (start fraction, target, seconds since the target was set)

    def grow(mob: VMobject, dt: float) -> None:
        start, target, elapsed = mob.glide
        if mob.goal != target:  # a new scene began: glide from where the bar is now
            start, target, elapsed = mob.fraction, mob.goal, 0.0
        elapsed += dt
        mob.glide = (start, target, elapsed)
        alpha = min(1.0, elapsed / mob.glide_time)
        mob.fraction = target if alpha >= 1.0 else start + (target - start) * smooth(alpha)
        mob.stretch_to_fit_width(max(mob.fraction, MIN_FRACTION) * config.frame_width)
        mob.move_to([(mob.width - config.frame_width) / 2,
                     (config.frame_height - PROGRESS_HEIGHT) / 2, 0])

    grow(bar, 0.0)
    bar.add_updater(grow)
    return bar


def finish_glide(bar: Rectangle) -> None:
    """End the current glide now, so the bar shows its goal exactly from the next frame on.
    The Director calls it before the closing wait: at a low frame rate and a fast pace that
    wait has too few frames to finish the glide (Manim's first frame advances 0 s)."""
    bar.glide = (bar.goal, bar.goal, bar.glide_time)
    bar.update(0.0)
