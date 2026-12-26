"""v0.8.2 T7: the `vectors3d` primitive, 3D arrows and a vector field (S3)."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import yaml

from colabgram import Video
from colabgram.primitives import PRIMITIVES, ScriptError
from colabgram.script import dump_script, normalize_script

from conftest import LayoutScene

ROOT = Path(__file__).resolve().parents[1]
RANGE = "must be [min, max] with min < max, within ±1e+06 and at least 1e-06 apart"
WHITELIST = ("use x, y, numbers, + - * / ** %, and: abs, acos, asin, atan, ceil, cos, cosh, e, "
             "exp, floor, log, log10, log2, pi, sin, sinh, sqrt, tan, tanh, tau")
VECTORS = "must be a list of 1 to 8 vectors, each [x, y, z] or {from, to, label, color}"
POINT = "three numbers within ±1e+06"
FIELD = "must be a mapping {x: expr, y: expr, z: expr} of non-empty expressions in x and y"
ROTATION = {"x": "-y", "y": "x", "z": "0"}


def norm(*scenes, **top):
    return normalize_script({**top, "scenes": list(scenes)})


def error(*scenes):
    with pytest.raises(ScriptError) as exc:
        norm(*scenes)
    return str(exc.value)


# -- contract ------------------------------------------------------------------------------
def test_vectors3d_is_registered_in_the_3d_family():
    from colabgram.handlers import HANDLERS, load_extensions
    from colabgram.render import scene_class
    from colabgram.three_d import spec
    from colabgram.three_d.scene import ColabgramScene3D

    assert "vectors3d" in PRIMITIVES and "vectors3d" in spec.FAMILY
    assert "vectors3d" in [p.name for p in spec.PRIMITIVES]
    load_extensions()
    assert "vectors3d" in HANDLERS
    script = norm({"title": "a"}, {"vectors3d": [[1, 0, 0]], "camera": {"view": "top"}})
    assert scene_class(script) is ColabgramScene3D
    assert script["scenes"][1]["camera"] == {"view": "top"}


def test_vectors3d_shorthand_and_defaults():
    scene = norm({"vectors3d": [[1, 2, 3]]})["scenes"][0]
    assert scene == {"type": "vectors3d", "params": {
        "vectors": [[1.0, 2.0, 3.0]], "field": None, "density": 4, "range": [-2.0, 2.0],
        "label": None, "caption": None, "axes": True, "color": "primary"}}


def test_vector_items_normalize_both_forms():
    params = norm({"vectors3d": {"vectors": [
        [1, 0, 0],
        {"from": [1, 1, 0], "to": [2, 3, 1]},
        {"from": [0, 0, 0], "to": [0, 0, 2], "label": r"\vec{b}", "color": "accent"},
    ]}})["scenes"][0]["params"]
    assert params["vectors"] == [
        [1.0, 0.0, 0.0],
        {"from": [1.0, 1.0, 0.0], "to": [2.0, 3.0, 1.0]},
        {"from": [0.0, 0.0, 0.0], "to": [0.0, 0.0, 2.0], "label": r"\vec{b}", "color": "accent"},
    ]


def test_vectors3d_round_trips_and_leaves_defaults_out():
    full = {"vectors3d": {
        "vectors": [[1, 0, 0], {"from": [0, 0, 0], "to": [1, 1, 1], "label": r"\vec{a}"}],
        "field": ROTATION, "density": 5, "range": [-1, 1], "label": r"\vec{F} = (-y, x, 0)",
        "caption": "Un remolino", "axes": False, "color": "secondary"},
        "camera": {"view": "side"}}
    script = norm(full)
    text = dump_script(script)
    assert normalize_script(yaml.safe_load(text)) == script
    short = yaml.safe_load(dump_script(norm({"vectors3d": {"field": ROTATION, "density": 4}})))
    assert short["scenes"][0] == {"vectors3d": {"field": ROTATION}}


def test_video_api_vectors3d():
    v = Video()
    v.vectors3d([[1, 0, 0], [0, 1, 0]], label=r"\vec{v}").camera(orbit=False)
    v.vectors3d(field=ROTATION, density=3)
    scenes = v.to_dict()["scenes"]
    assert scenes[0] == {"vectors3d": {"vectors": [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]],
                                       "label": r"\vec{v}"}, "camera": {"orbit": False}}
    assert scenes[1] == {"vectors3d": {"field": ROTATION, "density": 3}}
    assert Video.from_dict(v.to_dict()).to_dict() == v.to_dict()
    with pytest.raises(ScriptError, match=r"^scene 3 \(vectors3d\): needs 'vectors', 'field' or both$"):
        v.vectors3d()
    assert len(v.to_dict()["scenes"]) == 2


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ({}, "needs 'vectors', 'field' or both"),
        ({"label": "v"}, "needs 'vectors', 'field' or both"),
        ({"vectors": []}, f"parameter 'vectors' {VECTORS}"),
        ({"vectors": [[1, 0, 0]] * 9}, f"parameter 'vectors' {VECTORS}"),
        ({"vectors": [1, 0, 0]}, "parameter 'vectors' item 1: must be [x, y, z] or "
                                 "{from: [x, y, z], to: [x, y, z], label, color}"),
        ({"vectors": "1,0,0"}, f"parameter 'vectors' {VECTORS}"),
        ({"vectors": [[1, 0]]}, f"parameter 'vectors' item 1: must be [x, y, z], {POINT}"),
        ({"vectors": [[1, 0, 0], [1, "a", 0]]},
         f"parameter 'vectors' item 2: must be [x, y, z], {POINT}"),
        ({"vectors": [[1, 0, float("nan")]]}, f"parameter 'vectors' item 1: must be [x, y, z], {POINT}"),
        ({"vectors": [[2e6, 0, 0]]}, f"parameter 'vectors' item 1: must be [x, y, z], {POINT}"),
        ({"vectors": [[True, 0, 0]]}, f"parameter 'vectors' item 1: must be [x, y, z], {POINT}"),
        ({"vectors": [[0, 0, 0]]}, "parameter 'vectors' item 1: has zero length"),
        ({"vectors": [{"to": [1, 0, 0]}]}, "parameter 'vectors' item 1: needs 'from' and 'to'"),
        ({"vectors": [{"from": [0, 0, 0], "to": [1, 0]}]},
         f"parameter 'vectors' item 1: 'to' must be [x, y, z], {POINT}"),
        ({"vectors": [{"from": [0, 0], "to": [1, 0, 0]}]},
         f"parameter 'vectors' item 1: 'from' must be [x, y, z], {POINT}"),
        ({"vectors": [{"from": [1, 2, 3], "to": [1, 2, 3]}]},
         "parameter 'vectors' item 1: has zero length"),
        ({"vectors": [{"from": [0, 0, 0], "to": [1, 0, 0], "size": 2}]},
         "parameter 'vectors' item 1: unknown key 'size'; valid: from, to, label, color"),
        ({"vectors": [{"from": [0, 0, 0], "to": [1, 0, 0], "label": ""}]},
         "parameter 'vectors' item 1: 'label' must be a non-empty string"),
        ({"vectors": [{"from": [0, 0, 0], "to": [1, 0, 0], "color": "red"}]},
         "parameter 'vectors' item 1: 'color' must be one of: primary, secondary, accent"),
        ({"field": "x"}, f"parameter 'field' {FIELD}"),
        ({"field": {"x": "1", "y": "0"}}, f"parameter 'field' {FIELD}"),
        ({"field": {"x": "1", "y": "0", "z": "0", "w": "1"}}, f"parameter 'field' {FIELD}"),
        ({"field": {"x": "1", "y": "", "z": "0"}}, f"parameter 'field' {FIELD}"),
        ({"field": {"x": "z", "y": "0", "z": "0"}},
         f"parameter 'field' x: unsupported element 'z'; {WHITELIST}"),
        ({"field": {"x": "1", "y": "x**2+(", "z": "0"}},
         "parameter 'field' y: invalid expression 'x**2+(': '(' was never closed"),
        ({"field": {"x": "1", "y": "0", "z": "log(x)"}},
         "parameter 'field' z: 'log(x)' is undefined at x=-2, y=-2 inside range "
         "x [-2, 2], y [-2, 2]"),
        ({"field": {"x": "0", "y": "0", "z": "0"}}, "parameter 'field' is zero at every grid point"),
        ({"field": ROTATION, "density": 2}, "parameter 'density' must be a whole number from 3 to 5"),
        ({"field": ROTATION, "density": 6}, "parameter 'density' must be a whole number from 3 to 5"),
        ({"field": ROTATION, "density": 4.5}, "parameter 'density' must be a whole number from 3 to 5"),
        ({"field": ROTATION, "density": True}, "parameter 'density' must be a whole number from 3 to 5"),
        ({"field": ROTATION, "range": [2, 1]}, f"parameter 'range' {RANGE}"),
        ({"field": ROTATION, "range": [0, 2e6]}, f"parameter 'range' {RANGE}"),
        ({"field": ROTATION, "range": [0]}, f"parameter 'range' {RANGE}"),
        ({"vectors": [[1, 0, 0]], "label": ""}, "parameter 'label' must be a non-empty string"),
        ({"vectors": [[1, 0, 0]], "caption": 5}, "parameter 'caption' must be a non-empty string"),
        ({"vectors": [[1, 0, 0]], "axes": "yes"}, "parameter 'axes' must be true or false"),
        ({"vectors": [[1, 0, 0]], "color": "red"},
         "parameter 'color' must be one of: primary, secondary, accent"),
        ({"vectors": [[1, 0, 0]], "size": 3}, "unknown parameter 'size'; valid: vectors, field, "
                                              "density, range, label, caption, axes, color"),
    ],
)
def test_vectors3d_errors_name_the_scene_and_parameter(body, message):
    assert error({"title": "a"}, {"vectors3d": body}) == f"scene 2 (vectors3d): {message}"


def test_log_field_is_fine_on_a_positive_range():
    norm({"vectors3d": {"field": {"x": "log(x)", "y": "0", "z": "1"}, "range": [1, 3]}})


# -- field samples -------------------------------------------------------------------------
def test_field_samples_are_exact_on_a_tiny_grid():
    from colabgram.three_d.vectors_spec import field_samples

    grid = [-1.0, 0.0, 1.0]
    samples = field_samples({"x": "-y", "y": "x", "z": "x*y + 1"}, [-1.0, 1.0], 3)
    assert samples == [((x, y, z), (-y, x, x * y + 1)) for x in grid for y in grid for z in grid]


def test_zero_field_vectors_are_skipped():
    from colabgram.three_d.vectors_spec import field_samples

    samples = field_samples(ROTATION, [-1.0, 1.0], 3)
    assert len(samples) == 24  # the z axis (x = y = 0) has no rotation: 3 of 27 skipped
    assert all(p[:2] != (0.0, 0.0) for p, _ in samples)
    assert len(field_samples({"x": "1 + x", "y": "0", "z": "0"}, [-1.0, 1.0], 3)) == 18


def test_field_samples_report_the_component():
    from colabgram.safe_math import ExpressionError
    from colabgram.three_d.vectors_spec import field_samples

    with pytest.raises(ExpressionError, match=r"^y: unsupported element 'z'"):
        field_samples({"x": "1", "y": "z", "z": "0"}, [-1.0, 1.0], 3)


# -- handler -------------------------------------------------------------------------------
class Scene3D(LayoutScene):
    """LayoutScene plus a ThreeDScene's fixed-in-frame / fixed-orientation registries."""

    def __init__(self, phi=65.0):
        from manim import DEGREES

        super().__init__()
        self.fixed, self.oriented, self.waits = [], [], []
        self.camera = SimpleNamespace(background_color=None, get_phi=lambda: phi * DEGREES)

    def add_fixed_in_frame_mobjects(self, *mobs):
        self.fixed.extend(mobs)
        self.add(*mobs)

    def add_fixed_orientation_mobjects(self, *mobs):
        self.oriented.extend(mobs)
        self.add(*mobs)

    def wait(self, seconds=None, *_args, **_kwargs):
        self.waits.append(seconds)


