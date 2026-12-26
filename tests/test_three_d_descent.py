"""v0.8.2 T5: the `descent` primitive, gradient descent on a surface z = f(x, y) (S6, S3)."""

from __future__ import annotations

import re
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
DOC = ROOT / "docs/engines/three_d.md"
BOWL = "x**2 + 2*y**2"
RANGE = "must be [min, max] with min < max, within ±1e+06 and at least 1e-06 apart"


def norm(*scenes, **top):
    return normalize_script({**top, "scenes": list(scenes)})


def error(*scenes):
    with pytest.raises(ScriptError) as exc:
        norm(*scenes)
    return str(exc.value)


# -- contract ------------------------------------------------------------------------------
def test_descent_is_a_registered_3d_primitive():
    from colabgram.render import scene_class
    from colabgram.three_d import spec
    from colabgram.three_d.scene import ColabgramScene3D

    assert "descent" in PRIMITIVES and "descent" in spec.FAMILY
    assert [p.name for p in spec.PRIMITIVES][:2] == ["surface", "descent"]
    assert PRIMITIVES["descent"].primary == "fn"
    script = norm({"descent": BOWL, "camera": {"view": "top"}})
    assert scene_class(script) is ColabgramScene3D
    assert script["scenes"][0]["camera"] == {"view": "top"}


def test_descent_shorthand_and_defaults():
    scene = norm({"descent": BOWL})["scenes"][0]
    assert scene == {"type": "descent", "params": {
        "fn": BOWL, "start": None, "lr": 0.1, "steps": 20, "x_range": [-2.0, 2.0],
        "y_range": [-2.0, 2.0], "style": "wireframe", "label": None, "caption": None}}


def test_descent_round_trips_and_leaves_defaults_out():
    full = {"descent": {"fn": BOWL, "start": [1, 0.05], "lr": 1.2, "steps": 30,
                        "x_range": [-3, 3], "y_range": [-3, 3], "style": "solid",
                        "label": "\\theta \\leftarrow \\theta - \\eta \\nabla L",
                        "caption": "η demasiado grande"},
            "camera": {"orbit": False}}
    script = norm(full)
    text = dump_script(script)
    assert normalize_script(yaml.safe_load(text)) == script
    assert yaml.safe_load(text)["scenes"][0]["descent"]["start"] == [1.0, 0.05]
    short = yaml.safe_load(dump_script(norm({"descent": {"fn": BOWL, "lr": 0.1, "steps": 20}})))
    assert short["scenes"][0] == {"descent": {"fn": BOWL}}


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ({}, "missing required parameter 'fn'"),
        ({"fn": ""}, "parameter 'fn' must be a non-empty string"),
        ({"fn": 3}, "parameter 'fn' must be a non-empty string"),
        ({"fn": "x + z"}, "parameter 'fn' unsupported element 'z'; use x, y, numbers"),
        ({"fn": "1/x"}, "parameter 'fn' '1/x' is undefined at x=0, y=-2 inside range "
                        "x [-2, 2], y [-2, 2]"),
        ({"fn": BOWL, "start": [3, 0]}, "parameter 'start' [3, 0] must be inside "
                                        "x_range [-2, 2] and y_range [-2, 2]"),
        ({"fn": BOWL, "start": [0, -2.5]}, "parameter 'start' [0, -2.5] must be inside "
                                           "x_range [-2, 2] and y_range [-2, 2]"),
        ({"fn": BOWL, "start": [1]}, "parameter 'start' must be [x, y], two numbers"),
        ({"fn": BOWL, "start": "1,1"}, "parameter 'start' must be [x, y], two numbers"),
        ({"fn": BOWL, "start": [1, float("nan")]}, "parameter 'start' must be [x, y], two numbers"),
        ({"fn": BOWL, "start": [True, 1]}, "parameter 'start' must be [x, y], two numbers"),
        ({"fn": BOWL, "lr": 0}, "parameter 'lr' must be a number > 0"),
        ({"fn": BOWL, "lr": -0.1}, "parameter 'lr' must be a number > 0"),
        ({"fn": BOWL, "lr": "big"}, "parameter 'lr' must be a number > 0"),
        ({"fn": BOWL, "lr": float("inf")}, "parameter 'lr' must be a number > 0"),
        ({"fn": BOWL, "steps": 0}, "parameter 'steps' must be a whole number from 1 to 60"),
        ({"fn": BOWL, "steps": 61}, "parameter 'steps' must be a whole number from 1 to 60"),
        ({"fn": BOWL, "steps": 2.5}, "parameter 'steps' must be a whole number from 1 to 60"),
        ({"fn": BOWL, "steps": True}, "parameter 'steps' must be a whole number from 1 to 60"),
        ({"fn": BOWL, "x_range": [2, 1]}, f"parameter 'x_range' {RANGE}"),
        ({"fn": BOWL, "style": "dots"}, "parameter 'style' must be one of: solid, wireframe"),
        ({"fn": BOWL, "label": ""}, "parameter 'label' must be a non-empty string"),
        ({"fn": BOWL, "color": "red"}, "unknown parameter 'color'; valid: fn, start, lr, steps, "
                                       "x_range, y_range, style, label, caption"),
    ],
)
def test_descent_errors_name_the_scene_and_parameter(body, message):
    assert error({"title": "a"}, {"descent": body}).startswith(f"scene 2 (descent): {message}")


