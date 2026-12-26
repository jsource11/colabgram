"""v0.8.2 T6: the `solid` and `curve3d` primitives on the 3D path (S3)."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest
import yaml

from colabgram import Video
from colabgram.primitives import PRIMITIVES, ScriptError
from colabgram.script import dump_script, normalize_script

from conftest import LayoutScene

ROOT = Path(__file__).resolve().parents[1]
RANGE = "must be [min, max] with min < max, within ±1e+06 and at least 1e-06 apart"
WHITELIST_T = ("use t, numbers, + - * / ** %, and: abs, acos, asin, atan, ceil, cos, cosh, e, "
               "exp, floor, log, log10, log2, pi, sin, sinh, sqrt, tan, tanh, tau")
HELIX = {"x": "cos(3*t)", "y": "sin(3*t)", "z": "t/3"}


def norm(*scenes, **top):
    return normalize_script({**top, "scenes": list(scenes)})


def error(*scenes):
    with pytest.raises(ScriptError) as exc:
        norm(*scenes)
    return str(exc.value)


# -- contract ------------------------------------------------------------------------------
def test_solid_and_curve3d_are_registered_3d_primitives():
    from colabgram.handlers import HANDLERS, load_extensions
    from colabgram.three_d import spec

    load_extensions()
    names = [p.name for p in spec.PRIMITIVES]
    assert "solid" in names and "curve3d" in names
    for name in ("solid", "curve3d"):
        assert name in PRIMITIVES and name in spec.FAMILY and name in HANDLERS


def test_solid_shorthand_and_defaults():
    scene = norm({"solid": "torus"})["scenes"][0]
    assert scene == {"type": "solid", "params": {
        "kind": "torus", "label": None, "caption": None, "color": "primary", "style": "solid"}}


def test_curve3d_defaults():
    scene = norm({"curve3d": HELIX})["scenes"][0]
    assert scene == {"type": "curve3d", "params": {
        **HELIX, "t_range": [0.0, 2 * math.pi], "label": None, "caption": None,
        "color": "accent", "axes": True}}


def test_solid_and_curve3d_round_trip_and_leave_defaults_out():
    full = [{"solid": {"kind": "cone", "label": "V = \\frac{1}{3}\\pi r^2 h", "caption": "Un cono",
                       "color": "secondary", "style": "wireframe"},
             "camera": {"view": "side"}},
            {"curve3d": {**HELIX, "t_range": [-1, 4], "label": "r(t)", "caption": "Hélice",
                         "color": "primary", "axes": False}}]
    script = norm(*full)
    text = dump_script(script)
    assert normalize_script(yaml.safe_load(text)) == script
    assert yaml.safe_load(text)["scenes"][1]["curve3d"]["t_range"] == [-1.0, 4.0]
    short = yaml.safe_load(dump_script(norm(
        {"solid": {"kind": "cube", "color": "primary", "style": "solid"}},
        {"curve3d": {**HELIX, "t_range": [0, 2 * math.pi], "axes": True}})))
    assert short["scenes"] == [{"solid": {"kind": "cube"}}, {"curve3d": HELIX}]


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ({}, "missing required parameter 'kind'"),
        ({"kind": "pyramid"}, "parameter 'kind' must be one of: sphere, cube, cone, cylinder, torus"),
        ({"kind": "cube", "style": "dots"}, "parameter 'style' must be one of: solid, wireframe"),
        ({"kind": "cube", "color": "red"},
         "parameter 'color' must be one of: primary, secondary, accent"),
        ({"kind": "cube", "label": ""}, "parameter 'label' must be a non-empty string"),
        ({"kind": "cube", "caption": 5}, "parameter 'caption' must be a non-empty string"),
        ({"kind": "cube", "size": 3},
         "unknown parameter 'size'; valid: kind, label, caption, color, style"),
    ],
)
def test_solid_errors_name_the_scene_and_parameter(body, message):
    assert error({"title": "a"}, {"solid": body}) == f"scene 2 (solid): {message}"


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ({"y": "t", "z": "t"}, "missing required parameter 'x'"),
        ({"x": "t", "z": "t"}, "missing required parameter 'y'"),
        ({"x": "t", "y": "t"}, "missing required parameter 'z'"),
        ({**HELIX, "x": ""}, "parameter 'x' must be a non-empty string"),
        ({**HELIX, "y": 3}, "parameter 'y' must be a non-empty string"),
        ({**HELIX, "x": "x + t"}, f"x(t): unsupported element 'x'; {WHITELIST_T}"),
        ({**HELIX, "y": "1/t"}, "y(t): '1/t' is undefined at t=0 inside range [0, 6.28319]"),
        ({**HELIX, "z": "t+("}, "z(t): invalid expression 't+(': '(' was never closed"),
        ({**HELIX, "z": "exp(t)**200"}, "z(t): 'exp(t)**200' exceeds 1e+12 in magnitude at t=0.157"),
        ({**HELIX, "y": "log(t)", "t_range": [1, 3]}, None),
        ({**HELIX, "t_range": [2, 1]}, f"parameter 't_range' {RANGE}"),
        ({**HELIX, "t_range": [0, float("inf")]}, f"parameter 't_range' {RANGE}"),
        ({**HELIX, "t_range": [float("nan"), 1]}, f"parameter 't_range' {RANGE}"),
        ({**HELIX, "t_range": [0, 2e6]}, f"parameter 't_range' {RANGE}"),
        ({**HELIX, "t_range": [0]}, f"parameter 't_range' {RANGE}"),
        ({**HELIX, "axes": "yes"}, "parameter 'axes' must be true or false"),
        ({**HELIX, "color": "red"}, "parameter 'color' must be one of: primary, secondary, accent"),
        ({**HELIX, "size": 3}, "unknown parameter 'size'; valid: x, y, z, t_range, label, caption, "
                               "color, axes"),
    ],
)
def test_curve3d_errors_name_the_scene_and_component(body, message):
    if message is None:  # log(t) is fine on t in [1, 3]
        norm({"curve3d": body})
        return
    assert error({"title": "a"}, {"curve3d": body}) == f"scene 2 (curve3d): {message}"


def test_curve3d_needs_a_mapping():
    assert error({"curve3d": "t"}) == "scene 1 (curve3d): expects a mapping of parameters"


def test_solid_and_curve3d_take_the_3d_path_with_the_camera_key():
    from colabgram.render import scene_class
    from colabgram.three_d.scene import ColabgramScene3D

    for scene in ({"solid": "sphere"}, {"curve3d": HELIX}):
        script = norm({"title": "a"}, {**scene, "camera": {"view": "side"}})
        assert scene_class(script) is ColabgramScene3D
        assert script["scenes"][1]["camera"] == {"view": "side"}


def test_video_api_solid_and_curve3d():
    v = Video()
    v.solid("torus", label="T").camera(view="top")
    v.curve3d(**HELIX, t_range=[0, 3], axes=False)
    scenes = v.to_dict()["scenes"]
    assert scenes[0] == {"solid": {"kind": "torus", "label": "T"}, "camera": {"view": "top"}}
    assert scenes[1] == {"curve3d": {**HELIX, "t_range": [0.0, 3.0], "axes": False}}
    assert Video.from_dict(v.to_dict()).to_dict() == v.to_dict()
    with pytest.raises(ScriptError, match=r"^scene 3 \(curve3d\): y\(t\): '1/t' is undefined"):
        v.curve3d(x="t", y="1/t", z="t")
    with pytest.raises(ScriptError, match=r"^scene 3 \(solid\): parameter 'kind'"):
        v.solid("pyramid")
    assert len(v.to_dict()["scenes"]) == 2


# -- handler layout ----------------------------------------------------------------------
class Scene3D(LayoutScene):
    """LayoutScene plus a ThreeDScene's fixed-in-frame / fixed-orientation registries."""

    def __init__(self, phi=65.0):
        from types import SimpleNamespace

        from manim import DEGREES

        super().__init__()
        self.fixed, self.oriented = [], []
        self.camera = SimpleNamespace(background_color=None, get_phi=lambda: phi * DEGREES)

    def add_fixed_in_frame_mobjects(self, *mobs):
        self.fixed.extend(mobs)
        self.add(*mobs)

    def add_fixed_orientation_mobjects(self, *mobs):
        self.oriented.extend(mobs)
        self.add(*mobs)


