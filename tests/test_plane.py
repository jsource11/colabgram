"""colabgram.plane: vectors, matrix transformations, eigenvectors and complex rotations (fast, no render)."""

from __future__ import annotations

import math

import pytest
from matplotlib.mathtext import MathTextParser
from typer.testing import CliRunner

from colabgram import ScriptError, Video
from colabgram.cli import app
from colabgram.library import get_topic, topics
from colabgram.primitives import PRIMITIVES, normalize_scene, serialize_scene
from colabgram.script import normalize_script, serialize_script

runner = CliRunner()
NAMES = ("plane_vectors", "plane_matrix", "plane_complex")
TEMPLATES = {
    "vectors_2d": ("high_school", "math_high_school_vectors_2d_vectors_in_2d"),
    "matrix_transformations": (
        "university", "math_university_matrix_transformations_matrix_transformations_in_2d"
    ),
    "eigenvalues_eigenvectors": (
        "university", "math_university_eigenvalues_eigenvectors_eigenvalues_eigenvectors"
    ),
    "complex_numbers": (
        "university", "math_university_complex_numbers_complex_numbers_as_rotations"
    ),
}


def error(raw):
    with pytest.raises(ScriptError) as exc:
        normalize_scene(0, raw)
    return str(exc.value)


# -- registration -----------------------------------------------------------------
def test_plane_primitives_are_registered_and_listed():
    assert set(NAMES) <= set(PRIMITIVES)
    result = runner.invoke(app, ["primitives"])
    assert result.exit_code == 0
    for name in NAMES:
        assert f"\n{name} " in "\n" + result.stdout


def test_plane_handlers_are_registered():
    from colabgram.handlers import HANDLERS, load_extensions

    load_extensions()
    assert set(NAMES) <= set(HANDLERS)


# -- shorthand and defaults ---------------------------------------------------------
def test_plane_vectors_shorthand_and_defaults():
    assert normalize_scene(0, {"plane_vectors": [[3, 2]]}) == {
        "type": "plane_vectors",
        "params": {"vectors": [[3.0, 2.0]], "labels": [], "op": "show", "factor": 2.0,
                   "components": False, "caption": None},
    }


def test_plane_matrix_shorthand_and_defaults():
    assert normalize_scene(0, {"plane_matrix": [[0, -1], [1, 0]]}) == {
        "type": "plane_matrix",
        "params": {"matrix": [[0.0, -1.0], [1.0, 0.0]], "vectors": [], "eigen": False,
                   "caption": None},
    }


def test_plane_complex_shorthand_and_defaults():
    assert normalize_scene(0, {"plane_complex": [2, 1]}) == {
        "type": "plane_complex",
        "params": {"z": [2.0, 1.0], "by": [0.0, 1.0], "times": 1, "circle": False,
                   "label": None, "caption": None},
    }


def test_bounds_are_inclusive():
    p = normalize_scene(0, {"plane_vectors": {"vectors": [[-6, 6]] * 4, "op": "show"}})["params"]
    assert p["vectors"] == [[-6.0, 6.0]] * 4
    p = normalize_scene(0, {"plane_vectors": {"vectors": [[1, 0]], "op": "scale", "factor": -3}})
    assert p["params"]["factor"] == -3.0
    assert normalize_scene(0, {"plane_matrix": [[4, -4], [0, 0]]})["params"]["matrix"] == [
        [4.0, -4.0], [0.0, 0.0]
    ]
    p = normalize_scene(0, {"plane_complex": {"z": [1, 0], "by": [-2, 0], "times": 3}})["params"]
    assert (p["by"], p["times"]) == ([-2.0, 0.0], 3)


