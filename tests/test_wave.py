"""colabgram.wave: rope waves, sound, two-source interference and the double slit
(v0.5.2 T3: S1, S3, S4).

Fast, no video: handlers run on the frameless layout fixture (conftest ``layout_director``).
"""

from __future__ import annotations

import math
import re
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

runner = CliRunner()
ROOT = Path(__file__).resolve().parents[1]
NAMES = ("wave", "wave_sound", "wave_sources", "wave_slits")
TOPICS = {
    "waves": ("middle", "physics_middle_waves_wave_properties"),
    "sound_as_waves": ("primary", "physics_primary_sound_as_waves_sound_as_waves"),
    "wave_interference": ("university",
                          "physics_university_wave_interference_wave_interference_double_slit"),
}
FORMATS = ["landscape", "vertical", "square"]
THEMES = ("aurora", "cyber", "synth", "ink", "neon", "candy")


# -- registration ----------------------------------------------------------------------
def test_wave_primitives_are_registered_listed_and_prefixed():
    assert set(NAMES) <= set(PRIMITIVES)
    from colabgram.wave.spec import PRIMITIVES as OWN

    assert [p.name for p in OWN] == list(NAMES)
    result = runner.invoke(app, ["primitives"])
    assert result.exit_code == 0
    for name in NAMES:
        assert f"\n{name} " in "\n" + result.output


# -- shorthand, defaults and round trips --------------------------------------------------
@pytest.mark.parametrize(("raw", "params"), [
    ({"wave": 2}, {"wavelength": 2.0, "amplitude": 1.0, "frequency": 2.0, "caption": None}),
    ({"wave_sound": 1.5}, {"wavelength": 1.5, "caption": None}),
    ({"wave_sources": 2}, {"separation": 2.0, "wavelength": 0.8, "caption": None}),
    ({"wave_slits": 2}, {"separation": 2.0, "wavelength": 0.5, "orders": 2, "caption": None}),
    ({"wave": None}, {"wavelength": 2.0, "amplitude": 1.0, "frequency": 2.0, "caption": None}),
    ({"wave_sound": {}}, {"wavelength": 1.5, "caption": None}),
])
def test_shorthand_and_defaults(raw, params):
    assert normalize_scene(0, raw) == {"type": next(iter(raw)), "params": params}


@pytest.mark.parametrize("raw", [
    {"wave": {"wavelength": 1, "amplitude": 0.3, "frequency": 0.5}},
    {"wave": {"wavelength": 3, "amplitude": 1.5, "frequency": 10}},
    {"wave_sound": 0.8},
    {"wave_sound": 2.5},
    {"wave_sources": {"separation": 1, "wavelength": 1}},  # 1 wavelength apart
    {"wave_sources": {"separation": 4, "wavelength": 0.8}},  # 5 wavelengths apart
    {"wave_slits": {"separation": 3, "wavelength": 0.5, "orders": 1}},  # 6 wavelengths apart
    {"wave_slits": {"separation": 2.4, "wavelength": 0.4, "orders": 3}},
])
def test_bounds_are_accepted(raw):
    assert normalize_scene(0, raw)["type"] == next(iter(raw))


@pytest.mark.parametrize("raw", [
    {"wave": {"wavelength": 1.5, "amplitude": 0.5, "frequency": 4, "caption": "Una cuerda"}},
    {"wave_sound": {"wavelength": 0.8, "caption": "Sonido agudo"}},
    {"wave_sources": {"separation": 3, "wavelength": 1}},
    {"wave_slits": {"separation": 2.5, "wavelength": 0.5, "orders": 1, "caption": "Young"}},
])
def test_wave_scenes_round_trip(raw):
    script = normalize_script({"scenes": [raw]})
    assert normalize_script(serialize_script(script)) == script


