"""colabgram.motion: bodies moving over time with their vectors + Physics templates (v0.5.2 T1).

Fast, no video: spec values are plain Python; handlers run on the frameless layout scene, whose
``play`` jumps every animation to its end (a probe variant also looks at alpha 0.5).
"""

from __future__ import annotations

import math
from functools import partial
from pathlib import Path

import pytest
import yaml
from matplotlib.mathtext import MathTextParser
from typer.testing import CliRunner

from colabgram import ScriptError
from colabgram.cli import app
from colabgram.library import get_topic, topics
from colabgram.primitives import PRIMITIVES, normalize_scene
from colabgram.script import normalize_script, serialize_script

from conftest import LayoutScene

runner = CliRunner()
ROOT = Path(__file__).resolve().parents[1]
NAMES = ("motion_drop", "motion_track", "motion_path", "motion_collide", "motion_projectile", "motion_orbit")
TOPICS = {  # id -> (level, exact source slug)
    "gravity": ("primary", "physics_primary_gravity_gravity"),
    "newtons_first_law": ("middle", "physics_middle_newtons_first_law_newton_s_first_law_inertia"),
    "newtons_second_law": ("middle", "physics_middle_newtons_second_law_newton_s_second_law_f_ma"),
    "speed_vs_velocity": ("middle", "physics_middle_speed_vs_velocity_speed_vs_velocity"),
    "conservation_of_momentum": ("high_school",
                                 "physics_high_school_conservation_of_momentum_conservation_of_momentum"),
    "projectile_motion": ("high_school", "physics_high_school_projectile_motion_projectile_motion"),
    "circular_motion": ("high_school",
                        "physics_high_school_circular_motion_circular_motion_centripetal_force"),
}
FORMATS = ["landscape", "vertical", "square"]
LANE = {"mass": 1.0, "v0": 0.0, "force": 0.0, "friction": 0.0, "body": "block", "label": None}


# -- registration ----------------------------------------------------------------------
def test_motion_primitives_are_registered_prefixed_and_listed():
    from colabgram.motion.spec import PRIMITIVES as OWN

    assert tuple(p.name for p in OWN)[:6] == NAMES  # synced displays follow (test_motion_synced.py)
    assert set(NAMES) <= set(PRIMITIVES)
    result = runner.invoke(app, ["primitives"])
    assert result.exit_code == 0
    for name in NAMES:
        assert f"\n{name} " in "\n" + result.output


# -- shorthand and defaults --------------------------------------------------------------
@pytest.mark.parametrize(("raw", "params"), [
    ({"motion_drop": [1, 10]},
     {"masses": [1.0, 10.0], "labels": [], "height": 5.0, "g": 9.8, "trace": True, "timer": True,
      "caption": None}),
    ({"motion_drop": 2}, {"masses": [2.0], "labels": [], "height": 5.0, "g": 9.8, "trace": True,
                          "timer": True, "caption": None}),
    ({"motion_track": [{"v0": 3}]},
     {"lanes": [{**LANE, "v0": 3.0}], "seconds": 4.0, "g": 9.8, "vectors": True, "trace": True,
      "readout": True, "caption": None}),
    ({"motion_path": [{"shape": "circle"}]},
     {"paths": [{"shape": "circle", "distance": 400.0, "label": None}], "seconds": 60.0, "vectors": True,
      "readout": True, "caption": None}),
    ({"motion_collide": "elastic"},
     {"kind": "elastic", "masses": [1.0, 1.0], "velocities": [2.0, 0.0], "vectors": True, "readout": True,
      "caption": None}),
    ({"motion_projectile": 30},
     {"angle": 30.0, "speed": 20.0, "g": 9.8, "components": True, "trace": True, "equations": True,
      "caption": None}),
    ({"motion_projectile": {}},
     {"angle": 45.0, "speed": 20.0, "g": 9.8, "components": True, "trace": True, "equations": True,
      "caption": None}),
    ({"motion_orbit": 2},
     {"radius": 2.0, "speed": 3.0, "mass": 0.5, "turns": 1.5, "release": False, "vectors": True,
      "readout": True, "caption": None}),
])
def test_shorthand_and_defaults(raw, params):
    assert normalize_scene(0, raw) == {"type": next(iter(raw)), "params": params}