# -- every invalid parameter names the scene -------------------------------------------
VECTORS_MSG = "must be a list of 1 to 4 nonzero vectors [x, y], numbers between -6 and 6"
EXTRA_MSG = "must be a list of up to 4 nonzero vectors [x, y], numbers between -6 and 6"
MATRIX_MSG = "must be a 2x2 matrix [[a, b], [c, d]], numbers between -4 and 4"
Z_MSG = "must be a nonzero complex number [re, im], numbers between -4 and 4"
BY_MSG = "must be a nonzero complex number [re, im], numbers between -2 and 2"
LABELS_MSG = "must be a list of math labels that parse without LaTeX, e.g. '\\vec{v}'"
LABEL_MSG = "must be a math label that parses without LaTeX, e.g. 'e^{i\\pi} = -1'"


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ({"plane_vectors": None}, "scene 1 (plane_vectors): missing required parameter 'vectors'"),
        ({"plane_vectors": []}, f"scene 1 (plane_vectors): parameter 'vectors' {VECTORS_MSG}"),
        ({"plane_vectors": [[1, 1]] * 5}, f"scene 1 (plane_vectors): parameter 'vectors' {VECTORS_MSG}"),
        ({"plane_vectors": [3, 2]}, f"scene 1 (plane_vectors): parameter 'vectors' {VECTORS_MSG}"),
        ({"plane_vectors": [[0, 0]]}, f"scene 1 (plane_vectors): parameter 'vectors' {VECTORS_MSG}"),
        ({"plane_vectors": [[7, 0]]}, f"scene 1 (plane_vectors): parameter 'vectors' {VECTORS_MSG}"),
        ({"plane_vectors": [[1, 2, 3]]}, f"scene 1 (plane_vectors): parameter 'vectors' {VECTORS_MSG}"),
        ({"plane_vectors": [[True, 2]]}, f"scene 1 (plane_vectors): parameter 'vectors' {VECTORS_MSG}"),
        ({"plane_vectors": [["1", 2]]}, f"scene 1 (plane_vectors): parameter 'vectors' {VECTORS_MSG}"),
        ({"plane_vectors": {"vectors": [[1, 2]], "labels": ["\\vec{"]}},
         f"scene 1 (plane_vectors): parameter 'labels' {LABELS_MSG}"),
        ({"plane_vectors": {"vectors": [[1, 2]], "labels": [""]}},
         f"scene 1 (plane_vectors): parameter 'labels' {LABELS_MSG}"),
        ({"plane_vectors": {"vectors": [[1, 2]], "labels": ["a", "b"]}},
         "scene 1 (plane_vectors): 'labels' has 2 names but 'vectors' has 1 vectors"),
        ({"plane_vectors": {"vectors": [[1, 2]], "op": "rotate"}},
         "scene 1 (plane_vectors): parameter 'op' must be one of: show, scale, add"),
        ({"plane_vectors": {"vectors": [[1, 2]], "op": "add"}},
         "scene 1 (plane_vectors): op 'add' needs exactly 2 vectors, got 1"),
        ({"plane_vectors": {"vectors": [[1, 2], [2, 1]], "op": "scale"}},
         "scene 1 (plane_vectors): op 'scale' needs exactly 1 vector, got 2"),
        ({"plane_vectors": {"vectors": [[1, 2]], "op": "scale", "factor": 0}},
         "scene 1 (plane_vectors): parameter 'factor' must be a number between -3 and 3, other than 0"),
        ({"plane_vectors": {"vectors": [[1, 2]], "factor": 3.5}},
         "scene 1 (plane_vectors): parameter 'factor' must be a number between -3 and 3, other than 0"),
        ({"plane_vectors": {"vectors": [[1, 2]], "components": "yes"}},
         "scene 1 (plane_vectors): parameter 'components' must be true or false"),
        ({"plane_vectors": {"vectors": [[1, 2]], "caption": ""}},
         "scene 1 (plane_vectors): parameter 'caption' must be a non-empty string"),
        ({"plane_vectors": {"vectors": [[1, 2]], "grid": 4}},
         "scene 1 (plane_vectors): unknown parameter 'grid'; valid: vectors, labels, op, factor, "
         "components, caption"),
        ({"plane_matrix": None}, "scene 1 (plane_matrix): missing required parameter 'matrix'"),
        ({"plane_matrix": [[1, 0]]}, f"scene 1 (plane_matrix): parameter 'matrix' {MATRIX_MSG}"),
        ({"plane_matrix": [[1, 0], [0, 5]]}, f"scene 1 (plane_matrix): parameter 'matrix' {MATRIX_MSG}"),
        ({"plane_matrix": [[1, 0], [0, None]]}, f"scene 1 (plane_matrix): parameter 'matrix' {MATRIX_MSG}"),
        ({"plane_matrix": [1, 0, 0, 1]}, f"scene 1 (plane_matrix): parameter 'matrix' {MATRIX_MSG}"),
        ({"plane_matrix": {"matrix": [[1, 0], [0, 1]], "vectors": [[0, 0]]}},
         f"scene 1 (plane_matrix): parameter 'vectors' {EXTRA_MSG}"),
        ({"plane_matrix": {"matrix": [[1, 0], [0, 1]], "vectors": [[1, 1]] * 5}},
         f"scene 1 (plane_matrix): parameter 'vectors' {EXTRA_MSG}"),
        ({"plane_matrix": {"matrix": [[0, -1], [1, 0]], "eigen": True}},
         "scene 1 (plane_matrix): 'eigen' needs a matrix with real eigenvalues"),
        ({"plane_matrix": {"matrix": [[1, 0], [0, 1]], "eigen": 1}},
         "scene 1 (plane_matrix): parameter 'eigen' must be true or false"),
        ({"plane_matrix": {"matrix": [[1, 0], [0, 1]], "basis": False}},
         "scene 1 (plane_matrix): unknown parameter 'basis'; valid: matrix, vectors, eigen, caption"),
        ({"plane_complex": None}, "scene 1 (plane_complex): missing required parameter 'z'"),
        ({"plane_complex": [0, 0]}, f"scene 1 (plane_complex): parameter 'z' {Z_MSG}"),
        ({"plane_complex": [5, 0]}, f"scene 1 (plane_complex): parameter 'z' {Z_MSG}"),
        ({"plane_complex": 2}, f"scene 1 (plane_complex): parameter 'z' {Z_MSG}"),
        ({"plane_complex": {"z": [1, 0], "by": [0, 0]}}, f"scene 1 (plane_complex): parameter 'by' {BY_MSG}"),
        ({"plane_complex": {"z": [1, 0], "by": [3, 0]}}, f"scene 1 (plane_complex): parameter 'by' {BY_MSG}"),
        ({"plane_complex": {"z": [1, 0], "times": 0}},
         "scene 1 (plane_complex): parameter 'times' must be an integer between 1 and 4"),
        ({"plane_complex": {"z": [1, 0], "times": 5}},
         "scene 1 (plane_complex): parameter 'times' must be an integer between 1 and 4"),
        ({"plane_complex": {"z": [1, 0], "circle": "no"}},
         "scene 1 (plane_complex): parameter 'circle' must be true or false"),
        ({"plane_complex": {"z": [1, 0], "label": "e^{"}},
         f"scene 1 (plane_complex): parameter 'label' {LABEL_MSG}"),
        ({"plane_complex": {"z": [3, 0], "by": [2, 0], "times": 2}},
         "scene 1 (plane_complex): z grows to 12 after 2 multiplications; every step must "
         "stay within 10"),
        ({"plane_complex": {"z": [1, 0], "angle": 90}},
         "scene 1 (plane_complex): unknown parameter 'angle'; valid: z, by, times, circle, label, "
         "caption"),
    ],
)
def test_invalid_plane_params(raw, message):
    assert error(raw) == message