# -- validation: exact messages naming the scene -------------------------------------------
@pytest.mark.parametrize(("raw", "message"), [
    ({"wave": 0.9}, "scene 1 (wave): parameter 'wavelength' must be a number between 1 and 3"),
    ({"wave": 3.5}, "scene 1 (wave): parameter 'wavelength' must be a number between 1 and 3"),
    ({"wave": True}, "scene 1 (wave): parameter 'wavelength' must be a number between 1 and 3"),
    ({"wave": "2"}, "scene 1 (wave): parameter 'wavelength' must be a number between 1 and 3"),
    ({"wave": {"amplitude": 0.2}}, "scene 1 (wave): parameter 'amplitude' must be a number between 0.3 and 1.5"),
    ({"wave": {"amplitude": 2}}, "scene 1 (wave): parameter 'amplitude' must be a number between 0.3 and 1.5"),
    ({"wave": {"frequency": 0}}, "scene 1 (wave): parameter 'frequency' must be a number between 0.5 and 10"),
    ({"wave": {"frequency": 11}}, "scene 1 (wave): parameter 'frequency' must be a number between 0.5 and 10"),
    ({"wave": {"speed": 4}}, "scene 1 (wave): unknown parameter 'speed'; valid: wavelength, amplitude, frequency, caption"),
    ({"wave_sound": 0.5}, "scene 1 (wave_sound): parameter 'wavelength' must be a number between 0.8 and 2.5"),
    ({"wave_sound": 3}, "scene 1 (wave_sound): parameter 'wavelength' must be a number between 0.8 and 2.5"),
    ({"wave_sources": 0.5}, "scene 1 (wave_sources): parameter 'separation' must be a number between 1 and 4"),
    ({"wave_sources": {"wavelength": 0.3}},
     "scene 1 (wave_sources): parameter 'wavelength' must be a number between 0.4 and 1.5"),
    ({"wave_sources": {"separation": 1, "wavelength": 1.5}},
     "scene 1 (wave_sources): 'separation' must be 1 to 5 times 'wavelength' (got 1 / 1.5 = 0.667)"),
    ({"wave_sources": {"separation": 4, "wavelength": 0.5}},
     "scene 1 (wave_sources): 'separation' must be 1 to 5 times 'wavelength' (got 4 / 0.5 = 8)"),
    ({"wave_slits": {"orders": 0}}, "scene 1 (wave_slits): parameter 'orders' must be an integer between 1 and 3"),
    ({"wave_slits": {"orders": 4}}, "scene 1 (wave_slits): parameter 'orders' must be an integer between 1 and 3"),
    ({"wave_slits": {"orders": 1.5}}, "scene 1 (wave_slits): parameter 'orders' must be an integer between 1 and 3"),
    ({"wave_slits": {"separation": 5}}, "scene 1 (wave_slits): parameter 'separation' must be a number between 1 and 4"),
    ({"wave_slits": {"wavelength": 2}}, "scene 1 (wave_slits): parameter 'wavelength' must be a number between 0.4 and 1.5"),
    ({"wave_slits": {"separation": 1, "wavelength": 0.5}},
     "scene 1 (wave_slits): order 2 needs m·λ < d: 2 · 0.5 = 1 is not smaller than d = 1"),
    ({"wave_slits": {"separation": 3, "wavelength": 0.4, "orders": 1}},
     "scene 1 (wave_slits): 'separation' must be at most 6 times 'wavelength' so the bright bands "
     "stay apart (got 3 / 0.4 = 7.5)"),
    ({"wave_slits": {"separation": 2, "wavelength": 0.6}},
     "scene 1 (wave_slits): order 2 lands at y = 3.00, off the screen (|y| <= 2.5); use fewer orders, "
     "a smaller wavelength or a wider separation"),
])
def test_invalid_parameters_name_the_scene(raw, message):
    with pytest.raises(ScriptError) as exc:
        normalize_scene(0, raw)
    assert str(exc.value) == message


