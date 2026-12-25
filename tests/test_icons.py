"""T4.0: built-in line icons (stroke only, centered, fit a size x size box)."""

from __future__ import annotations

import numpy as np
import pytest
from manim import ORIGIN, ManimColor

from colabgram.icons import ICONS, icon

EXPECTED = (
    "cpu", "database", "bolt", "mail", "inbox", "send", "pencil", "check", "user",
    "shield", "cloud", "sun", "moon", "mic", "laptop", "layers", "calendar", "server",
)
COLOR = "#5fb3d9"


def test_icon_names_in_order():
    assert ICONS == EXPECTED


@pytest.mark.parametrize("name", EXPECTED)
@pytest.mark.parametrize("size", [1.0, 0.55, 2.4])
def test_icon_fits_box_and_is_centered(name, size):
    mob = icon(name, COLOR, size)
    assert mob.width <= size + 1e-6
    assert mob.height <= size + 1e-6
    assert max(mob.width, mob.height) == pytest.approx(size, abs=1e-6)
    assert np.allclose(mob.get_center(), ORIGIN, atol=1e-6)


@pytest.mark.parametrize("name", EXPECTED)
def test_icon_is_stroke_only_in_color(name):
    mob = icon(name, COLOR)
    parts = [m for m in mob.family_members_with_points()]
    assert parts
    for part in parts:
        assert part.get_stroke_color() == ManimColor(COLOR)
        assert part.get_stroke_width() > 0
        assert part.get_stroke_opacity() > 0
        assert part.get_fill_opacity() == 0


def test_icon_default_size_is_one():
    mob = icon("cpu", COLOR)
    assert max(mob.width, mob.height) == pytest.approx(1.0, abs=1e-6)


def test_unknown_icon_message():
    with pytest.raises(ValueError) as err:
        icon("rocket", COLOR)
    assert str(err.value) == "unknown icon 'rocket'; valid: " + ", ".join(EXPECTED)