def test_invalid_scene_index_in_script():
    with pytest.raises(ScriptError, match=r"^scene 2 \(plane_matrix\): parameter 'matrix'"):
        normalize_script({"scenes": [{"plane_vectors": [[1, 1]]}, {"plane_matrix": [[9, 0], [0, 1]]}]})


def test_rejected_api_call_leaves_video_unchanged():
    v = Video()
    v.plane_vectors([[3, 2]])
    with pytest.raises(ScriptError, match=r"^scene 2 \(plane_vectors\): op 'add'"):
        v.plane_vectors([[3, 2]], op="add")
    assert v.to_dict()["scenes"] == [{"plane_vectors": {"vectors": [[3.0, 2.0]]}}]


# -- round trips ------------------------------------------------------------------------
SCRIPT = {
    "theme": "ink",
    "format": "vertical",
    "scenes": [
        {"plane_vectors": {"vectors": [[3.0, 2.0]]}},
        {"plane_vectors": {"vectors": [[3.0, 1.0], [1.0, 2.0]], "labels": ["\\vec{a}", "\\vec{b}"],
                           "op": "add", "components": True, "caption": "punta con cola"}},
        {"plane_vectors": {"vectors": [[1.0, -2.0]], "op": "scale", "factor": -0.5}},
        {"plane_matrix": {"matrix": [[1.0, 1.0], [0.0, 1.0]]}},
        {"plane_matrix": {"matrix": [[3.0, 1.0], [0.0, 2.0]], "vectors": [[1.0, 1.0]],
                          "eigen": True, "caption": "solo se estiran"}},
        {"plane_complex": {"z": [2.0, 1.0], "times": 4}},
        {"plane_complex": {"z": [1.0, 0.0], "by": [-1.0, 0.0], "circle": True,
                           "label": "e^{i\\pi} = -1", "caption": "media vuelta"}},
    ],
}


