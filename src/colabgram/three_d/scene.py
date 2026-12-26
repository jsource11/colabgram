"""The 3D scene class: taken only by scripts with a 3D scene (see ``render.scene_class``).

It runs the same Director as the 2D scene. Its camera draws the backdrop first, then the
middle tier (axes), then the 3D faces by depth, then the flat overlays, and the backdrop,
brand frame and progress bar are fixed in frame, so they stay still while the camera turns.
At phi = 0, theta = -90 degrees (the 2D orientation) flat mobjects project unchanged.
"""

from __future__ import annotations

from typing import Any

from manim import DEGREES, Mobject, ThreeDScene
from manim.camera.three_d_camera import ThreeDCamera

from ..render import ColabgramScene
from .spec import FLAT, camera_view, is_3d

BACKDROP_TIER = -60  # z_index below this: the backdrop, drawn first
ORBIT_RATE = 0.25  # radians per second of the default slow orbit


def draw_order(mobjects: list[Mobject]) -> list[Mobject]:
    """Backdrop (z_index < -60), then the middle tier (-60 <= z_index < 0, e.g. axes), then
    the rest in the given order (ThreeDCamera's: 3D faces by depth, then flat overlays)."""
    def z(mob: Mobject) -> float:
        return getattr(mob, "z_index", 0)

    back = [m for m in mobjects if z(m) < BACKDROP_TIER]
    middle = [m for m in mobjects if BACKDROP_TIER <= z(m) < 0]
    return back + middle + [m for m in mobjects if z(m) >= 0]


class OrderedThreeDCamera(ThreeDCamera):
    def get_mobjects_to_display(self, *args: Any, **kwargs: Any) -> list[Mobject]:
        return draw_order(super().get_mobjects_to_display(*args, **kwargs))


def enter_scene(scene: Any, director: Any, item: dict[str, Any]) -> None:
    """Director hook, before each scene's content: a 3D scene gets its camera (view, zoom,
    slow orbit unless ``orbit: false``); a 2D scene after a 3D one gets the flat camera back.
    The previous stage leaves first, under the camera it was shown with."""
    three_d = is_3d(item["type"])
    if not three_d and not getattr(scene, "_three_d", False):
        return  # 2D after 2D: nothing changes
    director.clear_stage()
    if getattr(scene, "_orbiting", False):
        scene.stop_ambient_camera_rotation()
        scene._orbiting = False
    if three_d:
        phi, theta, zoom, orbit = camera_view(item.get("camera"))
    else:
        (phi, theta), zoom, orbit = FLAT, 1.0, False
    scene.set_camera_orientation(phi=phi * DEGREES, theta=theta * DEGREES, zoom=zoom)
    if orbit:
        scene.begin_ambient_camera_rotation(rate=ORBIT_RATE)
        scene._orbiting = True
    scene._three_d = three_d


def light_exit(scene: Any, director: Any) -> None:
    """A stage shown under the 3D camera leaves with the soft fade of the whole group, whatever
    the script's ``transition``: a surface has hundreds of faces, and a per-leaf dissolve or
    sweep over them is heavy. 2D stages keep the script's transition. Only this director
    instance changes; ``Director.clear_stage`` itself (and the 2D path) stays as it is."""
    clear = director.clear_stage

    def clear_stage(breathe: bool = True) -> None:
        if not getattr(scene, "_three_d", False):  # the stage on screen is a 2D one
            clear(breathe)
            return
        transition, director.transition = director.transition, "fade"
        try:
            clear(breathe)
        finally:
            director.transition = transition

    director.clear_stage = clear_stage


class ColabgramScene3D(ColabgramScene, ThreeDScene):
    """``ColabgramScene`` on a ThreeDScene with the ordered camera and the camera hook."""

    colabgram_enter_scene = enter_scene

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, camera_class=OrderedThreeDCamera, **kwargs)

    def director_ready(self, director: Any) -> None:
        # Everything on screen now is the backdrop, the brand frame and the progress bar.
        self.add_fixed_in_frame_mobjects(*self.mobjects)
        light_exit(self, director)
