"""v0.8.2 T2: the 3D path is chosen from the YAML, the `camera` scene key (S1, S2, S4)."""

from __future__ import annotations

import pytest
import yaml

from colabgram import Video
from colabgram.primitives import ScriptError
from colabgram.script import dump_script, normalize_script
from colabgram.three_d import spec as three_d_spec

TWO_D = (
    "scene 1 (equation): 'camera' only applies to 3D scenes "
    "(surface, descent, solid, curve3d, vectors3d); scene type 'equation' is 2D"
)


@pytest.fixture
def plot_is_3d(monkeypatch):
    """``plot`` stands in for a 3D primitive: the camera tests need no 3D rendering."""
    monkeypatch.setattr(three_d_spec, "FAMILY", (*three_d_spec.FAMILY, "plot"))


def norm(*scenes):
    return normalize_script({"scenes": list(scenes)})


# -- path selection (S1, S2) ------------------------------------------------------------
def test_script_without_3d_scenes_keeps_the_2d_scene_class():
    from colabgram.render import ColabgramScene, scene_class

    script = norm({"title": "Hola"}, {"plot": "sin(x)"}, {"equation": "x"})
    assert scene_class(script) is ColabgramScene


def test_script_with_a_3d_scene_takes_the_3d_scene_class(plot_is_3d):
    from colabgram.render import scene_class
    from colabgram.three_d.scene import ColabgramScene3D

    script = norm({"title": "Hola"}, {"plot": "sin(x)"})
    assert scene_class(script) is ColabgramScene3D


def test_3d_family_names_every_3d_primitive():
    assert three_d_spec.FAMILY == ("surface", "descent", "solid", "curve3d", "vectors3d")
    assert {p.name for p in three_d_spec.PRIMITIVES} <= set(three_d_spec.FAMILY)


def test_three_d_package_is_registered_and_loads():
    import sys

    from colabgram.handlers import load_extensions
    from colabgram.primitives import EXTENSIONS

    assert "three_d" in EXTENSIONS
    load_extensions()
    assert "colabgram.three_d.handlers" in sys.modules


# -- camera scene key (S4) ----------------------------------------------------------------
def test_camera_is_normalized_and_round_trips(plot_is_3d):
    script = norm({"plot": "x", "camera": {"view": "top", "phi": 30, "theta": -60,
                                            "orbit": False, "zoom": 0.8}})
    camera = {"view": "top", "phi": 30.0, "theta": -60.0, "orbit": False, "zoom": 0.8}
    assert script["scenes"][0]["camera"] == camera
    text = dump_script(script)
    assert normalize_script(yaml.safe_load(text))["scenes"][0]["camera"] == camera


def test_camera_defaults_are_left_out(plot_is_3d):
    script = norm(
        {"plot": "x", "camera": {"view": "iso", "orbit": True, "zoom": 1}},
        {"plot": "x", "camera": {"view": "side", "orbit": True}},
        {"plot": "x", "camera": {"phi": None}},
    )
    first, second, third = script["scenes"]
    assert "camera" not in first and "camera" not in third
    assert second["camera"] == {"view": "side"}
    assert "camera" not in dump_script(norm({"plot": "x", "camera": {"view": "iso"}}))


def test_camera_on_a_2d_scene_names_the_scene_type():
    with pytest.raises(ScriptError) as exc:
        norm({"equation": "x", "camera": {"view": "top"}})
    assert str(exc.value) == TWO_D


@pytest.mark.parametrize(
    ("camera", "message"),
    [
        ("top", "'camera' must be a mapping with view, phi, theta, orbit, zoom"),
        ({"tilt": 3}, "'camera' has unknown key 'tilt'; valid: view, phi, theta, orbit, zoom"),
        ({"view": "under"}, "'camera' view must be one of: iso, top, side, front"),
        ({"phi": "high"}, "'camera' phi must be a number of degrees"),
        ({"theta": True}, "'camera' theta must be a number of degrees"),
        ({"phi": float("inf")}, "'camera' phi must be a number of degrees"),
        ({"orbit": "yes"}, "'camera' orbit must be true or false"),
        ({"zoom": 0}, "'camera' zoom must be a number > 0"),
        ({"zoom": "big"}, "'camera' zoom must be a number > 0"),
    ],
)
def test_bad_camera_fails_before_rendering(plot_is_3d, camera, message):
    with pytest.raises(ScriptError) as exc:
        norm({"plot": "x", "camera": camera})
    assert str(exc.value) == f"scene 1 (plot): {message}"