def build(layout_director, fmt, scene, phi=65.0, played=None, **top):
    """The finished stage of one vectors3d scene in ``fmt`` under a camera at ``phi``."""
    from manim import tempconfig

    from colabgram.handlers import HANDLERS
    from colabgram.render import frame_settings

    script = norm(scene, format=fmt, **top)
    with tempconfig(frame_settings(fmt, "draft")):
        d = layout_director(script)
        d.scene = Scene3D(phi)
        if played is not None:
            jump = d.play
            d.play = lambda *anims, run_time=None: (played.append(anims),
                                                    jump(*anims, run_time=run_time))
        HANDLERS["vectors3d"](d, **script["scenes"][0]["params"])
        area = (d.max_w, d.stage_center[1] + d.max_h / 2, d.stage_center[1] - d.max_h / 2)
    return d, area


def arrows(stage):
    from colabgram.three_d.vectors_handlers import LightArrow

    return [m for m in stage.get_family() if isinstance(m, LightArrow)]


def points(mob):
    return np.vstack([m.points for m in mob.get_family() if m.has_points()])


def projected(pts, angles):
    from manim import DEGREES

    from colabgram.three_d.scene import OrderedThreeDCamera

    camera = OrderedThreeDCamera()
    out = []
    for phi, theta in angles:
        camera.set_phi(phi * DEGREES)
        camera.set_theta(theta * DEGREES)
        camera.reset_rotation_matrix()
        out.append(camera.project_points(pts))
    return np.vstack(out)