# -- values the renderer draws ---------------------------------------------------------------
def test_rope_speed_crests_troughs_and_marks():
    from colabgram.wave.spec import (
        ROPE_LENGTH, amplitude_tex, crests, lambda_tex, rope_marks, rope_y, speed_tex, troughs, wave_speed,
    )

    assert ROPE_LENGTH == 8.0
    assert wave_speed(2.0, 2.0) == 4.0 and wave_speed(0.5, 3.0) == 1.5
    assert speed_tex(2.0, 2.0) == "v = f \\cdot \\lambda = 2\\ \\mathrm{Hz} \\cdot 2\\ \\mathrm{m} = 4\\ \\mathrm{m/s}"
    assert speed_tex(3.0, 1.5) == "v = f \\cdot \\lambda = 3\\ \\mathrm{Hz} \\cdot 1.5\\ \\mathrm{m} = 4.5\\ \\mathrm{m/s}"
    assert lambda_tex(2.0) == "\\lambda = 2\\ \\mathrm{m}" and amplitude_tex(0.75) == "A = 0.75\\ \\mathrm{m}"
    assert crests(2.0) == [0.5, 2.5, 4.5, 6.5] and troughs(2.0) == [1.5, 3.5, 5.5, 7.5]
    assert crests(3.0) == [0.75, 3.75, 6.75] and troughs(3.0) == [2.25, 5.25]
    for x in crests(1.5):
        assert rope_y(x, 1.5, 0.8, 0.0) == pytest.approx(0.8)
        assert rope_y(x, 1.5, 0.8, 4 * math.pi) == pytest.approx(0.8)  # two periods later
    for x in troughs(1.5):
        assert rope_y(x, 1.5, 0.8, 0.0) == pytest.approx(-0.8)
    # travelling right: a quarter period later the crest has moved λ/4 to the right
    assert rope_y(0.5 + 0.5, 2.0, 1.0, math.pi / 2) == pytest.approx(1.0)
    assert rope_marks(2.0) == {"span": (0.5, 2.5), "crest": 6.5, "trough": 1.5, "particle": 2.5}
    assert rope_marks(3.0) == {"span": (0.75, 3.75), "crest": 6.75, "trough": 2.25, "particle": 3.75}
    parser = MathTextParser("path")
    for tex in (speed_tex(10.0, 3.0), lambda_tex(1.25), amplitude_tex(1.5)):
        parser.parse(f"${tex}$")


def test_air_stays_still_ahead_of_the_front_and_bunches_into_compressions():
    from colabgram.wave.spec import (
        SOUND_DISTANCE, air_layers, diaphragm, layer_density, sound_phases, sound_zones, zone_marks,
    )

    lam = 1.5
    still = air_layers(lam, 0.0)
    gap = lam / 8
    assert np.allclose(np.diff(still), gap) and still[0] == pytest.approx(gap)
    arrive, end = sound_phases(lam)
    assert arrive == pytest.approx(2 * math.pi * SOUND_DISTANCE / lam) and end == pytest.approx(arrive + 4 * math.pi)
    half = air_layers(lam, arrive / 2)  # the front is half way: the far half is still air
    front = SOUND_DISTANCE / 2
    far = [x for x, x0 in zip(half, still) if x0 > front]
    assert far == pytest.approx([x0 for x0 in still if x0 > front])
    moved = air_layers(lam, end)
    assert len(moved) == len(still) and max(moved) < SOUND_DISTANCE + 0.25 and all(np.diff(moved) > 0)
    zones = sound_zones(lam, end)
    dens = layer_density(moved, lam)
    assert layer_density(still, lam) == pytest.approx([1.0] * len(still))
    assert len(dens) == len(moved) and all(isinstance(v, float) for v in dens)
    nearest = lambda x: dens[int(np.argmin([abs(m - x) for m in moved]))]  # noqa: E731
    assert all(nearest(c) > 1.3 for c in zones["compressions"][1:-1])
    assert all(nearest(r) < 0.8 for r in zones["rarefactions"][1:-1])
    assert np.allclose(np.diff(zones["compressions"]), lam)
    c, r = zone_marks(lam, end)
    assert 2.5 <= c <= 5.5 and 2.5 <= r <= 5.5
    assert c in zones["compressions"] and r in zones["rarefactions"]
    assert diaphragm(lam, 0.0) == 0.0
    assert abs(diaphragm(lam, math.pi / 2)) == pytest.approx(0.6 * lam / (2 * math.pi))
    for wl in (0.8, 2.5):  # a labelled compression and rarefaction exist for every wavelength
        a, b = zone_marks(wl, sound_phases(wl)[1])
        assert 2.5 <= a <= 5.5 and 2.5 <= b <= 5.5


