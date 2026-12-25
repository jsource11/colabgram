"""colabgram.motion synced displays + Physics templates (v0.5.2 T2).

A ball on a ramp with energy bars, a mass-spring with x(t), v(t) and phase panels, and special
relativity's clocks and rulers. Fast, no video: spec values are plain Python; handlers run on
the frameless layout scene (helpers shared with tests/test_motion.py).
"""

from __future__ import annotations

import math
from functools import partial
from pathlib import Path

import numpy as np
import pytest
import yaml
from matplotlib.mathtext import MathTextParser
from typer.testing import CliRunner

from colabgram import ScriptError
from colabgram.cli import app
from colabgram.library import get_topic, topics
from colabgram.primitives import PRIMITIVES, normalize_scene
from colabgram.script import normalize_script, serialize_script

from test_motion import FORMATS, StripScene, _box, _labels, _probe, _run, _size

runner = CliRunner()
ROOT = Path(__file__).resolve().parents[1]
NAMES = ("motion_ramp", "motion_spring", "motion_relativity")
TOPICS = {  # id -> (level, exact source slug)
    "work_and_energy": ("high_school", "physics_high_school_work_and_energy_work_energy_potential_kinetic"),
    "simple_harmonic_oscillator": ("university",
                                   "physics_university_simple_harmonic_oscillator_simple_harmonic_oscillator"),
    "special_relativity": ("university", "physics_university_special_relativity_special_relativity"),
}


# -- registration ----------------------------------------------------------------------
def test_synced_primitives_follow_the_six_motion_primitives_in_order():
    from colabgram.motion.spec import PRIMITIVES as OWN

    assert tuple(p.name for p in OWN)[6:] == NAMES
    assert set(NAMES) <= set(PRIMITIVES)
    result = runner.invoke(app, ["primitives"])
    assert result.exit_code == 0
    for name in NAMES:
        assert f"\n{name} " in "\n" + result.output


# -- shorthand and defaults --------------------------------------------------------------
@pytest.mark.parametrize(("raw", "params"), [
    ({"motion_ramp": 5},
     {"height": 5.0, "angle": 30.0, "mass": 2.0, "g": 9.8, "readout": True, "caption": None}),
    ({"motion_ramp": {}},
     {"height": 5.0, "angle": 30.0, "mass": 2.0, "g": 9.8, "readout": True, "caption": None}),
    ({"motion_spring": 1},
     {"mass": 1.0, "k": 4.0, "amplitude": 0.5, "periods": 2.0, "readout": True, "caption": None}),
    ({"motion_spring": {}},
     {"mass": 1.0, "k": 4.0, "amplitude": 0.5, "periods": 2.0, "readout": True, "caption": None}),
    ({"motion_relativity": 0.6},
     {"speed": 0.6, "effect": "both", "seconds": 12.0, "readout": True, "caption": None}),
    ({"motion_relativity": {}},
     {"speed": 0.8, "effect": "both", "seconds": 12.0, "readout": True, "caption": None}),
])
def test_shorthand_and_defaults(raw, params):
    assert normalize_scene(0, raw) == {"type": next(iter(raw)), "params": params}


def test_synced_primitives_accept_bounds():
    for h, angle, m, g in ((0.5, 10, 0.1, 1), (50, 60, 100, 30)):
        p = normalize_scene(0, {"motion_ramp": {"height": h, "angle": angle, "mass": m, "g": g}})["params"]
        assert (p["height"], p["angle"], p["mass"], p["g"]) == (h, angle, m, g)
    for m, k, a, n in ((0.1, 0.1, 0.05, 0.5), (10, 100, 2, 4)):
        p = normalize_scene(0, {"motion_spring": {"mass": m, "k": k, "amplitude": a, "periods": n}})["params"]
        assert (p["mass"], p["k"], p["amplitude"], p["periods"]) == (m, k, a, n)
    for v, s, effect in ((0.1, 1, "time"), (0.99, 60, "length")):
        p = normalize_scene(0, {"motion_relativity": {"speed": v, "seconds": s, "effect": effect}})["params"]
        assert (p["speed"], p["seconds"], p["effect"]) == (v, s, effect)