ORBIT = range(0, 360, 15)
LABELED = {"vectors": [
    {"from": [0, 0, 0], "to": [2, 0, 0], "label": r"\vec{a}"},
    {"from": [0, 0, 0], "to": [0, 2, 1], "label": r"\vec{b}", "color": "secondary"},
    {"from": [0, 0, 0], "to": [2, 2, 1], "label": r"\vec{a}+\vec{b}", "color": "accent"},
]}


@pytest.mark.parametrize("fmt", ["landscape", "vertical", "square"])
@pytest.mark.parametrize("phi", [65, 0, 90])
@pytest.mark.parametrize("body", [LABELED, {"field": ROTATION},
                                  {"vectors": [[3, -1, 2]], "field": {"x": "1", "y": "x", "z": "y"},
                                   "range": [-1, 1]}])
def test_vectors_never_leave_the_stage_during_the_orbit(layout_director, fmt, phi, body):
    from manim import tempconfig

    from colabgram.render import frame_settings

    d, (max_w, top, bottom) = build(
        layout_director, fmt,
        {"vectors3d": {**body, "label": r"\vec{F}(x, y, z)", "caption": "Flechas en 3D"}}, phi=phi)
    body_mob, *tips, label, caption = d.stage.submobjects
    assert label in d.scene.fixed and caption in d.scene.fixed  # the HUD does not turn
    assert body_mob not in d.scene.fixed
    assert all(t in d.scene.oriented and t not in d.scene.fixed for t in tips)
    eps = 1e-6
    assert label.get_top()[1] <= top + eps and caption.get_bottom()[1] >= bottom - eps
    angles = [(phi, theta) for theta in ORBIT]
    with tempconfig(frame_settings(fmt, "draft")):
        screen = projected(points(body_mob), angles)
        centers = [projected(np.array([t.get_center()]), angles) for t in tips]
    assert np.abs(screen[:, 0]).max() <= max_w / 2 + eps
    assert screen[:, 1].max() <= label.get_bottom()[1] + eps
    assert screen[:, 1].min() >= caption.get_top()[1] - eps
    for tip, at in zip(tips, centers):  # a tip label keeps its whole box inside, too
        assert np.abs(at[:, 0]).max() + tip.width / 2 <= max_w / 2 + eps
        assert at[:, 1].max() + tip.height / 2 <= label.get_bottom()[1] + eps
        assert at[:, 1].min() - tip.height / 2 >= caption.get_top()[1] - eps