def test_motion_accepts_bounds():
    drop = normalize_scene(0, {"motion_drop": {"masses": [0.1, 1000, 5, 5], "labels": ["a" * 16, "b", "c", "d"],
                                               "height": 100, "g": 1}})["params"]
    assert drop["masses"] == [0.1, 1000.0, 5.0, 5.0] and drop["height"] == 100.0 and drop["g"] == 1.0
    lanes = [{"mass": 0.1, "v0": 50, "force": 1000, "friction": 1, "body": "car", "label": "x" * 20},
             {"mass": 1000, "body": "ball"}, {"v0": 1}]
    track = normalize_scene(0, {"motion_track": {"lanes": lanes, "seconds": 20, "g": 30}})["params"]
    assert track["lanes"][0] == {"mass": 0.1, "v0": 50.0, "force": 1000.0, "friction": 1.0, "body": "car",
                                 "label": "x" * 20}
    assert track["seconds"] == 20.0
    paths = [{"shape": "line", "distance": 10000, "label": "y" * 20}, {"shape": "circle", "distance": 1}]
    assert normalize_scene(0, {"motion_path": {"paths": paths, "seconds": 3600}})["params"]["paths"][1] == {
        "shape": "circle", "distance": 1.0, "label": None}
    hit = normalize_scene(0, {"motion_collide": {"kind": "inelastic", "masses": [0.1, 100],
                                                 "velocities": [20, -20]}})["params"]
    assert hit["velocities"] == [20.0, -20.0]
    for angle in (5, 85):
        assert normalize_scene(0, {"motion_projectile": {"angle": angle, "speed": 50}})["params"]["angle"] == angle
    orbit = normalize_scene(0, {"motion_orbit": {"radius": 10, "speed": 30, "mass": 100, "turns": 3}})
    assert orbit["params"]["turns"] == 3.0
    assert normalize_scene(0, {"motion_orbit": {"radius": 0.2, "speed": 0.1, "turns": 0.25}})


@pytest.mark.parametrize("raw", [
    {"motion_drop": {"masses": [1, 10], "labels": ["pluma", "piedra"], "height": 8, "caption": "A la vez"}},
    {"motion_track": {"lanes": [{"v0": 3, "friction": 0.2, "body": "ball", "label": "con fricción"},
                                {"v0": 3, "body": "ball"}], "seconds": 3, "trace": False}},
    {"motion_path": {"paths": [{"shape": "circle", "label": "A"}, {"shape": "line"}], "seconds": 80}},
    {"motion_collide": {"kind": "inelastic", "masses": [1, 3], "velocities": [4, -1], "vectors": False}},
    {"motion_projectile": {"angle": 60, "speed": 15, "g": 1.6, "components": False}},
    {"motion_orbit": {"radius": 1, "speed": 2, "release": True, "caption": "Sale por la tangente"}},
])
def test_motion_scenes_round_trip(raw):
    script = normalize_script({"scenes": [raw]})
    assert normalize_script(serialize_script(script)) == script


# -- validation: exact messages naming the scene -------------------------------------------
MASSES = "parameter 'masses' must be a number or a list of 1 to 4 numbers, each between 0.1 and 1000"
LANES = ("parameter 'lanes' must be a list of 1 to 3 lanes; each lane is a mapping with keys: "
         "mass, v0, force, friction, body, label")
PATHS = ("parameter 'paths' must be a list of 1 to 2 paths; each path is a mapping with keys: "
         "shape, distance, label")