def test_two_sources_bright_and_dark_lines():
    from colabgram.wave.spec import (
        FIELD, antinodal, arc_segments, crest_radii, hyperbola, nodal, path_difference, source_intensity,
    )

    assert FIELD == (5.0, 2.5)
    assert antinodal(2.0, 0.8) == [-2, -1, 0, 1, 2]
    assert nodal(2.0, 0.8) == [-1.5, -0.5, 0.5, 1.5]
    assert antinodal(1.0, 1.0) == [0] and nodal(1.0, 1.0) == [-0.5, 0.5]
    for order in (*antinodal(2.0, 0.8), *nodal(2.0, 0.8)):
        points = hyperbola(order * 0.8, 2.0)
        assert len(points) >= 2 and points[0][0] == pytest.approx(0.0)
        for x, y in points:
            assert path_difference(x, y, 2.0) == pytest.approx(order * 0.8, abs=1e-9)
            assert 0 <= x <= FIELD[0] + 1e-9 and abs(y) <= FIELD[1] + 1e-9
            expected = 1.0 if float(order).is_integer() else 0.0
            assert source_intensity(x, y, 2.0, 0.8) == pytest.approx(expected, abs=1e-9)
    assert hyperbola(0.0, 2.0) == [(0.0, 0.0), (FIELD[0], 0.0)]
    assert crest_radii(0.0, 0.8, 6.0) == []
    assert crest_radii(2 * math.pi * 2.5, 0.8, 6.0) == pytest.approx([2.0, 1.2, 0.4])
    assert crest_radii(2 * math.pi * 10, 0.8, 6.0)[0] <= 6.0
    for seg in arc_segments(0.0, 1.0, 3.0):
        for x, y in seg:
            assert math.hypot(x, y - 1.0) == pytest.approx(3.0)
            assert 0 <= x <= FIELD[0] + 1e-9 and abs(y) <= FIELD[1] + 1e-9
    assert len(arc_segments(0.0, 1.0, 3.0)) == 1  # leaves through the top: one piece below it
    assert len(arc_segments(0.0, 0.0, 3.0)) == 1 and arc_segments(0.0, 0.0, 9.0) == []


def test_double_slit_orders_intensity_and_lines():
    from colabgram.wave.spec import SLIT_SCREEN, order_tex, plane_crests, slit_intensity, slit_lines, slit_orders

    assert SLIT_SCREEN == 4.0
    orders = slit_orders(2.0, 0.5, 2)
    assert [m for m, _ in orders] == [-2, -1, 0, 1, 2]
    ys = dict(orders)
    assert ys[0] == 0.0 and ys[1] == pytest.approx(4 * math.tan(math.asin(0.25)))
    assert ys[-2] == pytest.approx(-ys[2]) and ys[2] == pytest.approx(4 * math.tan(math.asin(0.5)))
    assert slit_intensity(0.0, 2.0, 0.5) == pytest.approx(1.0)
    at = lambda order: SLIT_SCREEN * math.tan(math.asin(order * 0.5 / 2.0))  # noqa: E731
    for m, y in orders:  # each maximum is brighter than a quarter order away, darker going out
        assert y == pytest.approx(at(m))
        assert slit_intensity(y, 2.0, 0.5) > slit_intensity(at(m + 0.25), 2.0, 0.5)
        assert slit_intensity(y, 2.0, 0.5) > slit_intensity(at(m - 0.25), 2.0, 0.5)
    assert slit_intensity(ys[1], 2.0, 0.5) < 1.0 and slit_intensity(ys[2], 2.0, 0.5) < slit_intensity(ys[1], 2.0, 0.5)
    dark = SLIT_SCREEN * math.tan(math.asin(0.5 * 0.5 / 2.0))  # half an order: path difference λ/2
    assert slit_intensity(dark, 2.0, 0.5) == pytest.approx(0.0, abs=1e-12)
    assert slit_lines(2.0, 0.5) == ["d \\cdot \\sin\\theta = m\\lambda", "m = 1:\\ \\sin\\theta_1 = \\lambda / d",
                                    "\\sin\\theta_1 = 0.5 / 2 = 0.25"]
    assert [order_tex(m) for m in (-1, 0, 2)] == ["m = -1", "m = 0", "m = 2"]
    assert plane_crests(0.0, 0.5, 2.0) == pytest.approx([0.0, -0.5, -1.0, -1.5, -2.0])
    assert plane_crests(2 * math.pi * 0.25, 0.5, 2.0) == pytest.approx([-0.375, -0.875, -1.375, -1.875])
    parser = MathTextParser("path")
    for tex in (*slit_lines(3.0, 0.75), order_tex(-3)):
        parser.parse(f"${tex}$")