@pytest.mark.parametrize("raw", [
    {"motion_ramp": {"height": 8, "angle": 20, "mass": 1, "readout": False, "caption": "Se conserva"}},
    {"motion_spring": {"mass": 4, "k": 1, "amplitude": 1, "periods": 1.5, "caption": "Elipse"}},
    {"motion_relativity": {"speed": 0.99, "effect": "time", "seconds": 30, "readout": False}},
])
def test_synced_scenes_round_trip(raw):
    script = normalize_script({"scenes": [raw]})
    assert normalize_script(serialize_script(script)) == script


# -- validation: exact messages naming the scene -------------------------------------------
@pytest.mark.parametrize(("raw", "message"), [
    ({"motion_ramp": 0.4}, "scene 1 (motion_ramp): parameter 'height' must be a number between 0.5 and 50"),
    ({"motion_ramp": 51}, "scene 1 (motion_ramp): parameter 'height' must be a number between 0.5 and 50"),
    ({"motion_ramp": "5 m"}, "scene 1 (motion_ramp): parameter 'height' must be a number between 0.5 and 50"),
    ({"motion_ramp": {"angle": 9}}, "scene 1 (motion_ramp): parameter 'angle' must be a number between 10 and 60"),
    ({"motion_ramp": {"angle": 61}},
     "scene 1 (motion_ramp): parameter 'angle' must be a number between 10 and 60"),
    ({"motion_ramp": {"mass": 0}}, "scene 1 (motion_ramp): parameter 'mass' must be a number between 0.1 and 100"),
    ({"motion_ramp": {"mass": 101}},
     "scene 1 (motion_ramp): parameter 'mass' must be a number between 0.1 and 100"),
    ({"motion_ramp": {"g": 31}}, "scene 1 (motion_ramp): parameter 'g' must be a number between 1 and 30"),
    ({"motion_ramp": {"readout": "sí"}}, "scene 1 (motion_ramp): parameter 'readout' must be true or false"),
    ({"motion_spring": 0.05}, "scene 1 (motion_spring): parameter 'mass' must be a number between 0.1 and 10"),
    ({"motion_spring": 11}, "scene 1 (motion_spring): parameter 'mass' must be a number between 0.1 and 10"),
    ({"motion_spring": {"k": 0}}, "scene 1 (motion_spring): parameter 'k' must be a number between 0.1 and 100"),
    ({"motion_spring": {"k": 101}},
     "scene 1 (motion_spring): parameter 'k' must be a number between 0.1 and 100"),
    ({"motion_spring": {"amplitude": 0.04}},
     "scene 1 (motion_spring): parameter 'amplitude' must be a number between 0.05 and 2"),
    ({"motion_spring": {"amplitude": 2.1}},
     "scene 1 (motion_spring): parameter 'amplitude' must be a number between 0.05 and 2"),
    ({"motion_spring": {"periods": 0.4}},
     "scene 1 (motion_spring): parameter 'periods' must be a number between 0.5 and 4"),
    ({"motion_spring": {"periods": 5}},
     "scene 1 (motion_spring): parameter 'periods' must be a number between 0.5 and 4"),
    ({"motion_spring": {"stiffness": 4}},
     "scene 1 (motion_spring): unknown parameter 'stiffness'; valid: mass, k, amplitude, periods, readout, caption"),
    ({"motion_relativity": 0.09},
     "scene 1 (motion_relativity): parameter 'speed' must be a number between 0.1 and 0.99"),
    ({"motion_relativity": 1},
     "scene 1 (motion_relativity): parameter 'speed' must be a number between 0.1 and 0.99"),
    ({"motion_relativity": {"effect": "mass"}},
     "scene 1 (motion_relativity): parameter 'effect' must be one of: time, length, both"),
    ({"motion_relativity": {"seconds": 0.5}},
     "scene 1 (motion_relativity): parameter 'seconds' must be a number between 1 and 60"),
    ({"motion_relativity": {"seconds": 61}},
     "scene 1 (motion_relativity): parameter 'seconds' must be a number between 1 and 60"),
])
def test_invalid_parameters_name_the_scene(raw, message):
    with pytest.raises(ScriptError) as exc:
        normalize_scene(0, raw)
    assert str(exc.value) == message