def example_scene(index):
    """Scene ``index`` of examples/vectors_demo.yaml, serialized again for ``build``."""
    from colabgram.script import load_script

    scene = load_script(ROOT / "examples/vectors_demo.yaml")["scenes"][index]
    return {"vectors3d": scene["params"]}


def fill(layout_director, fmt, scene):
    """How much of the stage area the arrows fill at the iso start view: their projected
    height / stage height or width / stage width, whichever binds."""
    from manim import tempconfig

    from colabgram.render import frame_settings

    d, (max_w, top, bottom) = build(layout_director, fmt, scene)
    pts = np.vstack([points(a) for a in arrows(d.stage)])
    with tempconfig(frame_settings(fmt, "draft")):
        screen = projected(pts, [(65, -45)])
    return max(np.ptp(screen[:, 1]) / (top - bottom), np.ptp(screen[:, 0]) / max_w)


@pytest.mark.parametrize("fmt", ["landscape", "vertical", "square"])
@pytest.mark.parametrize("index", [1, 2])  # the a + b scene, the rotation field
def test_the_example_vectors_fill_most_of_the_stage(layout_director, fmt, index):
    # A field fills a cube; a few explicit vectors are sparse (a + b lies across the screen at
    # iso, so even an exact fit stays near 0.43 in landscape): each gets its own floor (L12).
    ratio = fill(layout_director, fmt, example_scene(index))
    assert ratio >= (0.3 if index == 1 else 0.5), ratio