def test_slit_condition_renders_with_a_dot_between_d_and_sin():
    """Without LaTeX, mathtext drops the space in "d \\sin": the condition must still read d·sinθ = mλ,
    wider than the run-together "dsinθ = mλ"."""
    from matplotlib.textpath import TextPath

    from colabgram.wave.spec import slit_lines

    condition = slit_lines(2.0, 0.5)[0]
    assert condition == "d \\cdot \\sin\\theta = m\\lambda"
    width = TextPath((0, 0), f"${condition}$", size=10).get_extents().width
    tight = TextPath((0, 0), "$d\\sin\\theta = m\\lambda$", size=10).get_extents().width
    assert width > tight + 3


# -- handlers on the frameless layout fixture ------------------------------------------------
CASES = [
    ("wave", {"wavelength": 2, "amplitude": 1, "frequency": 2, "caption": "Una onda transversal en una cuerda"}),
    ("wave", {"wavelength": 1, "amplitude": 1.5, "frequency": 10}),
    ("wave", {"wavelength": 3, "amplitude": 0.3, "frequency": 0.5}),
    ("wave_sound", {"wavelength": 1.5, "caption": "El aire se aprieta y se estira"}),
    ("wave_sound", {"wavelength": 0.8}),
    ("wave_sound", {"wavelength": 2.5}),
    ("wave_sources", {"separation": 2, "wavelength": 0.8, "caption": "Dos fuentes en fase"}),
    ("wave_sources", {"separation": 4, "wavelength": 0.8}),
    ("wave_sources", {"separation": 1, "wavelength": 1}),
    ("wave_slits", {"separation": 2, "wavelength": 0.5, "orders": 2, "caption": "Franjas en la pantalla"}),
    ("wave_slits", {"separation": 3, "wavelength": 0.5, "orders": 1}),
    ("wave_slits", {"separation": 2.4, "wavelength": 0.4, "orders": 3}),
]


def _run(make, fmt, kind, raw, theme="aurora", play=None):
    """Director after the ``kind`` scene laid out in ``fmt`` (the stage has the whole frame)."""
    from manim import config, tempconfig

    from colabgram.handlers import HANDLERS
    from colabgram.render import frame_settings

    script = normalize_script({"format": fmt, "theme": theme, "scenes": [{kind: raw}]})
    with tempconfig(frame_settings(fmt, "draft")):
        d = make(script)
        backdrop = {id(p) for m in d.scene.mobjects for p in m.get_family()}
        if play is not None:
            d.play = partial(play, d)
            d.scene.remove = partial(_remove_like_manim, d.scene)
        HANDLERS[kind](d, **script["scenes"][0]["params"])
        frame = (config.frame_width, config.frame_height)
    d.backdrop = backdrop
    return d, frame


def _remove_like_manim(scene, *mobs):
    """As Scene.remove: a removed part also leaves the groups holding it (a pen tip)."""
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

    scene.mobjects = strip(scene.mobjects)


def _texts(mob):
    from manim import Text

    return [m for m in mob.get_family() if isinstance(m, Text)]


def _labels(mob):
    """Every word or formula drawn: Text and the mathtext the handlers tag ``wave_role``."""
    return [m for m in mob.get_family() if getattr(m, "wave_role", None) in ("label", "formula")]


def _strokes(mob, labels):
    """Points along every visible stroke that is not a label (ropes, arcs, arrows, barriers).
    Faint strokes (opacity < 0.5: the dimmed wave field) and fills are backgrounds."""
    glyphs = {id(g) for label in labels for g in label.get_family()}
    out = [np.zeros((0, 3))]
    for part in mob.get_family():
        if id(part) in glyphs or not part.has_points() or part.submobjects:
            continue
        if part.get_stroke_width() < 1 or part.get_stroke_opacity() < 0.5:
            continue
        pts = part.points
        steps = np.linspace(0, 1, 9)[:, None, None]
        out.append((pts[:-1][None] * (1 - steps) + pts[1:][None] * steps).reshape(-1, 3))
    return np.concatenate(out)


