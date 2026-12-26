"""v0.8.2 T4: the `surface` primitive, z = f(x, y) on turning 3D axes (S3, S6)."""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pytest
import yaml

from colabgram import Video
from colabgram.primitives import PRIMITIVES, ScriptError
from colabgram.script import dump_script, normalize_script

from conftest import LayoutScene

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs/engines/three_d.md"
RANGE = "must be [min, max] with min < max, within ±1e+06 and at least 1e-06 apart"
WHITELIST = ("use x, y, numbers, + - * / ** %, and: abs, acos, asin, atan, ceil, cos, cosh, e, "
             "exp, floor, log, log10, log2, pi, sin, sinh, sqrt, tan, tanh, tau")


def norm(*scenes, **top):
    return normalize_script({**top, "scenes": list(scenes)})


def error(*scenes):
    with pytest.raises(ScriptError) as exc:
        norm(*scenes)
    return str(exc.value)


# -- contract ------------------------------------------------------------------------------
def test_surface_is_the_first_3d_primitive():
    from colabgram.three_d import spec

    assert [p.name for p in spec.PRIMITIVES][0] == "surface"
    assert "surface" in PRIMITIVES and "surface" in spec.FAMILY
    assert spec.GRID <= 30


def test_surface_shorthand_and_defaults():
    scene = norm({"surface": "x**2 + y**2"})["scenes"][0]
    assert scene == {"type": "surface", "params": {
        "fn": "x**2 + y**2", "x_range": [-2.0, 2.0], "y_range": [-2.0, 2.0], "style": "solid",
        "contours": True, "label": None, "caption": None, "color": "primary"}}


def test_surface_round_trips_and_leaves_defaults_out():
    full = {"surface": {"fn": "sin(x)*cos(y)", "x_range": [-3, 3], "y_range": [0, 1],
                        "style": "wireframe", "contours": False, "label": "z = f(x,y)",
                        "caption": "Una ola", "color": "accent"},
            "camera": {"view": "top"}}
    script = norm(full)
    text = dump_script(script)
    assert normalize_script(yaml.safe_load(text)) == script
    assert yaml.safe_load(text)["scenes"][0]["surface"]["x_range"] == [-3.0, 3.0]
    short = yaml.safe_load(dump_script(norm({"surface": {"fn": "x*y", "x_range": [-2, 2]}})))
    assert short["scenes"][0] == {"surface": {"fn": "x*y"}}


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ({}, "missing required parameter 'fn'"),
        ({"fn": ""}, "parameter 'fn' must be a non-empty string"),
        ({"fn": 3}, "parameter 'fn' must be a non-empty string"),
        ({"fn": "x + z"}, f"parameter 'fn' unsupported element 'z'; {WHITELIST}"),
        ({"fn": "x**2+("}, "parameter 'fn' invalid expression 'x**2+(': '(' was never closed"),
        ({"fn": "1/x"}, "parameter 'fn' '1/x' is undefined at x=0, y=-2 inside range "
                        "x [-2, 2], y [-2, 2]"),
        ({"fn": "log(x)", "x_range": [1, 3], "y_range": [-1, 1]}, None),
        ({"fn": "exp(x)**200"}, "parameter 'fn' 'exp(x)**200' exceeds 1e+12 in magnitude "
                                "at x=0.167, y=-2"),
        ({"fn": "x", "x_range": [2, 1]}, f"parameter 'x_range' {RANGE}"),
        ({"fn": "x", "x_range": [0, float("inf")]}, f"parameter 'x_range' {RANGE}"),
        ({"fn": "x", "y_range": [float("nan"), 1]}, f"parameter 'y_range' {RANGE}"),
        ({"fn": "x", "y_range": [0, 2e6]}, f"parameter 'y_range' {RANGE}"),
        ({"fn": "x", "y_range": [0, 1e-7]}, f"parameter 'y_range' {RANGE}"),
        ({"fn": "x", "y_range": [0]}, f"parameter 'y_range' {RANGE}"),
        ({"fn": "x", "style": "dots"}, "parameter 'style' must be one of: solid, wireframe"),
        ({"fn": "x", "contours": "yes"}, "parameter 'contours' must be true or false"),
        ({"fn": "x", "label": ""}, "parameter 'label' must be a non-empty string"),
        ({"fn": "x", "caption": 5}, "parameter 'caption' must be a non-empty string"),
        ({"fn": "x", "color": "red"}, "parameter 'color' must be one of: primary, secondary, accent"),
        ({"fn": "x", "size": 3}, "unknown parameter 'size'; valid: fn, x_range, y_range, style, "
                                 "contours, label, caption, color"),
    ],
)
def test_surface_errors_name_the_scene_and_parameter(body, message):
    if message is None:  # log(x) is fine on x in [1, 3]
        norm({"surface": body})
        return
    assert error({"title": "a"}, {"surface": body}) == f"scene 2 (surface): {message}"