def test_descent_accepts_the_range_edges_and_numbers_for_start():
    assert norm({"descent": {"fn": BOWL, "start": [2, -2]}})["scenes"][0]["params"]["start"] == [2.0, -2.0]


def test_video_api_descent():
    v = Video()
    v.descent(BOWL, lr=1.2, start=[1, 0.05]).camera(orbit=False)
    v.descent(fn="x*x + y*y", steps=10, style="solid")
    scenes = v.to_dict()["scenes"]
    assert scenes[0] == {"descent": {"fn": BOWL, "start": [1.0, 0.05], "lr": 1.2},
                         "camera": {"orbit": False}}
    assert scenes[1] == {"descent": {"fn": "x*x + y*y", "steps": 10, "style": "solid"}}
    assert Video.from_dict(v.to_dict()).to_dict() == v.to_dict()
    with pytest.raises(ScriptError, match=r"^scene 3 \(descent\): parameter 'lr' must be a number > 0"):
        v.descent(BOWL, lr=0)
    assert len(v.to_dict()["scenes"]) == 2


# -- the path (pure, no manim) -------------------------------------------------------------
def run(fn=BOWL, x_range=(-2.0, 2.0), y_range=(-2.0, 2.0), start=None, lr=0.1, steps=20):
    from colabgram.three_d.spec import descent_run

    return descent_run(fn, list(x_range), list(y_range), start, lr, steps)


def test_default_start_is_the_far_corner_at_80_percent():
    from colabgram.three_d.spec import default_start

    assert default_start([-2.0, 2.0], [-2.0, 2.0]) == pytest.approx([1.6, 1.6])
    assert default_start([0.0, 10.0], [-1.0, 3.0]) == pytest.approx([9.0, 2.6])
    assert run()["points"][0] == pytest.approx((1.6, 1.6))


def test_first_steps_follow_the_gradient_exactly():
    path = run(start=[1.6, 1.6], lr=0.1, steps=3)
    points = np.array(path["points"])
    # grad = (2x, 4y): x <- 0.8 x, y <- 0.6 y
    assert points[:3] == pytest.approx(np.array([[1.6, 1.6], [1.28, 0.96], [1.024, 0.576]]), abs=1e-6)
    assert path["losses"][0] == pytest.approx(1.6 ** 2 + 2 * 1.6 ** 2, abs=0.01)
    assert path["losses"][1] == pytest.approx(1.28 ** 2 + 2 * 0.96 ** 2, abs=0.01)
    assert len(path["points"]) == len(path["losses"]) == 4 and path["diverged"] is False


def test_small_lr_converges_toward_the_minimum():
    path = run(lr=0.1, steps=20)
    assert path["diverged"] is False and len(path["points"]) == 21
    assert np.hypot(*path["points"][-1]) < 0.05
    assert path["losses"][-1] < 0.01
    assert all(b <= a for a, b in zip(path["losses"], path["losses"][1:]))