# -- deterministic values the renderer draws -------------------------------------------------
def test_ramp_turns_potential_into_kinetic_energy_with_a_constant_total():
    from colabgram.motion.spec import energy_lines, joules, ramp, ramp_state

    r = ramp(5, 30, 9.8)
    assert (r["length"], r["accel"], r["time"], r["speed"]) == pytest.approx(
        (10, 4.9, math.sqrt(20 / 4.9), math.sqrt(98)))
    s = ramp_state(2, 5, 30, 9.8, 1.0)
    assert (s["s"], s["y"], s["v"], s["pe"], s["ke"], s["total"]) == pytest.approx(
        (2.45, 3.775, 4.9, 73.99, 24.01, 98))
    for t in np.linspace(0, r["time"], 9):
        s = ramp_state(2, 5, 30, 9.8, float(t))
        assert s["pe"] + s["ke"] == pytest.approx(98)
    start, end = ramp_state(2, 5, 30, 9.8, 0.0), ramp_state(2, 5, 30, 9.8, 99.0)
    assert (start["pe"], start["ke"]) == pytest.approx((98, 0))
    assert (end["s"], end["y"], end["pe"], end["ke"], end["v"]) == pytest.approx((10, 0, 0, 98, math.sqrt(98)))
    assert all(type(v) is float for v in end.values())
    # the bottom speed depends on the height only, not on the slope
    assert ramp(5, 15, 9.8)["speed"] == pytest.approx(ramp(5, 60, 9.8)["speed"])
    assert ramp(5, 15, 9.8)["time"] > ramp(5, 60, 9.8)["time"]
    assert energy_lines(2, 5, 9.8) == [
        "E_p = m g h = 2 \\cdot 9.8 \\cdot 5 = 98\\ \\mathrm{J}",
        "E_c = \\frac{1}{2} m v^2 = 98\\ \\mathrm{J}",
        "v = \\sqrt{2 g h} = \\sqrt{2 \\cdot 9.8 \\cdot 5} = 9.9\\ \\mathrm{m/s}",
    ]
    assert [joules(v) for v in (98.0, 73.99, 0.0001, 99.994, 100.4, 73512.5)] == [
        "98 J", "73.99 J", "0 J", "99.99 J", "100 J", "73512 J"]


def test_spring_oscillates_and_traces_an_ellipse_in_phase_space():
    from colabgram.motion.spec import spring, spring_lines, spring_state

    sp = spring(1, 4, 0.5)
    assert (sp["omega"], sp["period"], sp["vmax"]) == pytest.approx((2, math.pi, 1))
    assert spring(4, 4, 0.5)["period"] == pytest.approx(2 * spring(1, 4, 0.5)["period"])  # 4x mass, 2x period
    s = spring_state(1, 4, 0.5, 0.0)
    assert (s["x"], s["v"], s["a"]) == pytest.approx((0.5, 0, -2))
    s = spring_state(1, 4, 0.5, math.pi / 4)  # quarter period: through the middle at top speed
    assert (s["x"], s["v"], s["a"]) == pytest.approx((0, -1, 0), abs=1e-9)
    s = spring_state(1, 4, 0.5, math.pi / 2)
    assert (s["x"], s["v"]) == pytest.approx((-0.5, 0), abs=1e-9)
    for t in np.linspace(0, 2 * math.pi, 13):
        s = spring_state(1, 4, 0.5, float(t))
        assert (s["x"] / 0.5) ** 2 + (s["v"] / 1) ** 2 == pytest.approx(1)  # the phase ellipse
    assert all(type(v) is float for v in s.values())
    assert spring_lines(1, 4) == [
        "\\omega = \\sqrt{\\frac{k}{m}} = \\sqrt{\\frac{4}{1}} = 2\\ \\mathrm{rad/s}",
        "T = \\frac{2\\pi}{\\omega} = 3.14\\ \\mathrm{s}",
    ]


