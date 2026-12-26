"""v0.5 geometry engine: primitives, helpers and Math templates (fast, no render)."""

from __future__ import annotations

import math
from pathlib import Path

import pytest
from matplotlib.mathtext import MathTextParser
from typer.testing import CliRunner

from colabgram import ScriptError, Video
from colabgram.cli import app
from colabgram.library import get_topic
from colabgram.primitives import PRIMITIVES, normalize_scene, serialize_scene
from colabgram.script import normalize_script

runner = CliRunner()
ROOT = Path(__file__).resolve().parents[1]
NAMES = (
    "geometry",
    "geometry_clock",
    "geometry_pythagoras",
    "geometry_rearrange",
    "geometry_halving",
    "geometry_unit_circle",
)
TEMPLATES = {
    "shapes_symmetry": ("primary", "math_primary_shapes_symmetry_shapes_symmetry"),
    "fractions_shapes": ("primary", "math_primary_fractions_shapes_fractions_as_sliced_shapes"),
    "clock_reading": ("primary", "math_primary_clock_reading_reading_a_clock"),
    "pythagorean_theorem": ("middle", "math_middle_pythagorean_theorem_the_pythagorean_theorem"),
    "area_triangle_circle": ("middle", "math_middle_area_triangle_circle_area_of_triangle_and_circle"),
    "geometric_series": ("high_school", "math_high_school_geometric_series_geometric_series"),
    "trig_unit_circle": ("high_school", "math_high_school_trig_unit_circle_trigonometry_the_unit_circle"),
}


# -- registration ----------------------------------------------------------------
def test_geometry_primitives_are_registered_with_engine_prefix():
    from colabgram.geometry.spec import PRIMITIVES as GEOMETRY

    assert tuple(p.name for p in GEOMETRY) == NAMES
    assert all(PRIMITIVES[name] is prim for name, prim in zip(NAMES, GEOMETRY))


def test_geometry_primitives_listed_by_cli():
    result = runner.invoke(app, ["primitives"])
    assert result.exit_code == 0
    for name in NAMES:
        assert f"\n{name} " in "\n" + result.output


def test_handlers_import_and_register():
    from colabgram.handlers import HANDLERS, load_extensions

    load_extensions()
    assert set(NAMES) <= set(HANDLERS)


# -- shorthand and defaults --------------------------------------------------------
@pytest.mark.parametrize(
    ("raw", "params"),
    [
        ({"geometry": "square"}, {"shape": "square", "reflect": 0, "rotate": False, "slices": None,
                                  "shade": None, "label": None, "color": "primary"}),
        ({"geometry_clock": "3:00"}, {"times": ["3:00"]}),
        ({"geometry_pythagoras": None}, {"legs": [3, 4], "grid": True}),
        ({"geometry_rearrange": "circle"}, {"proof": "circle", "pieces": 16}),
        ({"geometry_halving": None}, {"terms": 6, "whole": True}),
        ({"geometry_unit_circle": None}, {"turns": 1.0, "waves": True}),
    ],
)
def test_shorthand_and_defaults(raw, params):
    scene = normalize_scene(0, raw)
    assert scene == {"type": next(iter(raw)), "params": params}
    assert serialize_scene(scene) == {next(iter(raw)): {k: v for k, v in params.items()
                                                       if k in ("shape", "times", "proof")}}


def test_bounds_are_inclusive():
    assert normalize_scene(0, {"geometry": {"shape": "octagon", "reflect": 8}})["params"]["reflect"] == 8
    assert normalize_scene(0, {"geometry": {"shape": "circle", "slices": 12, "shade": 12}})["params"][
        "shade"] == 12
    assert normalize_scene(0, {"geometry_clock": ["12:59", "1:00"] + ["6:30"] * 4})["params"][
        "times"][0] == "12:59"
    assert normalize_scene(0, {"geometry_pythagoras": [1, 12]})["params"]["legs"] == [1, 12]
    assert normalize_scene(0, {"geometry_rearrange": {"proof": "circle", "pieces": 48}})["params"][
        "pieces"] == 48
    assert normalize_scene(0, {"geometry_halving": 10})["params"]["terms"] == 10
    assert normalize_scene(0, {"geometry_unit_circle": 0.25})["params"]["turns"] == 0.25