def build(layout_director, fmt, scene, phi=65.0, played=None, **top):
    from manim import tempconfig

    from colabgram.handlers import HANDLERS
    from colabgram.render import frame_settings

    script = norm(scene, format=fmt, **top)
    item = script["scenes"][0]
    with tempconfig(frame_settings(fmt, "draft")):
        d = layout_director(script)
        d.scene = Scene3D(phi)
        if played is not None:
            jump = d.play
            d.play = lambda *anims, run_time=None: (played.append((anims, run_time)),
                                                    jump(*anims, run_time=run_time))
        HANDLERS[item["type"]](d, **item["params"])
        area = (d.max_w, d.stage_center[1] + d.max_h / 2, d.stage_center[1] - d.max_h / 2)
    return d, area


def points(mob):
    return np.vstack([m.points for m in mob.get_family() if m.has_points()])


def projected(mob, angles):
    """Screen points of ``mob`` under the real 3D camera at each (phi, theta) in degrees."""
    from manim import DEGREES

    from colabgram.three_d.scene import OrderedThreeDCamera

    camera = OrderedThreeDCamera()
    pts = points(mob)
    out = []
    for phi, theta in angles:
        camera.set_phi(phi * DEGREES)
        camera.set_theta(theta * DEGREES)
        camera.reset_rotation_matrix()
        out.append(camera.project_points(pts))
    return np.vstack(out)