def perpendicular_width(arrow_part, direction):
    """Widest extent of ``arrow_part`` across ``direction``."""
    pts = points(arrow_part) - arrow_part.get_center()
    across = pts - np.outer(pts @ direction, direction)
    return 2 * float(np.linalg.norm(across, axis=1).max())


@pytest.mark.parametrize("fmt", ["landscape", "vertical"])
def test_shafts_and_tips_are_clearly_visible(layout_director, fmt):
    d, _ = build(layout_director, fmt, example_scene(1))
    for arrow in arrows(d.stage):
        direction = arrow.tip.get_center() - arrow.shaft.get_center()
        direction /= np.linalg.norm(direction)
        assert perpendicular_width(arrow.shaft, direction) >= 0.05
        assert perpendicular_width(arrow.tip, direction) >= 0.16
    d, _ = build(layout_director, fmt, example_scene(2))
    longest = max(arrows(d.stage), key=lambda a: np.ptp(points(a), 0).max())
    direction = longest.tip.get_center() - longest.shaft.get_center()
    direction /= np.linalg.norm(direction)
    assert perpendicular_width(longest.shaft, direction) >= 0.03


def test_example_tip_labels_never_share_a_spot(layout_director):
    from colabgram.three_d.vectors_handlers import LABEL_CLEAR

    d, _ = build(layout_director, "landscape", example_scene(1))
    body, *tips, label, caption = d.stage.submobjects
    assert len(tips) == 3
    centers = [t.get_center() for t in tips]
    for i in range(3):
        for j in range(i):
            assert np.linalg.norm(centers[i] - centers[j]) >= LABEL_CLEAR
    # b ends where a + b ends: the later label (a + b) moved next to its arrow's middle
    a_b = arrows(d.stage)[2]
    middle = (points(a_b).min(0) + points(a_b).max(0)) / 2
    assert np.linalg.norm(centers[2] - middle) < np.linalg.norm(centers[2] - a_b.tip.get_center())


def test_field_colors_span_primary_to_accent(layout_director):
    from manim import ManimColor

    d, _ = build(layout_director, "landscape", {"vectors3d": {"field": ROTATION}})
    colors = [a.tip.get_fill_color().to_rgb() for a in arrows(d.stage)]

    def has(color):
        return any(np.allclose(c, ManimColor(color).to_rgb(), atol=0.02) for c in colors)

    assert has(d.theme.primary) and has(d.theme.accent)


def test_labels_sit_at_the_tips_and_keep_facing_the_camera(layout_director):
    d, _ = build(layout_director, "landscape", {"vectors3d": LABELED})
    body, *tips = d.stage.submobjects
    assert len(tips) == 3 and d.scene.oriented == tips
    assert d.scene.fixed == []
    drawn = arrows(d.stage)
    for arrow, tip in zip(drawn, tips):  # nearer its own arrow's end than its start
        end, start = arrow.tip.get_center(), arrow.shaft.get_center()
        assert np.linalg.norm(tip.get_center() - end) < np.linalg.norm(tip.get_center() - start)


def test_arrow_counts_and_colors(layout_director):
    from manim import ManimColor

    def near(mob, color):
        return np.allclose(mob.get_fill_color().to_rgb(), ManimColor(color).to_rgb(), atol=0.02)

    d, _ = build(layout_director, "landscape", {"vectors3d": LABELED})
    drawn = arrows(d.stage)
    assert len(drawn) == 3
    theme = d.theme
    for arrow, color in zip(drawn, (theme.primary, theme.secondary, theme.accent)):
        assert all(near(face, color) for face in arrow.get_family() if face.has_points())
    d, _ = build(layout_director, "landscape",
                 {"vectors3d": {"vectors": [[1, 1, 1]], "field": ROTATION, "density": 3,
                                "range": [-1, 1], "color": "accent"}})
    assert len(arrows(d.stage)) == 1 + 24
    assert near(arrows(d.stage)[0].tip, theme.accent)