@pytest.mark.parametrize(("raw", "message"), [
    ({"motion_drop": []}, f"scene 1 (motion_drop): {MASSES}"),
    ({"motion_drop": [1] * 5}, f"scene 1 (motion_drop): {MASSES}"),
    ({"motion_drop": 0.05}, f"scene 1 (motion_drop): {MASSES}"),
    ({"motion_drop": [1001]}, f"scene 1 (motion_drop): {MASSES}"),
    ({"motion_drop": [True]}, f"scene 1 (motion_drop): {MASSES}"),
    ({"motion_drop": ["1 kg"]}, f"scene 1 (motion_drop): {MASSES}"),
    ({"motion_drop": {"masses": [1], "labels": ["a" * 17]}},
     "scene 1 (motion_drop): parameter 'labels' must be a list of non-empty texts of at most 16 characters"),
    ({"motion_drop": {"masses": [1, 2], "labels": ["uno"]}},
     "scene 1 (motion_drop): 'labels' needs one text per mass: 2 masses, 1 labels"),
    ({"motion_drop": {"masses": 1, "height": 0.5}},
     "scene 1 (motion_drop): parameter 'height' must be a number between 1 and 100"),
    ({"motion_drop": {"masses": 1, "height": 101}},
     "scene 1 (motion_drop): parameter 'height' must be a number between 1 and 100"),
    ({"motion_drop": {"masses": 1, "g": 0.5}},
     "scene 1 (motion_drop): parameter 'g' must be a number between 1 and 30"),
    ({"motion_drop": {"masses": 1, "trace": "sí"}},
     "scene 1 (motion_drop): parameter 'trace' must be true or false"),
    ({"motion_track": []}, f"scene 1 (motion_track): {LANES}"),
    ({"motion_track": [{"v0": 1}] * 4}, f"scene 1 (motion_track): {LANES}"),
    ({"motion_track": [3]}, f"scene 1 (motion_track): {LANES}"),
    ({"motion_track": [{"speed": 1}]},
     "scene 1 (motion_track): parameter 'lanes' lane 1: unknown key 'speed'; valid: "
     "mass, v0, force, friction, body, label"),
    ({"motion_track": [{"v0": 1}, {"mass": 0}]},
     "scene 1 (motion_track): parameter 'lanes' lane 2: 'mass' must be a number between 0.1 and 1000"),
    ({"motion_track": [{"v0": -1}]},
     "scene 1 (motion_track): parameter 'lanes' lane 1: 'v0' must be a number between 0 and 50"),
    ({"motion_track": [{"force": 1001}]},
     "scene 1 (motion_track): parameter 'lanes' lane 1: 'force' must be a number between 0 and 1000"),
    ({"motion_track": [{"v0": 1, "friction": 1.5}]},
     "scene 1 (motion_track): parameter 'lanes' lane 1: 'friction' must be a number between 0 and 1"),
    ({"motion_track": [{"v0": 1, "body": "rocket"}]},
     "scene 1 (motion_track): parameter 'lanes' lane 1: 'body' must be one of: ball, block, car"),
    ({"motion_track": [{"v0": 1, "label": "x" * 21}]},
     "scene 1 (motion_track): parameter 'lanes' lane 1: 'label' must be a non-empty text of at most "
     "20 characters"),
    ({"motion_track": [{"mass": 10, "force": 10, "friction": 0.2}, {}]},
     "scene 1 (motion_track): no lane moves: give a lane 'v0' or a 'force' larger than its friction μ·m·g"),
    ({"motion_track": {"lanes": [{"v0": 1}], "seconds": 0.4}},
     "scene 1 (motion_track): parameter 'seconds' must be a number between 0.5 and 20"),
    ({"motion_path": []}, f"scene 1 (motion_path): {PATHS}"),
    ({"motion_path": [{}, {}, {}]}, f"scene 1 (motion_path): {PATHS}"),
    ({"motion_path": [{"shape": "square"}]},
     "scene 1 (motion_path): parameter 'paths' path 1: 'shape' must be one of: circle, line"),
    ({"motion_path": [{"shape": "line", "distance": 0.5}]},
     "scene 1 (motion_path): parameter 'paths' path 1: 'distance' must be a number between 1 and 10000"),
    ({"motion_path": [{"shape": "line", "laps": 2}]},
     "scene 1 (motion_path): parameter 'paths' path 1: unknown key 'laps'; valid: shape, distance, label"),
    ({"motion_path": {"paths": [{"shape": "line"}], "seconds": 0}},
     "scene 1 (motion_path): parameter 'seconds' must be a number between 1 and 3600"),
    ({"motion_collide": "sticky"},
     "scene 1 (motion_collide): parameter 'kind' must be one of: elastic, inelastic"),
    ({"motion_collide": {}}, "scene 1 (motion_collide): missing required parameter 'kind'"),
    ({"motion_collide": {"kind": "elastic", "masses": [1]}},
     "scene 1 (motion_collide): parameter 'masses' must be two numbers [m1, m2], each between 0.1 and 100"),
    ({"motion_collide": {"kind": "elastic", "masses": [1, 101]}},
     "scene 1 (motion_collide): parameter 'masses' must be two numbers [m1, m2], each between 0.1 and 100"),
    ({"motion_collide": {"kind": "elastic", "velocities": [21, 0]}},
     "scene 1 (motion_collide): parameter 'velocities' must be two numbers [v1, v2], each between -20 and 20"),
    ({"motion_collide": {"kind": "elastic", "velocities": [1, 1]}},
     "scene 1 (motion_collide): ball 1 must move faster than ball 2 to reach it: 'velocities' needs v1 > v2"),
    ({"motion_projectile": 4}, "scene 1 (motion_projectile): parameter 'angle' must be a number between 5 and 85"),
    ({"motion_projectile": 86}, "scene 1 (motion_projectile): parameter 'angle' must be a number between 5 and 85"),
    ({"motion_projectile": {"speed": 51}},
     "scene 1 (motion_projectile): parameter 'speed' must be a number between 1 and 50"),
    ({"motion_orbit": 0.1}, "scene 1 (motion_orbit): parameter 'radius' must be a number between 0.2 and 10"),
    ({"motion_orbit": {"speed": 31}},
     "scene 1 (motion_orbit): parameter 'speed' must be a number between 0.1 and 30"),
    ({"motion_orbit": {"mass": 0}},
     "scene 1 (motion_orbit): parameter 'mass' must be a number between 0.1 and 100"),
    ({"motion_orbit": {"turns": 3.5}},
     "scene 1 (motion_orbit): parameter 'turns' must be a number between 0.25 and 3"),
])
def test_invalid_parameters_name_the_scene(raw, message):
    with pytest.raises(ScriptError) as exc:
        normalize_scene(0, raw)
    assert str(exc.value) == message


def test_clg_check_reports_a_motion_error(tmp_path):
    path = tmp_path / "bad.yaml"
    path.write_text("scenes:\n  - title: Hola\n  - motion_projectile: 90\n", encoding="utf-8")
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code != 0
    assert "scene 2 (motion_projectile): parameter 'angle' must be a number between 5 and 85" in result.output


# -- deterministic values the renderer draws -------------------------------------------------
def test_numbers_are_short_and_plain():
    from colabgram.motion.spec import fmt

    assert [fmt(v) for v in (9.8, 1.9600000001, 2.0, -0.0001, 35.3532, 1000.0, -2.5)] == [
        "9.8", "1.96", "2", "0", "35.35", "1000", "-2.5"]


def test_play_seconds_and_strobe_times():
    from colabgram.motion.spec import play_seconds, strobe_times

    assert [play_seconds(t) for t in (1.01, 4.0, 60.0)] == [2.5, 4.0, 6.0]
    assert strobe_times(2.0, 5) == [0.0, 0.5, 1.0, 1.5, 2.0]


