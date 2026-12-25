"""colabgram.apparatus: optics, simple machines and circuits + Physics templates (v0.5.2 T6).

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
NAMES = ("apparatus_reflect", "apparatus_focus", "apparatus_machine", "apparatus_pipe", "apparatus_circuit")
TOPICS = {  # id -> (level, exact source slug)
    "light_reflection": ("primary", "physics_primary_light_reflection_light_reflection"),
    "simple_machines": ("middle", "physics_middle_simple_machines_simple_machines"),
    "ohms_law": ("high_school", "physics_high_school_ohms_law_ohm_s_law_v_ir"),
}
FORMATS = ["landscape", "vertical", "square"]


# -- registration ----------------------------------------------------------------------
def test_apparatus_primitives_are_registered_prefixed_and_listed():
    from colabgram.apparatus.spec import PRIMITIVES as OWN

    assert tuple(p.name for p in OWN) == NAMES
    assert set(NAMES) <= set(PRIMITIVES)
    result = runner.invoke(app, ["primitives"])
    assert result.exit_code == 0
    for name in NAMES:
        assert f"\n{name} " in "\n" + result.output


# -- shorthand and defaults --------------------------------------------------------------
@pytest.mark.parametrize(("raw", "params"), [
    ({"apparatus_reflect": 30}, {"angle": 30.0, "arcs": True, "normal": "normal", "caption": None}),
    ({"apparatus_reflect": None}, {"angle": 40.0, "arcs": True, "normal": "normal", "caption": None}),
    ({"apparatus_focus": 4}, {"rays": 4, "caption": None}),
    ({"apparatus_focus": None}, {"rays": 6, "caption": None}),
    ({"apparatus_machine": "lever"},
     {"kind": "lever", "load": 300.0, "advantage": 3.0, "lift": 0.5, "caption": None}),
    ({"apparatus_pipe": 2}, {"pressure": [2.0], "labels": ["V", "I", "R"], "caption": None}),
    ({"apparatus_pipe": None}, {"pressure": [1.0, 2.0, 3.0], "labels": ["V", "I", "R"], "caption": None}),
    ({"apparatus_circuit": [3, 6, 12]}, {"voltage": [3.0, 6.0, 12.0], "resistance": 4.0, "caption": None}),
    ({"apparatus_circuit": 9}, {"voltage": [9.0], "resistance": 4.0, "caption": None}),
])
def test_shorthand_and_defaults(raw, params):
    kind = next(iter(raw))
    assert normalize_scene(0, raw) == {"type": kind, "params": params}


def test_apparatus_accepts_bounds():
    assert normalize_scene(0, {"apparatus_reflect": 15})["params"]["angle"] == 15.0
    assert normalize_scene(0, {"apparatus_reflect": 75})["params"]["angle"] == 75.0
    assert normalize_scene(0, {"apparatus_focus": 2})["params"]["rays"] == 2
    assert normalize_scene(0, {"apparatus_focus": 8})["params"]["rays"] == 8
    low = {"kind": "lever", "load": 1, "advantage": 1, "lift": 0.1}
    high = {"kind": "lever", "load": 10000, "advantage": 5, "lift": 10}
    assert normalize_scene(0, {"apparatus_machine": low})["params"]["advantage"] == 1.0
    assert normalize_scene(0, {"apparatus_machine": high})["params"]["load"] == 10000.0
    assert normalize_scene(0, {"apparatus_machine": {"kind": "pulley", "advantage": 4}})["params"]["advantage"] == 4.0
    assert normalize_scene(0, {"apparatus_machine": {"kind": "pulley", "advantage": 1}})["params"]["advantage"] == 1.0
    assert normalize_scene(0, {"apparatus_machine": {"kind": "incline", "advantage": 1.1}})["params"]["advantage"] == 1.1
    assert normalize_scene(0, {"apparatus_pipe": [1, 5, 2.5, 4]})["params"]["pressure"] == [1.0, 5.0, 2.5, 4.0]
    assert normalize_scene(0, {"apparatus_pipe": {"labels": ["a" * 24, "b", "c"]}})["params"]["labels"][0] == "a" * 24
    circuit = normalize_scene(0, {"apparatus_circuit": {"voltage": [0.5, 240], "resistance": 1000}})["params"]
    assert circuit["voltage"] == [0.5, 240.0] and circuit["resistance"] == 1000.0
    assert normalize_scene(0, {"apparatus_circuit": {"voltage": 1, "resistance": 0.5}})["params"]["resistance"] == 0.5


@pytest.mark.parametrize("raw", [
    {"apparatus_reflect": {"angle": 25, "arcs": False, "normal": "normal", "caption": "Ángulos iguales"}},
    {"apparatus_focus": {"rays": 8, "caption": "Se juntan en el foco"}},
    {"apparatus_machine": {"kind": "pulley", "load": 200, "advantage": 2, "lift": 1}},
    {"apparatus_machine": {"kind": "incline", "advantage": 4}},
    {"apparatus_pipe": {"pressure": [1, 3], "labels": ["Bomba", "Caudal", "Estrechez"]}},
    {"apparatus_circuit": {"voltage": [3, 6, 12], "resistance": 3, "caption": "Más voltaje, más corriente"}},
])
def test_apparatus_scenes_round_trip(raw):
    script = normalize_script({"scenes": [raw]})
    assert normalize_script(serialize_script(script)) == script


# -- validation: exact messages naming the scene ------------------------------------------
ANGLE = "parameter 'angle' must be a number between 15 and 75"
RAYS = "parameter 'rays' must be an even whole number between 2 and 8"
PRESSURE = "parameter 'pressure' must be a level from 1 to 5 or a list of 1 to 4 of them"
LABELS = "parameter 'labels' must be 3 names (pump, flow, narrow section) of at most 24 characters"
VOLTAGE = "parameter 'voltage' must be a voltage between 0.5 and 240 or a list of 1 to 4 of them"
PULLEY = ("a pulley system's advantage is the number of rope strands holding the load: "
          "a whole number from 1 to 4")
INCLINE = "an inclined plane's advantage (its length over its height) must be above 1"


@pytest.mark.parametrize(("raw", "message"), [
    ({"apparatus_reflect": 14.9}, f"scene 1 (apparatus_reflect): {ANGLE}"),
    ({"apparatus_reflect": 75.1}, f"scene 1 (apparatus_reflect): {ANGLE}"),
    ({"apparatus_reflect": True}, f"scene 1 (apparatus_reflect): {ANGLE}"),
    ({"apparatus_reflect": "40"}, f"scene 1 (apparatus_reflect): {ANGLE}"),
    ({"apparatus_reflect": {"angle": 40, "arcs": "sí"}},
     "scene 1 (apparatus_reflect): parameter 'arcs' must be true or false"),
    ({"apparatus_reflect": {"normal": ""}}, "scene 1 (apparatus_reflect): parameter 'normal' must be a non-empty string"),
    ({"apparatus_focus": 3}, f"scene 1 (apparatus_focus): {RAYS}"),
    ({"apparatus_focus": 0}, f"scene 1 (apparatus_focus): {RAYS}"),
    ({"apparatus_focus": 10}, f"scene 1 (apparatus_focus): {RAYS}"),
    ({"apparatus_focus": 4.0}, f"scene 1 (apparatus_focus): {RAYS}"),
    ({"apparatus_focus": True}, f"scene 1 (apparatus_focus): {RAYS}"),
    ({"apparatus_machine": "wheel"},
     "scene 1 (apparatus_machine): parameter 'kind' must be one of: lever, pulley, incline"),
    ({"apparatus_machine": {}}, "scene 1 (apparatus_machine): missing required parameter 'kind'"),
    ({"apparatus_machine": {"kind": "lever", "load": 0.5}},
     "scene 1 (apparatus_machine): parameter 'load' must be a number between 1 and 10000"),
    ({"apparatus_machine": {"kind": "lever", "load": 10001}},
     "scene 1 (apparatus_machine): parameter 'load' must be a number between 1 and 10000"),
    ({"apparatus_machine": {"kind": "lever", "advantage": 0.9}},
     "scene 1 (apparatus_machine): parameter 'advantage' must be a number between 1 and 5"),
    ({"apparatus_machine": {"kind": "lever", "advantage": 5.5}},
     "scene 1 (apparatus_machine): parameter 'advantage' must be a number between 1 and 5"),
    ({"apparatus_machine": {"kind": "lever", "lift": 0.05}},
     "scene 1 (apparatus_machine): parameter 'lift' must be a number between 0.1 and 10"),
    ({"apparatus_machine": {"kind": "lever", "lift": 11}},
     "scene 1 (apparatus_machine): parameter 'lift' must be a number between 0.1 and 10"),
    ({"apparatus_machine": {"kind": "pulley", "advantage": 2.5}}, f"scene 1 (apparatus_machine): {PULLEY}"),
    ({"apparatus_machine": {"kind": "pulley", "advantage": 5}}, f"scene 1 (apparatus_machine): {PULLEY}"),
    ({"apparatus_machine": {"kind": "incline", "advantage": 1}}, f"scene 1 (apparatus_machine): {INCLINE}"),
    ({"apparatus_pipe": 0.5}, f"scene 1 (apparatus_pipe): {PRESSURE}"),
    ({"apparatus_pipe": 6}, f"scene 1 (apparatus_pipe): {PRESSURE}"),
    ({"apparatus_pipe": []}, f"scene 1 (apparatus_pipe): {PRESSURE}"),
    ({"apparatus_pipe": [1, 2, 3, 4, 5]}, f"scene 1 (apparatus_pipe): {PRESSURE}"),
    ({"apparatus_pipe": [1, True]}, f"scene 1 (apparatus_pipe): {PRESSURE}"),
    ({"apparatus_pipe": "alta"}, f"scene 1 (apparatus_pipe): {PRESSURE}"),
    ({"apparatus_pipe": {"labels": ["a", "b"]}}, f"scene 1 (apparatus_pipe): {LABELS}"),
    ({"apparatus_pipe": {"labels": ["a", "b", " "]}}, f"scene 1 (apparatus_pipe): {LABELS}"),
    ({"apparatus_pipe": {"labels": ["a" * 25, "b", "c"]}}, f"scene 1 (apparatus_pipe): {LABELS}"),
    ({"apparatus_pipe": {"labels": "V"}}, f"scene 1 (apparatus_pipe): {LABELS}"),
    ({"apparatus_circuit": 0.4}, f"scene 1 (apparatus_circuit): {VOLTAGE}"),
    ({"apparatus_circuit": 241}, f"scene 1 (apparatus_circuit): {VOLTAGE}"),
    ({"apparatus_circuit": [1, 2, 3, 4, 5]}, f"scene 1 (apparatus_circuit): {VOLTAGE}"),
    ({"apparatus_circuit": []}, f"scene 1 (apparatus_circuit): {VOLTAGE}"),
    ({"apparatus_circuit": "12 V"}, f"scene 1 (apparatus_circuit): {VOLTAGE}"),
    ({"apparatus_circuit": {}}, "scene 1 (apparatus_circuit): missing required parameter 'voltage'"),
    ({"apparatus_circuit": {"voltage": 6, "resistance": 0.4}},
     "scene 1 (apparatus_circuit): parameter 'resistance' must be a number between 0.5 and 1000"),
    ({"apparatus_circuit": {"voltage": 6, "resistance": 1001}},
     "scene 1 (apparatus_circuit): parameter 'resistance' must be a number between 0.5 and 1000"),
])
def test_invalid_parameters_name_the_scene(raw, message):
    with pytest.raises(ScriptError) as exc:
        normalize_scene(0, raw)
    assert str(exc.value) == message


def test_clg_check_reports_an_apparatus_error(tmp_path):
    path = tmp_path / "bad.yaml"
    path.write_text("scenes:\n  - apparatus_machine: { kind: incline, advantage: 1 }\n", encoding="utf-8")
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code != 0
    assert f"scene 1 (apparatus_machine): {INCLINE}" in result.output


# -- optics: values the renderer draws -----------------------------------------------------
def _angle(u, v):
    """Angle in degrees between two directions."""
    cos = (u[0] * v[0] + u[1] * v[1]) / (math.hypot(*u) * math.hypot(*v))
    return math.degrees(math.acos(max(-1.0, min(1.0, cos))))


def _seg_dist(p, a, b):
    """Distance from point p to segment ab."""
    ax, ay = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((p[0] - a[0]) * ax + (p[1] - a[1]) * ay) / (ax * ax + ay * ay)))
    return math.hypot(p[0] - a[0] - t * ax, p[1] - a[1] - t * ay)


@pytest.mark.parametrize("angle", [15, 30, 40, 62.5, 75])
def test_reflection_angle_equals_incidence(angle):
    from colabgram.apparatus.spec import RAY, reflect

    ray = reflect(angle)
    assert ray["hit"] == (0.0, 0.0)
    assert ray["incidence"] == ray["reflection"] == float(angle)
    start, end = ray["start"], ray["end"]
    normal = (0.0, 1.0)
    assert _angle(start, normal) == pytest.approx(angle)  # incoming side, measured from the normal
    assert _angle(end, normal) == pytest.approx(angle)
    assert start[0] < 0 < end[0] and start[1] > 0  # mirror images across the normal
    assert (start[0], start[1]) == pytest.approx((-end[0], end[1]))
    assert math.hypot(*start) == pytest.approx(RAY) and math.hypot(*end) == pytest.approx(RAY)
    assert all(type(c) is float for p in (start, end) for c in p)


@pytest.mark.parametrize("angle", [15, 20, 40, 75])
def test_angle_labels_sit_between_the_ray_and_the_normal_clear_of_both(angle):
    from colabgram.apparatus.spec import ARC_R, label_points, reflect

    half = 0.3
    ray = reflect(angle)
    left, right = label_points(angle, half)
    assert left[0] < 0 < right[0] and left[1] == pytest.approx(right[1])
    for point, line_end in ((left, ray["start"]), (right, ray["end"])):
        assert math.hypot(*point) > ARC_R  # beyond the arc
        assert _seg_dist(point, (0.0, 0.0), line_end) >= half  # clear of the ray
        assert abs(point[0]) >= half  # clear of the normal
        assert _angle(point, (0.0, 1.0)) == pytest.approx(angle / 2)  # on the arc's bisector


def test_reflection_line_reads_both_angles():
    from colabgram.apparatus.spec import reflect_line

    assert reflect_line(40) == "\\theta_i = \\theta_r = 40^\\circ"
    assert reflect_line(62.5) == "\\theta_i = \\theta_r = 62.5^\\circ"


@pytest.mark.parametrize("rays", [2, 4, 6, 8])
def test_parallel_rays_reflect_off_the_parabola_into_the_focus(rays):
    from colabgram.apparatus.spec import FOCAL, focus_rays, mirror_x

    paths = focus_rays(rays)
    assert len(paths) == rays
    heights = [p["start"][1] for p in paths]
    assert heights == sorted(heights, reverse=True) and 0.0 not in heights
    assert heights == pytest.approx([-h for h in reversed(heights)])  # symmetric, none on the axis
    for p in paths:
        (sx, sy), (hx, hy), (fx, fy) = p["start"], p["hit"], p["focus"]
        assert sy == hy and sx < hx  # parallel to the axis, travelling right
        assert hx == pytest.approx(mirror_x(hy))
        assert (fx, fy) == (-FOCAL, 0.0)
        normal = (-1.0, -hy / (2 * FOCAL))  # the mirror's normal at the hit, facing the rays
        assert normal[0] * (-hy / (2 * FOCAL)) + normal[1] * 1.0 == pytest.approx(0.0)  # ⟂ tangent (dx/dy, 1)
        back = (sx - hx, sy - hy)  # back along the arriving ray
        outgoing = (fx - hx, fy - hy)
        assert _angle(back, normal) == pytest.approx(_angle(outgoing, normal))  # equal angles
        assert _angle(back, normal) > 0
    assert focus_rays(rays) == paths  # deterministic


def test_focus_label_has_room_between_the_innermost_rays():
    from colabgram.apparatus.spec import FOCAL, focus_label_point, focus_rays

    for rays in (2, 4, 6, 8):
        x, y = focus_label_point()
        inner = min(abs(p["start"][1]) for p in focus_rays(rays))
        assert y == 0.0 and x < -FOCAL and inner >= 0.25


# -- simple machines -----------------------------------------------------------------------
@pytest.mark.parametrize(("load", "advantage", "lift"), [(300, 3, 0.5), (100, 3, 1.5), (1, 1, 0.1), (10000, 5, 10)])
def test_machines_trade_force_for_distance_with_the_same_work(load, advantage, lift):
    from colabgram.apparatus.spec import machine

    m = machine(load, advantage, lift)
    assert m["effort"] == pytest.approx(load / advantage)
    assert m["distance"] == pytest.approx(lift * advantage)
    assert m["effort"] * m["distance"] == pytest.approx(load * lift) == pytest.approx(m["work"])


def test_machine_lines_show_both_works_equal():
    from colabgram.apparatus.spec import machine_lines

    assert machine_lines(300, 3, 0.5) == [
        "P \\cdot h = 300\\ \\mathrm{N} \\times 0.5\\ \\mathrm{m} = 150\\ \\mathrm{J}",
        "F \\cdot d = 100\\ \\mathrm{N} \\times 1.5\\ \\mathrm{m} = 150\\ \\mathrm{J}",
    ]
    load_line, effort_line = machine_lines(100, 3, 1.5)
    assert effort_line == "F \\cdot d = 33.33\\ \\mathrm{N} \\times 4.5\\ \\mathrm{m} = 150\\ \\mathrm{J}"


@pytest.mark.parametrize("advantage", [1, 2, 3, 5])
def test_lever_arms_and_tilt(advantage):
    from colabgram.apparatus.spec import BEAM, PIVOT_H, lever

    g = lever(advantage)
    assert g["load_arm"] + g["effort_arm"] == pytest.approx(BEAM)
    assert g["effort_arm"] / g["load_arm"] == pytest.approx(advantage)
    assert g["drop"] / g["rise"] == pytest.approx(advantage)  # the long arm travels farther
    assert g["drop"] == pytest.approx(g["effort_arm"] * math.sin(math.radians(g["tilt"])))
    assert 0 < g["tilt"] <= 20 and g["drop"] < PIVOT_H  # the effort end never reaches the ground


@pytest.mark.parametrize("strands", [1, 2, 3, 4])
def test_pulley_pulls_rope_strands_times_the_lift(strands):
    from colabgram.apparatus.spec import pulley

    g = pulley(strands)
    assert g["pull"] == pytest.approx(strands * g["rise"])
    assert 0 < g["rise"] <= 0.8 and g["pull"] <= 2.4
    assert len(g["strands"]) == strands and g["free"] > max(g["strands"])
    assert g["hand"] - g["pull"] - g["arrow"] >= 0  # the hand and its arrow stay above the ground


@pytest.mark.parametrize("advantage", [1.1, 1.5, 3, 5])
def test_incline_length_over_height_is_the_advantage(advantage):
    from colabgram.apparatus.spec import incline

    g = incline(advantage)
    assert g["length"] / g["height"] == pytest.approx(advantage)
    assert g["height"] <= 3.0 and g["length"] <= 6.0
    assert math.hypot(g["base"], g["height"]) == pytest.approx(g["length"])
    assert math.degrees(math.asin(1 / advantage)) == pytest.approx(g["angle"])


# -- circuits ------------------------------------------------------------------------------
def test_loop_runs_clockwise_from_the_source():
    from colabgram.apparatus.spec import LOOP, loop_point

    w, h = LOOP
    assert loop_point(0.0) == pytest.approx((-w / 2, 0.0))
    assert loop_point(1.0) == pytest.approx(loop_point(0.0))
    assert loop_point(0.5) == pytest.approx((w / 2, 0.0))  # the load sits opposite the source
    x, y = loop_point(0.02)
    assert x == pytest.approx(-w / 2) and y > 0  # up out of the source
    x, y = loop_point(0.25)
    assert y == pytest.approx(h / 2) and x > -w / 2  # then right along the top
    for s in (0.1, 0.33, 0.6, 0.9):
        x, y = loop_point(s)
        assert abs(x) == pytest.approx(w / 2) or abs(y) == pytest.approx(h / 2)


def test_ohms_law_current_and_line():
    from colabgram.apparatus.spec import circuit_labels, current, ohm_line

    assert current(12, 4) == 3.0
    assert current(6, 4) == 1.5
    assert ohm_line(12, 4) == ("I = \\frac{V}{R} = \\frac{12\\ \\mathrm{V}}{4\\ \\Omega} = 3\\ \\mathrm{A}")
    assert ohm_line(1, 3) == ("I = \\frac{V}{R} = \\frac{1\\ \\mathrm{V}}{3\\ \\Omega} = 0.33\\ \\mathrm{A}")
    assert circuit_labels(12, 4) == {"battery": "V = 12\\ \\mathrm{V}", "resistor": "R = 4\\ \\Omega",
                                     "current": "I = 3\\ \\mathrm{A}"}


def test_flow_speed_follows_the_current():
    from colabgram.apparatus.spec import FLOW_MAX, flow_speeds

    assert flow_speeds([3, 6, 12]) == pytest.approx([FLOW_MAX / 4, FLOW_MAX / 2, FLOW_MAX])
    assert flow_speeds([5]) == pytest.approx([FLOW_MAX])
    assert flow_speeds([2, 1]) == pytest.approx([FLOW_MAX, FLOW_MAX / 2])


def test_every_math_line_parses_without_latex():
    from colabgram.apparatus import spec

    parser = MathTextParser("path")
    texes = [spec.reflect_line(40), *spec.machine_lines(300, 3, 0.5), spec.ohm_line(12, 4),
             *spec.circuit_labels(12, 4).values(), *spec.MATH_LABELS.values()]
    for tex in texes:
        parser.parse(f"${tex}$")


# -- handlers on the layout scene ----------------------------------------------------------
CASES = [
    ("apparatus_reflect", {"angle": 40, "caption": "El ángulo de reflexión es igual al de incidencia"}),
    ("apparatus_reflect", {"angle": 15}),
    ("apparatus_reflect", {"angle": 75, "arcs": False}),
    ("apparatus_focus", {"rays": 6, "caption": "Los rayos paralelos se juntan en el foco"}),
    ("apparatus_focus", {"rays": 2}),
    ("apparatus_focus", {"rays": 8}),
    ("apparatus_machine", {"kind": "lever", "caption": "Menos fuerza, más distancia"}),
    ("apparatus_machine", {"kind": "lever", "advantage": 5, "load": 10000, "lift": 10}),
    ("apparatus_machine", {"kind": "lever", "advantage": 1}),
    ("apparatus_machine", {"kind": "pulley", "advantage": 1, "caption": "Una polea fija cambia la dirección"}),
    ("apparatus_machine", {"kind": "pulley", "advantage": 2}),
    ("apparatus_machine", {"kind": "pulley", "advantage": 4, "load": 400, "lift": 1}),
    ("apparatus_machine", {"kind": "incline", "advantage": 1.1}),
    ("apparatus_machine", {"kind": "incline", "advantage": 3, "caption": "Una rampa larga pide menos fuerza"}),
    ("apparatus_machine", {"kind": "incline", "advantage": 5}),
    ("apparatus_pipe", {"pressure": [1, 3], "labels": ["Bomba: voltaje", "Caudal: corriente",
                                                       "Estrechez: resistencia"],
                        "caption": "Más presión, más caudal"}),
    ("apparatus_pipe", {"pressure": 5}),
    ("apparatus_circuit", {"voltage": [3, 6, 12], "resistance": 3, "caption": "Más voltaje, más corriente"}),
    ("apparatus_circuit", {"voltage": [0.5, 240], "resistance": 1000}),
    ("apparatus_circuit", {"voltage": 12}),
]


def _tag_equations(monkeypatch):
    """Remember each math label's build scale and height, to measure its size after the fit."""
    from colabgram.apparatus import handlers

    real = handlers.build_equation

    def tagged(tex, *args, **kwargs):
        eq, found = real(tex, *args, **kwargs)
        eq.tex, eq.built = tex, (kwargs.get("scale", 1.8), eq.height)
        return eq, found

    monkeypatch.setattr(handlers, "build_equation", tagged)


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
    return [m for m in mob.get_family() if getattr(m, "apparatus_label", False)]