ORBIT = range(0, 360, 15)
SCENES = [
    {"solid": {"kind": "torus", "label": "V = 2\\pi^2 R r^2", "caption": "Un toro"}},
    {"solid": {"kind": "cone", "label": "V = \\frac{1}{3}\\pi r^2 h", "caption": "Un cono",
               "style": "wireframe"}},
    {"curve3d": {**HELIX, "label": "r(t) = (\\cos 3t, \\sin 3t, t/3)", "caption": "Una hélice"}},
    {"curve3d": {"x": "t", "y": "0", "z": "0", "label": "x = t", "caption": "Una recta",
                 "axes": False}},
]


@pytest.mark.parametrize("fmt", ["landscape", "vertical", "square"])
@pytest.mark.parametrize("phi", [65, 0, 90])
@pytest.mark.parametrize("scene", SCENES, ids=["torus", "cone", "helix", "line"])
def test_solid_and_curve_never_leave_the_stage_during_the_orbit(layout_director, fmt, phi, scene):
    from manim import tempconfig

    from colabgram.render import frame_settings

    d, (max_w, top, bottom) = build(layout_director, fmt, scene, phi=phi)
    body, label, caption = d.stage.submobjects[0], d.stage.submobjects[-2], d.stage.submobjects[-1]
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


@pytest.mark.parametrize("kind", ["sphere", "cube", "cone", "cylinder", "torus"])
def test_every_solid_kind_fills_the_stage_without_hud(layout_director, kind):
    from manim import tempconfig

    from colabgram.render import frame_settings

    d, (max_w, top, bottom) = build(layout_director, "vertical", {"solid": kind})
    (body,) = d.stage.submobjects
    assert d.scene.fixed == []
    with tempconfig(frame_settings("vertical", "draft")):
        screen = projected(body, [(65, theta) for theta in ORBIT])
    assert np.abs(screen[:, 0]).max() <= max_w / 2 + 1e-6
    assert bottom - 1e-6 <= screen[:, 1].min() and screen[:, 1].max() <= top + 1e-6
    with tempconfig(frame_settings("vertical", "draft")):
        start = projected(body, [(65, -45)])
    assert max(np.ptp(start[:, 1]) / (top - bottom), np.ptp(start[:, 0]) / max_w) >= 0.5


@pytest.mark.parametrize(("kind", "cls", "faces"), [
    ("sphere", "Sphere", 24 * 12), ("cube", "Cube", 6), ("cone", "Cone", None),
    ("cylinder", "Cylinder", None), ("torus", "Torus", 24 * 16)])
def test_solids_are_cheap_manim_solids(layout_director, kind, cls, faces):
    import manim

    d, _ = build(layout_director, "landscape", {"solid": kind})
    (body,) = d.stage.submobjects
    (mob,) = [m for m in body.get_family() if isinstance(m, getattr(manim, cls))]
    if isinstance(mob, manim.Surface):
        assert len(mob.list_of_faces) <= 24 * 24
        if faces is not None:
            assert len(mob.list_of_faces) == faces
    else:
        assert len(mob.submobjects) == faces


def test_solid_is_translucent_in_its_role_color_with_a_light_stroke(layout_director, monkeypatch):
    from manim import ManimColor, ThreeDAxes

    from colabgram import style

    def no_halo(*_args, **_kwargs):
        raise AssertionError("solids have no glow halo")

    monkeypatch.setattr(style, "halo", no_halo)
    d, _ = build(layout_director, "landscape", {"solid": {"kind": "sphere", "color": "secondary"}})
    (body,) = d.stage.submobjects
    faces = [m for m in body.get_family() if m.has_points()]
    assert not [m for m in body.get_family() if isinstance(m, ThreeDAxes)]
    for face in faces:
        assert face.get_fill_opacity() == pytest.approx(0.55)
        assert face.get_fill_color().to_hex() == ManimColor(d.theme.secondary).to_hex()
        assert 0 < face.get_stroke_width() <= 1


@pytest.mark.parametrize("kind", ["sphere", "cube", "cone", "cylinder", "torus"])
def test_wireframe_has_no_fill(layout_director, kind):
    from manim import ManimColor

    d, _ = build(layout_director, "landscape", {"solid": {"kind": kind, "style": "wireframe"}})
    (body,) = d.stage.submobjects
    for face in [m for m in body.get_family() if m.has_points()]:
        assert face.get_fill_opacity() == 0
        assert face.get_stroke_width() > 0
        assert face.get_stroke_color().to_hex() == ManimColor(d.theme.primary).to_hex()