def test_drop_falls_together_whatever_the_mass():
    from colabgram.motion.spec import body_radius, drop_height, fall_time

    assert fall_time(5, 9.8) == pytest.approx(math.sqrt(10 / 9.8))
    assert drop_height(5, 9.8, 0.5) == pytest.approx(3.775)
    assert drop_height(5, 9.8, 2.0) == 0.0
    radii = [body_radius(m, [1, 10, 100]) for m in (1, 10, 100)]
    assert radii == sorted(radii) and radii[0] < radii[2]
    assert body_radius(3, [3, 3]) == body_radius(3, [3])
    assert all(0.22 <= r <= 0.5 for r in radii)


def _lane(**kw):
    return {**LANE, **{k: float(v) if k not in ("body", "label") else v for k, v in kw.items()}}


def test_track_lanes_follow_newtons_laws():
    from colabgram.motion.spec import lane_state

    rolling = _lane(v0=3, friction=0.2)  # a = -μg = -1.96 until it stops at 3/1.96 s
    s = lane_state(rolling, 9.8, 1.0)
    assert (s["x"], s["v"], s["a"], s["force"], s["friction"]) == pytest.approx((2.02, 1.04, -1.96, 0, -1.96))
    s = lane_state(rolling, 9.8, 3.0)
    assert (s["x"], s["v"], s["a"], s["friction"]) == pytest.approx((9 / 3.92, 0, 0, 0))
    free = lane_state(_lane(v0=2), 9.8, 4.0)
    assert (free["x"], free["v"], free["a"]) == pytest.approx((8, 2, 0))
    pushed = lane_state(_lane(mass=2, force=10), 9.8, 2.0)
    assert (pushed["x"], pushed["v"], pushed["a"], pushed["force"]) == pytest.approx((10, 10, 5, 10))
    held = lane_state(_lane(mass=10, force=10, friction=0.2), 9.8, 2.0)  # static friction balances F
    assert (held["x"], held["v"], held["friction"]) == pytest.approx((0, 0, -10))
    assert all(type(v) is float for v in s.values())


def test_track_readouts_and_extremes():
    from colabgram.motion.spec import lane_readout, track_extent

    assert lane_readout(_lane(mass=2, force=10), 9.8) == "a = \\frac{F}{m} = \\frac{10}{2} = 5\\ \\mathrm{m/s^2}"
    assert lane_readout(_lane(v0=3, friction=0.2), 9.8) == "a = -\\mu g = -0.2 \\cdot 9.8 = -1.96\\ \\mathrm{m/s^2}"
    assert lane_readout(_lane(v0=3), 9.8) == "F_{neta} = 0 \\Rightarrow v = 3\\ \\mathrm{m/s}"
    assert lane_readout(_lane(force=10, friction=0.1), 9.8) == (
        "a = \\frac{F - \\mu m g}{m} = \\frac{10 - 0.98}{1} = 9.02\\ \\mathrm{m/s^2}")
    assert lane_readout(_lane(mass=10, force=10, friction=0.2), 9.8) == (
        "F = 10\\ \\mathrm{N} \\leq \\mu m g = 19.6\\ \\mathrm{N} \\Rightarrow a = 0")
    ext = track_extent([_lane(v0=3, friction=0.2), _lane(v0=3)], 9.8, 4.0)
    assert ext == pytest.approx({"length": 12.0, "speed": 3.0, "force": 1.96})


def test_car_rider_lurches_forward_while_braking_and_settles():
    from colabgram.motion.spec import LEAN_MAX, rider_lean

    car = _lane(v0=10, friction=0.7, body="car")  # stops at 10/6.86 = 1.46 s
    assert rider_lean(car, 9.8, 0.0) == 0.0
    assert rider_lean(car, 9.8, 0.8) == pytest.approx(LEAN_MAX)  # leans forward (positive)
    assert rider_lean(car, 9.8, 5.0) == 0.0  # settled after the stop
    assert rider_lean(_lane(v0=10, body="car"), 9.8, 1.0) == 0.0  # no braking: no lurch


def test_paths_distance_and_displacement():
    from colabgram.motion.spec import path_lines, path_point, path_tangent

    r = 400 / (2 * math.pi)
    assert path_point("circle", 400, 100) == pytest.approx((r, r))
    assert path_point("circle", 400, 400) == pytest.approx((0, 0), abs=1e-9)
    assert path_point("line", 400, 100) == (100.0, 0.0)
    assert path_tangent("circle", 400, 0) == pytest.approx((1, 0))
    assert path_tangent("circle", 400, 100) == pytest.approx((0, 1))
    assert path_tangent("line", 400, 50) == (1.0, 0.0)
    assert path_lines("circle", 400, 60) == [
        "\\mathrm{rapidez} = \\frac{400\\ \\mathrm{m}}{60\\ \\mathrm{s}} = 6.67\\ \\mathrm{m/s}",
        "|\\vec{v}_{media}| = \\frac{0\\ \\mathrm{m}}{60\\ \\mathrm{s}} = 0\\ \\mathrm{m/s}",
    ]
    assert path_lines("line", 400, 80)[1] == (
        "|\\vec{v}_{media}| = \\frac{400\\ \\mathrm{m}}{80\\ \\mathrm{s}} = 5\\ \\mathrm{m/s}")