def _role(mob, role):
    return [m for m in mob.get_family() if getattr(m, "apparatus_role", None) == role]


def _box(m):
    return (m.get_left()[0], m.get_bottom()[1], m.get_right()[0], m.get_top()[1])


IDS = [f"{k}-{i}" for i, (k, _) in enumerate(CASES)]


@pytest.mark.parametrize("fmt", FORMATS)
@pytest.mark.parametrize(("kind", "raw"), CASES, ids=IDS)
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


def _crosses(box, line, pad=0.0):
    """Does the straight segment ``line`` (a Line) pass through ``box``?"""
    (x0, y0, x1, y1) = box
    a, b = line.get_start(), line.get_end()
    for k in range(61):
        t = k / 60
        x, y = a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])
        if x0 - pad < x < x1 + pad and y0 - pad < y < y1 + pad:
            return True
    return False


@pytest.mark.parametrize(("kind", "raw"), CASES[:6], ids=IDS[:6])
def test_optics_labels_never_sit_on_a_ray_mirror_or_normal(kind, raw, layout_director):
    d, _ = _run(layout_director, "landscape", kind, raw)
    from manim import Line

    parts = _role(d.stage, "ray") + _role(d.stage, "normal") + _role(d.stage, "mirror")
    lines = [m for m in parts if isinstance(m, Line)]  # straight rays, the normal, a flat mirror
    assert lines
    for label in _labels(d.stage):
        for line in lines:
            assert not _crosses(_box(label), line), (getattr(label, "text", "math"), line.apparatus_role)