def test_growing_loss_for_three_steps_is_flagged_as_divergence():
    path = run(x_range=(-10, 10), y_range=(-10, 10), start=[0.5, 0.0], lr=1.2, steps=20)
    assert path["diverged"] is True
    assert np.array(path["points"])[:, 0] == pytest.approx([0.5, -0.7, 0.98, -1.372], abs=1e-6)
    assert all(b > a for a, b in zip(path["losses"], path["losses"][1:]))


def test_lr_too_big_on_the_example_diverges():
    path = run(x_range=(-3, 3), y_range=(-3, 3), start=[1, 0.05], lr=1.2)
    assert path["diverged"] is True and 2 <= len(path["points"]) < 21


def test_leaving_the_ranges_stops_the_run_there():
    path = run(start=[1.6, 1.6], lr=1.2)  # x -> 1.6 - 1.2 * 3.2 = -2.24, outside [-2, 2]
    assert path == {"points": [pytest.approx((1.6, 1.6))], "losses": [pytest.approx(7.68, abs=0.01)],
                    "diverged": True}


def test_path_comes_from_the_validated_grid(monkeypatch):
    from colabgram import safe_math
    from colabgram.three_d import spec

    calls = []
    real = safe_math.sample_grid

    def spy(source, x_range, y_range, n):
        calls.append(n)
        return real(source, x_range, y_range, n)

    monkeypatch.setattr(spec, "sample_grid", spy)
    run(steps=5)
    assert calls == [spec.PATH_GRID] and spec.PATH_GRID <= 60
    calls.clear()
    norm({"descent": BOWL})
    assert sorted(calls) == sorted([spec.GRID, spec.PATH_GRID])  # check validates both grids


def test_bilinear_and_gradient_on_the_grid():
    from colabgram.three_d.spec import bilinear, node_gradients

    xs, ys = [0.0, 1.0, 2.0], [0.0, 1.0, 2.0]
    zs = [[x + 10 * y for y in ys] for x in xs]
    assert bilinear(xs, ys, zs, 0.5, 1.5) == pytest.approx(15.5)
    gx, gy = node_gradients(xs, ys, zs)
    assert np.array(gx) == pytest.approx(np.ones((3, 3)))
    assert np.array(gy) == pytest.approx(10 * np.ones((3, 3)))


# -- handler (fakes, no render) ------------------------------------------------------------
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


def chip_texts(scene):
    """The step / loss / η chips on screen now (pinned in frame)."""
    from manim import Text

    fixed = {id(m) for m in scene.fixed}
    texts = []
    for mob in scene.mobjects:
        if id(mob) in fixed:
            texts += [t.original_text for t in mob.get_family() if isinstance(t, Text)
                      and t.original_text.split()[0] in ("step", "loss", "η")]
    return texts


def build(layout_director, fmt, body, phi=65.0, step_hold=None, **top):
    from manim import tempconfig

    from colabgram.handlers import HANDLERS
    from colabgram.render import frame_settings

    script = norm({"descent": body}, format=fmt, **top)
    snaps, plays, arrows = [], [], []
    with tempconfig(frame_settings(fmt, "draft")):
        d = layout_director(script)
        d.scene = Scene3D(phi)
        d.step_hold = step_hold
        jump = d.play

        def play(*anims, run_time=None):
            jump(*anims, run_time=run_time)
            plays.append(run_time)
            snaps.append(chip_texts(d.scene))
            arrows.append([m for m in d.scene.mobjects if type(m).__name__ == "Arrow"])

        d.play = play
        HANDLERS["descent"](d, **script["scenes"][0]["params"])
        snaps.append(chip_texts(d.scene))  # the chips it ends with
        area = (d.max_w, d.stage_center[1] + d.max_h / 2, d.stage_center[1] - d.max_h / 2)
    return SimpleNamespace(d=d, area=area, snaps=snaps, plays=plays, arrows=arrows,
                           script=script)