def test_arrows_are_light(layout_director):
    from manim import Cone, Line3D, VectorizedPoint

    def faces(mob):
        return [m for m in mob.submobjects if not isinstance(m, VectorizedPoint)]

    d, _ = build(layout_director, "landscape", {"vectors3d": {"vectors": [[1, 0, 0]],
                                                              "field": ROTATION}})
    for arrow in arrows(d.stage):
        assert isinstance(arrow.shaft, Line3D) and isinstance(arrow.tip, Cone)
        assert len(faces(arrow.tip)) <= 8 and len(faces(arrow.shaft)) <= 8


def test_field_arrows_are_normalized_and_colored_by_magnitude(layout_director):
    from manim import ManimColor

    from colabgram.three_d.vectors_handlers import FIELD_SHARE

    d, _ = build(layout_director, "landscape",
                 {"vectors3d": {"field": {"x": "1 + x", "y": "0", "z": "0"}, "range": [-1, 1],
                                "density": 3, "axes": False}})
    drawn = arrows(d.stage)
    assert len(drawn) == 18  # the x = -1 plane is zero: skipped
    lengths = [float(np.ptp(points(a)[:, 0])) for a in drawn]
    tails = sorted({round(float(points(a)[:, 0].min()), 9) for a in drawn})
    spacing = tails[1] - tails[0]
    assert max(lengths) == pytest.approx(FIELD_SHARE * spacing, rel=1e-6)
    assert min(lengths) == pytest.approx(max(lengths) / 2, rel=1e-6)  # magnitudes 1 and 2
    longest, shortest = drawn[int(np.argmax(lengths))], drawn[int(np.argmin(lengths))]
    assert np.allclose(longest.tip.get_fill_color().to_rgb(),
                       ManimColor(d.theme.accent).to_rgb(), atol=0.02)
    assert np.allclose(shortest.tip.get_fill_color().to_rgb(),
                       ManimColor(d.theme.primary).to_rgb(), atol=0.02)


def test_axes_sit_on_the_middle_tier_and_there_is_no_glow(layout_director, monkeypatch):
    from manim import ThreeDAxes

    from colabgram import style

    def no_halo(*_args, **_kwargs):
        raise AssertionError("3D vectors have no glow halo")

    monkeypatch.setattr(style, "halo", no_halo)
    d, _ = build(layout_director, "landscape", {"vectors3d": {"vectors": [[1, 2, 3]],
                                                              "field": ROTATION}})
    (axes,) = [m for m in d.stage.get_family() if isinstance(m, ThreeDAxes)]
    assert {m.z_index for m in axes.get_family()} == {-50}
    d, _ = build(layout_director, "landscape", {"vectors3d": {"vectors": [[1, 2, 3]],
                                                              "axes": False}})
    assert not [m for m in d.stage.get_family() if isinstance(m, ThreeDAxes)]


def test_vectors_grow_one_by_one_and_the_field_fades_in_together(layout_director):
    played = []
    d, _ = build(layout_director, "landscape",
                 {"vectors3d": {**LABELED, "field": ROTATION, "label": "F"}}, played=played)
    names = [[type(a).__name__ for a in anims] for anims in played]
    assert names == [["Create", "FadeIn"], ["GrowFromPoint", "FadeIn"],
                     ["GrowFromPoint", "FadeIn"], ["GrowFromPoint", "FadeIn"], ["FadeIn"]]
    grow, first = played[1][0], arrows(d.stage)[0]  # from its origin: the shaft's far end
    assert np.linalg.norm(grow.point - first.shaft.get_center()) < 0.6 * np.ptp(points(first), 0).max()
    assert (np.linalg.norm(grow.point - first.tip.get_center())
            > np.linalg.norm(first.shaft.get_center() - first.tip.get_center()))
    assert played[-1][0].mobject.submobjects == arrows(d.stage)[3:]


def test_vectors3d_example_script():
    from colabgram.script import load_script

    scenes = load_script(ROOT / "examples/vectors_demo.yaml")["scenes"]
    assert [s["type"] for s in scenes] == ["title", "vectors3d", "vectors3d"]
    a, b, a_b = scenes[1]["params"]["vectors"]
    assert [v["label"] for v in (a, b, a_b)] == [r"\vec{a}", r"\vec{b}", r"\vec{a}+\vec{b}"]
    assert b["from"] == a["to"] and b["to"] == a_b["to"]  # the triangle rule
    assert scenes[2]["params"]["field"] == ROTATION