def test_collisions_conserve_momentum():
    from colabgram.motion.spec import collide, collision_positions, momentum_lines

    assert collide("elastic", [1, 1], [2, 0]) == pytest.approx((0, 2))
    assert collide("inelastic", [1, 1], [2, 0]) == pytest.approx((1, 1))
    assert collide("elastic", [1, 3], [4, 0]) == pytest.approx((-2, 2))
    for kind in ("elastic", "inelastic"):
        u1, u2 = collide(kind, [2, 5], [3, -1])
        assert 2 * u1 + 5 * u2 == pytest.approx(2 * 3 + 5 * -1)
    assert momentum_lines("elastic", [1, 1], [2, 0]) == [
        "p = m_1 v_1 + m_2 v_2 = 1 \\cdot 2 + 1 \\cdot 0 = 2\\ \\mathrm{kg\\,m/s}",
        "p' = m_1 v_1' + m_2 v_2' = 1 \\cdot 0 + 1 \\cdot 2 = 2\\ \\mathrm{kg\\,m/s}",
    ]
    assert momentum_lines("elastic", [1, 3], [4, 0])[1] == (
        "p' = m_1 v_1' + m_2 v_2' = 1 \\cdot (-2) + 3 \\cdot 2 = 4\\ \\mathrm{kg\\,m/s}")
    assert momentum_lines("inelastic", [1, 1], [2, 0])[1] == (
        "p' = (m_1 + m_2)\\,v' = 2 \\cdot 1 = 2\\ \\mathrm{kg\\,m/s}")
    from colabgram.motion.spec import COLLIDE_SECONDS, collision_contact

    radii, start = collision_contact("elastic", [1, 1], [2, 0])
    assert start == pytest.approx([-(radii[0] + radii[1] + 3.0), 0])
    x1, x2 = collision_positions("elastic", [1, 1], [2, 0], COLLIDE_SECONDS[0])
    assert x2 - x1 == pytest.approx(radii[0] + radii[1])  # touching at the contact time
    x1, x2 = collision_positions("inelastic", [1, 1], [2, 0], sum(COLLIDE_SECONDS))
    assert x2 - x1 == pytest.approx(radii[0] + radii[1])  # stuck together
    # nearly equal speeds: the balls start close instead of far away
    _, start = collision_contact("elastic", [1, 1], [20, 19.9])
    assert -start[0] < 1.2


def test_projectile_values_and_equations():
    from colabgram.motion.spec import projectile, projectile_lines, projectile_point, projectile_velocity

    p = projectile(20, 30, 9.8)
    assert (p["vx"], p["vy"], p["time"], p["range"], p["height"]) == pytest.approx(
        (17.3205, 10, 2.0408, 35.3479, 5.1020), abs=1e-3)
    assert projectile_point(20, 30, 9.8, p["time"]) == pytest.approx((p["range"], 0), abs=1e-9)
    assert projectile_velocity(20, 30, 9.8, p["time"] / 2) == pytest.approx((p["vx"], 0), abs=1e-9)
    assert projectile_lines(20, 30, 9.8) == [
        "x(t) = v_0 \\cos\\theta\\ t = 17.32\\,t",
        "y(t) = v_0 \\sin\\theta\\ t - \\frac{1}{2} g t^2 = 10\\,t - 4.9\\,t^2",
        "R = \\frac{v_0^2 \\sin 2\\theta}{g} = 35.35\\ \\mathrm{m}",
    ]


def test_orbit_values_and_tangential_release():
    from colabgram.motion.spec import orbit, orbit_lines, orbit_point, release_point

    o = orbit(0.5, 3, 1)
    assert (o["accel"], o["force"], o["period"]) == pytest.approx((9, 4.5, 2 * math.pi / 3))
    assert orbit_point(1, 3, 0) == pytest.approx((1, 0))
    assert orbit_point(1, 3, math.pi / 6) == pytest.approx((0, 1), abs=1e-9)
    # after one full turn the ball leaves along the tangent (straight up from (r, 0))
    assert release_point(1, 3, 1.0, 0.5) == pytest.approx((1, 1.5), abs=1e-9)
    assert orbit_lines(0.5, 3, 1) == [
        "a_c = \\frac{v^2}{r} = \\frac{3^2}{1} = 9\\ \\mathrm{m/s^2}",
        "F_c = m\\,a_c = 0.5 \\cdot 9 = 4.5\\ \\mathrm{N}",
    ]


def test_every_math_line_parses_without_latex():
    from colabgram.motion import spec

    parser = MathTextParser("path")
    lanes = [_lane(mass=2, force=10), _lane(v0=3, friction=0.2), _lane(v0=3), _lane(force=10, friction=0.1),
             _lane(mass=10, force=10, friction=0.2)]
    lines = [spec.lane_readout(lane, 9.8) for lane in lanes]
    lines += spec.path_lines("circle", 400, 60) + spec.path_lines("line", 400, 80)
    lines += spec.momentum_lines("elastic", [1, 3], [4, 0]) + spec.momentum_lines("inelastic", [1, 1], [2, 0])
    lines += spec.projectile_lines(20, 30, 9.8) + spec.orbit_lines(0.5, 3, 1)
    lines += list(spec.VECTOR_LABELS.values())
    for tex in lines:
        parser.parse(f"${tex}$")


