"""The script option ``progress`` (catalog E1): a thin full-width bar on the top edge.

The Director adds it once, above the backdrop and the brand frame, and never removes it; it
sets ``bar.goal`` to ``(k + 1) / n`` when scene ``k`` of ``n`` starts, and the bar glides toward
it, so it fills scene by scene and is full at the end. It takes no stage space.
"""

from __future__ import annotations

from manim import RIGHT, Rectangle, VMobject, config

PROGRESS_HEIGHT = 0.04  # scene units: a few pixels in every format
PROGRESS_EASE = 1.0  # seconds: the bar covers ~63% of the way to its goal in this time
MIN_FRACTION = 1e-3  # a bar is never zero-wide (stretching a zero width cannot grow back)


def progress_bar(color_from: str, color_to: str) -> Rectangle:
    """Bar flush with the top-left corner, gradient ``color_from`` -> ``color_to`` (left to
    right); its width follows ``bar.fraction`` of the frame width, eased toward ``bar.goal``."""
    bar = Rectangle(width=config.frame_width, height=PROGRESS_HEIGHT, stroke_width=0)
    bar.set_fill([color_from, color_to], opacity=1)
    bar.set_sheen_direction(RIGHT)
    bar.fraction = 0.0
    bar.goal = 0.0

    def grow(mob: VMobject, dt: float) -> None:
        if dt:
            mob.fraction += (mob.goal - mob.fraction) * min(1.0, dt / PROGRESS_EASE)
        mob.stretch_to_fit_width(max(mob.fraction, MIN_FRACTION) * config.frame_width)
        mob.move_to([(mob.width - config.frame_width) / 2,
                     (config.frame_height - PROGRESS_HEIGHT) / 2, 0])

    grow(bar, 0.0)
    bar.add_updater(grow)
    return bar