def test_round_trip_to_dict_from_dict_and_yaml(tmp_path):
    v = Video.from_dict(SCRIPT)
    assert v.to_dict() == SCRIPT
    path = tmp_path / "plane.yaml"
    path.write_text(v.to_yaml(), encoding="utf-8")
    assert Video.from_yaml(path).to_dict() == SCRIPT


def test_defaults_serialize_away():
    raw = {"plane_complex": {"z": [1, 0], "by": [0, 1], "times": 1, "circle": False}}
    assert serialize_scene(normalize_scene(0, raw)) == {"plane_complex": {"z": [1.0, 0.0]}}
    raw = {"plane_vectors": {"vectors": [[1, 1]], "op": "show", "factor": 2, "labels": []}}
    assert serialize_scene(normalize_scene(0, raw)) == {"plane_vectors": {"vectors": [[1.0, 1.0]]}}


def test_generic_video_methods():
    v = Video(theme="synth")
    v.plane_vectors([[3, 2]], op="scale", factor=2)
    v.plane_matrix([[0, -1], [1, 0]], vectors=[[1, 1]])
    v.plane_complex([2, 1], by=[0, 1], times=2)
    assert v.to_dict()["scenes"] == [
        {"plane_vectors": {"vectors": [[3.0, 2.0]], "op": "scale"}},
        {"plane_matrix": {"matrix": [[0.0, -1.0], [1.0, 0.0]], "vectors": [[1.0, 1.0]]}},
        {"plane_complex": {"z": [2.0, 1.0], "times": 2}},
    ]


# -- deterministic math the renderer draws ------------------------------------------------
@pytest.mark.parametrize(
    ("matrix", "values"),
    [
        ([[3, 1], [0, 2]], [3.0, 2.0]),
        ([[2, 0], [0, 2]], [2.0, 2.0]),  # every vector is an eigenvector: show both axes
        ([[1, 1], [0, 1]], [1.0]),  # shear: a single eigen-direction
        ([[0, 1], [1, 0]], [1.0, -1.0]),
        ([[0, -1], [1, 0]], []),  # rotation: none real
    ],
)
def test_eigen_pairs(matrix, values):
    from colabgram.plane.spec import eigen_pairs

    pairs = eigen_pairs(matrix)
    assert [round(lam, 9) for lam, _ in pairs] == values
    (a, b), (c, d) = matrix
    for lam, (x, y) in pairs:
        assert math.isclose(math.hypot(x, y), 1.0)
        assert math.isclose(a * x + b * y, lam * x, abs_tol=1e-9)
        assert math.isclose(c * x + d * y, lam * y, abs_tol=1e-9)


def test_complex_steps():
    from colabgram.plane.spec import complex_steps

    assert complex_steps([2, 1], [0, 1], 4) == [2 + 1j, -1 + 2j, -2 - 1j, 1 - 2j, 2 + 1j]
    assert complex_steps([1, 0], [-1, 0], 1) == [1 + 0j, -1 + 0j]


# -- templates (S1, S4, S5) -----------------------------------------------------------------
_MATH = MathTextParser("path")


def _math_strings(scene):
    params = scene["params"]
    kind = scene["type"]
    if kind == "equation":
        yield params["tex"]
    elif kind == "morph" and params["mode"] == "math":
        yield from params["steps"]
    elif kind == "plane_vectors":
        yield from params["labels"]
    elif kind == "plane_complex" and params["label"]:
        yield params["label"]


@pytest.mark.parametrize("topic_id", sorted(TEMPLATES))
def test_template_metadata_narration_and_engine(topic_id):
    assert topic_id in topics()
    topic = get_topic(topic_id)
    assert (topic.category, topic.level, topic.source) == ("math", *TEMPLATES[topic_id])
    assert topic.script["voice"]["engine"] == "edge"
    assert topic.script["music"] is not None
    assert all(scene.get("say") for scene in topic.script["scenes"])
    assert any(scene["type"].startswith("plane") for scene in topic.script["scenes"])
    assert normalize_script(serialize_script(topic.script)) == topic.script


@pytest.mark.parametrize("topic_id", sorted(TEMPLATES))
def test_template_math_parses_without_latex(topic_id):
    for scene in get_topic(topic_id).script["scenes"]:
        for tex in _math_strings(scene):
            _MATH.parse(f"${tex}$")