# -- every invalid parameter names the scene ----------------------------------------
TIMES_MSG = (
    "parameter 'times' must be a list of 1 to 6 quoted times like '3:00' "
    "(hours 1-12, minutes 00-59)"
)
LEGS_MSG = "parameter 'legs' must be a list of 2 integers between 1 and 12"
PIECES_MSG = "parameter 'pieces' must be an even integer between 4 and 48"


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ({"geometry": None}, "scene 1 (geometry): missing required parameter 'shape'"),
        ({"geometry": "star"}, "scene 1 (geometry): parameter 'shape' must be one of: "
                               "circle, triangle, square, rectangle, pentagon, hexagon, octagon"),
        ({"geometry": {"shape": "square", "reflect": 9}},
         "scene 1 (geometry): parameter 'reflect' must be an integer between 0 and 8"),
        ({"geometry": {"shape": "square", "reflect": 5}},
         "scene 1 (geometry): 'reflect' must be at most 4 for a square"),
        ({"geometry": {"shape": "rectangle", "reflect": 3}},
         "scene 1 (geometry): 'reflect' must be at most 2 for a rectangle"),
        ({"geometry": {"shape": "square", "rotate": "yes"}},
         "scene 1 (geometry): parameter 'rotate' must be true or false"),
        ({"geometry": {"shape": "circle", "slices": 1}},
         "scene 1 (geometry): parameter 'slices' must be an integer between 2 and 12"),
        ({"geometry": {"shape": "circle", "slices": 13}},
         "scene 1 (geometry): parameter 'slices' must be an integer between 2 and 12"),
        ({"geometry": {"shape": "hexagon", "slices": 3}},
         "scene 1 (geometry): 'slices' works only on a circle, square or rectangle"),
        ({"geometry": {"shape": "circle", "shade": 1}}, "scene 1 (geometry): 'shade' needs 'slices'"),
        ({"geometry": {"shape": "circle", "slices": 4, "shade": 5}},
         "scene 1 (geometry): 'shade' must be at most 'slices' (4)"),
        ({"geometry": {"shape": "circle", "slices": 4, "shade": 0}},
         "scene 1 (geometry): parameter 'shade' must be an integer between 1 and 12"),
        ({"geometry": {"shape": "circle", "label": ""}},
         "scene 1 (geometry): parameter 'label' must be a non-empty string"),
        ({"geometry": {"shape": "circle", "color": "red"}},
         "scene 1 (geometry): parameter 'color' must be one of: primary, secondary, accent"),
        ({"geometry": {"shape": "circle", "size": 2}},
         "scene 1 (geometry): unknown parameter 'size'; "
         "valid: shape, reflect, rotate, slices, shade, label, color"),
        ({"geometry_clock": None}, "scene 1 (geometry_clock): missing required parameter 'times'"),
        ({"geometry_clock": []}, f"scene 1 (geometry_clock): {TIMES_MSG}"),
        ({"geometry_clock": 180}, f"scene 1 (geometry_clock): {TIMES_MSG}"),  # YAML 3:00 unquoted
        ({"geometry_clock": ["13:00"]}, f"scene 1 (geometry_clock): {TIMES_MSG}"),
        ({"geometry_clock": ["0:30"]}, f"scene 1 (geometry_clock): {TIMES_MSG}"),
        ({"geometry_clock": ["3:60"]}, f"scene 1 (geometry_clock): {TIMES_MSG}"),
        ({"geometry_clock": ["3:5"]}, f"scene 1 (geometry_clock): {TIMES_MSG}"),
        ({"geometry_clock": ["3:00"] * 7}, f"scene 1 (geometry_clock): {TIMES_MSG}"),
        ({"geometry_pythagoras": [3]}, f"scene 1 (geometry_pythagoras): {LEGS_MSG}"),
        ({"geometry_pythagoras": [3, 13]}, f"scene 1 (geometry_pythagoras): {LEGS_MSG}"),
        ({"geometry_pythagoras": [3, 0]}, f"scene 1 (geometry_pythagoras): {LEGS_MSG}"),
        ({"geometry_pythagoras": [3, 4.5]}, f"scene 1 (geometry_pythagoras): {LEGS_MSG}"),
        ({"geometry_pythagoras": [3, True]}, f"scene 1 (geometry_pythagoras): {LEGS_MSG}"),
        ({"geometry_pythagoras": {"grid": 1}},
         "scene 1 (geometry_pythagoras): parameter 'grid' must be true or false"),
        ({"geometry_rearrange": None}, "scene 1 (geometry_rearrange): missing required parameter 'proof'"),
        ({"geometry_rearrange": "square"},
         "scene 1 (geometry_rearrange): parameter 'proof' must be one of: triangle, parallelogram, circle"),
        ({"geometry_rearrange": {"proof": "circle", "pieces": 2}}, f"scene 1 (geometry_rearrange): {PIECES_MSG}"),
        ({"geometry_rearrange": {"proof": "circle", "pieces": 15}}, f"scene 1 (geometry_rearrange): {PIECES_MSG}"),
        ({"geometry_rearrange": {"proof": "circle", "pieces": 50}}, f"scene 1 (geometry_rearrange): {PIECES_MSG}"),
        ({"geometry_halving": 1}, "scene 1 (geometry_halving): parameter 'terms' must be an integer between 2 and 10"),
        ({"geometry_halving": 11}, "scene 1 (geometry_halving): parameter 'terms' must be an integer between 2 and 10"),
        ({"geometry_halving": {"whole": "no"}},
         "scene 1 (geometry_halving): parameter 'whole' must be true or false"),
        ({"geometry_unit_circle": 0.1},
         "scene 1 (geometry_unit_circle): parameter 'turns' must be a number between 0.25 and 3"),
        ({"geometry_unit_circle": 4},
         "scene 1 (geometry_unit_circle): parameter 'turns' must be a number between 0.25 and 3"),
        ({"geometry_unit_circle": {"waves": "si"}},
         "scene 1 (geometry_unit_circle): parameter 'waves' must be true or false"),
    ],
)
def test_invalid_geometry_params(raw, message):
    with pytest.raises(ScriptError) as exc:
        normalize_scene(0, raw)
    assert str(exc.value) == message