def _size(d, text):
    return 100 * text[0].height / d.text(text.text[0], 100).height


@pytest.mark.parametrize(("kind", "raw"), CASES, ids=IDS)
def test_texts_stay_readable_in_landscape(kind, raw, layout_director, monkeypatch):
    from manim import Text

    from colabgram.mathtext import build_equation

    _tag_equations(monkeypatch)
    d, _ = _run(layout_director, "landscape", kind, raw)
    caption = "".join(raw.get("caption", "").split())
    texts = [m for m in d.stage.get_family() if isinstance(m, Text)]
    assert any(t.text == caption for t in texts) == bool(caption)
    for text in texts:
        floor = 28 if caption and text.text == caption else 24
        assert _size(d, text) >= floor - 1e-6, (text.original_text, _size(d, text))
    one, _ = build_equation("0", "#ffffff", [], "#ffffff", scale=1.0)
    per_scale = 24 * one.height / d.text("0", 24).height
    for eq in [m for m in d.stage.get_family() if hasattr(m, "built")]:
        scale, height = eq.built
        assert per_scale * scale * eq.height / height >= 24 - 1e-6, eq.tex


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
    """Play like manim's renderer and record the parts drawn at alpha 0.5."""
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


@pytest.mark.parametrize(("kind", "raw"), CASES, ids=IDS)
def test_everything_left_drawn_belongs_to_the_stage(kind, raw, layout_director):
    seen = []
    d, _ = _run(layout_director, "landscape", kind, raw, play=partial(_probe, seen), scene_cls=StripScene)
    assert len(seen) > 2
    drawn = {id(p) for m in d.scene.mobjects for p in m.get_family() if p.has_points()} - d.backdrop_ids
    live = {id(p) for p in d.stage.get_family() if p.has_points()}
    assert drawn == live