def test_handler_draws_ball_trail_and_live_chips(layout_director):
    from colabgram.three_d.handlers import STEP_TIME

    out = build(layout_director, "vertical", {"fn": BOWL, "steps": 12, "label": "L"})
    body, trail, ball, chips, *hud = out.d.stage.submobjects
    assert len(trail.submobjects) == 13  # steps + 1 positions
    assert ball in out.d.scene.oriented and all(dot in out.d.scene.oriented for dot in trail)
    assert chips in out.d.scene.fixed and all(m in out.d.scene.fixed for m in hud)
    steps = [next(t for t in snap if t.startswith("step")) for snap in out.snaps if snap]
    assert steps[0] == "step 0" and steps[-1] == "step 12"
    assert [f"step {k}" for k in range(13)] == list(dict.fromkeys(steps))
    path = run(steps=12)
    losses = [next(t for t in snap if t.startswith("loss")) for snap in out.snaps if snap]
    assert losses[0] == f"loss {path['losses'][0]:.3g}"
    assert f"loss {path['losses'][5]:.3g}" in losses
    final = chip_texts(out.d.scene)
    assert final == ["step 12", f"loss ≈ {path['losses'][-1]:.3g}", "η = 0.1"]  # converged
    assert out.plays.count(STEP_TIME) == 12 and STEP_TIME == 0.25
    # the ball ends on the last point of the path
    (axes,) = [m for m in body.get_family() if type(m).__name__ == "ThreeDAxes"]
    x, y = path["points"][-1]
    assert np.allclose(ball.get_center()[:2], axes.c2p(x, y, 0)[:2], atol=1e-6)


def test_step_hold_pauses_between_steps(layout_director):
    out = build(layout_director, "landscape", {"fn": BOWL, "steps": 5}, step_hold=0.5)
    assert out.d.scene.waits.count(0.5) == 5


def test_divergence_turns_chips_and_ball_red(layout_director):
    from manim import ManimColor, Text

    from colabgram.three_d.handlers import WARNING

    out = build(layout_director, "vertical",
                {"fn": BOWL, "x_range": [-3, 3], "y_range": [-3, 3], "start": [1, 0.05], "lr": 1.2})
    body, trail, ball, chips, *hud = out.d.stage.submobjects
    path = run(x_range=(-3, 3), y_range=(-3, 3), start=[1, 0.05], lr=1.2)
    assert len(trail.submobjects) == len(path["points"])
    red = ManimColor(WARNING).to_hex()
    assert all(chip[1].get_stroke_color().to_hex() == red for chip in chips)
    assert all(core.get_fill_color().to_hex() == red for core in ball)
    notes = [t for m in hud for t in m.get_family() if isinstance(t, Text)]
    assert "η too big" in [t.original_text for t in notes]
    assert chip_texts(out.d.scene)[1] == f"loss {path['losses'][-1]:.3g}"  # no ≈ when diverged


def test_gradient_arrow_points_uphill_and_fades_after_the_first_step(layout_director):
    from manim import Arrow

    from colabgram.three_d.handlers import WARNING

    from manim import ManimColor, Text

    from colabgram.three_d.handlers import STEP_TIME

    out = build(layout_director, "landscape", {"fn": BOWL, "steps": 3})
    shown = [i for i, found in enumerate(out.arrows) if found]
    assert shown and out.plays[shown[-1] + 1] == STEP_TIME  # gone with the first step
    (arrow,) = out.arrows[shown[0]]
    assert out.arrows[-1] == [] and not [m for m in out.d.stage.get_family() if isinstance(m, Arrow)]
    body = out.d.stage.submobjects[0]
    (axes,) = [m for m in body.get_family() if type(m).__name__ == "ThreeDAxes"]
    assert np.allclose(arrow.get_start()[:2], axes.c2p(1.6, 1.6, 0)[:2], atol=1e-6)
    ux, uy = (arrow.get_end() - arrow.get_start())[:2]
    assert ux > 0 and uy > 0 and uy > ux  # grad (3.2, 6.4): uphill
    assert arrow.get_color().to_hex() == ManimColor(WARNING).to_hex()
    labels = [t.original_text for t in out.d.scene.oriented if isinstance(t, Text)]
    assert "gradient (uphill)" in labels