def test_rejected_api_call_leaves_video_unchanged():
    v = Video()
    v.geometry("square", reflect=1)
    with pytest.raises(ScriptError, match=r"^scene 2 \(geometry_clock\): parameter 'times'"):
        v.geometry_clock(["25:00"])
    assert v.to_dict()["scenes"] == [{"geometry": {"shape": "square", "reflect": 1}}]


# -- round trips ------------------------------------------------------------------
SCRIPT = {
    "theme": "ink",
    "scenes": [
        {"geometry": {"shape": "square"}},
        {"geometry": {"shape": "pentagon", "reflect": 5, "rotate": True, "label": "cinco",
                      "color": "accent"}},
        {"geometry": {"shape": "circle", "slices": 4, "shade": 3}},
        {"geometry": {"shape": "rectangle", "slices": 2, "label": "mitades"}},
        {"geometry": {"shape": "square", "rotate": True}},
        {"geometry_pythagoras": {}},
        {"geometry_clock": {"times": ["3:00", "6:30", "9:15"]}},
        {"geometry_pythagoras": {"legs": [5, 12], "grid": False}},
        {"geometry_rearrange": {"proof": "circle", "pieces": 24}},
        {"geometry_rearrange": {"proof": "triangle"}},
        {"geometry_halving": {"terms": 4, "whole": False}},
        {"geometry_unit_circle": {"turns": 2.0, "waves": False}},
    ],
}


def test_round_trip_to_dict_from_dict():
    v = Video.from_dict(SCRIPT)
    assert v.to_dict() == SCRIPT
    assert Video.from_dict(v.to_dict()).to_dict() == SCRIPT


def test_round_trip_yaml(tmp_path):
    path = tmp_path / "g.yaml"
    path.write_text(Video.from_dict(SCRIPT).to_yaml(), encoding="utf-8")
    assert Video.from_yaml(path).to_dict() == SCRIPT


# -- deterministic values ---------------------------------------------------------------
def test_clock_hand_angles_and_forward_minutes():
    from colabgram.geometry.spec import hand_angles, minutes_between

    assert hand_angles("3:00") == (90.0, 0.0)
    assert hand_angles("6:30") == (195.0, 180.0)
    assert hand_angles("9:15") == (277.5, 90.0)
    assert hand_angles("12:00") == (0.0, 0.0)
    assert minutes_between("12:00", "3:00") == 180
    assert minutes_between("9:15", "3:00") == 345
    assert minutes_between("3:00", "3:00") == 0


def test_symmetry_axes_start_vertical():
    from colabgram.geometry.spec import rotation_angle, symmetry_axes

    assert symmetry_axes("square", 4) == pytest.approx([math.pi * k / 4 + math.pi / 2 for k in range(4)])
    assert symmetry_axes("triangle", 1) == pytest.approx([math.pi / 2])
    assert symmetry_axes("circle", 2) == pytest.approx([math.pi / 2, math.pi])
    assert rotation_angle("square") == pytest.approx(math.pi / 2)
    assert rotation_angle("hexagon") == pytest.approx(math.pi / 3)
    assert rotation_angle("rectangle") == pytest.approx(math.pi)