def test_relativity_gamma_dilation_and_contraction():
    from colabgram.motion.spec import DIAL, lorentz, relativity, relativity_lines

    assert lorentz(0.8) == pytest.approx(5 / 3)
    assert lorentz(0.6) == pytest.approx(1.25)
    assert lorentz(0.99) == pytest.approx(7.0888, abs=1e-4)
    gammas = [lorentz(v) for v in (0.1, 0.5, 0.9, 0.99)]
    assert gammas == sorted(gammas) and gammas[0] == pytest.approx(1.005, abs=1e-3)
    r = relativity(0.8, 12)
    assert (r["gamma"], r["moving"], r["length"]) == pytest.approx((5 / 3, 7.2, 0.6))
    assert DIAL == 12  # one turn of a clock hand = 12 s
    assert relativity_lines(0.8, 12, "both") == [
        "\\gamma = \\frac{1}{\\sqrt{1 - v^2/c^2}} = \\frac{1}{\\sqrt{1 - 0.8^2}} = 1.67",
        "\\Delta t' = \\frac{\\Delta t}{\\gamma} = \\frac{12\\ \\mathrm{s}}{1.67} = 7.2\\ \\mathrm{s}",
        "L = \\frac{L_0}{\\gamma} = \\frac{1\\ \\mathrm{m}}{1.67} = 0.6\\ \\mathrm{m}",
    ]
    both = relativity_lines(0.8, 12, "both")
    assert relativity_lines(0.8, 12, "time") == both[:2]
    assert relativity_lines(0.8, 12, "length") == [both[0], both[2]]


def test_every_math_line_parses_without_latex():
    from colabgram.motion import spec

    parser = MathTextParser("path")
    lines = spec.energy_lines(2, 5, 9.8) + spec.energy_lines(100, 50, 30) + spec.spring_lines(1, 4)
    lines += spec.spring_lines(10, 0.1) + spec.relativity_lines(0.99, 60, "both")
    lines += spec.relativity_lines(0.1, 1, "both")
    for tex in lines:
        parser.parse(f"${tex}$")


# -- handlers on the layout scene ----------------------------------------------------------
CASES = [
    ("motion_ramp", {"caption": "La energía total no cambia"}),
    ("motion_ramp", {"height": 50, "angle": 10, "mass": 100, "g": 30, "readout": False}),
    ("motion_ramp", {"height": 0.5, "angle": 60, "mass": 0.1}),
    ("motion_spring", {"caption": "Un solo reloj mueve las tres gráficas"}),
    ("motion_spring", {"mass": 10, "k": 0.1, "amplitude": 2, "periods": 4, "readout": False}),
    ("motion_spring", {"mass": 0.1, "k": 100, "amplitude": 0.05, "periods": 0.5}),
    ("motion_relativity", {"caption": "El reloj que se mueve va más lento"}),
    ("motion_relativity", {"speed": 0.99, "effect": "time", "seconds": 60}),
    ("motion_relativity", {"speed": 0.1, "effect": "length", "seconds": 1, "readout": False}),
]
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


@pytest.mark.parametrize(("kind", "raw"), CASES, ids=IDS)
def test_texts_stay_readable_in_landscape(kind, raw, layout_director):
    from manim import Text

    d, _ = _run(layout_director, "landscape", kind, raw)
    caption = "".join(raw.get("caption", "").split())
    texts = [m for m in d.stage.get_family() if isinstance(m, Text)]
    assert texts
    assert any(t.text == caption for t in texts) == bool(caption)
    for text in texts:
        floor = 28 if caption and text.text == caption else 24
        assert _size(d, text) >= floor - 1e-6, (text.original_text, _size(d, text))