def test_descent_reuses_the_surface_drawing(layout_director, monkeypatch):
    from colabgram.three_d import handlers

    calls = []
    real = handlers.surface_stage

    def spy(*args, **kwargs):
        calls.append(kwargs.get("style"))
        return real(*args, **kwargs)

    monkeypatch.setattr(handlers, "surface_stage", spy)
    build(layout_director, "square", {"fn": BOWL, "steps": 2})
    build(layout_director, "square", {"fn": BOWL, "steps": 2, "style": "solid"})
    assert calls == ["wireframe", "solid"]
    from manim import Surface

    out = build(layout_director, "square", {"fn": BOWL, "steps": 2})
    (mesh,) = [m for m in out.d.stage.get_family() if isinstance(m, Surface)]
    assert all(f.get_fill_opacity() == 0 for f in mesh.list_of_faces)  # wireframe default


def points(mob):
    return np.vstack([m.points for m in mob.get_family() if m.has_points()])


def project(pts, angles):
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


@pytest.mark.parametrize("fmt", ["landscape", "vertical", "square"])
@pytest.mark.parametrize("phi", [65, 0, 90])
def test_descent_fits_the_stage_during_the_orbit(layout_director, fmt, phi):
    from manim import tempconfig

    from colabgram.render import frame_settings
    from colabgram.three_d.handlers import HALO

    out = build(layout_director, fmt, {"fn": BOWL, "label": "L", "caption": "c",
                                       "x_range": [-3, 3], "y_range": [-3, 3],
                                       "start": [1, 0.05], "lr": 1.2}, phi=phi)
    max_w, top, bottom = out.area
    body, trail, ball, chips, *hud = out.d.stage.submobjects
    eps = 1e-6
    floor = max(m.get_top()[1] for m in [chips, *hud] if m.get_center()[1] < 0)
    ceiling = min(m.get_bottom()[1] for m in hud if m.get_center()[1] > 0)
    assert chips.get_bottom()[1] >= bottom - eps and chips.width <= max_w + eps
    assert all(m.get_top()[1] <= top + eps and m.get_bottom()[1] >= bottom - eps for m in hud)
    centers = np.array([dot.get_center() for dot in trail])
    angles = [(phi, theta) for theta in range(0, 360, 15)]
    with tempconfig(frame_settings(fmt, "draft")):
        screen = project(points(body), angles)
        balls = project(centers, angles)
    assert np.abs(screen[:, 0]).max() <= max_w / 2 + eps
    assert floor - eps <= screen[:, 1].min() and screen[:, 1].max() <= ceiling + eps
    assert np.abs(balls[:, 0]).max() + HALO <= max_w / 2 + eps
    assert floor - eps <= balls[:, 1].min() - HALO and balls[:, 1].max() + HALO <= ceiling + eps


# -- docs and example ----------------------------------------------------------------------
def test_three_d_doc_covers_descent():
    doc = DOC.read_text(encoding="utf-8")
    assert "### `descent` (primary: `fn`)" in doc
    for name in ("start", "lr", "steps", "η too big", "gradient (uphill)"):
        assert name in doc, name
    blocks = [b for b in re.findall(r"```yaml\n(.*?)```", doc, re.S) if "descent:" in b]
    assert blocks
    runs = []
    for block in blocks:
        for scene in normalize_script(yaml.safe_load(block))["scenes"]:
            if scene["type"] == "descent":
                p = scene["params"]
                runs.append(run(p["fn"], p["x_range"], p["y_range"], p["start"], p["lr"],
                                p["steps"])["diverged"])
    assert False in runs and True in runs  # a converging and a diverging run
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert '| `descent` | `- descent: "x**2 + 2*y**2"` |' in readme


def test_descent_example_script():
    from colabgram.script import load_script

    script = load_script(ROOT / "examples/descent_demo.yaml")
    assert script["format"] == "vertical"
    scenes = script["scenes"]
    assert [s["type"] for s in scenes] == ["title", "descent", "descent"]
    first, second = scenes[1]["params"], scenes[2]["params"]
    assert first["fn"] == second["fn"] == BOWL
    assert first["label"] == "\\theta \\leftarrow \\theta - \\eta \\nabla L"
    assert (first["lr"], second["lr"]) == (0.1, 1.2)
    assert run(first["fn"], first["x_range"], first["y_range"], first["start"], first["lr"],
               first["steps"])["diverged"] is False
    assert run(second["fn"], second["x_range"], second["y_range"], second["start"], second["lr"],
               second["steps"])["diverged"] is True
