"""Shared test helpers: a frameless scene for layout tests."""

from __future__ import annotations

from types import SimpleNamespace

import pytest


class LayoutScene:
    """Just enough of a Manim scene for the Director: mobjects are tracked, no frame is drawn."""

    def __init__(self):
        self.mobjects = []
        self.renderer = SimpleNamespace(time=0.0)
        self.camera = SimpleNamespace(background_color=None)

    def add(self, *mobs):
        self.mobjects.extend(mobs)

    def remove(self, *mobs):
        self.mobjects = [m for m in self.mobjects if m not in mobs]

    def bring_to_front(self, *mobs):
        self.remove(*mobs)
        self.add(*mobs)

    def wait(self, *_args, **_kwargs):
        pass

    def replace(self, old, new):
        self.remove(old)
        self.add(new)

    def get_mobject_family_members(self):
        return [part for mob in self.mobjects for part in mob.get_family()]


@pytest.fixture
def layout_director():
    """Factory ``make(script) -> Director`` on a :class:`LayoutScene` whose ``play`` jumps every
    animation to its end state. Call it inside the format's ``tempconfig``."""
    from manim.animation.animation import prepare_animation

    from colabgram.director import Director
    from colabgram.fonts import register_fonts

    register_fonts()  # as render does: Pango must see the bundled fonts before any Text

    def make(script):
        d = Director(LayoutScene(), script)

        def play(*anims, run_time=None):
            for anim in map(prepare_animation, anims):
                anim._setup_scene(d.scene)
                anim.begin()
                anim.interpolate(1.0)
                anim.finish()
                anim.clean_up_from_scene(d.scene)

        d.play = play
        return d

    return make