def test_reflected_ray_mirrors_the_incoming_one_on_screen(layout_director):
    d, _ = _run(layout_director, "landscape", "apparatus_reflect", {"angle": 30})
    incoming, outgoing = _role(d.stage, "ray")
    a = incoming.get_end() - incoming.get_start()
    b = outgoing.get_end() - outgoing.get_start()
    assert a[1] < 0 < b[1] and a[0] > 0 and b[0] > 0  # down to the mirror, back up
    assert math.degrees(math.atan2(-a[1], a[0])) == pytest.approx(math.degrees(math.atan2(b[1], b[0])))
    assert len(_role(d.stage, "arc")) == 2


def test_focus_rays_meet_at_the_focus_on_screen(layout_director):
    d, _ = _run(layout_director, "landscape", "apparatus_focus", {"rays": 6})
    focus = _role(d.stage, "focus")[0].get_center()
    reflected = [r for r in _role(d.stage, "ray") if getattr(r, "reflected", False)]
    assert len(reflected) == 6
    for ray in reflected:
        assert ray.get_end()[:2] == pytest.approx(focus[:2], abs=1e-6)


@pytest.mark.parametrize(("kind", "advantage"), [("lever", 3), ("lever", 1), ("pulley", 2), ("pulley", 4),
                                                 ("incline", 3)])