@pytest.mark.parametrize("topic_id", sorted(TEMPLATES))
def test_template_passes_clg_check(tmp_path, topic_id):
    path = tmp_path / f"{topic_id}.yaml"
    result = runner.invoke(app, ["library", "new", topic_id, str(path)])
    assert result.exit_code == 0, result.output
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 0, result.output


def test_templates_show_what_the_reference_describes():
    kinds = {t: [s for s in get_topic(t).script["scenes"]] for t in TEMPLATES}
    ops = {s["params"]["op"] for s in kinds["vectors_2d"] if s["type"] == "plane_vectors"}
    assert ops == {"show", "scale", "add"}
    assert any(s["type"] == "plane_vectors" and s["params"]["components"]
               for s in kinds["vectors_2d"])
    matrices = [s["params"]["matrix"] for s in kinds["matrix_transformations"]
                if s["type"] == "plane_matrix"]
    assert matrices[:2] == [[[1.0, 0.0], [0.0, 1.0]], [[0.0, -1.0], [1.0, 0.0]]]
    assert len(matrices) == 4
    eigen = [s for s in kinds["eigenvalues_eigenvectors"] if s["type"] == "plane_matrix"]
    assert any(s["params"]["eigen"] for s in eigen) and any(s["params"]["vectors"] for s in eigen)
    complex_scenes = [s for s in kinds["complex_numbers"] if s["type"] == "plane_complex"]
    assert any(s["params"]["by"] == [0.0, 1.0] for s in complex_scenes)
    assert any(s["params"]["by"] == [-1.0, 0.0] and s["params"]["circle"] for s in complex_scenes)


# -- handlers build their mobjects without rendering frames -----------------------------------
FORMATS = {
    "landscape": {},
    "vertical": {"frame_width": 8.0, "frame_height": 8.0 * 16 / 9},
    "square": {"frame_width": 8.0, "frame_height": 8.0},
}


@pytest.mark.parametrize(("fmt", "theme"), [("landscape", "aurora"), ("vertical", "ink"),
                                            ("square", "candy")])
def test_handlers_build_dry(tmp_path, monkeypatch, fmt, theme):
    """Run every plane scene through the Director with play/wait stubbed: each animation is
    begun, interpolated and finished, but no frame is rasterized and no file is written."""
    from manim import Scene, tempconfig
    from manim.animation.animation import prepare_animation

    from colabgram.director import Director

    class DryScene(Scene):
        def play(self, *anims, **kwargs):
            for raw in anims:
                anim = prepare_animation(raw)
                anim._setup_scene(self)
                anim.begin()
                anim.interpolate(0.5)
                anim.finish()
                anim.clean_up_from_scene(self)

        def wait(self, *args, **kwargs):
            pass

    script = normalize_script({**SCRIPT, "theme": theme, "format": fmt})
    monkeypatch.chdir(tmp_path)  # Text caches its SVGs under the media dir
    settings = {"pixel_width": 64, "pixel_height": 36, "media_dir": str(tmp_path), **FORMATS[fmt]}
    with tempconfig(settings):
        scene = DryScene()
        director = Director(scene, script)
        director.run(script["scenes"])
        assert director.stage is None