@pytest.mark.parametrize(("kind", "raw"), CASES, ids=IDS)
def test_labels_never_sit_on_lines(kind, raw, layout_director):
    """No text or math label overlaps a drawn line of the figure (axes, ramp, rulers, clock hands)."""
    from manim import Line, Polygon

    d, _ = _run(layout_director, "landscape", kind, raw)
    lines = [m for m in d.stage.get_family() if isinstance(m, (Line, Polygon))
             and getattr(m, "motion_role", None) != "tick" and m.get_stroke_opacity() > 0]
    assert lines
    for label in _labels(d.stage):
        x0, y0, x1, y1 = _box(label)
        for line in lines:
            for f in np.linspace(0, 1, 81):
                p = line.point_from_proportion(f)
                inside = x0 < p[0] < x1 and y0 < p[1] < y1
                assert not inside, (getattr(label, "text", "math"), getattr(line, "motion_role", None))


@pytest.mark.parametrize("theme", ["aurora", "cyber", "synth", "ink", "neon", "candy"])
def test_every_primitive_builds_in_every_theme_with_theme_colors(theme, layout_director):
    from colabgram.themes import get_theme

    colors = {c.lower() for c in vars(get_theme(theme)).values() if isinstance(c, str) and c.startswith("#")}
    for kind, raw in CASES[::3]:
        d, _ = _run(layout_director, "square", kind, raw, theme=theme)
        for part in d.stage.get_family():
            if part.has_points() and part.get_stroke_width() > 0 and part.get_stroke_opacity() > 0:
                assert part.get_stroke_color().to_hex().lower() in colors | {"#ffffff"}, (kind, part)


@pytest.mark.parametrize(("kind", "raw"), CASES, ids=IDS)
def test_everything_left_drawn_belongs_to_the_stage(kind, raw, layout_director):
    seen = []
    d, _ = _run(layout_director, "landscape", kind, raw, play=partial(_probe, seen), scene_cls=StripScene)
    assert len(seen) > 2
    drawn = {id(p) for m in d.scene.mobjects for p in m.get_family() if p.has_points()} - d.backdrop_ids
    live = {id(p) for p in d.stage.get_family() if p.has_points()}
    assert drawn == live


def _role(d, role):
    found = [m for m in d.stage.get_family() if getattr(m, "motion_role", None) == role]
    assert len(found) == 1, (role, len(found))
    return found[0]


@pytest.mark.parametrize("effect", ["length", "both"])
def test_contracted_ruler_keeps_its_label_next_to_its_end(effect, layout_director):
    """After contracting to L0/gamma, the moving ruler's "L = ..." label sits as far from the
    ruler's end as "L₀ = 1 m" sits from the rest ruler's end."""
    d, _ = _run(layout_director, "landscape", "motion_relativity", {"speed": 0.8, "effect": effect})
    rest, moving = _role(d, "ruler_rest"), _role(d, "ruler_moving")
    assert moving.width == pytest.approx(0.6 * rest.width, rel=1e-3)
    labels = {m.original_text: m for m in _labels(d.stage) if getattr(m, "original_text", "").startswith("L")}
    gap_rest = labels["L₀ = 1 m"].get_left()[0] - rest.get_right()[0]
    gap_moving = labels["L = 0.6 m"].get_left()[0] - moving.get_right()[0]
    assert gap_rest > 0
    assert gap_moving == pytest.approx(gap_rest, abs=1e-3)


def test_ramp_bars_end_with_all_the_energy_kinetic(layout_director):
    d, _ = _run(layout_director, "landscape", "motion_ramp", {})
    pe, ke, total = (_role(d, r) for r in ("bar_pe", "bar_ke", "bar_total"))
    assert pe.height == pytest.approx(0, abs=1e-6)
    assert ke.height == pytest.approx(total.height, rel=1e-6) and total.height > 0.5
    assert ke.get_bottom()[1] == pytest.approx(total.get_bottom()[1])
    ball, ramp = _role(d, "body"), _role(d, "ramp")
    assert ball.get_bottom()[1] == pytest.approx(ramp.get_bottom()[1], abs=0.05)  # rolled to the bottom