def test_surface_takes_the_3d_path_and_accepts_the_camera_key():
    from colabgram.render import scene_class
    from colabgram.three_d.scene import ColabgramScene3D

    script = norm({"title": "a"}, {"surface": "x*y", "camera": {"view": "side", "orbit": False}})
    assert scene_class(script) is ColabgramScene3D
    assert script["scenes"][1]["camera"] == {"view": "side", "orbit": False}


def test_video_api_surface():
    v = Video()
    v.surface("x**2 + y**2", label="z").camera(view="top")
    v.surface(fn="x*y", style="wireframe", x_range=[-1, 1])
    scenes = v.to_dict()["scenes"]
    assert scenes[0] == {"surface": {"fn": "x**2 + y**2", "label": "z"}, "camera": {"view": "top"}}
    assert scenes[1] == {"surface": {"fn": "x*y", "x_range": [-1.0, 1.0], "style": "wireframe"}}
    assert Video.from_dict(v.to_dict()).to_dict() == v.to_dict()
    with pytest.raises(ScriptError, match=r"^scene 3 \(surface\): parameter 'fn' '1/y' is undefined"):
        v.surface("1/y")
    assert len(v.to_dict()["scenes"]) == 2


# -- handler layout ----------------------------------------------------------------------
class Scene3D(LayoutScene):
    """LayoutScene plus the fixed-in-frame registry and the camera angle of a ThreeDScene."""

    def __init__(self, phi=65.0):
        from types import SimpleNamespace

        from manim import DEGREES

        super().__init__()
        self.fixed = []
        self.camera = SimpleNamespace(background_color=None, get_phi=lambda: phi * DEGREES)

    def add_fixed_in_frame_mobjects(self, *mobs):
        self.fixed.extend(mobs)
        self.add(*mobs)


def build(layout_director, fmt, scene, phi=65.0, **top):
    """The finished stage of one surface scene in ``fmt`` under a camera at ``phi`` degrees
    (the angle enter_scene set before the handler), plus the director and the stage area."""
    from manim import tempconfig

    from colabgram.handlers import HANDLERS
    from colabgram.render import frame_settings

    script = norm(scene, format=fmt, **top)
    with tempconfig(frame_settings(fmt, "draft")):
        d = layout_director(script)
        d.scene = Scene3D(phi)
        HANDLERS["surface"](d, **script["scenes"][0]["params"])
        area = (d.max_w, d.stage_center[1] + d.max_h / 2, d.stage_center[1] - d.max_h / 2)
    return d, area


def parts(stage):
    from manim import Surface, ThreeDAxes

    family = stage.get_family()
    axes = [m for m in family if isinstance(m, ThreeDAxes)]
    surfaces = [m for m in family if isinstance(m, Surface)]
    return axes, surfaces


def points(mob):
    return np.vstack([m.points for m in mob.get_family() if m.has_points()])


def projected(body, angles):
    """Screen points of ``body`` under the real 3D camera at each (phi, theta) in degrees."""
    from manim import DEGREES

    from colabgram.three_d.scene import OrderedThreeDCamera

    camera = OrderedThreeDCamera()
    pts = points(body)
    out = []
    for phi, theta in angles:
        camera.set_phi(phi * DEGREES)
        camera.set_theta(theta * DEGREES)
        camera.reset_rotation_matrix()
        out.append(camera.project_points(pts))
    return np.vstack(out)


ORBIT = range(0, 360, 15)  # every theta the slow orbit passes