def test_effort_travels_advantage_times_the_load_on_screen(kind, advantage, layout_director):
    d, _ = _run(layout_director, "landscape", "apparatus_machine", {"kind": kind, "advantage": advantage})
    load, = _role(d.stage, "load")
    effort, = _role(d.stage, "effort")
    rise = load.get_center()[1] - load.start[1]
    travel = effort.start[1] - effort.get_center()[1]  # the effort end goes down
    if kind == "incline":  # the block climbs the ramp: it travels d along the slope while it rises h
        travel = math.dist(load.get_center()[:2], load.start[:2])
    assert rise > 0
    assert travel / rise == pytest.approx(advantage, rel=1e-3)


def test_circuit_ends_on_the_last_voltage_and_its_current(layout_director, monkeypatch):
    _tag_equations(monkeypatch)
    d, _ = _run(layout_director, "landscape", "apparatus_circuit", {"voltage": [3, 6, 12], "resistance": 3})
    from colabgram.apparatus.spec import ohm_line

    texes = [m.tex for m in d.stage.get_family() if hasattr(m, "tex")]
    assert ohm_line(12, 3) in texes
    assert len(_role(d.stage, "charge")) >= 8


# -- templates -----------------------------------------------------------------------------
def test_physics_library_ships_the_three_apparatus_topics():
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
    assert any(scene["type"].startswith("apparatus_") for scene in script["scenes"])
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
    reflects = _scenes("light_reflection", "apparatus_reflect")
    assert any(p["arcs"] for p in reflects) and _scenes("light_reflection", "apparatus_focus")
    kinds = [s["type"] for s in get_topic("light_reflection").script["scenes"]]
    assert kinds.index("apparatus_reflect") < kinds.index("apparatus_focus")  # flat mirror first
    machines = [p["kind"] for p in _scenes("simple_machines", "apparatus_machine")]
    assert machines[:3] == ["lever", "pulley", "incline"]  # in the reference order
    pipes = _scenes("ohms_law", "apparatus_pipe")
    assert pipes and any(len(p["pressure"]) > 1 for p in pipes)
    circuits = _scenes("ohms_law", "apparatus_circuit")
    assert any(p["voltage"] == sorted(p["voltage"]) and len(p["voltage"]) > 1 for p in circuits)
    lines = _scenes("ohms_law", "axes")
    assert lines and all(c.startswith("x/") for p in lines for c in p["curves"])  # V-I lines
    kinds = [s["type"] for s in get_topic("ohms_law").script["scenes"]]
    assert kinds.index("apparatus_pipe") < kinds.index("apparatus_circuit") < kinds.index("axes")