def test_ramp_bars_split_the_total_at_any_instant(layout_director):
    """Mid-run (alpha 0.5 of the clock) the two bars still add up to the total bar."""
    from colabgram.motion.spec import ramp, ramp_state

    heights = []

    def play(d, *anims, run_time=None):
        from manim import UpdateFromAlphaFunc
        from manim.animation.animation import prepare_animation

        for anim in map(prepare_animation, anims):
            anim._setup_scene(d.scene)
            anim.begin()
            if isinstance(anim, UpdateFromAlphaFunc) and not heights:
                anim.interpolate(0.5)
                heights.append([_role(VGroupLike(d), r).height for r in ("bar_pe", "bar_ke", "bar_total")])
            anim.interpolate(1.0)
            anim.finish()
            anim.clean_up_from_scene(d.scene)

    _run(layout_director, "landscape", "motion_ramp", {}, play=play)
    pe, ke, total = heights[0]
    assert pe + ke == pytest.approx(total, rel=1e-6)
    t = ramp(5, 30, 9.8)["time"] / 2
    assert ke / total == pytest.approx(ramp_state(2, 5, 30, 9.8, t)["ke"] / 98, rel=1e-6)


class VGroupLike:
    """The scene's drawn family, looked up like a stage (bars are on the scene before the stage ends)."""

    def __init__(self, d):
        from manim import VGroup

        self.stage = VGroup(*d.scene.mobjects)


def test_spring_panels_share_one_clock(layout_director):
    """1.25 periods end at x = 0 with the lowest velocity: every display shows that same instant."""
    d, _ = _run(layout_director, "landscape", "motion_spring", {"periods": 1.25})
    x_dot, x_axis = _role(d, "x_dot"), _role(d, "x_axis")
    assert x_dot.get_center()[1] == pytest.approx(x_axis.get_center()[1], abs=1e-3)
    v_dot, v_curve = _role(d, "v_dot"), _role(d, "v_curve")
    assert v_dot.get_center()[1] == pytest.approx(v_curve.get_bottom()[1], abs=1e-2)
    assert v_dot.get_center()[0] == pytest.approx(v_curve.get_right()[0], abs=1e-3)
    p_dot, p_curve = _role(d, "phase_dot"), _role(d, "phase_curve")
    assert p_dot.get_center()[1] == pytest.approx(p_curve.get_bottom()[1], abs=1e-2)
    assert p_dot.get_center()[0] == pytest.approx(p_curve.get_center()[0], abs=1e-2)
    assert p_curve.width / p_curve.height != pytest.approx(1, abs=0.05)  # an ellipse, not a circle
    body, rest = _role(d, "body"), _role(d, "equilibrium")
    assert body.get_center()[0] == pytest.approx(rest.get_center()[0], abs=1e-3)


def _hand_angle(hand):
    a, b = hand.get_start(), hand.get_end()
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))


def test_moving_clock_ticks_slower_and_its_ruler_is_shorter(layout_director):
    d, _ = _run(layout_director, "landscape", "motion_relativity", {"speed": 0.8, "seconds": 12})
    assert _hand_angle(_role(d, "hand_rest")) == pytest.approx(90, abs=0.01)  # 12 s: one full turn
    assert _hand_angle(_role(d, "hand_moving")) == pytest.approx(90 - 360 * 0.6, abs=0.01)  # 7.2 s
    rest, moving = _role(d, "ruler_rest"), _role(d, "ruler_moving")
    assert moving.width / rest.width == pytest.approx(0.6, rel=1e-3)
    assert moving.get_center()[0] > rest.get_center()[0]  # it travelled to the right
    texts = {getattr(m, "text", "") for m in d.stage.get_family()}
    assert {"t=12.00s", "t'=7.20s", "L₀=1m", "L=0.6m"} <= texts


@pytest.mark.parametrize(("effect", "roles"), [("time", {"hand_rest", "hand_moving"}),
                                               ("length", {"ruler_rest", "ruler_moving"})])
def test_relativity_effect_shows_only_its_part(effect, roles, layout_director):
    d, _ = _run(layout_director, "landscape", "motion_relativity", {"effect": effect})
    found = {getattr(m, "motion_role", None) for m in d.stage.get_family()}
    others = {"hand_rest", "hand_moving", "ruler_rest", "ruler_moving"} - roles
    assert roles <= found and not (others & found)