def _box(m, pad=0.0):
    return (m.get_left()[0] - pad, m.get_bottom()[1] - pad, m.get_right()[0] + pad, m.get_top()[1] + pad)


def _name(label):
    return getattr(label, "wave_text", "?")


@pytest.mark.parametrize("fmt", FORMATS)
@pytest.mark.parametrize(("kind", "raw"), CASES)
def test_stage_fits_the_frame_and_no_label_overlaps(kind, raw, fmt, layout_director):
    d, (fw, fh) = _run(layout_director, fmt, kind, raw)
    stage = d.stage
    assert -fw / 2 <= stage.get_left()[0] and stage.get_right()[0] <= fw / 2
    assert -fh / 2 <= stage.get_bottom()[1] and stage.get_top()[1] <= fh / 2
    labels = _labels(stage)
    assert len(labels) >= 3
    boxes = [_box(t) for t in labels]
    for i, a in enumerate(boxes):  # no label overlaps another label
        for j in range(i + 1, len(boxes)):
            b = boxes[j]
            assert a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1], (_name(labels[i]), _name(labels[j]))
    pts = _strokes(stage, labels)
    assert len(pts)
    for label, (x0, y0, x1, y1) in zip(labels, boxes):  # ...nor a rope, arc, arrow or barrier
        inside = (pts[:, 0] > x0 - 0.02) & (pts[:, 0] < x1 + 0.02) & (pts[:, 1] > y0 - 0.02) & (pts[:, 1] < y1 + 0.02)
        assert not inside.any(), (_name(label), pts[inside][:3])


def _size(d, label):
    """Font size a label shows at after the fit: Text from its first glyph; a formula from
    the font size of its build scale (a mathtext "0" against a Text "0") times its shrink."""
    if label.wave_role == "formula":
        from colabgram.mathtext import build_equation

        one, _ = build_equation("0", "#ffffff", [], "#ffffff", scale=1.0)
        per_scale = 24 * one.height / d.text("0", 24).height
        return per_scale * label.wave_scale * label.height / label.wave_height
    return 100 * label[0].height / d.text(label.text[0], 100).height


@pytest.mark.parametrize(("kind", "raw"), CASES)
def test_labels_and_captions_stay_readable_in_landscape(kind, raw, layout_director):
    d, _ = _run(layout_director, "landscape", kind, raw)
    caption = "".join(raw.get("caption", "").split())
    texts = _texts(d.stage)
    assert any(t.text == caption for t in texts) == bool(caption)
    for label in _labels(d.stage):
        floor = 28 if caption and getattr(label, "text", None) == caption else 24
        assert _size(d, label) >= floor - 1e-6, (_name(label), _size(d, label))


@pytest.mark.parametrize("theme", THEMES)
def test_every_primitive_builds_in_every_theme(theme, layout_director):
    from colabgram.themes import get_theme

    colors = {c.lower() for c in vars(get_theme(theme)).values() if isinstance(c, str) and c.startswith("#")}
    for kind, raw in CASES[::3]:
        d, _ = _run(layout_director, "square", kind, raw, theme=theme)
        for part in d.stage.get_family():
            if part.has_points() and part.get_stroke_width() > 0 and part.get_stroke_opacity() > 0:
                assert part.get_stroke_color().to_hex().lower() in colors | {"#ffffff"}, (kind, part)


def _probe(record, d, *anims, run_time=None):
    """Play like manim's Cairo renderer, recording how many parts with points are drawn at
    alpha 0.5 (an animation that rebuilds a wave must not leave old copies behind)."""
    from manim.animation.animation import prepare_animation
    from manim.utils.family import extract_mobject_family_members

    prepared = [prepare_animation(a) for a in anims]
    for anim in prepared:
        anim._setup_scene(d.scene)
        anim.begin()
        if anim.mobject not in d.scene.mobjects:
            d.scene.add(anim.mobject)
    for anim in prepared:
        anim.interpolate(0.5)
    record.append(len(extract_mobject_family_members(d.scene.mobjects, only_those_with_points=True)))
    for anim in prepared:
        anim.interpolate(1.0)
        anim.finish()
        anim.clean_up_from_scene(d.scene)