def test_video_api_camera_round_trips(plot_is_3d):
    v = Video()
    v.plot("x").camera(view="front", orbit=False).set(label="y")
    v.plot("x").camera(view="iso")
    scenes = v.to_dict()["scenes"]
    assert scenes[0] == {"plot": {"fn": "x", "label": "y"},
                         "camera": {"view": "front", "orbit": False}}
    assert scenes[1] == {"plot": {"fn": "x"}}
    assert Video.from_dict(v.to_dict()).to_dict() == v.to_dict()


def test_video_api_camera_errors_keep_the_scene(plot_is_3d):
    v = Video()
    ref = v.plot("x").camera(view="top")
    with pytest.raises(ScriptError, match=r"^scene 1 \(plot\): 'camera' zoom must be a number > 0$"):
        ref.camera(zoom=-1)
    assert v.to_dict()["scenes"][0]["camera"] == {"view": "top"}
    eq = v.equation("x")
    with pytest.raises(ScriptError) as exc:
        eq.camera(view="top")
    message = str(exc.value)  # the fixture adds plot to the family it lists
    assert message.startswith("scene 2 (equation): 'camera' only applies to 3D scenes (")
    assert message.endswith("); scene type 'equation' is 2D")
    assert "camera" not in v.to_dict()["scenes"][1]


def test_generate_catalog_describes_the_camera_key():
    from colabgram.generate.catalog import describe_top_level

    line = next(l for l in describe_top_level().splitlines() if l.startswith("- scenes:"))
    assert "camera: {view: iso|top|side|front, phi, theta, orbit, zoom}" in line
    assert "3D scenes only" in line


# -- the 3D scene class with fakes (S1, S4) -----------------------------------------------
class Fake3DScene:
    """LayoutScene plus the ThreeDScene calls the 3D path makes, recorded in ``calls``."""

    def __init__(self, base):
        self.base, self.calls, self.cleared = base, [], []

    def __getattr__(self, name):
        return getattr(self.base, name)

    def add_fixed_in_frame_mobjects(self, *mobs):
        self.calls.append(("fixed", mobs))

    def set_camera_orientation(self, **kwargs):
        self.calls.append(("orient", {k: round(v, 6) for k, v in kwargs.items()}))
        self.cleared.append(self.director_ref.stage is None)

    def begin_ambient_camera_rotation(self, rate):
        self.calls.append(("orbit", rate))

    def stop_ambient_camera_rotation(self):
        self.calls.append(("stop",))

    def colabgram_enter_scene(self, director, item):
        from colabgram.three_d.scene import enter_scene

        enter_scene(self, director, item)


def _run(layout_director, script):
    from manim import tempconfig

    from colabgram.render import frame_settings

    with tempconfig(frame_settings("landscape", "draft")):
        d = layout_director(script)
        d.scene = Fake3DScene(d.scene)
        d.scene.director_ref = d
        d.run(script["scenes"])
    return d.scene


def test_2d_scene_class_has_no_3d_hook():
    from colabgram.render import ColabgramScene

    assert not hasattr(ColabgramScene, "colabgram_enter_scene")


def test_3d_scene_class_uses_the_ordered_camera():
    from manim import ThreeDScene

    from manim.camera.three_d_camera import ThreeDCamera

    from colabgram.three_d.scene import ColabgramScene3D, OrderedThreeDCamera, enter_scene

    assert issubclass(ColabgramScene3D, ThreeDScene)
    assert ColabgramScene3D.colabgram_enter_scene is enter_scene
    assert issubclass(OrderedThreeDCamera, ThreeDCamera)