# -- templates -----------------------------------------------------------------------------
def test_physics_library_ships_the_three_synced_topics():
    assert set(TOPICS) <= set(topics(category="physics"))


@pytest.mark.parametrize("topic_id", TOPICS)
def test_template_metadata_voice_theme_and_math(topic_id, tmp_path):
    topic = get_topic(topic_id)
    level, source = TOPICS[topic_id]
    assert (topic.category, topic.level, topic.source) == ("physics", level, source)
    script = topic.script
    assert script["voice"]["engine"] == "edge" and script["voice"]["voice"] == "es-MX-JorgeNeural"
    assert script["music"]
    assert all(scene.get("say") for scene in script["scenes"])
    parser = MathTextParser("path")
    for scene in script["scenes"]:
        if scene["type"] == "equation":
            parser.parse(f"${scene['params']['tex']}$")
    path = tmp_path / f"{topic_id}.yaml"
    assert runner.invoke(app, ["library", "new", topic_id, str(path)]).exit_code == 0
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 0, result.output


def test_templates_alternate_aurora_and_cyber():
    assert [get_topic(t).script["theme"] for t in TOPICS] == ["aurora", "cyber", "aurora"]


def _scenes(topic_id, kind):
    return [s["params"] for s in get_topic(topic_id).script["scenes"] if s["type"] == kind]


def test_templates_show_the_reference_worked_examples():
    ramps = _scenes("work_and_energy", "motion_ramp")
    assert ramps and any(p["readout"] for p in ramps)
    assert len({p["angle"] for p in ramps}) > 1 and len({p["height"] for p in ramps}) == 1  # same h, same v
    springs = _scenes("simple_harmonic_oscillator", "motion_spring")
    assert springs and any(p["periods"] >= 1 for p in springs)  # the ellipse closes
    assert len({p["mass"] / p["k"] for p in springs}) > 1  # a second period to compare
    rel = _scenes("special_relativity", "motion_relativity")
    effects = {p["effect"] for p in rel}
    assert {"time", "length"} <= effects or "both" in effects
    plots = _scenes("special_relativity", "axes")
    assert plots and any("sqrt(1 - x**2)" in c for p in plots for c in p["curves"])  # γ diverges as v -> c


@pytest.mark.parametrize("topic_id", TOPICS)
def test_template_engine_scenes_build_in_every_format(topic_id, layout_director):
    data = yaml.safe_load((ROOT / "src/colabgram/library/physics" / f"{topic_id}.yaml").read_text("utf-8"))
    scenes = [{k: v for k, v in s.items() if k != "say"} for s in data["scenes"]]
    scenes = [s for s in scenes if next(iter(s)).startswith(("motion_", "axes", "plane", "grid", "geometry"))]
    assert any(next(iter(s)).startswith("motion_") for s in scenes)
    for fmt in FORMATS:
        for raw in scenes:
            kind = next(iter(raw))
            d, (fw, fh) = _run(layout_director, fmt, kind, raw[kind], theme=data["theme"])
            assert -fw / 2 <= d.stage.get_left()[0] and d.stage.get_right()[0] <= fw / 2
            assert -fh / 2 <= d.stage.get_bottom()[1] and d.stage.get_top()[1] <= fh / 2


# -- docs ---------------------------------------------------------------------------------
def test_engine_doc_covers_synced_primitives_params_and_templates():
    import re

    doc = (ROOT / "docs/engines/motion.md").read_text(encoding="utf-8")
    for name in (*NAMES, *TOPICS):
        assert f"`{name}`" in doc, name
    for name in NAMES:
        section = doc.split(f"### `{name}`", 1)[1].split("\n### ", 1)[0]
        for param in PRIMITIVES[name].param_map:
            assert f"| `{param}` |" in section, (name, param)
    blocks = re.findall(r"```yaml\n(.*?)```", doc, re.S)
    script = normalize_script(yaml.safe_load(blocks[0]))
    assert {s["type"] for s in script["scenes"]} >= set(NAMES)