# -- handlers on the layout scene ----------------------------------------------------------
CASES = [
    ("motion_drop", {"masses": [1, 10], "labels": ["pelota", "bola"], "caption": "Llegan a la vez"}),
    ("motion_drop", {"masses": [0.1, 1, 100, 1000], "height": 100, "g": 1.6}),
    ("motion_drop", {"masses": 2, "trace": False, "timer": False}),
    ("motion_track", {"lanes": [{"v0": 3, "friction": 0.2, "body": "ball", "label": "con fricción"},
                                {"v0": 3, "body": "ball", "label": "sin fricción"}],
                      "caption": "Sin fricción no se detiene"}),
    ("motion_track", {"lanes": [{"mass": 1, "force": 8, "label": "1 kg"}, {"mass": 2, "force": 8, "label": "2 kg"},
                                {"mass": 4, "force": 8, "label": "4 kg"}], "seconds": 2}),
    ("motion_track", {"lanes": [{"v0": 10, "friction": 0.7, "body": "car", "label": "frenada"}],
                      "seconds": 2.5, "caption": "El pasajero sigue hacia delante"}),
    ("motion_path", {"paths": [{"shape": "circle", "label": "Corredora A"},
                               {"shape": "line", "label": "Corredor B"}], "seconds": 80,
                     "caption": "Misma distancia, distinto desplazamiento"}),
    ("motion_path", {"paths": [{"shape": "line", "distance": 1}], "seconds": 1, "readout": False}),
    ("motion_collide", {"kind": "elastic", "caption": "La bola 1 se detiene"}),
    ("motion_collide", {"kind": "inelastic", "masses": [0.1, 100], "velocities": [20, -20]}),
    ("motion_collide", {"kind": "elastic", "masses": [1, 3], "velocities": [4, 0], "vectors": False}),
    ("motion_projectile", {"angle": 30, "caption": "Horizontal constante, vertical acelerado"}),
    ("motion_projectile", {"angle": 85, "speed": 50, "equations": False}),
    ("motion_projectile", {"angle": 5, "speed": 1, "components": False, "trace": False}),
    ("motion_orbit", {"radius": 1, "caption": "v tangente, F hacia el centro"}),
    ("motion_orbit", {"radius": 10, "speed": 0.1, "turns": 0.25, "release": True, "readout": False}),
    ("motion_orbit", {"release": True, "vectors": False}),
]


def _run(make, fmt, kind, raw, theme="aurora", play=None, scene_cls=None):
    from manim import config, tempconfig

    from colabgram.handlers import HANDLERS
    from colabgram.render import frame_settings

    script = normalize_script({"format": fmt, "theme": theme, "scenes": [{kind: raw}]})
    with tempconfig(frame_settings(fmt, "draft")):
        d = make(script)
        if play is not None:
            d.play = partial(play, d)
        d.backdrop_ids = {id(p) for m in d.scene.mobjects for p in m.get_family()}
        if scene_cls is not None:
            d.scene.__class__ = scene_cls
        HANDLERS[kind](d, **script["scenes"][0]["params"])
        frame = (config.frame_width, config.frame_height)
    return d, frame


def _labels(mob):
    """Texts and math labels the handler marked (vector names, readouts, captions)."""
    return [m for m in mob.get_family() if getattr(m, "motion_label", False)]


def _box(m):
    return (m.get_left()[0], m.get_bottom()[1], m.get_right()[0], m.get_top()[1])


@pytest.mark.parametrize("fmt", FORMATS)
@pytest.mark.parametrize(("kind", "raw"), CASES, ids=[f"{k}-{i}" for i, (k, _) in enumerate(CASES)])
def test_stage_fits_the_band_and_labels_never_overlap(kind, raw, fmt, layout_director):
    from colabgram.director import CARD_MARGIN

    d, (fw, fh) = _run(layout_director, fmt, kind, raw)
    stage = d.stage
    assert -fw / 2 <= stage.get_left()[0] and stage.get_right()[0] <= fw / 2
    assert -fh / 2 <= stage.get_bottom()[1] and stage.get_top()[1] <= fh / 2
    top = d.stage_center[1] + d.max_h / 2 + CARD_MARGIN + 1e-6
    bottom = d.stage_center[1] - d.max_h / 2 - CARD_MARGIN - 1e-6
    assert bottom <= stage.get_bottom()[1] and stage.get_top()[1] <= top
    labels = _labels(stage)
    assert labels
    boxes = [_box(m) for m in labels]
    for i, a in enumerate(boxes):
        for j, b in enumerate(boxes[i + 1:], start=i + 1):
            apart = a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1]
            assert apart, (getattr(labels[i], "text", "math"), getattr(labels[j], "text", "math"))


def _size(d, text):
    return 100 * text[0].height / d.text(text.text[0], 100).height


