"""colabgram.box: particles in a container (v0.5.2 T5: S1, S3, S4).

States of matter (solid, liquid, gas and the heating changes between them) and entropy
(particles spread from one half; microstates of each macrostate, S = k_B ln Ω). Fast, no
video: the motion is seeded, so the positions the renderer draws are plain floats tested
here, and handlers run on the frameless layout scene (``layout_director``).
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
NAMES = ("box_states", "box_entropy")
TOPICS = {
    "states_of_matter": ("middle", "physics_middle_states_of_matter_states_of_matter"),
    "entropy": ("university", "physics_university_entropy_entropy_microstates_and_macrostates"),
}
FORMATS = ("landscape", "vertical", "square")
ALL = ["solid", "liquid", "gas"]


# -- registration ----------------------------------------------------------------------------
def test_box_primitives_are_registered_listed_and_prefixed():
    assert set(NAMES) <= set(PRIMITIVES)
    from colabgram.box.spec import PRIMITIVES as OWN

    assert {p.name for p in OWN} == set(NAMES)
    result = runner.invoke(app, ["primitives"])
    assert result.exit_code == 0
    for name in NAMES:
        assert f"\n{name} " in "\n" + result.output


# -- shorthand, defaults and round trips -----------------------------------------------------
def test_box_states_shorthand_and_defaults():
    assert normalize_scene(0, {"box_states": "solid"}) == {
        "type": "box_states",
        "params": {"states": ["solid"], "particles": 24, "seconds": 3.0, "seed": 0, "thermometer": True,
                   "caption": None},
    }
    assert normalize_scene(0, {"box_states": ALL})["params"]["states"] == ALL


def test_box_entropy_shorthand_and_defaults():
    assert normalize_scene(0, {"box_entropy": 12}) == {
        "type": "box_entropy",
        "params": {"particles": 12, "seconds": 8.0, "seed": 0, "chart": True, "formula": True, "caption": None},
    }


def test_box_accepts_bounds():
    for states in (["solid", "gas"], ["liquid", "gas"], ["solid", "liquid"], ["gas"]):
        assert normalize_scene(0, {"box_states": states})["params"]["states"] == states
    low = normalize_scene(0, {"box_states": {"states": "gas", "particles": 8, "seconds": 1, "seed": 0}})
    assert (low["params"]["particles"], low["params"]["seconds"], low["params"]["seed"]) == (8, 1.0, 0)
    high = normalize_scene(0, {"box_states": {"states": "gas", "particles": 40, "seconds": 10, "seed": 1000000}})
    assert (high["params"]["particles"], high["params"]["seconds"], high["params"]["seed"]) == (40, 10.0, 1000000)
    low = normalize_scene(0, {"box_entropy": {"particles": 4, "seconds": 2}})["params"]
    high = normalize_scene(0, {"box_entropy": {"particles": 30, "seconds": 20, "seed": 1000000}})["params"]
    assert (low["particles"], low["seconds"], high["particles"], high["seconds"]) == (4, 2.0, 30, 20.0)


@pytest.mark.parametrize("raw", [
    {"box_states": {"states": ALL, "particles": 30, "caption": "Al calentar cambia el estado"}},
    {"box_states": {"states": "liquid", "seed": 7, "thermometer": False}},
    {"box_entropy": {"particles": 4, "seconds": 5, "chart": False}},
    {"box_entropy": {"particles": 20, "seed": 3, "formula": False, "caption": "El gas se reparte"}},
])
def test_box_scenes_round_trip(raw):
    script = normalize_script({"scenes": [raw]})
    assert normalize_script(serialize_script(script)) == script


# -- validation: exact messages naming the scene ---------------------------------------------
STATES = ("parameter 'states' must be a list of 1 to 3 states from: solid, liquid, gas, in heating order "
          "(each hotter than the one before)")


@pytest.mark.parametrize(("raw", "message"), [
    ({"box_states": "ice"}, f"scene 1 (box_states): {STATES}"),
    ({"box_states": "Solid"}, f"scene 1 (box_states): {STATES}"),
    ({"box_states": []}, f"scene 1 (box_states): {STATES}"),
    ({"box_states": ["liquid", "solid"]}, f"scene 1 (box_states): {STATES}"),
    ({"box_states": ["gas", "liquid"]}, f"scene 1 (box_states): {STATES}"),
    ({"box_states": ["solid", "solid"]}, f"scene 1 (box_states): {STATES}"),
    ({"box_states": ["solid", "liquid", "gas", "gas"]}, f"scene 1 (box_states): {STATES}"),
    ({"box_states": 3}, f"scene 1 (box_states): {STATES}"),
    ({"box_states": {}}, "scene 1 (box_states): missing required parameter 'states'"),
    ({"box_states": {"states": "gas", "particles": 7}},
     "scene 1 (box_states): parameter 'particles' must be an integer between 8 and 40"),
    ({"box_states": {"states": "gas", "particles": 41}},
     "scene 1 (box_states): parameter 'particles' must be an integer between 8 and 40"),
    ({"box_states": {"states": "gas", "particles": 8.5}},
     "scene 1 (box_states): parameter 'particles' must be an integer between 8 and 40"),
    ({"box_states": {"states": "gas", "particles": True}},
     "scene 1 (box_states): parameter 'particles' must be an integer between 8 and 40"),
    ({"box_states": {"states": "gas", "seconds": 0.5}},
     "scene 1 (box_states): parameter 'seconds' must be a number between 1 and 10"),
    ({"box_states": {"states": "gas", "seconds": 11}},
     "scene 1 (box_states): parameter 'seconds' must be a number between 1 and 10"),
    ({"box_states": {"states": "gas", "seed": -1}},
     "scene 1 (box_states): parameter 'seed' must be an integer between 0 and 1000000"),
    ({"box_states": {"states": "gas", "seed": 1000001}},
     "scene 1 (box_states): parameter 'seed' must be an integer between 0 and 1000000"),
    ({"box_states": {"states": "gas", "seed": 1.5}},
     "scene 1 (box_states): parameter 'seed' must be an integer between 0 and 1000000"),
    ({"box_states": {"states": "gas", "thermometer": "sí"}},
     "scene 1 (box_states): parameter 'thermometer' must be true or false"),
    ({"box_entropy": 3}, "scene 1 (box_entropy): parameter 'particles' must be an integer between 4 and 30"),
    ({"box_entropy": 31}, "scene 1 (box_entropy): parameter 'particles' must be an integer between 4 and 30"),
    ({"box_entropy": "doce"}, "scene 1 (box_entropy): parameter 'particles' must be an integer between 4 and 30"),
    ({"box_entropy": {"particles": 12, "seconds": 1}},
     "scene 1 (box_entropy): parameter 'seconds' must be a number between 2 and 20"),
    ({"box_entropy": {"particles": 12, "seconds": 21}},
     "scene 1 (box_entropy): parameter 'seconds' must be a number between 2 and 20"),
    ({"box_entropy": {"particles": 12, "seed": -3}},
     "scene 1 (box_entropy): parameter 'seed' must be an integer between 0 and 1000000"),
    ({"box_entropy": {"particles": 12, "chart": "x"}},
     "scene 1 (box_entropy): parameter 'chart' must be true or false"),
    ({"box_entropy": {"particles": 12, "formula": 1}},
     "scene 1 (box_entropy): parameter 'formula' must be true or false"),
])
def test_invalid_parameters_name_the_scene(raw, message):
    with pytest.raises(ScriptError) as exc:
        normalize_scene(0, raw)
    assert str(exc.value) == message


def test_clg_check_reports_a_box_error(tmp_path):
    path = tmp_path / "bad.yaml"
    path.write_text("scenes:\n  - box_states: [gas, solid]\n", encoding="utf-8")
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code != 0
    assert STATES in result.output


# -- states of matter: deterministic positions (plain floats) -------------------------------
TIMES = [i * 0.05 for i in range(121)]  # 0 to 6 s


def _inside(points, box, radius):
    w, h = box
    return all(radius - 1e-9 <= x <= w - radius + 1e-9 and radius - 1e-9 <= y <= h - radius + 1e-9
               for x, y in points)


def _speed(state, n, seed):
    """Mean speed (design units per second) over the sampled times."""
    from colabgram.box.spec import state_positions

    total, dt = 0.0, 0.01
    for t in TIMES:
        a, b = state_positions(state, n, seed, t), state_positions(state, n, seed, t + dt)
        total += sum(math.dist(p, q) for p, q in zip(a, b)) / n / dt
    return total / len(TIMES)


def test_solid_sits_on_a_lattice_and_only_vibrates():
    from colabgram.box.spec import BOX, RADIUS, SOLID_AMP, SOLID_GAP, lattice, state_positions

    sites = lattice(24)
    assert len(sites) == len(set(sites)) == 24
    assert all(type(c) is float for p in sites for c in p)
    assert min(y for _, y in sites) == pytest.approx(RADIUS + SOLID_AMP)  # it rests on the floor
    xs = [x for x, _ in sites]
    assert (min(xs) + max(xs)) / 2 == pytest.approx(BOX[0] / 2)  # centred
    near = [min(math.dist(p, q) for q in sites if q != p) for p in sites]
    assert near == pytest.approx([SOLID_GAP] * 24)  # neighbours one gap apart: a tight block
    moved = 0.0
    for t in TIMES:
        points = state_positions("solid", 24, 0, t)
        assert len(points) == 24 and _inside(points, BOX, RADIUS)
        for p, site in zip(points, sites):
            assert math.dist(p, site) <= SOLID_AMP * math.sqrt(2) + 1e-9  # never leaves its site
            moved = max(moved, math.dist(p, site))
    assert moved > SOLID_AMP / 2  # but it does vibrate


def test_liquid_stays_close_at_the_bottom_and_flows():
    from colabgram.box.spec import BOX, LIQUID_GAP, RADIUS, state_positions

    start = state_positions("liquid", 30, 0, 0.0)
    top = max(y for _, y in start)
    assert top < BOX[1] / 2  # it fills the bottom of the container, not all of it
    slid = 0.0
    for t in TIMES:
        points = state_positions("liquid", 30, 0, t)
        assert _inside(points, BOX, RADIUS)
        assert max(y for _, y in points) < BOX[1] / 2
        near = [min(math.dist(p, q) for j, q in enumerate(points) if j != i) for i, p in enumerate(points)]
        assert max(near) < 1.6 * LIQUID_GAP  # every particle stays close to a neighbour
        slid = max(slid, max(abs(p[0] - q[0]) for p, q in zip(points, start)))
    assert slid > LIQUID_GAP  # particles slide past their neighbours: the liquid flows


def test_gas_fills_the_whole_box_and_moves_fastest():
    from colabgram.box.spec import BOX, RADIUS, state_positions

    ys = []
    for t in TIMES:
        points = state_positions("gas", 24, 0, t)
        assert _inside(points, BOX, RADIUS)
        ys += [y for _, y in points]
    assert max(ys) > 0.85 * BOX[1] and min(ys) < 0.15 * BOX[1]  # bottom to lid
    solid, liquid, gas = (_speed(s, 24, 0) for s in ALL)
    assert solid < liquid < gas
    assert gas > 3 * liquid


@pytest.mark.parametrize("state", ALL)
def test_motion_is_seeded(state):
    from colabgram.box.spec import state_positions

    assert state_positions(state, 20, 4, 1.3) == state_positions(state, 20, 4, 1.3)
    assert state_positions(state, 20, 4, 1.3) != state_positions(state, 20, 5, 1.3)


def test_heating_timeline_moves_through_the_states_and_changes():
    from colabgram.box.spec import HEAT, TEMPS, box_state_at, state_positions, states_duration

    seconds = 3.0
    assert states_duration(ALL, seconds) == pytest.approx(3 * seconds + 2 * HEAT)
    assert states_duration(["gas"], seconds) == pytest.approx(seconds)
    start = box_state_at(ALL, 24, 0, seconds, 0.0)
    assert (start["phase"], start["label"], start["heat"]) == (0.0, "Sólido", TEMPS["solid"])
    assert start["positions"] == state_positions("solid", 24, 0, 0.0)
    melting = box_state_at(ALL, 24, 0, seconds, seconds + HEAT / 2)
    assert melting["label"] == "Fusión" and 0 < melting["phase"] < 1
    assert TEMPS["solid"] < melting["heat"] < TEMPS["liquid"]
    liquid = box_state_at(ALL, 24, 0, seconds, seconds + HEAT + 1.0)
    assert (liquid["phase"], liquid["label"], liquid["heat"]) == (1.0, "Líquido", TEMPS["liquid"])
    assert liquid["positions"] == state_positions("liquid", 24, 0, HEAT + 1.0)  # its clock ran since the heat
    boiling = box_state_at(ALL, 24, 0, seconds, 2 * seconds + 1.5 * HEAT)
    assert boiling["label"] == "Vaporización" and 1 < boiling["phase"] < 2
    end = box_state_at(ALL, 24, 0, seconds, states_duration(ALL, seconds))
    assert (end["phase"], end["label"], end["heat"]) == (2.0, "Gas", TEMPS["gas"])
    assert box_state_at(["solid", "gas"], 24, 0, seconds, seconds + HEAT / 2)["label"] == "Sublimación"


def test_heating_is_smooth_and_only_warms():
    from colabgram.box.spec import box_state_at, states_duration

    total = states_duration(ALL, 2.0)
    steps = [box_state_at(ALL, 24, 0, 2.0, total * i / 400) for i in range(401)]
    heats = [s["heat"] for s in steps]
    assert heats == sorted(heats)
    for a, b in zip(steps, steps[1:]):  # no particle jumps between two frames
        assert max(math.dist(p, q) for p, q in zip(a["positions"], b["positions"])) < 0.2


# -- entropy: deterministic positions and counts -----------------------------------------------
def test_entropy_starts_in_the_left_half_and_spreads():
    from colabgram.box.spec import ENTROPY_BOX, RADIUS, entropy_positions, left_count

    start = entropy_positions(12, 0, 0.0)
    assert len(start) == 12 and all(x < ENTROPY_BOX[0] / 2 for x, _ in start)
    assert left_count(start) == 12
    late = []
    for i in range(81):
        t = 8.0 * i / 80
        points = entropy_positions(12, 0, t)
        assert _inside(points, ENTROPY_BOX, RADIUS)
        if t >= 4:
            late.append(left_count(points))
    assert 0.3 * 12 <= sum(late) / len(late) <= 0.7 * 12  # mixed: about half on each side
    assert left_count(entropy_positions(12, 0, 8.0)) < 12
    for seed in range(5):
        assert left_count(entropy_positions(20, seed, 8.0)) < 20  # never all back on the left
    assert entropy_positions(12, 3, 2.5) == entropy_positions(12, 3, 2.5)
    assert entropy_positions(12, 3, 2.5) != entropy_positions(12, 4, 2.5)


def test_microstates_of_each_macrostate_and_entropy():
    from colabgram.box.spec import entropy_kb, microstates

    assert [microstates(4, k) for k in range(5)] == [1, 4, 6, 4, 1]
    assert sum(microstates(12, k) for k in range(13)) == 2 ** 12
    assert microstates(30, 15) == 155117520
    assert entropy_kb(12, 12) == 0.0
    assert entropy_kb(4, 2) == pytest.approx(math.log(6))
    assert max(range(13), key=lambda k: entropy_kb(12, k)) == 6  # the even split is the most likely


def test_entropy_lines_with_their_numbers():
    from colabgram.box.spec import entropy_lines, side_counts

    assert entropy_lines(4, 2) == ["\\Omega = \\binom{4}{2} = 6", "S = k_B \\ln \\Omega = 1.79\\,k_B"]
    assert entropy_lines(12, 12) == ["\\Omega = \\binom{12}{12} = 1", "S = k_B \\ln \\Omega = 0"]
    assert entropy_lines(30, 15) == ["\\Omega = \\binom{30}{15} = 155\\,117\\,520",
                                     "S = k_B \\ln \\Omega = 18.86\\,k_B"]
    parser = MathTextParser("path")
    for k in (0, 7, 15):
        for line in entropy_lines(30, k):
            parser.parse(f"${line}$")
    assert side_counts(12, 9) == ("izquierda: 9", "derecha: 3")


# -- handlers on the frameless layout scene ---------------------------------------------------
SAMPLES = [
    {"box_states": {"states": "solid", "caption": "Sólido: vibran en su sitio"}},
    {"box_states": {"states": "liquid", "particles": 40}},
    {"box_states": {"states": "gas", "particles": 8, "thermometer": False}},
    {"box_states": {"states": ALL, "seconds": 1, "caption": "Al calentar cambia el estado"}},
    {"box_entropy": {"particles": 4, "caption": "Cuatro partículas"}},
    {"box_entropy": {"particles": 12}},
    {"box_entropy": {"particles": 30, "chart": False, "formula": False}},
    {"box_entropy": {"particles": 24, "seconds": 2, "caption": "El orden se pierde solo"}},
]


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


def _run(make, fmt, scenes, theme="aurora", title=None, retire=True):
    """Run ``scenes`` (after an optional title, retired before each scene as the Director does
    unless ``retire`` is false) on the layout scene; (director, stages, frame)."""
    from manim import config, tempconfig

    from colabgram.handlers import HANDLERS
    from colabgram.render import frame_settings

    raw = ([{"title": title}] if title else []) + scenes
    script = normalize_script({"format": fmt, "theme": theme, "scenes": raw})
    stages = []
    with tempconfig(frame_settings(fmt, "draft")):
        d = make(script)
        d.scene.__class__ = StripScene
        backdrop = {id(p) for m in d.scene.mobjects for p in m.get_family()}
        for item in script["scenes"]:
            if item["type"] == "title":
                d._title(**item["params"])
                continue
            if retire:
                d.retire_title()
            partial(HANDLERS[item["type"]], d)(**item["params"])
            live = {id(p) for p in d.stage.get_family()}
            live |= {id(p) for p in d.title.get_family()} if d.title else set()
            drawn = {id(p) for m in d.scene.mobjects for p in m.get_family() if p.has_points()}
            assert not drawn - live - backdrop, item  # nothing replaced stays on the scene
            stages.append(d.stage.copy())
        frame = (config.frame_width, config.frame_height)
    return d, stages, frame


def _labels(mob):
    return [m for m in mob.get_family() if getattr(m, "box_label", False)]


def _role(mob, role):
    return [m for m in mob.get_family() if getattr(m, "box_role", None) == role]


def _box(m):
    return (m.get_left()[0], m.get_bottom()[1], m.get_right()[0], m.get_top()[1])


@pytest.mark.parametrize("fmt", FORMATS)
def test_every_sample_fits_the_band_without_label_clashes(fmt, layout_director):
    from colabgram.director import CARD_MARGIN

    d, stages, (fw, fh) = _run(layout_director, fmt, SAMPLES)
    top = d.stage_center[1] + d.max_h / 2 + CARD_MARGIN + 1e-6
    bottom = d.stage_center[1] - d.max_h / 2 - CARD_MARGIN - 1e-6
    for raw, stage in zip(SAMPLES, stages):
        assert -fw / 2 <= stage.get_left()[0] and stage.get_right()[0] <= fw / 2, raw
        assert bottom <= stage.get_bottom()[1] and stage.get_top()[1] <= top, raw
        card = stage[0]
        labels = _labels(stage)
        assert labels, raw
        for label in labels:
            assert card.get_left()[0] <= label.get_left()[0] and label.get_right()[0] <= card.get_right()[0]
            assert card.get_bottom()[1] <= label.get_bottom()[1] and label.get_top()[1] <= card.get_top()[1]
        boxes = [_box(m) for m in labels]
        for i, a in enumerate(boxes):
            for j, b in enumerate(boxes[i + 1:], start=i + 1):
                apart = a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1]
                assert apart, (raw, getattr(labels[i], "text", "math"), getattr(labels[j], "text", "math"))
        container = _role(stage, "container")[0]
        for dot in _role(stage, "particle"):  # particles stay in the container
            assert container.get_left()[0] - 1e-6 <= dot.get_left()[0]
            assert dot.get_right()[0] <= container.get_right()[0] + 1e-6
            assert container.get_bottom()[1] - 1e-6 <= dot.get_bottom()[1]
            assert dot.get_top()[1] <= container.get_top()[1] + 1e-6


@pytest.mark.parametrize("fmt", FORMATS)
def test_card_stays_below_a_title(fmt, layout_director):
    d, _, _ = _run(layout_director, fmt, [SAMPLES[3]], title={"text": "Materia", "subtitle": "Estados"}, retire=False)
    assert d.stage.get_top()[1] <= d.title.get_bottom()[1] - 0.1
    d, _, _ = _run(layout_director, fmt, [SAMPLES[5]], title={"text": "Entropía", "subtitle": "Microestados"},
                   retire=False)
    assert d.stage.get_top()[1] <= d.title.get_bottom()[1] - 0.1


def _size(d, text):
    return 100 * text[0].height / d.text(text.text[0], 100).height


@pytest.mark.parametrize("raw", SAMPLES, ids=lambda raw: next(iter(raw)))
def test_text_stays_readable_in_landscape(raw, layout_director):
    """Labels keep font size 24 at the landscape draft, captions 28; math lines too."""
    from manim import Text

    from colabgram.mathtext import build_equation

    d, (stage,), _ = _run(layout_director, "landscape", [raw])
    body = next(iter(raw.values()))
    caption = "".join(body.get("caption", "").split()) if isinstance(body, dict) else ""
    texts = [m for m in stage.get_family() if isinstance(m, Text)]
    assert any(t.text == caption for t in texts) == bool(caption)
    for text in texts:
        floor = 28 if caption and text.text == caption else 24
        assert _size(d, text) >= floor - 1e-6, (text.original_text, _size(d, text))
    one, _ = build_equation("0", "#ffffff", [], "#ffffff", scale=1.0)
    per_scale = 24 * one.height / d.text("0", 24).height
    for eq in [m for m in stage.get_family() if hasattr(m, "box_tex")]:
        natural, _ = build_equation(eq.box_tex, "#ffffff", [], "#ffffff", scale=1.0)
        assert per_scale * eq.height / natural.height >= 23.9, eq.box_tex


@pytest.mark.parametrize("theme", ["aurora", "cyber", "synth", "ink", "neon", "candy"])
def test_every_sample_builds_in_every_theme_with_theme_colors(theme, layout_director):
    from colabgram.themes import get_theme

    colors = {c.lower() for c in vars(get_theme(theme)).values() if isinstance(c, str) and c.startswith("#")}
    _, stages, _ = _run(layout_director, "square", SAMPLES[::2] + SAMPLES[3:4], theme=theme)
    for stage in stages:
        for part in stage.get_family():
            if part.has_points() and part.get_stroke_width() > 0 and part.get_stroke_opacity() > 0:
                assert part.get_stroke_color().to_hex().lower() in colors | {"#ffffff"}, part


def _relative(dots, container, box):
    """Design positions of the drawn particles, read back through the container."""
    k = box[0] / container.width
    x0, y0 = container.get_left()[0], container.get_bottom()[1]
    return [((m.get_center()[0] - x0) * k, (m.get_center()[1] - y0) * k) for m in dots]


def test_states_end_where_the_spec_puts_them(layout_director):
    from colabgram.box.spec import BOX, box_state_at, states_duration

    raw = SAMPLES[3]
    _, (stage,), _ = _run(layout_director, "landscape", [raw])
    dots = _role(stage, "particle")
    assert len(dots) == 24
    want = box_state_at(ALL, 24, 0, 1.0, states_duration(ALL, 1.0))
    got = _relative(dots, _role(stage, "container")[0], BOX)
    assert got == [pytest.approx(p, abs=1e-3) for p in want["positions"]]
    names = [t.text for t in _labels(stage) if hasattr(t, "text")]
    assert "Gas" in names
    assert len(_role(stage, "thermometer")) == 1


def test_entropy_ends_with_the_spec_counts_and_lit_macrostate(layout_director):
    from colabgram.box.spec import ENTROPY_BOX, entropy_lines, entropy_positions, left_count, side_counts

    _, (stage,), _ = _run(layout_director, "landscape", [SAMPLES[5]])
    dots = _role(stage, "particle")
    assert len(dots) == 12
    final = entropy_positions(12, 0, 8.0)
    got = _relative(dots, _role(stage, "container")[0], ENTROPY_BOX)
    assert got == [pytest.approx(p, abs=1e-3) for p in final]
    k = left_count(final)
    texts = [t.text for t in _labels(stage) if hasattr(t, "text")]
    left, right = side_counts(12, k)
    assert "".join(left.split()) in texts and "".join(right.split()) in texts
    assert [m.box_tex for m in stage.get_family() if hasattr(m, "box_tex")] == entropy_lines(12, k)
    bars = _role(stage, "bar")
    assert len(bars) == 13
    lit = [i for i, bar in enumerate(bars) if getattr(bar, "box_lit", False)]
    assert lit == [k]
    assert bars[6].height > bars[k].height or k == 6  # the even split has the most microstates
    assert not _role(stage, "wall")  # the partition was lifted


def test_entropy_without_chart_or_formula(layout_director):
    _, (stage,), _ = _run(layout_director, "landscape", [SAMPLES[6]])
    assert not _role(stage, "bar") and not [m for m in stage.get_family() if hasattr(m, "box_tex")]
    assert len(_role(stage, "particle")) == 30


# -- templates -------------------------------------------------------------------------------
def test_physics_library_ships_the_box_topics():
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
    assert any(scene["type"].startswith("box_") for scene in script["scenes"])
    parser = MathTextParser("path")
    for scene in script["scenes"]:
        if scene["type"] == "equation":
            parser.parse(f"${scene['params']['tex']}$")
    path = tmp_path / f"{topic_id}.yaml"
    assert runner.invoke(app, ["library", "new", topic_id, str(path)]).exit_code == 0
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 0, result.output


def test_templates_alternate_aurora_and_cyber():
    assert {get_topic(t).script["theme"] for t in TOPICS} == {"aurora", "cyber"}


def _scenes(topic_id, kind):
    return [s["params"] for s in get_topic(topic_id).script["scenes"] if s["type"] == kind]


def test_states_of_matter_shows_each_state_and_the_heating_changes():
    shown = [p["states"] for p in _scenes("states_of_matter", "box_states")]
    for state in ALL:
        assert [state] in shown
    assert ALL in shown
    says = " ".join(s["say"] for s in get_topic("states_of_matter").script["scenes"]).lower()
    assert "fusión" in says and "calent" in says


def test_entropy_shows_spreading_microstates_and_boltzmann():
    shown = _scenes("entropy", "box_entropy")
    assert any(p["chart"] and p["formula"] for p in shown)
    assert any(p["particles"] <= 4 for p in shown)  # a case small enough to count by hand
    eqs = [p["tex"] for p in _scenes("entropy", "equation")]
    assert any("k_B" in tex and "\\ln" in tex and "\\Omega" in tex for tex in eqs)
    says = " ".join(s["say"] for s in get_topic("entropy").script["scenes"]).lower()
    assert "microestado" in says and "macroestado" in says


@pytest.mark.parametrize("topic_id", TOPICS)
def test_template_box_scenes_build_in_every_format(topic_id, layout_director):
    data = yaml.safe_load((ROOT / "src/colabgram/library/physics" / f"{topic_id}.yaml").read_text("utf-8"))
    scenes = [{k: v for k, v in s.items() if k != "say"} for s in data["scenes"]
              if next(k for k in s if k != "say").startswith("box_")]
    assert scenes
    for fmt in FORMATS:
        _, stages, _ = _run(layout_director, fmt, scenes, theme=data["theme"])
        assert len(stages) == len(scenes)


# -- docs ---------------------------------------------------------------------------------
def test_engine_doc_covers_primitives_params_templates_and_its_example_validates():
    import re

    doc = (ROOT / "docs/engines/box.md").read_text(encoding="utf-8")
    for name in (*NAMES, *TOPICS):
        assert f"`{name}`" in doc, name
    for name in NAMES:
        for param in PRIMITIVES[name].param_map:
            assert f"| `{param}` |" in doc, (name, param)
    blocks = re.findall(r"```yaml\n(.*?)```", doc, re.S)
    assert blocks
    script = normalize_script(yaml.safe_load(blocks[0]))
    assert {s["type"] for s in script["scenes"]} >= set(NAMES)