@pytest.mark.parametrize(("kind", "raw"), CASES[::3])
def test_everything_left_on_the_scene_belongs_to_the_stage(kind, raw, layout_director):
    """The stage exit must take every part with it: nothing drawn stays outside d.stage."""
    seen = []
    d, _ = _run(layout_director, "landscape", kind, raw, play=partial(_probe, seen))
    assert len(seen) >= 4
    live = {id(p) for p in d.stage.get_family()}
    drawn = {id(p) for m in d.scene.mobjects for p in m.get_family() if p.has_points()}
    assert not (drawn - live - d.backdrop)


def _shown(d):
    return [_name(label) for label in _labels(d.stage)]


def test_rope_labels_wavelength_amplitude_crest_trough_and_speed(layout_director):
    from colabgram.wave.spec import amplitude_tex, lambda_tex, speed_tex

    d, _ = _run(layout_director, "landscape", "wave", {"wavelength": 2, "amplitude": 1, "frequency": 2})
    shown = _shown(d)
    for label in ("cresta", "valle", lambda_tex(2.0), amplitude_tex(1.0), speed_tex(2.0, 2.0)):
        assert label in shown, (label, shown)


def test_rope_wave_travels_and_ends_with_crests_where_the_labels_say(layout_director):
    d, _ = _run(layout_director, "landscape", "wave", {"wavelength": 2, "amplitude": 1, "frequency": 2})
    rope = next(m for m in d.stage.get_family() if getattr(m, "wave_role", None) == "rope")
    crest = next(m for m in _labels(d.stage) if _name(m) == "cresta")
    trough = next(m for m in _labels(d.stage) if _name(m) == "valle")
    pts = rope.points
    top = pts[np.argmin(np.abs(pts[:, 0] - crest.get_center()[0]))]
    low = pts[np.argmin(np.abs(pts[:, 0] - trough.get_center()[0]))]
    assert top[1] == pytest.approx(pts[:, 1].max(), abs=0.02) and crest.get_bottom()[1] > top[1]
    assert low[1] == pytest.approx(pts[:, 1].min(), abs=0.02) and trough.get_top()[1] < low[1]


def test_sound_labels_speaker_ear_compression_and_rarefaction(layout_director):
    d, _ = _run(layout_director, "landscape", "wave_sound", {"wavelength": 1.5})
    shown = " ".join(_shown(d))
    for word in ("altavoz", "oído", "compresión", "rarefacción", "denso", "disperso"):
        assert word in shown, (word, shown)
    ear = next(m for m in d.stage.get_family() if getattr(m, "wave_role", None) == "ear")
    arcs = [m for m in d.stage.get_family() if getattr(m, "wave_role", None) == "air" and m.has_points()]
    assert arcs and max(a.get_right()[0] for a in arcs) < ear.get_left()[0]  # the wave reaches the ear


def test_sources_show_bright_and_dark_lines_with_a_legend(layout_director):
    from colabgram.wave.spec import antinodal, nodal

    d, _ = _run(layout_director, "landscape", "wave_sources", {"separation": 2, "wavelength": 0.8})
    roles = [getattr(m, "wave_role", None) for m in d.stage.get_family()]
    assert roles.count("bright") == len(antinodal(2.0, 0.8)) and roles.count("dark") == len(nodal(2.0, 0.8))
    shown = " ".join(_shown(d))
    for word in ("constructiva", "destructiva", "S_1", "S_2"):
        assert word in shown, (word, shown)
    assert roles.count("band") >= 20  # the screen strip: bright and dark bands


def test_slits_show_the_orders_and_the_maximum_condition(layout_director):
    from colabgram.wave.spec import order_tex, slit_lines

    d, _ = _run(layout_director, "landscape", "wave_slits", {"separation": 2, "wavelength": 0.5, "orders": 2})
    shown = _shown(d)
    for label in (*slit_lines(2.0, 0.5), *(order_tex(m) for m in range(-2, 3)), "d", "\\theta",
                  "rendijas", "pantalla"):
        assert label in shown, (label, shown)
    orders = {_name(m): m for m in _labels(d.stage) if _name(m).startswith("m = ")}
    ys = [orders[order_tex(m)].get_center()[1] for m in range(-2, 3)]
    assert ys == sorted(ys)  # m grows upwards, as the drawn angle θ