@pytest.mark.parametrize("subtitles", ["srt", "burn"])
@pytest.mark.parametrize("fmt", ["landscape", "vertical", "square"])
def test_complex_numbers_label_scene_stays_inside_the_stage_band(fmt, subtitles, layout_director,
                                                                 monkeypatch):
    """complex_numbers scene 5 (circle and the e^{i\\theta} label, L20): after every animation
    each visible part the scene added stays inside the Director's stage band (a glass card may
    reach CARD_MARGIN past it, the room the Director keeps for cards)."""
    from manim import tempconfig

    from colabgram import style
    from colabgram.director import CARD_MARGIN
    from colabgram.handlers import HANDLERS
    from colabgram.library import topic_script
    from colabgram.render import frame_settings

    script = topic_script("complex_numbers")
    scene = script["scenes"][4]
    assert scene["type"] == "plane_complex" and scene["params"]["circle"] and scene["params"]["label"]
    script = normalize_script({**serialize_script(script), "format": fmt, "subtitles": subtitles})
    eps = 1e-6
    cards = set()
    glass_card = style.glass_card

    def recorded_card(*args, **kwargs):
        card = glass_card(*args, **kwargs)
        cards.update(id(p) for p in card.get_family())
        return card

    monkeypatch.setattr(style, "glass_card", recorded_card)
    with tempconfig(frame_settings(fmt, "draft")):
        d = layout_director(script)
        backdrop = {id(p) for m in d.scene.mobjects for p in m.get_family()}
        low, high = d.stage_center[1] - d.max_h / 2, d.stage_center[1] + d.max_h / 2
        left, right = d.stage_center[0] - d.max_w / 2, d.stage_center[0] + d.max_w / 2
        jump = d.play
        checks = []

        def check():
            for part in d.scene.get_mobject_family_members():
                if id(part) in backdrop or not part.has_points():
                    continue
                if part.get_stroke_opacity() == 0 and part.get_fill_opacity() == 0:
                    continue
                box = (part.get_left()[0], part.get_bottom()[1], part.get_right()[0], part.get_top()[1])
                room = eps + (CARD_MARGIN if id(part) in cards else 0.0)
                inside = (left - room <= box[0] and box[2] <= right + room
                          and low - room <= box[1] and box[3] <= high + room)
                assert inside, (type(part).__name__, box, (left, low, right, high))
            checks.append(1)

        def play(*anims, run_time=None):
            jump(*anims, run_time=run_time)
            check()

        d.play = play
        HANDLERS["plane_complex"](d, **scene["params"])
        check()
    assert len(checks) > 10


PLANE_TOPICS = ("vectors_2d", "complex_numbers", "eigenvalues_eigenvectors",
                "matrix_transformations", "speed_vs_velocity")
COMPACT_BRAND = {"top_left": "// tu-marca", "top_right": "sistemas",
                 "bottom_left": "tu-marca", "bottom_right": "tu-web.dev"}


@pytest.mark.parametrize("brand", [False, True], ids=["no-brand", "brand"])
@pytest.mark.parametrize("subtitles", ["srt", "burn"])
@pytest.mark.parametrize("fmt", ["landscape", "vertical", "square"])
@pytest.mark.parametrize("topic", PLANE_TOPICS)
def test_tip_labels_stay_in_the_band_and_off_their_own_arrow(topic, fmt, subtitles, brand,
                                                             layout_director, monkeypatch):
    """Every arrow tip label of the plane scenes stays inside the stage band and its box (plus
    a small clearance) never touches its own arrow, start -> tip (L28 A1)."""
    import numpy as np
    from manim import tempconfig

    from colabgram.handlers import HANDLERS
    from colabgram.library import topic_script
    from colabgram.plane import handlers as H
    from colabgram.render import frame_settings

    clearance, eps = 0.05, 1e-6
    raw = {**serialize_script(topic_script(topic)), "format": fmt, "subtitles": subtitles}
    if brand:
        raw["brand"] = dict(COMPACT_BRAND)
    script = normalize_script(raw)
    scenes = [(i, s) for i, s in enumerate(script["scenes"]) if s["type"].startswith("plane_")]
    assert scenes
    tip_label = H._tip_label
    labels = []

    def spy(d, tex, end, start, color):  # measured as built: a later dissolve scatters it
        label = tip_label(d, tex, end, start, color)
        box = (label.get_left()[0], label.get_bottom()[1], label.get_right()[0], label.get_top()[1])
        labels.append((tex, np.array(start), np.array(end), box, d))
        return label

    monkeypatch.setattr(H, "_tip_label", spy)
    problems = []
    with tempconfig(frame_settings(fmt, "draft")):
        for index, scene in scenes:
            labels.clear()
            d = layout_director(script)
            HANDLERS[scene["type"]](d, **scene["params"])
            assert labels
            for tex, start, end, (left, bottom, right, top), ld in labels:
                cx, cy = ld.stage_center[0], ld.stage_center[1]
                inside = (cx - ld.max_w / 2 - eps <= left and right <= cx + ld.max_w / 2 + eps
                          and cy - ld.max_h / 2 - eps <= bottom and top <= cy + ld.max_h / 2 + eps)
                points = [start + (end - start) * t for t in np.linspace(0, 1, 401)]
                touches = any(left - clearance < p[0] < right + clearance
                              and bottom - clearance < p[1] < top + clearance for p in points)
                if not inside or touches:
                    problems.append((index + 1, tex, "outside" if not inside else "on arrow"))
    assert not problems, problems