@pytest.mark.parametrize("fmt", ["landscape", "vertical", "square"])
@pytest.mark.parametrize("phi", [65, 0, 90, 30, 120])  # iso, top, side/front, custom angles
@pytest.mark.parametrize("fn", ["x**2 + 2*y**2", "sin(x)*cos(y)"])
def test_surface_never_leaves_the_stage_during_the_orbit(layout_director, fmt, phi, fn):
    from manim import tempconfig

    from colabgram.render import frame_settings

    d, (max_w, top, bottom) = build(
        layout_director, fmt,
        {"surface": {"fn": fn, "label": "E(x,y) = x^2 + 2y^2", "caption": "La pérdida es un tazón"}},
        phi=phi)
    body, label, caption = d.stage.submobjects
    assert label in d.scene.fixed and caption in d.scene.fixed  # the HUD does not turn
    assert body not in d.scene.fixed
    eps = 1e-6
    assert label.get_top()[1] <= top + eps and caption.get_bottom()[1] >= bottom - eps
    assert label.width <= max_w + eps and caption.width <= max_w + eps
    with tempconfig(frame_settings(fmt, "draft")):
        screen = projected(body, [(phi, theta) for theta in ORBIT])
    assert np.abs(screen[:, 0]).max() <= max_w / 2 + eps
    assert screen[:, 1].max() <= label.get_bottom()[1] + eps
    assert screen[:, 1].min() >= caption.get_top()[1] - eps


@pytest.mark.parametrize("fmt", ["landscape", "vertical"])
def test_surface_without_hud_stays_inside_brand_and_subtitles(layout_director, fmt):
    from manim import tempconfig

    from colabgram.render import frame_settings

    d, (max_w, top, bottom) = build(layout_director, fmt, {"surface": "x*y"},
                                    subtitles="burn", brand="colabgram")
    (body,) = d.stage.submobjects
    assert d.scene.fixed == []
    with tempconfig(frame_settings(fmt, "draft")):
        screen = projected(body, [(65, theta) for theta in ORBIT])
    assert np.abs(screen[:, 0]).max() <= max_w / 2 + 1e-6
    assert bottom - 1e-6 <= screen[:, 1].min() and screen[:, 1].max() <= top + 1e-6


def fill(layout_director, fmt, scene):
    """How much of the stage area the surface fills at the iso start view: its projected
    height / stage height or width / stage width, whichever binds."""
    from manim import tempconfig

    from colabgram.render import frame_settings

    d, (max_w, top, bottom) = build(layout_director, fmt, scene)
    (_, (mesh,)) = parts(d.stage)
    with tempconfig(frame_settings(fmt, "draft")):
        screen = projected(mesh, [(65, -45)])
    return max(np.ptp(screen[:, 1]) / (top - bottom), np.ptp(screen[:, 0]) / max_w)


@pytest.mark.parametrize("fmt", ["landscape", "vertical", "square"])
@pytest.mark.parametrize("label", [None, "E(x,y) = x^2 + 2y^2"])
def test_any_surface_fills_most_of_the_stage(layout_director, fmt, label):
    bowl = fill(layout_director, fmt, {"surface": {"fn": "x**2 + 2*y**2", "label": label}})
    wave = fill(layout_director, fmt, {"surface": {"fn": "sin(x)*cos(y)", "label": label,
                                                   "style": "wireframe"}})
    assert bowl >= 0.55 and wave >= 0.55, (bowl, wave)
    assert 0.85 <= bowl / wave <= 1 / 0.85  # same visual size, whatever the heights


def axis_lengths(stage):
    (axes,), _ = parts(stage)
    return [float(np.ptp(points(axis)[:, k])) for k, axis in
            enumerate((axes.x_axis, axes.y_axis, axes.z_axis))]


@pytest.mark.parametrize(
    ("scene", "ratios"),
    [
        ({"fn": "x**2 + 2*y**2"}, (1.0, 0.6)),  # z up to 12 on x, y in [-2, 2]: the same box
        ({"fn": "0.001*sin(x)"}, (1.0, 0.6)),
        ({"fn": "x*y", "x_range": [-3, 3], "y_range": [-1, 2]}, (0.5, 0.6)),  # keeps x:y
        ({"fn": "x*y", "x_range": [0, 1], "y_range": [0, 2]}, (2.0, 1.2)),  # y is the longer
    ],
)
def test_height_is_normalized_into_a_fixed_box(layout_director, scene, ratios):
    d, _ = build(layout_director, "landscape", {"surface": scene})
    x, y, z = axis_lengths(d.stage)
    assert y / x == pytest.approx(ratios[0], rel=1e-3)
    assert z / x == pytest.approx(ratios[1], rel=1e-3)
    (axes,), (mesh,) = parts(d.stage)
    assert float(np.ptp(points(mesh)[:, 2])) == pytest.approx(z, rel=1e-3)  # z range = samples'


def test_constant_surface_sits_in_the_middle_of_its_axis(layout_director):
    d, _ = build(layout_director, "landscape", {"surface": "3"})
    (axes,), (mesh,) = parts(d.stage)
    assert list(axes.z_range[:2]) == [2.0, 4.0]
    heights = points(mesh)[:, 2]
    assert np.ptp(heights) < 1e-9
    zs = points(axes.z_axis)[:, 2]
    assert heights[0] == pytest.approx((zs.min() + zs.max()) / 2)