def test_draw_order_backdrop_then_axes_then_faces_then_overlays():
    from manim import Mobject

    from colabgram.three_d.scene import draw_order

    def mob(name, z, shaded=False):
        m = Mobject(name=name).set_z_index(z)
        m.shade_in_3d = shaded
        return m

    # as ThreeDCamera returns them: 3D faces by depth first, flat mobjects after
    faces = [mob("far", 0, True), mob("near", 0, True)]
    flat = [mob("title", 0), mob("back", -100), mob("axes", -50), mob("glow", -80), mob("grain", 100)]
    names = [m.name for m in draw_order(faces + flat)]
    assert names == ["back", "glow", "axes", "far", "near", "title", "grain"]


def test_camera_orbits_around_3d_scenes_and_resets_before_2d(plot_is_3d, layout_director):
    from math import radians

    from colabgram.three_d.scene import ORBIT_RATE

    script = norm({"text": "a"}, {"plot": "x"}, {"plot": "x", "camera": {"view": "top",
                                                  "orbit": False, "zoom": 0.8}},
                  {"text": "b"}, {"text": "c"})
    calls = _run(layout_director, script).calls
    iso = {"phi": round(radians(65), 6), "theta": round(radians(-45), 6), "zoom": 1.0}
    top = {"phi": 0.0, "theta": round(radians(-90), 6), "zoom": 0.8}
    flat = {"phi": 0.0, "theta": round(radians(-90), 6), "zoom": 1.0}
    assert calls == [
        ("orient", iso), ("orbit", ORBIT_RATE),  # scene 2: iso + slow orbit by default
        ("stop",), ("orient", top),  # scene 3: its own view, no orbit
        ("orient", flat),  # scene 4 (2D): flat again; scene 5 (2D after 2D): nothing
    ]


def test_camera_moves_only_after_the_previous_stage_left(plot_is_3d, layout_director):
    script = norm({"text": "a"}, {"plot": "x"}, {"text": "b"})
    assert _run(layout_director, script).cleared == [True, True]  # no stage turns with it


@pytest.mark.parametrize(
    ("view", "angles"),
    [("iso", (65, -45)), ("top", (0, -90)), ("side", (90, 0)), ("front", (90, -90))],
)
def test_camera_views_and_overrides(view, angles):
    assert three_d_spec.camera_view({"view": view}) == (*angles, 1.0, True)
    assert three_d_spec.camera_view({"view": view, "phi": 10, "theta": 20, "zoom": 2,
                                     "orbit": False}) == (10, 20, 2, False)
    assert three_d_spec.camera_view(None) == (65, -45, 1.0, True)


def test_3d_scene_pins_backdrop_brand_and_progress_in_frame():
    import types

    from manim import tempconfig

    from colabgram.fonts import register_fonts
    from colabgram.render import frame_settings
    from colabgram.three_d.scene import ColabgramScene3D

    from conftest import LayoutScene

    register_fonts()
    script = normalize_script({"brand": "colabgram", "progress": True,
                               "background": {"style": "aurora", "vignette": 0.3},
                               "scenes": [{"wait": 0.1}]})
    with tempconfig(frame_settings("vertical", "draft")):
        fake = Fake3DScene(LayoutScene())
        fake.script, fake.voice_seconds, fake.on_scene = script, [], None
        fake.director_ready = types.MethodType(ColabgramScene3D.director_ready, fake)
        ColabgramScene3D.construct(fake)
    fixed = [c for c in fake.calls if c[0] == "fixed"]
    assert len(fixed) == 1
    d = fake.director
    pinned = fixed[0][1]
    assert d.frame in pinned and d.progress_bar in pinned
    assert len(pinned) == 4  # aurora backdrop + vignette + brand frame + progress bar