def test_pythagoras_and_series_numbers():
    from colabgram.geometry.spec import halving_sums, hypotenuse_tex, sum_tex

    assert hypotenuse_tex(3, 4) == "5"
    assert hypotenuse_tex(1, 1) == r"\sqrt{2}"
    assert halving_sums(4, True) == [(1, 1), (3, 2), (7, 4), (15, 8)]
    assert halving_sums(3, False) == [(1, 2), (3, 4), (7, 8)]
    assert sum_tex(1, 1) == "S = 1"
    assert sum_tex(7, 4) == r"S = \frac{7}{4} = 1.75"
    assert sum_tex(1023, 512) == r"S = \frac{1023}{512} \approx 1.998"


# -- layout without rendering: every format, glow and flat themes -------------------------
class _Renderer:
    time = 0.0


class _Camera:
    background_color = None


class _LayoutScene:
    """Jumps every animation to its end state without drawing a frame: only the layout runs."""

    def __init__(self):
        self.camera = _Camera()
        self.renderer = _Renderer()

    def add(self, *mobs):
        pass

    def remove(self, *mobs):
        pass

    def get_mobject_family_members(self):
        return []

    def play(self, *anims, **kwargs):
        from manim.animation.animation import prepare_animation

        for anim in map(prepare_animation, anims):
            anim._setup_scene(self)  # as Scene.play does (Succession needs it)
            anim.begin()
            anim.finish()

    def wait(self, *args, **kwargs):
        pass


def _stages(script: dict, fmt: str, media_dir: Path) -> tuple[list, tuple]:
    """Every stage the director clears (its end state), and the frame size."""
    from manim import config, tempconfig

    from colabgram.director import Director
    from colabgram.fonts import register_fonts
    from colabgram.render import frame_settings

    register_fonts()
    normalized = normalize_script({**script, "format": fmt})
    stages = []
    with tempconfig({**frame_settings(fmt, "draft"), "media_dir": str(media_dir)}):  # Text SVG cache
        d = Director(_LayoutScene(), normalized)
        original = d.clear_stage

        def clear_stage(*args, **kwargs):
            if d.stage is not None:
                stages.append(d.stage.copy())  # before the exit sweep moves it
            original(*args, **kwargs)

        d.clear_stage = clear_stage
        d.run(normalized["scenes"])
        frame = (config.frame_width, config.frame_height)
    return stages, frame


def _box(mob) -> tuple[float, float, float, float]:
    return mob.get_left()[0], mob.get_right()[0], mob.get_bottom()[1], mob.get_top()[1]


def _stage_boxes(script: dict, fmt: str, media_dir: Path) -> tuple[list[tuple[float, float, float, float]], tuple]:
    stages, frame = _stages(script, fmt, media_dir)
    return [_box(s) for s in stages], frame


def _overlap(a, b) -> bool:
    (l1, r1, b1, t1), (l2, r2, b2, t2) = _box(a), _box(b)
    return l1 < r2 and l2 < r1 and b1 < t2 and b2 < t1


@pytest.mark.parametrize("theme", ["aurora", "ink"])
@pytest.mark.parametrize("fmt", ["landscape", "vertical", "square"])
def test_every_primitive_lays_out_inside_the_frame(tmp_path, theme, fmt):
    script = {**SCRIPT, "theme": theme, "scenes": [{"title": "Geometría"}, *SCRIPT["scenes"]]}
    boxes, (fw, fh) = _stage_boxes(script, fmt, tmp_path)
    assert len(boxes) == len(SCRIPT["scenes"])
    for left, right, bottom, top in boxes:
        assert -fw / 2 < left and right < fw / 2, (left, right)
        assert -fh / 2 < bottom and top < fh / 2, (bottom, top)


# -- readable labels (L18: collisions and tiny text at 854x480) ------------------------
MIN_LABEL_H = 0.4  # screen units: 24 px at 480p; the engine's floor for labels


@pytest.mark.parametrize("fmt", ["landscape", "vertical", "square"])
@pytest.mark.parametrize("legs", [[3, 4], [5, 12]])
def test_pythagoras_side_labels_do_not_collide(tmp_path, legs, fmt):
    stages, _ = _stages({"scenes": [{"geometry_pythagoras": {"legs": legs}}]}, fmt, tmp_path)
    # stage: glow, triangle, side labels, then (square, area label) per side, formula, ring
    sides, areas = stages[0][2], [stages[0][4], stages[0][6], stages[0][8]]
    assert len(sides) == 3
    heights = [round(m.height, 2) for m in [*sides, *areas]]
    assert all(h >= MIN_LABEL_H for h in heights), heights
    for i, label in enumerate(sides):
        for other in sides[i + 1:]:
            assert not _overlap(label, other), (legs, i)
        for area in areas:
            assert not _overlap(label, area), (legs, i)