def test_axes_sit_on_the_middle_tier_and_there_is_no_glow(layout_director, monkeypatch):
    from colabgram import style
    from colabgram.three_d.spec import GRID

    def no_halo(*_args, **_kwargs):
        raise AssertionError("surfaces have no glow halo")

    monkeypatch.setattr(style, "halo", no_halo)
    d, _ = build(layout_director, "landscape", {"surface": "x**2 - y**2"})
    (axes,), (surface,) = parts(d.stage)
    assert {m.z_index for m in axes.get_family()} == {-50}
    assert len(surface.list_of_faces) == (GRID - 1) ** 2


def test_solid_is_a_translucent_height_gradient(layout_director):
    from manim import ManimColor

    d, _ = build(layout_director, "landscape", {"surface": "x + y"})  # lowest corner (-2, -2)
    (_, (surface,)) = parts(d.stage)
    theme = d.theme
    faces = surface.list_of_faces
    assert {round(f.get_fill_opacity(), 2) for f in faces} == {0.55}
    low = min(faces, key=lambda f: f.u_index + f.v_index)
    high = max(faces, key=lambda f: f.u_index + f.v_index)

    def near(face, color):
        return np.allclose(face.get_fill_color().to_rgb(), ManimColor(color).to_rgb(), atol=0.08)

    assert near(low, theme.primary) and near(high, theme.accent)
    assert all(f.get_stroke_width() > 0 for f in faces)


def test_wireframe_is_a_stroke_only_mesh_in_the_role_color(layout_director):
    from manim import ManimColor

    d, _ = build(layout_director, "square",
                 {"surface": {"fn": "sin(x)*cos(y)", "style": "wireframe", "color": "secondary"}})
    (_, (surface,)) = parts(d.stage)
    for face in surface.list_of_faces:
        assert face.get_fill_opacity() == 0
        assert face.get_stroke_color().to_hex() == ManimColor(d.theme.secondary).to_hex()
        assert face.get_stroke_width() > 0


def test_surface_draws_the_validated_samples_only(layout_director, monkeypatch):
    from colabgram import safe_math
    from colabgram.three_d import handlers
    from colabgram.three_d.spec import GRID

    calls = []

    def fake_grid(source, x_range, y_range, n):
        calls.append((source, tuple(x_range), tuple(y_range), n))
        xs = [-2 + 4 * i / (n - 1) for i in range(n)]
        zs = [[1.0] * n for _ in range(n)]
        zs[0][0] = 5.0  # only the (x_min, y_min) corner is high: unlike x*y
        return xs, list(xs), zs

    monkeypatch.setattr(handlers, "sample_grid", fake_grid)
    real_eval = safe_math._eval
    d, _ = build(layout_director, "landscape", {"surface": {"fn": "x*y", "contours": False}})
    assert calls == [("x*y", (-2.0, 2.0), (-2.0, 2.0), GRID)]
    assert safe_math._eval is real_eval
    (_, (surface,)) = parts(d.stage)
    faces = surface.list_of_faces
    tops = [points(f)[:, 2].max() for f in faces]
    assert int(np.argmax(tops)) == next(i for i, f in enumerate(faces) if (f.u_index, f.v_index) == (0, 0))
    flat = [f for f in faces if f.u_index > 1 and f.v_index > 1]
    heights = np.concatenate([points(f)[:, 2] for f in flat])
    assert np.ptp(heights) < 1e-9  # every other face lies in one plane


def test_contours_are_level_curves_on_the_surface(layout_director):
    from manim import Surface, ThreeDAxes

    d, _ = build(layout_director, "landscape", {"surface": "x**2 + y**2"})
    body = d.stage.submobjects[0]
    levels = [m for m in body.submobjects if not isinstance(m, (Surface, ThreeDAxes))]
    assert len(levels) == 1 and len(levels[0].submobjects) >= 3
    for level in levels[0].submobjects:
        assert np.ptp(level.points[:, 2]) < 1e-9  # each one at a single height
    d, _ = build(layout_director, "landscape", {"surface": {"fn": "x**2 + y**2", "contours": False}})
    assert [type(m) for m in d.stage.submobjects[0].submobjects] == [ThreeDAxes, Surface]


