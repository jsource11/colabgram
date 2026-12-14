"""colabgram.field: field lines of charges and bar magnets (v0.5.2 T4: S1, S3, S4).

Fast, no video: the values the renderer draws are plain Python numbers, and handlers run on
the frameless layout scene (``layout_director``), which jumps every animation to its end.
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
from colabgram.library import get_topic
from colabgram.primitives import PRIMITIVES, normalize_scene
from colabgram.script import normalize_script, serialize_script

runner = CliRunner()
ROOT = Path(__file__).resolve().parents[1]
NAMES = ("field_charges", "field_magnets")
TOPICS = {
    "electric_fields": ("high_school", "physics_high_school_electric_fields_electric_fields"),
    "magnets": ("primary", "physics_primary_magnets_magnets_magnetic_fields"),
}
FORMATS = ("landscape", "vertical", "square")
DIPOLE = [[-2, 0, 1], [2, 0, -1]]


# -- registration ----------------------------------------------------------------------------
def test_field_primitives_are_registered_listed_and_prefixed():
    assert set(NAMES) <= set(PRIMITIVES)
    from colabgram.field.spec import PRIMITIVES as OWN

    assert {p.name for p in OWN} == set(NAMES)
    result = runner.invoke(app, ["primitives"])
    assert result.exit_code == 0
    for name in NAMES:
        assert f"\n{name} " in "\n" + result.output


# -- shorthand, defaults and round trips -----------------------------------------------------
def test_field_charges_shorthand_and_defaults():
    assert normalize_scene(0, {"field_charges": [[0, 0, 1]]}) == {
        "type": "field_charges",
        "params": {"charges": [[0.0, 0.0, 1]], "lines": 8, "test": None, "caption": None},
    }
    # one charge may be written without the outer list
    assert normalize_scene(0, {"field_charges": [1, -2, -3]})["params"]["charges"] == [[1.0, -2.0, -3]]


def test_field_magnets_shorthand_and_defaults():
    assert normalize_scene(0, {"field_magnets": "ns"}) == {
        "type": "field_magnets",
        "params": {"facing": "ns", "lines": 12, "move": True, "caption": None},
    }


def test_field_accepts_bounds():
    four = [[-4, 4, 3], [4, -4, -3], [-4, -4, 1], [4, 4, -1]]
    assert normalize_scene(0, {"field_charges": four})["params"]["charges"] == [
        [-4.0, 4.0, 3], [4.0, -4.0, -3], [-4.0, -4.0, 1], [4.0, 4.0, -1]]
    near = normalize_scene(0, {"field_charges": {"charges": [[0, 0, 1], [1.5, 0, -1]], "lines": 4}})
    assert near["params"]["lines"] == 4
    assert normalize_scene(0, {"field_charges": {"charges": [[0, 0, 1]], "lines": 16, "test": [1, 0]}})[
        "params"]["test"] == [1.0, 0.0]
    assert normalize_scene(0, {"field_magnets": {"facing": "ss", "lines": 4, "move": False}})["params"]["lines"] == 4


@pytest.mark.parametrize("raw", [
    {"field_charges": {"charges": DIPOLE, "caption": "Dipolo: de + a −"}},
    {"field_charges": {"charges": DIPOLE, "lines": 12, "test": [0, 1.5]}},
    {"field_magnets": {"facing": "nn", "lines": 8, "caption": "Polos iguales se repelen"}},
    {"field_magnets": {"facing": "single", "move": False}},
])
def test_field_scenes_round_trip(raw):
    script = normalize_script({"scenes": [raw]})
    assert normalize_script(serialize_script(script)) == script


# -- validation: exact messages naming the scene ---------------------------------------------
CHARGES = ("parameter 'charges' must be a list of 1 to 4 charges [x, y, q]: x and y between -4 and 4, "
           "q a whole number from -3 to 3 other than 0")
LINES = "parameter 'lines' must be a whole number between 4 and 16"
TEST = "parameter 'test' must be a point [x, y] with x and y between -4 and 4"


@pytest.mark.parametrize(("raw", "message"), [
    ({"field_charges": []}, f"scene 1 (field_charges): {CHARGES}"),
    ({"field_charges": [[5, 0, 1]]}, f"scene 1 (field_charges): {CHARGES}"),
    ({"field_charges": [[0, -4.5, 1]]}, f"scene 1 (field_charges): {CHARGES}"),
    ({"field_charges": [[0, 0, 0]]}, f"scene 1 (field_charges): {CHARGES}"),
    ({"field_charges": [[0, 0, 4]]}, f"scene 1 (field_charges): {CHARGES}"),
    ({"field_charges": [[0, 0, -4]]}, f"scene 1 (field_charges): {CHARGES}"),
    ({"field_charges": [[0, 0, 1.5]]}, f"scene 1 (field_charges): {CHARGES}"),
    ({"field_charges": [[0, 0, True]]}, f"scene 1 (field_charges): {CHARGES}"),
    ({"field_charges": [[0, "a", 1]]}, f"scene 1 (field_charges): {CHARGES}"),
    ({"field_charges": [[0, 0]]}, f"scene 1 (field_charges): {CHARGES}"),
    ({"field_charges": "positiva"}, f"scene 1 (field_charges): {CHARGES}"),
    ({"field_charges": [[x, 0, 1] for x in (-4, -2, 0, 2, 4)]}, f"scene 1 (field_charges): {CHARGES}"),
    ({"field_charges": {}}, "scene 1 (field_charges): missing required parameter 'charges'"),
    ({"field_charges": {"charges": [[0, 0, 1]], "lines": 3}}, f"scene 1 (field_charges): {LINES}"),
    ({"field_charges": {"charges": [[0, 0, 1]], "lines": 17}}, f"scene 1 (field_charges): {LINES}"),
    ({"field_charges": {"charges": [[0, 0, 1]], "lines": 8.0}}, f"scene 1 (field_charges): {LINES}"),
    ({"field_charges": {"charges": [[0, 0, 1]], "test": [5, 0]}}, f"scene 1 (field_charges): {TEST}"),
    ({"field_charges": {"charges": [[0, 0, 1]], "test": [1]}}, f"scene 1 (field_charges): {TEST}"),
    ({"field_charges": {"charges": [[0, 0, 1]], "test": "aquí"}}, f"scene 1 (field_charges): {TEST}"),
    ({"field_charges": [[0, 0, 1], [1, 0, -1]]},
     "scene 1 (field_charges): charges 1 and 2 are 1 apart; keep charges at least 1.5 apart"),
    ({"field_charges": [[0, 0, 1], [3, 0, 1], [3, 1.2, -1]]},
     "scene 1 (field_charges): charges 2 and 3 are 1.2 apart; keep charges at least 1.5 apart"),
    ({"field_charges": {"charges": [[0, 0, 1]], "test": [0.5, 0]}},
     "scene 1 (field_charges): the test charge must be at least 1 away from every charge "
     "(charge 1 is 0.5 away)"),
    ({"field_charges": {"charges": [[-2, 0, 1], [2, 0, 1]], "test": [0, 0]}},
     "scene 1 (field_charges): the field is zero at the test charge [0, 0]; move it off the balance point"),
    ({"field_magnets": "ew"}, "scene 1 (field_magnets): parameter 'facing' must be one of: single, ns, nn, ss"),
    ({"field_magnets": {}}, "scene 1 (field_magnets): missing required parameter 'facing'"),
    ({"field_magnets": {"facing": "ns", "lines": 20}}, f"scene 1 (field_magnets): {LINES}"),
    ({"field_magnets": {"facing": "ns", "move": "sí"}},
     "scene 1 (field_magnets): parameter 'move' must be true or false"),
])
def test_invalid_parameters_name_the_scene(raw, message):
    with pytest.raises(ScriptError) as exc:
        normalize_scene(0, raw)
    assert str(exc.value) == message


# -- values the renderer draws (plain floats) ----------------------------------------------
def _dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def test_field_of_a_point_charge_falls_with_the_square_of_distance():
    from colabgram.field.spec import field_at

    assert field_at([[0, 0, 1]], 2.0, 0.0) == pytest.approx((0.25, 0.0))
    assert field_at([[0, 0, -2]], 0.0, 1.0) == pytest.approx((0.0, -2.0))
    ex, ey = field_at(DIPOLE, 0.0, 0.0)  # between + and -: from + toward -
    assert ex > 0 and ey == pytest.approx(0.0)
    assert all(type(v) is float for v in field_at(DIPOLE, 0.3, 0.7))


def test_force_on_a_positive_test_charge_points_along_the_field():
    from colabgram.field.spec import field_at, force_direction

    assert force_direction(DIPOLE, (0.0, 0.0)) == pytest.approx((1.0, 0.0))
    ux, uy = force_direction(DIPOLE, (0.0, 1.5))
    assert ux > 0.99 and uy == pytest.approx(0.0, abs=1e-9)  # parallel to the axis on the bisector
    ex, ey = field_at(DIPOLE, 1.0, 1.0)
    ux, uy = force_direction(DIPOLE, (1.0, 1.0))
    assert math.hypot(ux, uy) == pytest.approx(1.0)
    assert ux * ey - uy * ex == pytest.approx(0.0, abs=1e-12) and ux * ex + uy * ey > 0


def test_box_keeps_room_around_the_charges_and_matches_the_stage_shape():
    from colabgram.field.spec import MARGIN, field_box

    x0, x1, y0, y1 = field_box([[0, 0, 1]], aspect=1.0)
    assert (x0, x1, y0, y1) == pytest.approx((-MARGIN, MARGIN, -MARGIN, MARGIN))
    x0, x1, y0, y1 = field_box(DIPOLE, aspect=2.0)
    assert (x1 - x0) / (y1 - y0) == pytest.approx(2.0)
    assert x0 <= -2 - MARGIN and x1 >= 2 + MARGIN and y0 <= -MARGIN and y1 >= MARGIN
    x0, x1, y0, y1 = field_box(DIPOLE, aspect=0.5)  # tall stage: the box grows up and down
    assert (x0, x1) == pytest.approx((-2 - MARGIN, 2 + MARGIN)) and (y1 - y0) == pytest.approx(2 * (x1 - x0))


def test_lines_radiate_from_a_positive_charge():
    from colabgram.field.spec import charge_radius, field_box, field_lines

    box = field_box([[0, 0, 1]], aspect=1.0)
    lines = field_lines([[0, 0, 1]], 8, box)
    assert len(lines) == 8
    r = charge_radius(1)
    for line in lines:
        assert _dist(line[0], (0, 0)) == pytest.approx(r)
        assert [_dist(p, (0, 0)) for p in line] == sorted(_dist(p, (0, 0)) for p in line)  # outward
        x, y = line[-1]
        assert min(abs(x - box[0]), abs(x - box[1]), abs(y - box[2]), abs(y - box[3])) < 1e-9  # to the edge
    assert lines[0][1][1] == pytest.approx(0.0)  # the first line leaves along +x
    assert all(type(c) is float for line in lines for p in line for c in p)


def test_lines_converge_on_a_negative_charge():
    from colabgram.field.spec import charge_radius, field_box, field_lines

    box = field_box([[0, 0, -1]], aspect=1.0)
    lines = field_lines([[0, 0, -1]], 8, box)
    assert len(lines) == 8
    for line in lines:
        assert _dist(line[-1], (0, 0)) == pytest.approx(charge_radius(-1))  # they end on the charge
        assert [_dist(p, (0, 0)) for p in line] == sorted((_dist(p, (0, 0)) for p in line), reverse=True)


def test_dipole_lines_flow_from_plus_to_minus():
    from colabgram.field.spec import charge_radius, field_box, field_lines

    box = field_box(DIPOLE, aspect=16 / 9)
    lines = field_lines(DIPOLE, 8, box)
    plus, minus = (-2, 0), (2, 0)
    starts_at_plus = [line for line in lines if _dist(line[0], plus) == pytest.approx(charge_radius(1))]
    assert len(starts_at_plus) == 8
    ends_at_minus = [line for line in starts_at_plus if _dist(line[-1], minus) == pytest.approx(charge_radius(-1))]
    assert len(ends_at_minus) >= 3  # the axis line and its neighbours; wider ones leave the box
    assert not [line for line in lines if _dist(line[-1], plus) < 0.5]  # nothing flows into +
    axis = starts_at_plus[0]  # the line along the axis goes straight to -
    assert all(abs(y) < 1e-9 for _, y in axis) and _dist(axis[-1], minus) == pytest.approx(charge_radius(-1))
    assert field_lines(DIPOLE, 8, box) == lines  # deterministic


def test_lines_from_a_bigger_charge_and_from_far_away():
    from colabgram.field.spec import charge_radius, field_box, field_lines

    charges = [[-2, 0, 2], [2, 0, -1]]
    lines = field_lines(charges, 4, field_box(charges, aspect=1.5))
    assert sum(_dist(line[0], (-2, 0)) == pytest.approx(charge_radius(2)) for line in lines) == 8  # 4 per unit
    lone = [[-2, 0, 1], [2, 0, -2]]  # the - charge needs lines from far away, not only from +
    lines = field_lines(lone, 4, field_box(lone, aspect=1.5))
    into_minus = [line for line in lines if _dist(line[-1], (2, 0)) == pytest.approx(charge_radius(-2))]
    assert len(into_minus) > 4
    assert charge_radius(3) > charge_radius(2) > charge_radius(1) == charge_radius(-1)


def test_line_through_the_test_charge_follows_the_field():
    from colabgram.field.spec import field_box, force_direction, line_through

    box = field_box(DIPOLE, aspect=16 / 9)
    line = line_through(DIPOLE, (0.0, 1.5), box)
    assert any(_dist(p, (0.0, 1.5)) < 1e-9 for p in line)
    assert _dist(line[0], (-2, 0)) < 0.5 and _dist(line[-1], (2, 0)) < 0.5  # from + to -
    i = next(i for i, p in enumerate(line) if _dist(p, (0.0, 1.5)) < 1e-9)
    step = (line[i + 1][0] - line[i][0], line[i + 1][1] - line[i][1])
    ux, uy = force_direction(DIPOLE, (0.0, 1.5))
    assert step[0] * ux + step[1] * uy > 0


def test_trace_is_generic_over_any_field():
    """Any field function can be traced (0.8.0: a current's B field circles the wire)."""
    from colabgram.field.spec import trace

    def circling(x, y):
        return -y, x

    points = trace(circling, (1.0, 0.0), step=0.05, max_steps=40)
    assert len(points) == 41
    assert all(_dist(p, (0, 0)) == pytest.approx(1.0, abs=0.01) for p in points)
    assert points[1][1] > 0  # counterclockwise
    stopped = trace(circling, (1.0, 0.0), step=0.05, max_steps=40, end=lambda x, y: (x, y) if y > 0.5 else None)
    assert stopped[-1][1] > 0.5 and len(stopped) < 41


# -- magnets ---------------------------------------------------------------------------------
def test_magnets_face_each_other_and_move_by_their_poles():
    from colabgram.field.spec import BAR, magnet_force, magnets

    half = BAR[0] / 2
    assert magnets("single") == [(0.0, 0.0, 1.0, 0.0)]
    start = magnets("ns")
    assert [m[2] for m in start] == [1.0, 1.0]  # left N faces the right magnet's S
    assert [m[2] for m in magnets("nn")] == [1.0, -1.0]
    assert [m[2] for m in magnets("ss")] == [-1.0, 1.0]
    gap = start[1][0] - start[0][0] - 2 * half
    closer = magnets("ns", moved=True)
    apart = magnets("nn", moved=True)
    assert closer[1][0] - closer[0][0] - 2 * half < gap < apart[1][0] - apart[0][0] - 2 * half
    assert closer[1][0] - closer[0][0] - 2 * half > 0  # they never overlap
    assert magnets("ss", moved=True) == [(m[0], m[1], -m[2], m[3]) for m in apart]
    assert [magnet_force(f) for f in ("single", "ns", "nn", "ss")] == [None, "attract", "repel", "repel"]


def test_magnets_stack_vertically_on_tall_stages():
    from colabgram.field.spec import magnets

    flat, tall = magnets("ns"), magnets("ns", vertical=True)
    assert [(m[1], -m[0], m[3], -m[2]) for m in flat] == tall
    assert tall[0][1] > tall[1][1]  # the first magnet is on top, its N facing down


def test_magnet_poles_and_lines_run_from_north_to_south():
    from colabgram.field.spec import POLE, STEP, magnet_box, magnet_lines, magnet_poles, magnets

    assert magnet_poles([(0.0, 0.0, 1.0, 0.0)]) == [[POLE, 0.0, 1], [-POLE, 0.0, -1]]
    bars = magnets("single")
    box = magnet_box([bars], aspect=16 / 9)
    lines = magnet_lines(bars, 12, box)
    assert lines and lines == magnet_lines(bars, 12, box)
    for line in lines:  # from the N half (or from far away) to the S half (or far away)
        assert line[0][0] > 0 if _bar_gap(line[0], bars) <= STEP + 1e-9 else _on_edge(line[0], box)
        assert line[-1][0] < 0 if _bar_gap(line[-1], bars) <= STEP + 1e-9 else _on_edge(line[-1], box)
    loops = [line for line in lines if _bar_gap(line[0], bars) <= STEP + 1e-9 and _bar_gap(line[-1], bars) <= STEP + 1e-9]
    assert loops and all(max(abs(y) for _, y in line) > 0.5 for line in loops)  # N curves round to S
    assert [line for line in lines if not _bar_gap(line[0], bars) <= STEP + 1e-9]  # S also takes lines from far away


def _bar_gap(p, bars):
    """Distance from ``p`` to the nearest bar (0 inside one)."""
    from colabgram.field.spec import BAR

    gaps = []
    for cx, cy, nx, _ in bars:
        half_w, half_h = (BAR[0] / 2, BAR[1] / 2) if nx else (BAR[1] / 2, BAR[0] / 2)
        gaps.append(math.hypot(max(abs(p[0] - cx) - half_w, 0.0), max(abs(p[1] - cy) - half_h, 0.0)))
    return min(gaps)


def _on_edge(p, box):
    return min(abs(p[0] - box[0]), abs(p[0] - box[1]), abs(p[1] - box[2]), abs(p[1] - box[3])) < 1e-9


def _length(line):
    return sum(_dist(a, b) for a, b in zip(line, line[1:]))


STATES = [(f, moved) for f in ("single", "ns", "nn", "ss") for moved in (False, True) if f != "single" or not moved]


@pytest.mark.parametrize(("facing", "moved"), STATES)
def test_magnet_lines_show_only_their_visible_part_and_no_fragments(facing, moved):
    """A line starts and ends at a bar's edge (or the box edge): the part under a bar is not
    drawn, and what is left is never a tick-like fragment (e.g. in the gap of touching bars)."""
    from colabgram.field.spec import MIN_LINE, STEP, magnet_box, magnet_lines, magnets

    bars = magnets(facing, moved=moved)
    box = magnet_box([bars], aspect=16 / 9)
    lines = magnet_lines(bars, 12, box)
    assert lines
    for line in lines:
        assert _length(line) >= MIN_LINE
        for end in (line[0], line[-1]):
            balance = facing in ("nn", "ss") and abs(end[0]) < 2 * STEP and abs(end[1]) < 1e-9  # field is 0 midway
            assert 0 < _bar_gap(end, bars) <= STEP + 1e-9 or _on_edge(end, box) or balance


def _mirror_gap(a, b):
    """Largest distance from a point of ``a`` mirrored (x -> -x) to the polyline ``b``'s points."""
    return max(min(_dist((-x, y), q) for q in b) for x, y in a)


@pytest.mark.parametrize(("facing", "moved"), [s for s in STATES if s[0] != "ns"])
def test_magnet_field_is_mirror_symmetric(facing, moved):
    """single, nn and ss map onto themselves under x -> -x, and so must their lines."""
    from colabgram.field.spec import magnet_box, magnet_lines, magnets

    bars = magnets(facing, moved=moved)
    box = magnet_box([bars], aspect=16 / 9)
    lines = magnet_lines(bars, 12, box)
    for line in lines:
        assert min(_mirror_gap(line, other) for other in lines) < 0.1, line[0]
    xs = [p[0] for line in lines for p in line]
    assert min(xs) == pytest.approx(-max(xs), abs=0.05)


def test_magnet_box_holds_every_position():
    from colabgram.field.spec import BAR, magnet_box, magnets

    states = [magnets("nn"), magnets("nn", moved=True)]
    x0, x1, y0, y1 = magnet_box(states, aspect=2.0)
    far = max(abs(m[0]) for m in states[1]) + BAR[0] / 2
    assert x0 < -far and x1 > far and (x1 - x0) / (y1 - y0) == pytest.approx(2.0)


# -- handlers on the frameless layout scene ---------------------------------------------------
SAMPLES = [
    {"field_charges": {"charges": [[0, 0, 1]], "caption": "Las líneas salen de la carga positiva"}},
    {"field_charges": [[0, 0, -2]]},
    {"field_charges": {"charges": DIPOLE, "test": [0, 1.5], "caption": "La fuerza sigue la línea de campo"}},
    {"field_charges": {"charges": [[-2, 0, 1], [2, 0, 1]], "lines": 6}},
    {"field_magnets": {"facing": "single", "caption": "Las líneas van de N a S"}},
    {"field_magnets": "ns"},
    {"field_magnets": {"facing": "nn", "caption": "Polos iguales se repelen"}},
    {"field_magnets": {"facing": "ss", "move": False}},
]


def _run(make, fmt, scenes, theme="aurora", title=None):
    """Run ``scenes`` (after an optional title) on the layout scene; (director, stage per scene)."""
    from manim import config, tempconfig

    from colabgram.handlers import HANDLERS
    from colabgram.render import frame_settings

    raw = ([{"title": title}] if title else []) + scenes
    script = normalize_script({"format": fmt, "theme": theme, "scenes": raw})
    stages = []
    with tempconfig(frame_settings(fmt, "draft")):
        d = make(script)
        backdrop = {id(p) for m in d.scene.mobjects for p in m.get_family()}
        for item in script["scenes"]:
            if item["type"] == "title":
                d._title(**item["params"])
                continue
            d.retire_title()
            partial(HANDLERS[item["type"]], d)(**item["params"])
            live = {id(p) for p in d.stage.get_family()}
            drawn = {id(p) for m in d.scene.mobjects for p in m.get_family() if p.has_points()}
            assert not drawn - live - backdrop, item  # nothing replaced stays on the scene
            stages.append(d.stage.copy())
        frame = (config.frame_width, config.frame_height)
    return d, stages, frame


def _texts(mob):
    from manim import Text

    return [m for m in mob.get_family() if isinstance(m, Text)]


def _equations(mob):
    return [m for m in mob.get_family() if hasattr(m, "tex")]


def _overlap(a, b):
    return not (a.get_right()[0] <= b.get_left()[0] or b.get_right()[0] <= a.get_left()[0]
                or a.get_top()[1] <= b.get_bottom()[1] or b.get_top()[1] <= a.get_bottom()[1])


def _tag_equations(monkeypatch):
    from colabgram.field import handlers

    real = handlers.build_equation

    def tagged(tex, *args, **kwargs):
        eq, found = real(tex, *args, **kwargs)
        eq.tex, eq.natural = tex, eq.height / kwargs.get("scale", 1.8)
        return eq, found

    monkeypatch.setattr(handlers, "build_equation", tagged)


@pytest.mark.parametrize("fmt", FORMATS)
def test_every_sample_fits_its_card_in_the_frame_without_label_clashes(fmt, layout_director, monkeypatch):
    _tag_equations(monkeypatch)
    _, stages, (fw, fh) = _run(layout_director, fmt, SAMPLES)
    for raw, stage in zip(SAMPLES, stages):
        card = stage[0]
        assert -fw / 2 <= card.get_left()[0] and card.get_right()[0] <= fw / 2, raw
        assert -fh / 2 <= card.get_bottom()[1] and card.get_top()[1] <= fh / 2, raw
        labels = _texts(stage) + _equations(stage)  # N/S, F and captions; charge signs are strokes
        for label in labels:
            assert card.get_left()[0] <= label.get_left()[0] and label.get_right()[0] <= card.get_right()[0]
            assert card.get_bottom()[1] <= label.get_bottom()[1] and label.get_top()[1] <= card.get_top()[1]
        clashes = [(getattr(a, "text", getattr(a, "tex", "")), getattr(b, "text", getattr(b, "tex", "")))
                   for i, a in enumerate(labels) for b in labels[i + 1:]
                   if b not in a.get_family() and a not in b.get_family() and _overlap(a, b)]
        assert not clashes, (raw, clashes)


@pytest.mark.parametrize("fmt", FORMATS)
def test_card_stays_below_a_title(fmt, layout_director):
    for raw in (SAMPLES[2], SAMPLES[6]):
        from manim import tempconfig

        from colabgram.handlers import HANDLERS
        from colabgram.render import frame_settings

        script = normalize_script({"format": fmt, "scenes": [{"title": {"text": "Campos", "subtitle": "Líneas"}}, raw]})
        with tempconfig(frame_settings(fmt, "draft")):
            d = layout_director(script)
            d._title(**script["scenes"][0]["params"])
            HANDLERS[script["scenes"][1]["type"]](d, **script["scenes"][1]["params"])
        assert d.stage.get_top()[1] <= d.title.get_bottom()[1] - 0.1, raw


def test_charges_show_signs_lines_and_the_force_on_the_test_charge(layout_director, monkeypatch):
    _tag_equations(monkeypatch)
    from colabgram.field.spec import force_direction

    _, (stage,), _ = _run(layout_director, "landscape", [SAMPLES[2]])
    roles = [getattr(m, "field_role", None) for m in stage.get_family()]
    assert roles.count("charge") == 2 and roles.count("test") == 1 and roles.count("force") == 1
    assert roles.count("line") >= 8 and roles.count("head") == roles.count("line")
    force = next(m for m in stage.get_family() if getattr(m, "field_role", None) == "force")
    direction = force.get_end() - force.get_start()
    ux, uy = force_direction(DIPOLE, (0, 1.5))
    assert direction[0] * ux + direction[1] * uy > 0.99 * math.hypot(*direction[:2])
    assert "\\vec{F}" in [e.tex for e in _equations(stage)]


def test_magnets_show_n_and_s_and_end_where_their_poles_take_them(layout_director):
    _, stages, _ = _run(layout_director, "landscape", [SAMPLES[4], SAMPLES[5], SAMPLES[6]])
    for stage, bars in zip(stages, (1, 2, 2)):
        letters = [t.text for t in _texts(stage) if t.text in ("N", "S")]
        assert sorted(letters) == ["N"] * bars + ["S"] * bars
        assert [getattr(m, "field_role", None) for m in stage.get_family()].count("line") >= 4
    gaps = []
    for stage in stages[1:]:
        magnets = [m for m in stage.get_family() if getattr(m, "field_role", None) == "magnet"]
        left, right = sorted(magnets, key=lambda m: m.get_center()[0])
        gaps.append((right.get_left()[0] - left.get_right()[0]) / left.width)
    assert gaps[0] < 0.2 < gaps[1]  # N-S ended close together, N-N far apart


@pytest.mark.parametrize("fmt", FORMATS)
def test_single_magnet_is_centered_with_lines_on_both_sides(fmt, layout_director):
    d, (stage,), _ = _run(layout_director, fmt, [{"field_magnets": "single"}])
    card = stage[0]
    bar = next(m for m in stage.get_family() if getattr(m, "field_role", None) == "magnet")
    assert bar.get_center()[0] == pytest.approx(card.get_center()[0], abs=0.02)
    assert bar.get_center()[0] == pytest.approx(d.stage_center[0], abs=0.02)
    lines = [m for m in stage.get_family() if getattr(m, "field_role", None) == "line"]
    left = bar.get_center()[0] - min(m.get_left()[0] for m in lines)
    right = max(m.get_right()[0] for m in lines) - bar.get_center()[0]
    assert left == pytest.approx(right, rel=0.03)
    heads = [m for m in stage.get_family() if getattr(m, "field_role", None) == "head"]
    assert len(heads) == len(lines)
    mid = bar.get_center()[0]
    assert sum(h.get_center()[0] < mid - 0.05 for h in heads) == sum(h.get_center()[0] > mid + 0.05 for h in heads)


@pytest.mark.parametrize("raw", SAMPLES, ids=lambda raw: next(iter(raw)))
def test_text_stays_readable_at_480p(raw, layout_director, monkeypatch):
    """Labels keep font size 24 at the 854x480 landscape draft, captions 28."""
    _tag_equations(monkeypatch)
    d, (stage,), _ = _run(layout_director, "landscape", [raw], title={"text": "Campos", "subtitle": "Líneas"})
    from colabgram.mathtext import build_equation

    for label in _texts(stage):
        assert label.font_size >= 23.9, label.text
    for eq in _equations(stage):
        one, _ = build_equation("0", "#ffffff", [], "#ffffff", scale=1.0)
        per_scale = 24 * one.height / d.text("0", 24).height
        assert per_scale * eq.height / eq.natural >= 23.9, eq.tex
    body = next(iter(raw.values()))
    if isinstance(body, dict) and body.get("caption"):
        cap = next(t for t in _texts(stage) if t.text.replace("\n", "") == "".join(body["caption"].split()))
        assert cap.font_size >= 27.9


# -- templates -------------------------------------------------------------------------------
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
    assert any(scene["type"].startswith("field_") for scene in script["scenes"])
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


def test_electric_fields_shows_plus_minus_dipole_and_test_charge():
    shown = _scenes("electric_fields", "field_charges")
    signs = [tuple(sorted(c[2] > 0 for c in p["charges"])) for p in shown]
    assert (True,) in signs and (False,) in signs  # a lone + and a lone -
    dipoles = [p for p in shown if sorted(c[2] for c in p["charges"]) == [-1, 1]]
    assert dipoles and any(p["test"] for p in dipoles)


def test_magnets_shows_one_magnet_attraction_and_both_repulsions_without_math():
    assert [p["facing"] for p in _scenes("magnets", "field_magnets")] == ["single", "ns", "nn", "ss"]
    assert not [s for s in get_topic("magnets").script["scenes"] if s["type"] in ("equation", "axes")]


@pytest.mark.parametrize("topic_id", TOPICS)
def test_template_field_scenes_build_in_every_format(topic_id, layout_director):
    data = yaml.safe_load((ROOT / "src/colabgram/library/physics" / f"{topic_id}.yaml").read_text("utf-8"))
    scenes = [{k: v for k, v in s.items() if k != "say"} for s in data["scenes"]
              if next(k for k in s if k != "say").startswith("field_")]
    for fmt in FORMATS:
        _, stages, _ = _run(layout_director, fmt, scenes, theme=data["theme"])
        assert len(stages) == len(scenes)