# -- templates -----------------------------------------------------------------------------
def _math(script):
    from colabgram.wave.spec import amplitude_tex, lambda_tex, slit_lines, speed_tex

    for scene in script["scenes"]:
        p = scene["params"]
        if scene["type"] == "equation":
            yield p["tex"]
        if scene["type"] == "wave":
            yield from (speed_tex(p["frequency"], p["wavelength"]), lambda_tex(p["wavelength"]),
                        amplitude_tex(p["amplitude"]))
        if scene["type"] == "wave_slits":
            yield from slit_lines(p["separation"], p["wavelength"])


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
    assert any(scene["type"].startswith("wave") for scene in script["scenes"])
    parser = MathTextParser("path")
    for tex in _math(script):
        parser.parse(f"${tex}$")
    path = tmp_path / f"{topic_id}.yaml"
    assert runner.invoke(app, ["library", "new", topic_id, str(path)]).exit_code == 0
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 0, result.output


def test_templates_alternate_dark_and_blue_themes():
    assert [get_topic(t).script["theme"] for t in TOPICS] == ["aurora", "cyber", "aurora"]
    assert set(TOPICS) <= set(topics(category="physics"))


def _scenes(topic_id, kind):
    return [s["params"] for s in get_topic(topic_id).script["scenes"] if s["type"] == kind]


def test_waves_topic_shows_the_rope_and_v_equals_f_lambda():
    ropes = _scenes("waves", "wave")
    assert ropes and len({p["frequency"] * p["wavelength"] for p in ropes}) == 1  # same rope, same speed
    says = " ".join(s["say"] for s in get_topic("waves").script["scenes"]).lower()
    for word in ("cresta", "valle", "amplitud", "longitud de onda", "frecuencia"):
        assert word in says, word


def test_sound_topic_reaches_the_ear_with_compressions_and_rarefactions():
    assert _scenes("sound_as_waves", "wave_sound")
    says = " ".join(s["say"] for s in get_topic("sound_as_waves").script["scenes"]).lower()
    for word in ("compresi", "rarefacci", "oído", "altavoz"):
        assert word in says, word


def test_interference_topic_goes_from_two_sources_to_the_double_slit():
    kinds = [s["type"] for s in get_topic("wave_interference").script["scenes"]]
    assert kinds.index("wave_sources") < kinds.index("wave_slits")
    says = " ".join(s["say"] for s in get_topic("wave_interference").script["scenes"]).lower()
    for word in ("constructiva", "destructiva", "rendija", "en fase"):
        assert word in says, word


@pytest.mark.parametrize("topic_id", TOPICS)
def test_template_wave_scenes_build_in_every_format(topic_id, layout_director):
    data = yaml.safe_load((ROOT / "src/colabgram/library/physics" / f"{topic_id}.yaml").read_text("utf-8"))
    scenes = [s for s in data["scenes"] if next(iter(k for k in s if k != "say")).startswith("wave")]
    assert scenes
    for scene in scenes:
        kind = next(k for k in scene if k != "say")
        for fmt in FORMATS:
            d, (fw, fh) = _run(layout_director, fmt, kind, scene[kind], theme=data["theme"])
            assert -fw / 2 <= d.stage.get_left()[0] and d.stage.get_right()[0] <= fw / 2
            assert -fh / 2 <= d.stage.get_bottom()[1] and d.stage.get_top()[1] <= fh / 2
            if fmt == "landscape":
                caption = "".join(scene[kind].get("caption", "").split())
                for label in _labels(d.stage):
                    floor = 28 if caption and getattr(label, "text", None) == caption else 24
                    assert _size(d, label) >= floor - 1e-6, (_name(label), _size(d, label))


# -- docs ---------------------------------------------------------------------------------
def test_engine_doc_covers_primitives_templates_and_its_example_validates():
    doc = (ROOT / "docs/engines/wave.md").read_text(encoding="utf-8")
    for name in (*NAMES, *TOPICS):
        assert f"`{name}`" in doc, name
    for name in NAMES:
        for param in PRIMITIVES[name].param_map:
            assert f"| `{param}` |" in doc, (name, param)
    blocks = re.findall(r"```yaml\n(.*?)```", doc, re.S)
    assert blocks
    script = normalize_script(yaml.safe_load(blocks[0]))
    assert {s["type"] for s in script["scenes"]} >= set(NAMES)