@pytest.mark.parametrize(("kind", "raw"), CASES, ids=[f"{k}-{i}" for i, (k, _) in enumerate(CASES)])
def test_texts_stay_readable_in_landscape(kind, raw, layout_director):
    from manim import Text

    d, _ = _run(layout_director, "landscape", kind, raw)
    caption = "".join(raw.get("caption", "").split())
    texts = [m for m in d.stage.get_family() if isinstance(m, Text)]
    assert any(t.text == caption for t in texts) == bool(caption)
    for text in texts:
        floor = 28 if caption and text.text == caption else 24
        assert _size(d, text) >= floor - 1e-6, (text.original_text, _size(d, text))


@pytest.mark.parametrize("theme", ["aurora", "cyber", "synth", "ink", "neon", "candy"])
def test_every_primitive_builds_in_every_theme_with_theme_colors(theme, layout_director):
    from colabgram.themes import get_theme

    colors = {c.lower() for c in vars(get_theme(theme)).values() if isinstance(c, str) and c.startswith("#")}
    for kind, raw in CASES[::2]:
        d, _ = _run(layout_director, "square", kind, raw, theme=theme)
        for part in d.stage.get_family():
            if part.has_points() and part.get_stroke_width() > 0 and part.get_stroke_opacity() > 0:
                assert part.get_stroke_color().to_hex().lower() in colors | {"#ffffff"}, (kind, part)


class StripScene(LayoutScene):
    """As manim's Scene.remove: a removed part also leaves the groups holding it."""

    def remove(self, *mobs):
        def strip(group):
            kept = []
            for m in group:
                if m in mobs:
                    continue
                if any(r in m.get_family() for r in mobs):
                    kept.extend(strip(m.submobjects))
                else:
                    kept.append(m)
            return kept

        self.mobjects = strip(self.mobjects)


def _probe(record, d, *anims, run_time=None):
    """Play like manim's renderer: the family captured at begin() is drawn for the whole play;
    record the parts drawn at alpha 0.5 that the handler had already taken off the scene."""
    from manim.animation.animation import prepare_animation
    from manim.utils.family import extract_mobject_family_members

    prepared = [prepare_animation(a) for a in anims]
    for anim in prepared:
        anim._setup_scene(d.scene)
        anim.begin()
        if anim.mobject not in d.scene.get_mobject_family_members():
            d.scene.add(anim.mobject)
    moving = extract_mobject_family_members(d.scene.mobjects)
    for anim in prepared:
        anim.interpolate(0.5)
    record.append(moving)
    for anim in prepared:
        anim.interpolate(1.0)
        anim.finish()
        anim.clean_up_from_scene(d.scene)


@pytest.mark.parametrize(("kind", "raw"), CASES, ids=[f"{k}-{i}" for i, (k, _) in enumerate(CASES)])
def test_everything_left_drawn_belongs_to_the_stage(kind, raw, layout_director):
    """Nothing the handler drew stays on the scene outside ``d.stage`` (the stage exit would
    leave it behind), and the stage holds nothing that is off the scene."""
    seen = []
    d, _ = _run(layout_director, "landscape", kind, raw, play=partial(_probe, seen), scene_cls=StripScene)
    assert len(seen) > 2
    backdrop = d.backdrop_ids
    drawn = {id(p) for m in d.scene.mobjects for p in m.get_family() if p.has_points()} - backdrop
    live = {id(p) for p in d.stage.get_family() if p.has_points()}
    assert drawn == live


def test_track_bodies_end_where_the_spec_puts_them(layout_director):
    """Final body spacing matches x(t): the frictionless ball is 12/2.3 times as far as the braked one."""
    from colabgram.motion.spec import lane_state

    raw = CASES[3][1]
    d, _ = _run(layout_director, "landscape", "motion_track", raw)
    bodies = [m for m in d.stage.get_family() if getattr(m, "motion_role", None) == "body"]
    starts = [m.motion_start for m in bodies]
    lanes = normalize_scene(0, {"motion_track": raw})["params"]["lanes"]
    run = [b.get_center()[0] - s[0] for b, s in zip(bodies, starts)]
    want = [lane_state(lane, 9.8, 4.0)["x"] for lane in lanes]
    assert run[1] / run[0] == pytest.approx(want[1] / want[0], rel=1e-3)


@pytest.mark.parametrize("fmt", FORMATS)
def test_braking_car_and_its_passenger_are_big_in_their_lane(fmt, layout_director):
    """The car is a quarter of its lane's length or more and its passenger a third of its height,
    so the forward lurch (inertia) reads in every format."""
    d, (_, fh) = _run(layout_director, fmt, "motion_track", CASES[5][1])
    roles = {r: [m for m in d.stage.get_family() if getattr(m, "motion_role", None) == r]
             for r in ("body", "track", "rider")}
    (car,), (track,), (rider,) = roles["body"], roles["track"], roles["rider"]
    assert car.width >= 0.25 * track.width, (car.width, track.width)
    assert rider.height >= 0.33 * car.height, (rider.height, car.height)
    if fmt == "landscape":
        assert car.height >= 0.15 * fh, (car.height, fh)