# -- T2 review/verify advisories (L9) ---------------------------------------------------------
def test_3d_scene_class_reuses_the_base_construct():
    from colabgram.render import ColabgramScene
    from colabgram.three_d.scene import ColabgramScene3D

    assert ColabgramScene3D.construct is ColabgramScene.construct
    assert ColabgramScene3D.director_ready is not ColabgramScene.director_ready


def test_2d_scene_construct_calls_a_no_op_director_hook():
    from colabgram.render import ColabgramScene

    calls = []

    class Spy:
        def __init__(self, scene, script, voice_seconds, on_scene=None):
            calls.append("built")

        def run(self, scenes):
            calls.append(("run", scenes))

    scene = ColabgramScene.__new__(ColabgramScene)
    scene.script, scene.voice_seconds, scene.on_scene = {"scenes": ["s"]}, [], None
    scene.director_ready = lambda director: calls.append(("ready", type(director).__name__))
    import colabgram.render as render

    real, render.Director = render.Director, Spy
    try:
        ColabgramScene.construct(scene)
    finally:
        render.Director = real
    assert calls == ["built", ("ready", "Spy"), ("run", ["s"])]
    assert ColabgramScene.director_ready(scene, None) is None


def test_real_3d_scene_has_the_ordered_camera(tmp_path):
    from manim import tempconfig

    from colabgram.render import frame_settings
    from colabgram.three_d.scene import ColabgramScene3D, OrderedThreeDCamera

    script = norm({"surface": "x*y"})
    settings = {**frame_settings("vertical", "draft"), "media_dir": str(tmp_path),
                "disable_caching": True, "write_to_movie": False, "verbosity": "WARNING"}
    with tempconfig(settings):
        scene = ColabgramScene3D(script, [])
        assert isinstance(scene.camera, OrderedThreeDCamera)
        assert scene.director is None  # nothing runs before render()


def test_2d_render_path_does_not_import_the_3d_scene():
    import subprocess
    import sys

    code = (
        "import sys\n"
        "from colabgram.handlers import load_extensions\n"
        "from colabgram.render import ColabgramScene, scene_class\n"
        "from colabgram.script import normalize_script\n"
        "load_extensions()\n"
        "script = normalize_script({'scenes': [{'title': 'a'}, {'plot': 'x'}]})\n"
        "assert scene_class(script) is ColabgramScene\n"
        "print('colabgram.three_d.scene' in sys.modules)\n"
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "False"


def test_camera_on_a_2d_scene_reports_2d_before_a_bad_value():
    with pytest.raises(ScriptError) as exc:
        norm({"equation": "x", "camera": {"zoom": -1, "view": "under"}})
    assert str(exc.value) == TWO_D


def test_ordered_camera_tiers_real_mobjects():
    from manim import Rectangle, Square, Surface, ThreeDAxes, tempconfig

    from colabgram.render import frame_settings
    from colabgram.three_d.scene import OrderedThreeDCamera

    with tempconfig(frame_settings("landscape", "draft")):
        back = Rectangle(width=4, height=3).set_z_index(-100)
        vignette = Rectangle(width=4, height=3).set_z_index(100)
        axes = ThreeDAxes(x_range=[-1, 1, 1], y_range=[-1, 1, 1], z_range=[-1, 1, 1],
                          x_length=2, y_length=2, z_length=2, tips=False).set_z_index(-50)
        surface = Surface(lambda u, v: (u, v, u * v), u_range=[-1, 1], v_range=[-1, 1],
                          resolution=2)
        flat = Square()
        camera = OrderedThreeDCamera(phi=1.1, theta=-0.8)
        shown = camera.get_mobjects_to_display([vignette, flat, surface, axes, back])
    def tier(mob):
        if mob in back.get_family():
            return 0
        if mob in axes.get_family():
            return 1
        if mob in surface.get_family():
            return 2
        return 3 if mob in flat.get_family() else 4

    tiers = [tier(m) for m in shown]
    assert tiers == sorted(tiers) and set(tiers) == {0, 1, 2, 3, 4}
    assert shown[-1] is vignette