@pytest.mark.parametrize("fmt", ["landscape", "vertical", "square"])
def test_halving_drops_square_labels_too_small_to_read(tmp_path, fmt):
    stages, _ = _stages({"scenes": [{"geometry_halving": {"terms": 8}}]}, fmt, tmp_path)
    # stage: squares, then (cell, label) per term, last partial sum, total, ring
    tags = [stages[0][2 + 2 * k] for k in range(8)]
    shown = [t for t in tags if len(t.get_family()) > 1]
    assert 3 <= len(shown) < 8  # 1, 1/2, 1/4 stay; the smallest squares go unlabeled
    assert all(t.height >= MIN_LABEL_H for t in shown), [round(t.height, 2) for t in shown]


@pytest.mark.parametrize("whole", [True, False])
@pytest.mark.parametrize("fmt", ["landscape", "vertical", "square"])
def test_halving_total_spotlight_never_crosses_the_last_sum(tmp_path, fmt, whole):
    stages, _ = _stages({"scenes": [{"geometry_halving": {"terms": 8, "whole": whole}}]}, fmt, tmp_path)
    last_sum, ring = stages[0][-3], stages[0][-1]
    # the spotlight enters from 1.6x its size (style.spotlight): clear even then
    entering = ring.copy().scale(1.6)
    assert entering.get_top()[1] < last_sum.get_bottom()[1], (entering.get_top()[1],
                                                               last_sum.get_bottom()[1])


def test_every_shipped_highlight_is_isolated_without_latex(monkeypatch):
    """The mathtext fallback spotlights the highlighted part, never the whole equation."""
    import warnings

    from colabgram import mathtext
    from colabgram.library import topics

    monkeypatch.setattr(mathtext, "latex_available", lambda: False)
    checked = 0
    for topic_id, topic in topics().items():
        for scene in topic.script["scenes"]:
            params = scene["params"]
            if scene["type"] != "equation" or not params["highlight"]:
                continue
            with warnings.catch_warnings():
                warnings.simplefilter("error")
                group, found = mathtext.build_equation(params["tex"], "#ffffff",
                                                       params["highlight"], "#ff0000")
            assert found and len(group) > len(found), (topic_id, params["tex"])
            checked += 1
    assert checked >= 8


def test_quadratic_formula_spotlights_the_discriminant_on_its_own():
    scenes = get_topic("quadratic_formula").script["scenes"]
    spotlit = [s["params"] for s in scenes if s["type"] == "equation" and s["params"]["highlight"]]
    assert spotlit == [{"tex": r"\Delta = b^2 - 4ac", "highlight": ["b^2 - 4ac"],
                        "caption": "El discriminante decide cuántas soluciones hay"}]


# -- templates --------------------------------------------------------------------------
def _formulas(scenes: list[dict]) -> list[str]:
    out = []
    for scene in scenes:
        params = scene["params"]
        if scene["type"] == "equation":
            out.append(params["tex"])
        elif scene["type"] == "morph" and params["mode"] == "math":
            out.extend(params["steps"])
    return out


@pytest.mark.parametrize("topic_id", sorted(TEMPLATES))
def test_template_metadata_narration_and_engine(topic_id):
    topic = get_topic(topic_id)
    level, source = TEMPLATES[topic_id]
    assert (topic.category, topic.level, topic.source) == ("math", level, source)
    script = topic.script
    assert script["voice"]["engine"] == "edge"
    assert script["music"] is not None
    assert all(scene.get("say") for scene in script["scenes"])
    assert any(scene["type"].startswith("geometry") for scene in script["scenes"])
    parser = MathTextParser("path")
    for tex in _formulas(script["scenes"]):
        parser.parse(f"${tex}$")


@pytest.mark.parametrize("topic_id", sorted(TEMPLATES))
def test_template_passes_clg_check(tmp_path, topic_id):
    path = tmp_path / f"{topic_id}.yaml"
    assert runner.invoke(app, ["library", "new", topic_id, str(path)]).exit_code == 0
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 0, result.output
    assert result.stdout.startswith("ok: ")


def test_engine_doc_covers_every_primitive_and_param():
    doc = (ROOT / "docs/engines/geometry.md").read_text(encoding="utf-8")
    for name in NAMES:
        assert f"## `{name}`" in doc, name
        for param in PRIMITIVES[name].params:
            assert f"`{param.name}`" in doc, (name, param.name)
    for topic_id in TEMPLATES:
        assert topic_id in doc