def test_orbit_release_leaves_no_string_or_force(layout_director):
    d, _ = _run(layout_director, "landscape", "motion_orbit", {"radius": 1, "release": True})
    roles = {getattr(m, "motion_role", None) for m in d.stage.get_family() if m.has_points()}
    assert "string" not in roles and "force" not in roles and "velocity" in roles


# -- templates -----------------------------------------------------------------------------
def test_physics_library_ships_the_seven_motion_topics():
    assert set(TOPICS) <= set(topics(category="physics"))


@pytest.mark.parametrize("topic_id", TOPICS)
def test_template_metadata_voice_theme_and_math(topic_id, tmp_path):
    topic = get_topic(topic_id)
    level, source = TOPICS[topic_id]
    assert (topic.category, topic.level, topic.source) == ("physics", level, source)
    script = topic.script
    assert script["theme"] in ("aurora", "cyber")
    assert script["voice"]["engine"] == "edge" and script["voice"]["voice"] == "es-MX-JorgeNeural"
    assert script["music"]
    assert all(scene.get("say") for scene in script["scenes"])
    assert any(scene["type"].startswith("motion_") for scene in script["scenes"])
    parser = MathTextParser("path")
    for scene in script["scenes"]:
        if scene["type"] == "equation":
            parser.parse(f"${scene['params']['tex']}$")
    path = tmp_path / f"{topic_id}.yaml"
    assert runner.invoke(app, ["library", "new", topic_id, str(path)]).exit_code == 0
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 0, result.output


def test_templates_alternate_aurora_and_cyber():
    themes = [get_topic(t).script["theme"] for t in TOPICS]
    assert all(a != b for a, b in zip(themes, themes[1:])), themes


def _scenes(topic_id, kind):
    return [s["params"] for s in get_topic(topic_id).script["scenes"] if s["type"] == kind]


def test_templates_show_the_reference_worked_examples():
    drops = _scenes("gravity", "motion_drop")
    assert any(len(set(p["masses"])) > 1 for p in drops)  # heavier and lighter, same timing
    first = [lane for p in _scenes("newtons_first_law", "motion_track") for lane in p["lanes"]]
    assert any(lane["friction"] > 0 and lane["v0"] > 0 for lane in first)
    assert any(lane["friction"] == 0 and lane["v0"] > 0 and lane["force"] == 0 for lane in first)
    assert any(lane["body"] == "car" for lane in first)
    says = " ".join(s["say"] for s in get_topic("newtons_first_law").script["scenes"]).lower()
    assert "fuerza neta" in says
    second = _scenes("newtons_second_law", "motion_track")
    three = next(p["lanes"] for p in second if len(p["lanes"]) == 3)
    assert len({lane["force"] for lane in three}) == 1 and len({lane["mass"] for lane in three}) == 3
    assert all(lane["friction"] == 0 for lane in three)
    paths = _scenes("speed_vs_velocity", "motion_path")
    assert any({q["shape"] for q in p["paths"]} == {"circle", "line"} for p in paths)
    kinds = [p["kind"] for p in _scenes("conservation_of_momentum", "motion_collide")]
    assert {"elastic", "inelastic"} <= set(kinds)
    assert any(p["kind"] == "elastic" and p["masses"][0] == p["masses"][1] and p["velocities"][1] == 0
               for p in _scenes("conservation_of_momentum", "motion_collide"))
    shots = _scenes("projectile_motion", "motion_projectile")
    assert any(p["components"] and p["equations"] for p in shots)
    orbits = _scenes("circular_motion", "motion_orbit")
    assert any(p["release"] for p in orbits) and any(p["vectors"] for p in orbits)


@pytest.mark.parametrize("topic_id", TOPICS)
def test_template_motion_scenes_build_in_every_format(topic_id, layout_director):
    data = yaml.safe_load((ROOT / "src/colabgram/library/physics" / f"{topic_id}.yaml").read_text("utf-8"))
    scenes = [{k: v for k, v in s.items() if k != "say"} for s in data["scenes"]]
    scenes = [s for s in scenes if next(iter(s)).startswith("motion_")]
    assert scenes
    for fmt in FORMATS:
        for raw in scenes:
            kind = next(iter(raw))
            d, (fw, fh) = _run(layout_director, fmt, kind, raw[kind], theme=data["theme"])
            assert -fw / 2 <= d.stage.get_left()[0] and d.stage.get_right()[0] <= fw / 2
            assert -fh / 2 <= d.stage.get_bottom()[1] and d.stage.get_top()[1] <= fh / 2


# -- docs ---------------------------------------------------------------------------------
def test_engine_doc_covers_primitives_params_templates_and_its_example_validates():
    import re

    doc = (ROOT / "docs/engines/motion.md").read_text(encoding="utf-8")
    for name in (*NAMES, *TOPICS):
        assert f"`{name}`" in doc, name
    for name in NAMES:
        for param in PRIMITIVES[name].param_map:
            assert f"| `{param}` |" in doc, (name, param)
    blocks = re.findall(r"```yaml\n(.*?)```", doc, re.S)
    assert blocks
    script = normalize_script(yaml.safe_load(blocks[0]))
    assert {s["type"] for s in script["scenes"]} >= set(NAMES)