def test_contour_segments_cross_cells_where_the_level_is():
    from colabgram.three_d.handlers import contour_segments

    segments = contour_segments([0.0, 1.0], [0.0, 1.0], [[0.0, 0.0], [1.0, 1.0]], 0.5)
    assert sorted(tuple(sorted(s)) for s in segments) == [((0.5, 0.0), (0.5, 1.0))]
    assert contour_segments([0.0, 1.0], [0.0, 1.0], [[0.0, 0.0], [1.0, 1.0]], 2.0) == []


def test_surface_enters_with_cheap_group_animations(layout_director, monkeypatch):
    from manim import tempconfig

    from colabgram import style
    from colabgram.handlers import HANDLERS
    from colabgram.render import frame_settings

    def no_per_leaf(*_args, **_kwargs):
        raise AssertionError("no per-leaf materialize on a surface")

    monkeypatch.setattr(style, "materialize", no_per_leaf)
    script = norm({"surface": {"fn": "x*y", "label": "z = xy"}})
    with tempconfig(frame_settings("landscape", "draft")):
        d = layout_director(script)
        d.scene = Scene3D()
        played = []
        jump = d.play
        d.play = lambda *anims, run_time=None: (played.append(anims), jump(*anims, run_time=run_time))
        HANDLERS["surface"](d, **script["scenes"][0]["params"])
    names = [[type(a).__name__ for a in anims] for anims in played]
    assert names == [["Create", "FadeIn"], ["FadeIn"], ["Create"]]  # axes + HUD, surface, contours


# -- the light exit ------------------------------------------------------------------------
def test_a_3d_stage_leaves_with_a_soft_fade_and_2d_stages_keep_the_transition(
        layout_director, monkeypatch):
    from manim import tempconfig

    from colabgram import style
    from colabgram.render import frame_settings
    from colabgram.three_d.scene import enter_scene, light_exit

    exits = []
    real = style.stage_exit
    monkeypatch.setattr(style, "stage_exit",
                        lambda name, mob, theme: (exits.append(name), real(name, mob, theme))[1])

    class Hooked(Scene3D):
        def set_camera_orientation(self, **_kwargs):
            pass

        def begin_ambient_camera_rotation(self, rate):
            pass

        def stop_ambient_camera_rotation(self):
            pass

        def colabgram_enter_scene(self, director, item):
            enter_scene(self, director, item)

    script = norm({"text": "a"}, {"surface": {"fn": "x*y", "label": "z"}}, {"text": "b"},
                  {"surface": "x"}, transition="sweep")
    with tempconfig(frame_settings("landscape", "draft")):
        d = layout_director(script)
        d.scene = Hooked()
        light_exit(d.scene, d)
        d.run(script["scenes"])
    assert exits == ["sweep", "fade", "sweep", "fade"]  # the last one at the video's end
    assert d.transition == "sweep" and d.stage is None
    from manim import Surface

    assert not [m for m in d.scene.get_mobject_family_members() if isinstance(m, Surface)]


# -- docs and example ----------------------------------------------------------------------
def test_three_d_doc_covers_the_path_camera_and_surface():
    from colabgram.three_d.spec import CAMERA_KEYS, VIEWS

    doc = DOC.read_text(encoding="utf-8")
    for name in (*CAMERA_KEYS, *VIEWS, "camera", "surface", "fn", "x_range", "y_range", "style",
                 "solid", "wireframe", "contours", "label", "caption", "color"):
        assert f"`{name}`" in doc, name
    assert "'camera' only applies to 3D scenes (surface, descent, solid, curve3d, vectors3d); " \
           "scene type 'equation' is 2D" in doc
    assert ".camera(" in doc
    assert "](engines/three_d.md)" in (ROOT / "docs/library.md").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert '| `surface` | `- surface: "x**2 + y**2"` |' in readme


def test_three_d_doc_scripts_validate():
    doc = DOC.read_text(encoding="utf-8")
    blocks = [b for b in re.findall(r"```yaml\n(.*?)```", doc, re.S) if "scenes:" in b]
    assert blocks
    for block in blocks:
        normalize_script(yaml.safe_load(block))


def test_surface_example_script():
    from colabgram.script import load_script

    scenes = load_script(ROOT / "examples/surface_demo.yaml")["scenes"]
    assert [s["type"] for s in scenes] == ["title", "surface", "surface"]
    assert scenes[1]["params"]["label"] == "E(x,y) = x^2 + 2y^2" and "camera" not in scenes[1]
    assert scenes[2]["params"]["style"] == "wireframe" and scenes[2]["camera"] == {"view": "top"}