def test_solid_enters_with_cheap_group_animations(layout_director, monkeypatch):
    from colabgram import style

    def no_per_leaf(*_args, **_kwargs):
        raise AssertionError("no per-leaf materialize on a solid")

    monkeypatch.setattr(style, "materialize", no_per_leaf)
    for scene, entrance in (({"kind": "torus", "label": "T"}, "FadeIn"),
                            ({"kind": "torus", "style": "wireframe"}, "Create")):
        played = []
        build(layout_director, "landscape", {"solid": scene}, played=played)
        names = [type(a).__name__ for anims, _ in played for a in anims]
        assert names.count(entrance) >= 1 and len(played) <= 2, names


def test_curve_draws_the_validated_samples_with_a_light_pen(layout_director, monkeypatch):
    from manim import ThreeDAxes

    from colabgram import safe_math, style
    from colabgram.three_d import solids_handlers
    from colabgram.three_d.solids_spec import CURVE_SAMPLES

    calls = []
    real = solids_handlers.sample_curve

    def spy(sources, t_range, n):
        calls.append((tuple(sources), tuple(t_range), n))
        return real(sources, t_range, n)

    monkeypatch.setattr(solids_handlers, "sample_curve", spy)
    monkeypatch.setattr(style, "halo", lambda *_a, **_k: (_ for _ in ()).throw(AssertionError))
    real_eval = safe_math._eval
    played = []
    d, _ = build(layout_director, "landscape", {"curve3d": {**HELIX, "label": "r(t)"}},
                 played=played)
    assert calls == [(("cos(3*t)", "sin(3*t)", "t/3"), (0.0, 2 * math.pi), CURVE_SAMPLES)]
    assert safe_math._eval is real_eval
    body = d.stage.submobjects[0]
    (axes,) = [m for m in body.get_family() if isinstance(m, ThreeDAxes)]
    assert {m.z_index for m in axes.get_family()} == {-50}
    body, head = d.stage.submobjects[:2]  # stage: (axes + curve), head, HUD
    curve = body.submobjects[-1]
    _, samples = real(("cos(3*t)", "sin(3*t)", "t/3"), (0.0, 2 * math.pi), CURVE_SAMPLES)
    expected = np.array([axes.c2p(*p) for p in samples])
    anchors = curve.get_anchors()
    assert np.allclose(anchors[0], expected[0]) and np.allclose(anchors[-1], expected[-1])
    assert np.allclose(np.unique(np.round(anchors, 9), axis=0),
                       np.unique(np.round(expected, 9), axis=0))
    assert head in d.scene.oriented
    assert np.allclose(head.get_center(), expected[-1])  # the head ends at the last sample
    pen = [(anims, t) for anims, t in played if any(type(a).__name__ == "Create" and a.mobject is curve
                                                     for a in anims)]
    assert len(pen) == 1 and pen[0][1] >= 1.5  # traced over ~2 s, paced by director.play


def test_curve_without_axes_and_with_a_flat_component(layout_director):
    from manim import ManimColor, ThreeDAxes

    d, _ = build(layout_director, "landscape",
                 {"curve3d": {"x": "cos(t)", "y": "sin(t)", "z": "0", "axes": False,
                              "color": "secondary"}})
    body = d.stage.submobjects[0]
    assert not [m for m in body.get_family() if isinstance(m, ThreeDAxes)]
    (curve,) = body.submobjects
    assert np.ptp(curve.points[:, 2]) < 1e-9  # a planar curve stays planar
    assert curve.get_stroke_color().to_hex() == ManimColor(d.theme.secondary).to_hex()


# -- example ---------------------------------------------------------------------------------
def test_solids_example_script():
    from colabgram.script import load_script

    script = load_script(ROOT / "examples/solids_demo.yaml")
    scenes = script["scenes"]
    assert script.get("format", "landscape") == "landscape"
    assert [s["type"] for s in scenes] == ["title", "solid", "curve3d", "solid"]
    assert scenes[1]["params"]["kind"] == "torus" and scenes[1]["params"]["label"]
    assert {k: scenes[2]["params"][k] for k in "xyz"} == {"x": "cos(3*t)", "y": "sin(3*t)", "z": "t/3"}
    assert scenes[2]["params"]["t_range"] == [0.0, 2 * math.pi]
    assert scenes[3]["params"]["kind"] == "sphere" and scenes[3]["params"]["style"] == "wireframe"
    assert scenes[3]["camera"] == {"view": "side"}
