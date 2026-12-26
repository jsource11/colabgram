"""v0.5 grid engine: grid_groups, grid_fill, grid_blocks, grid_bars + its Math templates.

Fast tests only (no video): handlers run on a layout-only scene that jumps every animation
to its end state without drawing a frame.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from typer.testing import CliRunner

from colabgram import ScriptError, Video
from colabgram.cli import app
from colabgram.library import get_topic
from colabgram.primitives import PRIMITIVES, normalize_scene
from colabgram.script import normalize_script

ROOT = Path(__file__).resolve().parents[1]
GRID = ("grid_groups", "grid_fill", "grid_blocks", "grid_bars")
TEMPLATES = {
    "multiplication_groups": (
        "primary", "math_primary_multiplication_groups_multiplication_as_repeated_groups"),
    "percentage": ("middle", "math_middle_percentage_percentages"),
    "place_value": ("primary", "math_primary_place_value_place_value_ones_tens_hundreds"),
    "perimeter_area": ("primary", "math_primary_perimeter_area_perimeter_vs_area"),
    "ratios_proportions": ("middle", "math_middle_ratios_proportions_ratios_proportions"),
}
runner = CliRunner()


# -- registration ---------------------------------------------------------------------
def test_grid_primitives_are_registered_and_listed():
    assert set(GRID) <= set(PRIMITIVES)
    out = runner.invoke(app, ["primitives"]).output
    for name in GRID:
        assert f"\n{name} " in f"\n{out}"


def test_grid_spec_does_not_import_manim():
    code = "import sys, colabgram.grid.spec; print('manim' in sys.modules)"
    out = subprocess.run(
        [str(ROOT / ".venv/bin/python"), "-c", code], capture_output=True, text=True, check=True
    ).stdout.strip()
    assert out == "False"


def test_grid_handlers_are_registered():
    from colabgram.handlers import HANDLERS, load_extensions

    load_extensions()
    assert set(GRID) <= set(HANDLERS)


# -- shorthand and defaults -------------------------------------------------------------
@pytest.mark.parametrize(
    ("raw", "params"),
    [
        (
            {"grid_groups": {"groups": 3, "size": 4}},
            {"groups": 3, "size": 4, "arrange": True, "label": None, "caption": None},
        ),
        (
            {"grid_fill": {"rows": 3, "cols": 4}},
            {"rows": 3, "cols": 4, "fill": None, "by": "cell", "count": "cells",
             "walk": False, "sides": False, "label": None, "caption": None},
        ),
        ({"grid_blocks": 234}, {"number": 234, "labels": [], "caption": None}),
        ({"grid_bars": [3, 2]}, {"parts": [3, 2], "names": [], "scale": [], "caption": None}),
    ],
)
def test_defaults(raw, params):
    assert normalize_scene(0, raw)["params"] == params


def test_bounds_are_inclusive():
    assert normalize_scene(0, {"grid_groups": {"groups": 10, "size": 12}})["params"]["size"] == 12
    fill = normalize_scene(0, {"grid_fill": {"rows": 12, "cols": 16, "fill": 192}})["params"]
    assert fill["fill"] == 192
    assert normalize_scene(0, {"grid_fill": {"rows": 1, "cols": 1, "fill": 0}})["params"]["fill"] == 0
    assert normalize_scene(0, {"grid_blocks": 999})["params"]["number"] == 999
    assert normalize_scene(0, {"grid_blocks": 1})["params"]["number"] == 1
    bars = normalize_scene(0, {"grid_bars": {"parts": (12, 1, 1, 1), "scale": [2, 3, 4]}})
    assert bars["params"]["parts"] == [12, 1, 1, 1] and bars["params"]["scale"] == [2, 3, 4]


# -- every invalid parameter names the scene and the parameter --------------------------------
GROUPS_MSG = "parameter 'groups' must be an integer between 1 and 10"
PARTS_MSG = "parameter 'parts' must be a list of 2 to 4 integers, each between 1 and 12"
SCALE_MSG = "parameter 'scale' must be a list of 0 to 3 integers, each between 2 and 4"


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ({"grid_groups": 3}, "scene 1 (grid_groups): expects a mapping of parameters"),
        ({"grid_groups": {"size": 4}}, "scene 1 (grid_groups): missing required parameter 'groups'"),
        ({"grid_groups": {"groups": 3}}, "scene 1 (grid_groups): missing required parameter 'size'"),
        ({"grid_groups": {"groups": 0, "size": 4}}, f"scene 1 (grid_groups): {GROUPS_MSG}"),
        ({"grid_groups": {"groups": 11, "size": 4}}, f"scene 1 (grid_groups): {GROUPS_MSG}"),
        ({"grid_groups": {"groups": 2.5, "size": 4}}, f"scene 1 (grid_groups): {GROUPS_MSG}"),
        ({"grid_groups": {"groups": True, "size": 4}}, f"scene 1 (grid_groups): {GROUPS_MSG}"),
        ({"grid_groups": {"groups": 3, "size": 13}},
         "scene 1 (grid_groups): parameter 'size' must be an integer between 1 and 12"),
        ({"grid_groups": {"groups": 3, "size": 4, "arrange": "yes"}},
         "scene 1 (grid_groups): parameter 'arrange' must be true or false"),
        ({"grid_groups": {"groups": 3, "size": 4, "label": " "}},
         "scene 1 (grid_groups): parameter 'label' must be a non-empty string"),
        ({"grid_groups": {"groups": 3, "size": 4, "color": "red"}},
         "scene 1 (grid_groups): unknown parameter 'color'; valid: groups, size, arrange, label, caption"),
        ({"grid_fill": {"cols": 4}}, "scene 1 (grid_fill): missing required parameter 'rows'"),
        ({"grid_fill": {"rows": 0, "cols": 4}},
         "scene 1 (grid_fill): parameter 'rows' must be an integer between 1 and 12"),
        ({"grid_fill": {"rows": 3, "cols": 17}},
         "scene 1 (grid_fill): parameter 'cols' must be an integer between 1 and 16"),
        ({"grid_fill": {"rows": 3, "cols": 4, "fill": -1}},
         "scene 1 (grid_fill): parameter 'fill' must be an integer between 0 and 192"),
        ({"grid_fill": {"rows": 3, "cols": 4, "fill": 13}},
         "scene 1 (grid_fill): 'fill' is 13 but the grid has only 12 cells"),
        ({"grid_fill": {"rows": 3, "cols": 4, "by": "diagonal"}},
         "scene 1 (grid_fill): parameter 'by' must be one of: cell, row, column"),
        ({"grid_fill": {"rows": 3, "cols": 4, "count": "ratio"}},
         "scene 1 (grid_fill): parameter 'count' must be one of: cells, percent, none"),
        ({"grid_fill": {"rows": 3, "cols": 4, "walk": 1}},
         "scene 1 (grid_fill): parameter 'walk' must be true or false"),
        ({"grid_fill": {"rows": 3, "cols": 4, "sides": "no"}},
         "scene 1 (grid_fill): parameter 'sides' must be true or false"),
        ({"grid_blocks": None}, "scene 1 (grid_blocks): missing required parameter 'number'"),
        ({"grid_blocks": 0},
         "scene 1 (grid_blocks): parameter 'number' must be an integer between 1 and 999"),
        ({"grid_blocks": 1000},
         "scene 1 (grid_blocks): parameter 'number' must be an integer between 1 and 999"),
        ({"grid_blocks": "234"},
         "scene 1 (grid_blocks): parameter 'number' must be an integer between 1 and 999"),
        ({"grid_blocks": {"number": 234, "labels": ["c", "d"]}},
         "scene 1 (grid_blocks): 'labels' needs 3 names (hundreds, tens, ones), got 2"),
        ({"grid_bars": None}, "scene 1 (grid_bars): missing required parameter 'parts'"),
        ({"grid_bars": [3]}, f"scene 1 (grid_bars): {PARTS_MSG}"),
        ({"grid_bars": [3, 0]}, f"scene 1 (grid_bars): {PARTS_MSG}"),
        ({"grid_bars": [3, 13]}, f"scene 1 (grid_bars): {PARTS_MSG}"),
        ({"grid_bars": [1, 2, 3, 4, 5]}, f"scene 1 (grid_bars): {PARTS_MSG}"),
        ({"grid_bars": "3:2"}, f"scene 1 (grid_bars): {PARTS_MSG}"),
        ({"grid_bars": {"parts": [3, 2], "scale": [1]}}, f"scene 1 (grid_bars): {SCALE_MSG}"),
        ({"grid_bars": {"parts": [3, 2], "scale": [2, 5]}}, f"scene 1 (grid_bars): {SCALE_MSG}"),
        ({"grid_bars": {"parts": [3, 2], "scale": [2, 2, 2, 2]}}, f"scene 1 (grid_bars): {SCALE_MSG}"),
        ({"grid_bars": {"parts": [3, 2], "names": ["harina"]}},
         "scene 1 (grid_bars): 'names' has 1 names but 'parts' has 2 bars"),
    ],
)
def test_invalid_params(raw, message):
    with pytest.raises(ScriptError) as exc:
        normalize_scene(0, raw)
    assert str(exc.value) == message


def test_error_names_the_scene_index_in_a_script():
    with pytest.raises(ScriptError, match=r"^scene 2 \(grid_blocks\): parameter 'number' "):
        normalize_script({"scenes": [{"title": "Hola"}, {"grid_blocks": 0}]})


def test_cli_check_reports_grid_errors(tmp_path):
    path = tmp_path / "bad.yaml"
    path.write_text("scenes:\n  - grid_fill: {rows: 3, cols: 4, fill: 13}\n", encoding="utf-8")
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 1
    assert result.stdout == ""
    assert result.stderr == "error: scene 1 (grid_fill): 'fill' is 13 but the grid has only 12 cells\n"


def test_rejected_set_leaves_scene_unchanged():
    v = Video()
    ref = v.grid_blocks(234)
    with pytest.raises(ScriptError):
        ref.set(number=0)
    assert ref.scene["params"]["number"] == 234


# -- round trip ------------------------------------------------------------------------------
def build_grid_video() -> Video:
    v = Video(theme="candy")
    v.grid_groups(groups=3, size=4, label="3 \\times 4 = 12")
    v.grid_groups(groups=2, size=5, arrange=False, caption="dos grupos")
    v.grid_fill(rows=10, cols=10, fill=20, count="percent")
    v.grid_fill(rows=3, cols=4, walk=True, by="column", sides=True)
    v.grid_blocks(234, labels=["centenas", "decenas", "unidades"])
    v.grid_bars([3, 2], names=["harina", "azúcar"], scale=[2, 3])
    return v


def test_round_trip_dict_and_yaml(tmp_path):
    v = build_grid_video()
    data = v.to_dict()
    assert data["scenes"][0] == {"grid_groups": {"groups": 3, "size": 4, "label": "3 \\times 4 = 12"}}
    assert data["scenes"][2] == {"grid_fill": {"rows": 10, "cols": 10, "fill": 20, "count": "percent"}}
    assert data["scenes"][5] == {
        "grid_bars": {"parts": [3, 2], "names": ["harina", "azúcar"], "scale": [2, 3]}
    }
    assert Video.from_dict(data).to_dict() == data
    path = tmp_path / "grid.yaml"
    path.write_text(v.to_yaml(), encoding="utf-8")
    assert Video.from_yaml(path).to_dict() == data


# -- templates (S1, S4) ------------------------------------------------------------------------
@pytest.mark.parametrize("topic_id", sorted(TEMPLATES))
def test_template_metadata_and_engine(topic_id):
    topic = get_topic(topic_id)
    level, source = TEMPLATES[topic_id]
    assert (topic.category, topic.level, topic.source) == ("math", level, source)
    script = topic.script
    assert script["voice"] is not None and script["music"] is not None
    assert all(scene.get("say") for scene in script["scenes"])
    assert {s["type"] for s in script["scenes"]} & set(GRID)


@pytest.mark.parametrize("topic_id", sorted(TEMPLATES))
def test_template_math_parses_with_mathtext(topic_id):
    from matplotlib.mathtext import MathTextParser

    parser = MathTextParser("path")
    for scene in get_topic(topic_id).script["scenes"]:
        p = scene["params"]
        formulas = list(p.get("steps") or []) if scene["type"] == "morph" else []
        if scene["type"] == "equation":
            formulas.append(p["tex"])
        if scene["type"] in GRID and p.get("label"):
            formulas.append(p["label"])
        for tex in formulas:
            parser.parse(f"${tex}$")


@pytest.mark.parametrize("topic_id", sorted(TEMPLATES))
def test_library_new_then_check(tmp_path, topic_id):
    path = tmp_path / f"{topic_id}.yaml"
    result = runner.invoke(app, ["library", "new", topic_id, str(path)])
    assert result.exit_code == 0
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 0
    script = get_topic(topic_id).script
    assert result.stdout == f"ok: {len(script['scenes'])} scenes, theme {script['theme']}\n"


# -- handlers lay out inside the frame (no video rendered) ---------------------------------
class _Renderer:
    time = 0.0


class _Camera:
    background_color = None


class _LayoutScene:
    """Jumps every animation to its end state without drawing a frame."""

    def __init__(self):
        self.camera = _Camera()
        self.renderer = _Renderer()

    def add(self, *mobs):
        pass

    def remove(self, *mobs):
        pass

    def play(self, *anims, **kwargs):
        from manim.animation.animation import prepare_animation

        for anim in map(prepare_animation, anims):
            anim.begin()
            anim.finish()

    def wait(self, *args, **kwargs):
        pass


def _layout(tmp_path, script, fmt):
    """Bounding boxes (left, right, bottom, top) of every grid stage, and the frame size."""
    from manim import config, tempconfig

    from colabgram.director import Director
    from colabgram.fonts import register_fonts
    from colabgram.render import frame_settings

    register_fonts()
    script = normalize_script({**script, "format": fmt})
    boxes = []
    with tempconfig({**frame_settings(fmt, "draft"), "media_dir": str(tmp_path)}):
        d = Director(_LayoutScene(), script)
        original = d.clear_stage

        def clear_stage(*args, **kwargs):
            s = d.stage
            if s is not None and getattr(d, "_grid_scene", False):
                title = d.title.get_bottom()[1] if d.title is not None else config.frame_height / 2
                boxes.append((s.get_left()[0], s.get_right()[0], s.get_bottom()[1], s.get_top()[1],
                              title))
            original(*args, **kwargs)

        d.clear_stage = clear_stage
        d._grid_scene = False
        for item in script["scenes"]:
            builtin = getattr(d, f"_{item['type']}", None)
            if builtin is not None:
                builtin(**item["params"])
            else:
                from colabgram.handlers import HANDLERS

                HANDLERS[item["type"]](d, **item["params"])
            d._grid_scene = item["type"] in GRID
        clear_stage()
        frame = (config.frame_width, config.frame_height)
    return boxes, frame


def _assert_inside(boxes, frame, expected):
    fw, fh = frame
    assert len(boxes) == expected
    for left, right, bottom, top, title_bottom in boxes:
        assert -fw / 2 < left and right < fw / 2, (left, right, fw)
        assert -fh / 2 < bottom, (bottom, fh)
        assert top < title_bottom, (top, title_bottom)


@pytest.mark.parametrize("fmt", ["landscape", "vertical", "square"])
@pytest.mark.parametrize("topic_id", sorted(TEMPLATES))
def test_template_lays_out_inside_the_frame(tmp_path, topic_id, fmt):
    from colabgram.script import serialize_script

    script = serialize_script(get_topic(topic_id).script)
    used = sum(1 for s in get_topic(topic_id).script["scenes"] if s["type"] in GRID)
    boxes, frame = _layout(tmp_path, script, fmt)
    _assert_inside(boxes, frame, used)


# The templates cover aurora, synth, ink, neon and candy in every format; this adds the
# remaining theme (cyber) and a non-glow one for every primitive and option.
@pytest.mark.parametrize("theme", ["cyber", "ink"])
def test_every_primitive_lays_out_in_every_theme(tmp_path, theme):
    v = build_grid_video()
    v.title("Cuadrícula")
    script = {**v.to_dict(), "theme": theme}
    script["scenes"] = script["scenes"][-1:] + script["scenes"][:-1]  # title first
    boxes, frame = _layout(tmp_path, script, "landscape")
    _assert_inside(boxes, frame, 6)


def test_extreme_sizes_fit_a_vertical_frame(tmp_path):
    script = {
        "scenes": [
            {"title": "Límites"},
            {"grid_groups": {"groups": 10, "size": 12, "label": "10 \\times 12 = 120"}},
            {"grid_fill": {"rows": 12, "cols": 16, "walk": True, "sides": True, "by": "row"}},
            {"grid_blocks": 999},
            {"grid_bars": {"parts": [12, 11, 10, 9], "scale": [4], "names": ["a", "b", "c", "d"]}},
        ]
    }
    boxes, frame = _layout(tmp_path, script, "vertical")
    _assert_inside(boxes, frame, 4)


@pytest.mark.parametrize("topic_id", sorted(TEMPLATES))
def test_template_captions_keep_their_readable_size(tmp_path, topic_id):
    """L18: no scene shrinks its caption below the size it was written at (854x480)."""
    from manim import Text, tempconfig

    from colabgram.director import Director
    from colabgram.fonts import register_fonts
    from colabgram.handlers import HANDLERS
    from colabgram.render import frame_settings
    from colabgram.script import serialize_script

    register_fonts()
    script = normalize_script({**serialize_script(get_topic(topic_id).script), "format": "landscape"})
    checked = 0
    with tempconfig({**frame_settings("landscape", "draft"), "media_dir": str(tmp_path)}):
        d = Director(_LayoutScene(), script)
        for item in script["scenes"]:
            builtin = getattr(d, f"_{item['type']}", None)
            if builtin is not None:
                builtin(**item["params"])
            else:
                HANDLERS[item["type"]](d, **item["params"])
            caption = item["params"].get("caption")
            if not caption:
                continue
            natural = d.text(caption, 26, d.theme.muted, width=56)
            shown = [m for m in d.stage.get_family()
                     if isinstance(m, Text) and m.original_text == natural.original_text]
            assert shown, (topic_id, caption)
            assert shown[0].height >= 0.9 * natural.height, (topic_id, caption)
            checked += 1
    assert checked


# -- docs ------------------------------------------------------------------------------------
def test_engine_doc_lists_every_primitive_and_param():
    doc = (ROOT / "docs/engines/grid.md").read_text(encoding="utf-8")
    for name in GRID:
        assert f"## `{name}`" in doc
        for param in PRIMITIVES[name].params:
            assert f"`{param.name}`" in doc
    for topic_id in TEMPLATES:
        assert topic_id in doc