@pytest.mark.parametrize("topic_id", TOPICS)
def test_template_apparatus_scenes_build_in_every_format(topic_id, layout_director):
    data = yaml.safe_load((ROOT / "src/colabgram/library/physics" / f"{topic_id}.yaml").read_text("utf-8"))
    scenes = [{k: v for k, v in s.items() if k != "say"} for s in data["scenes"]]
    scenes = [s for s in scenes if next(iter(s)).startswith("apparatus_")]
    assert scenes
    for fmt in FORMATS:
        for raw in scenes:
            kind = next(iter(raw))
            body = raw[kind] if isinstance(raw[kind], dict) else {PRIMITIVES[kind].primary: raw[kind]}
            d, (fw, fh) = _run(layout_director, fmt, kind, body, theme=data["theme"])
            assert -fw / 2 <= d.stage.get_left()[0] and d.stage.get_right()[0] <= fw / 2
            assert -fh / 2 <= d.stage.get_bottom()[1] and d.stage.get_top()[1] <= fh / 2


@pytest.mark.parametrize("topic_id", TOPICS)
def test_template_apparatus_texts_stay_readable_in_landscape(topic_id, layout_director):
    data = yaml.safe_load((ROOT / "src/colabgram/library/physics" / f"{topic_id}.yaml").read_text("utf-8"))
    from manim import Text

    for scene in data["scenes"]:
        kind = next(k for k in scene if k != "say")
        if not kind.startswith("apparatus_"):
            continue
        body = scene[kind] if isinstance(scene[kind], dict) else {PRIMITIVES[kind].primary: scene[kind]}
        d, _ = _run(layout_director, "landscape", kind, body, theme=data["theme"])
        caption = "".join((body.get("caption") or "").split())
        for text in [m for m in d.stage.get_family() if isinstance(m, Text)]:
            floor = 28 if caption and text.text == caption else 24
            assert _size(d, text) >= floor - 1e-6, (topic_id, text.original_text)


# -- docs ---------------------------------------------------------------------------------
def test_engine_doc_covers_primitives_params_templates_and_its_example_validates():
    import re

    doc = (ROOT / "docs/engines/apparatus.md").read_text(encoding="utf-8")
    for name in (*NAMES, *TOPICS):
        assert f"`{name}`" in doc, name
    for name in NAMES:
        for param in PRIMITIVES[name].param_map:
            assert f"| `{param}` |" in doc, (name, param)
    blocks = re.findall(r"```yaml\n(.*?)```", doc, re.S)
    assert blocks
    script = normalize_script(yaml.safe_load(blocks[0]))
    assert {s["type"] for s in script["scenes"]} >= set(NAMES)
