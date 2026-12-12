"""colabgram.fx: contract tests (fast) and one real render per theme (slow)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from typer.testing import CliRunner

from colabgram import ScriptError, Video
from colabgram.cli import app
from colabgram.primitives import PRIMITIVES, normalize_scene
from colabgram.script import load_script, normalize_script

ROOT = Path(__file__).resolve().parents[1]
FX = ("morph", "counter", "particles", "kinetic", "field", "zoom")


def scene_error(raw) -> str:
    with pytest.raises(ScriptError) as exc:
        normalize_scene(0, raw)
    return str(exc.value)


# -- registration ----------------------------------------------------------------
def test_fx_primitives_are_registered_and_listed():
    for name in FX:
        assert name in PRIMITIVES and PRIMITIVES[name].primary
    out = CliRunner().invoke(app, ["primitives"]).output
    for name in FX:
        assert f"\n{name}" in f"\n{out}"


def test_fx_specs_do_not_import_manim():
    code = "import sys, colabgram.fx.spec; print('manim' in sys.modules)"
    out = subprocess.run(
        [str(ROOT / ".venv/bin/python"), "-c", code], capture_output=True, text=True, check=True
    ).stdout.strip()
    assert out == "False"


# -- shorthand + defaults ----------------------------------------------------------
@pytest.mark.parametrize(
    ("raw", "params"),
    [
        (
            {"morph": ["a^2 + b^2", "c^2"]},
            {"steps": ["a^2 + b^2", "c^2"], "mode": "math", "caption": None},
        ),
        (
            {"counter": 42},
            {"to": 42.0, "from": 0.0, "decimals": 0, "prefix": None, "suffix": None,
             "label": None, "seconds": 2.5},
        ),
        (
            {"particles": "HOLA"},
            {"word": "HOLA", "count": 300, "burst": True, "color": "primary"},
        ),
        (
            {"kinetic": "Less is more"},
            {"text": "Less is more", "emphasis": [], "color": "accent"},
        ),
        ({"field": "vortex"}, {"kind": "vortex", "label": None, "seconds": 4.0}),
        ({"zoom": 2}, {"factor": 2.0, "hold": 1.0, "focus": "center"}),
        ({"zoom": None}, {"factor": 1.6, "hold": 1.0, "focus": "center"}),
    ],
)
def test_shorthand_fills_primary_and_defaults(raw, params):
    kind = next(iter(raw))
    assert normalize_scene(0, raw) == {"type": kind, "params": params}


def test_full_params_accepted():
    assert normalize_scene(0, {"counter": {"to": -2.5, "from": 10, "decimals": 2,
                                           "prefix": "$", "suffix": " M", "label": "debt",
                                           "seconds": 4}})["params"]["to"] == -2.5
    assert normalize_scene(0, {"kinetic": {"text": "Data, not opinions!",
                                           "emphasis": ["data", "Opinions"]}})
    assert normalize_scene(0, {"morph": {"steps": ["hello", "world"], "mode": "text"}})
    assert normalize_scene(0, {"particles": {"word": "AI", "count": 40, "burst": False,
                                             "color": "accent"}})
    assert normalize_scene(0, {"zoom": {"factor": 0.5, "hold": 0, "focus": "left"}})


# -- S4 invalid params ---------------------------------------------------------------
@pytest.mark.parametrize(
    ("raw", "message"),
    [
        # morph
        ({"morph": "x"}, "scene 1 (morph): parameter 'steps' must be a list of 2 to 6 non-empty strings (max 200 characters each)"),
        ({"morph": ["a"]}, "scene 1 (morph): parameter 'steps' must be a list of 2 to 6 non-empty strings"),
        ({"morph": ["a", " "]}, "scene 1 (morph): parameter 'steps' must be a list of 2 to 6 non-empty strings"),
        ({"morph": ["a"] * 7}, "scene 1 (morph): parameter 'steps' must be a list of 2 to 6"),
        ({"morph": ["a", "b" * 201]}, "scene 1 (morph): parameter 'steps' must be a list of 2 to 6"),
        ({"morph": {"steps": ["a", "b"], "mode": "svg"}}, "scene 1 (morph): parameter 'mode' must be one of: math, text"),
        ({"morph": {"mode": "text"}}, "scene 1 (morph): missing required parameter 'steps'"),
        # counter
        ({"counter": "ten"}, "scene 1 (counter): parameter 'to' must be a number between -1e+09 and 1e+09"),
        ({"counter": True}, "scene 1 (counter): parameter 'to' must be a number between -1e+09 and 1e+09"),
        ({"counter": 2e9}, "scene 1 (counter): parameter 'to' must be a number between -1e+09 and 1e+09"),
        ({"counter": {"to": 1, "from": -2e9}}, "scene 1 (counter): parameter 'from' must be a number between -1e+09 and 1e+09"),
        ({"counter": {"to": 1, "decimals": 7}}, "scene 1 (counter): parameter 'decimals' must be an integer between 0 and 6"),
        ({"counter": {"to": 1, "decimals": 1.5}}, "scene 1 (counter): parameter 'decimals' must be an integer between 0 and 6"),
        ({"counter": {"to": 1, "seconds": 0.1}}, "scene 1 (counter): parameter 'seconds' must be a number between 0.5 and 20"),
        ({"counter": {"to": 1, "prefix": ""}}, "scene 1 (counter): parameter 'prefix' must be a non-empty string"),
        ({"counter": {"to": 3, "from": 3}}, "scene 1 (counter): 'from' and 'to' must differ"),
        ({"counter": {"from": 3}}, "scene 1 (counter): missing required parameter 'to'"),
        # particles
        ({"particles": ""}, "scene 1 (particles): parameter 'word' must be a non-empty string of at most 24 characters on one line"),
        ({"particles": "x" * 25}, "scene 1 (particles): parameter 'word' must be a non-empty string of at most 24 characters"),
        ({"particles": "a\nb"}, "scene 1 (particles): parameter 'word' must be a non-empty string of at most 24 characters on one line"),
        ({"particles": {"word": "a", "count": 39}}, "scene 1 (particles): parameter 'count' must be an integer between 40 and 800"),
        ({"particles": {"word": "a", "count": 801}}, "scene 1 (particles): parameter 'count' must be an integer between 40 and 800"),
        ({"particles": {"word": "a", "burst": "yes"}}, "scene 1 (particles): parameter 'burst' must be true or false"),
        ({"particles": {"word": "a", "color": "red"}}, "scene 1 (particles): parameter 'color' must be one of: primary, secondary, accent"),
        # kinetic
        ({"kinetic": "  "}, "scene 1 (kinetic): parameter 'text' must be a non-empty string of at most 40 words"),
        ({"kinetic": " ".join(["w"] * 41)}, "scene 1 (kinetic): parameter 'text' must be a non-empty string of at most 40 words"),
        ({"kinetic": {"text": "a b", "emphasis": [1]}}, "scene 1 (kinetic): parameter 'emphasis' must be a list of non-empty strings"),
        ({"kinetic": {"text": "less is more", "emphasis": ["most"]}}, "scene 1 (kinetic): emphasis 'most' is not a word of the text"),
        ({"kinetic": {"text": "a b", "color": "pink"}}, "scene 1 (kinetic): parameter 'color' must be one of: primary, secondary, accent"),
        # field
        ({"field": "spiral"}, "scene 1 (field): parameter 'kind' must be one of: vortex, source, sink, saddle, wave, dipole"),
        ({"field": {"kind": "wave", "seconds": 0.5}}, "scene 1 (field): parameter 'seconds' must be a number between 1 and 20"),
        ({"field": {"kind": "wave", "label": 3}}, "scene 1 (field): parameter 'label' must be a non-empty string"),
        ({"field": {"label": "x"}}, "scene 1 (field): missing required parameter 'kind'"),
        # zoom
        ({"zoom": 5}, "scene 1 (zoom): parameter 'factor' must be a number between 0.25 and 4, other than 1"),
        ({"zoom": 1}, "scene 1 (zoom): parameter 'factor' must be a number between 0.25 and 4, other than 1"),
        ({"zoom": "in"}, "scene 1 (zoom): parameter 'factor' must be a number between 0.25 and 4, other than 1"),
        ({"zoom": {"hold": 11}}, "scene 1 (zoom): parameter 'hold' must be a number between 0 and 10"),
        ({"zoom": {"focus": "middle"}}, "scene 1 (zoom): parameter 'focus' must be one of: center, left, right, top, bottom"),
        ({"zoom": {"speed": 2}}, "scene 1 (zoom): unknown parameter 'speed'; valid: factor, hold, focus"),
    ],
)
def test_invalid_fx_params(raw, message):
    assert scene_error(raw).startswith(message)


def test_error_names_scene_index_in_a_script():
    with pytest.raises(ScriptError, match=r"^scene 2 \(zoom\): parameter 'factor'"):
        Video.from_dict({"scenes": [{"title": "x"}, {"zoom": 9}]})


def test_rejected_set_leaves_scene_unchanged():
    v = Video()
    ref = v.counter(10)
    with pytest.raises(ScriptError, match="parameter 'decimals'"):
        ref.set(decimals=-1)
    assert ref.scene["params"]["decimals"] == 0


# -- S4 round trip ------------------------------------------------------------------
def build_fx_video(theme: str = "aurora", pace: float = 1.0) -> Video:
    v = Video(theme=theme, pace=pace)
    v.title("Effects")
    v.morph(["a^2 + b^2", "c^2"], caption="Pythagoras")
    v.morph(["hello", "world"], mode="text")
    v.counter(1250, prefix="$", label="revenue")
    v.counter(to=-3.5, **{"from": 2}, decimals=1, seconds=1)
    v.particles("COLABGRAM", count=160)
    v.particles("AI", burst=False, color="accent")
    v.kinetic("Less noise, more signal", emphasis=["signal"])
    v.field("vortex", label="curl")
    v.zoom(2.2, focus="right", hold=0.3)
    v.field("dipole", seconds=1)
    v.zoom(0.6)
    return v


def test_round_trip_dict_and_yaml(tmp_path):
    v = build_fx_video("synth", pace=1.5)
    data = v.to_dict()
    assert data["scenes"][3] == {"counter": {"to": 1250.0, "prefix": "$", "label": "revenue"}}
    assert data["scenes"][4] == {"counter": {"to": -3.5, "from": 2.0, "decimals": 1, "seconds": 1.0}}
    assert data["scenes"][10] == {"field": {"kind": "dipole", "seconds": 1.0}}
    assert Video.from_dict(data).to_dict() == data
    path = tmp_path / "fx.yaml"
    path.write_text(v.to_yaml(), encoding="utf-8")
    assert Video.from_yaml(path).to_dict() == data


def test_showcase_example_and_docs():
    script = load_script(ROOT / "examples/fx_showcase.yaml")
    used = {s["type"] for s in script["scenes"]}
    assert set(FX) <= used
    doc = (ROOT / "docs/effects.md").read_text(encoding="utf-8")
    for name in FX:
        assert f"## `{name}`" in doc
        for param in PRIMITIVES[name].params:
            assert f"`{param.name}`" in doc


# -- motion language ---------------------------------------------------------------------
def test_light_sweep_animates_the_mobject_already_on_stage():
    from manim import Axes

    from colabgram import style
    from colabgram.themes import get_theme

    axes = Axes(x_range=[-1, 1, 1], y_range=[-1, 1, 1], tips=False)
    out, band = style.light_sweep(axes, get_theme("aurora"))
    assert out.mobject is axes
    assert band.mobject is not axes


# -- morph layout (T8b, S6): steps sized like an equation, on a padded card ---------------
class _LayoutScene:
    def __init__(self):
        from types import SimpleNamespace

        self.mobjects = []
        self.renderer = SimpleNamespace(time=0.0)
        self.camera = SimpleNamespace(background_color=None)

    def add(self, *mobs):
        self.mobjects.extend(mobs)

    def remove(self, *mobs):
        self.mobjects = [m for m in self.mobjects if m not in mobs]

    def bring_to_front(self, *mobs):
        self.remove(*mobs)
        self.add(*mobs)

    def wait(self, *_args, **_kwargs):
        pass

    def replace(self, old, new):
        self.remove(old)
        self.add(new)

    def get_mobject_family_members(self):
        return [part for mob in self.mobjects for part in mob.get_family()]


def _laid_out(fmt, scenes):
    """(director, copy of the stage after each scene) of ``scenes`` laid out in ``fmt``; no frames."""
    from manim import tempconfig
    from manim.animation.animation import prepare_animation

    from colabgram.director import Director
    from colabgram.fonts import register_fonts
    from colabgram.handlers import HANDLERS
    from colabgram.render import frame_settings

    register_fonts()  # as render does: Pango must see the bundled fonts before any Text
    script = normalize_script({"format": fmt, "scenes": scenes})
    stages = []
    with tempconfig(frame_settings(fmt, "draft")):
        d = Director(_LayoutScene(), script)

        def play(*anims, run_time=None):
            for anim in map(prepare_animation, anims):
                anim._setup_scene(d.scene)
                anim.begin()
                anim.interpolate(1.0)
                anim.finish()
                anim.clean_up_from_scene(d.scene)

        d.play = play
        for item in script["scenes"]:
            builtin = getattr(d, f"_{item['type']}", None)
            if builtin is not None:
                builtin(**item["params"])
            else:
                HANDLERS[item["type"]](d, **item["params"])
            stages.append(d.stage and d.stage.copy())  # the next scene's light sweep moves the original
    return d, stages


def test_morph_math_step_is_as_large_as_the_same_equation():
    _, (eq_stage, morph_stage) = _laid_out("landscape", [{"equation": "c^2"}, {"morph": ["a^2 + b^2", "c^2"]}])
    equation, step = eq_stage[1], morph_stage[1]
    assert step.height == pytest.approx(equation.height, rel=1e-3)
    assert step.width == pytest.approx(equation.width, rel=1e-3)


MORPH_TOPICS = ["percentage", "perimeter_area", "quadratic_formula"]


@pytest.mark.parametrize("fmt", ["landscape", "vertical", "square"])
@pytest.mark.parametrize("topic_id", MORPH_TOPICS)
def test_template_morph_steps_are_never_larger_than_an_equation_and_keep_padding(topic_id, fmt):
    from colabgram.library import get_topic
    from colabgram.mathtext import build_equation

    scenes = get_topic(topic_id).script["scenes"]
    raw = [{s["type"]: s["params"]} for s in scenes if s["type"] in ("title", "morph")]
    d, stages = _laid_out(fmt, raw)
    morphs = [(s, st) for s, st in zip(raw, stages) if "morph" in s]
    assert morphs
    for scene, stage in morphs:
        card, step = stage[0], stage[1]
        last = scene["morph"]["steps"][-1]
        natural = build_equation(last, "#ffffff", [], "#ffffff")[0]
        assert step.height <= natural.height * (1 + 1e-3), last  # never enlarged past equation size
        assert card.width - step.width >= 2 * 0.45 - 1e-3  # padding on both sides
        assert card.height - step.height >= 2 * 0.45 - 1e-3
        assert -d.max_w / 2 - 0.45 - 1e-3 <= card.get_left()[0] and card.get_right()[0] <= d.max_w / 2 + 0.45 + 1e-3


def test_text_morph_keeps_its_size():
    d, (stage,) = _laid_out("landscape", [{"morph": {"steps": ["hello", "world"], "mode": "text"}}])
    from manim import tempconfig

    from colabgram.render import frame_settings

    with tempconfig(frame_settings("landscape", "draft")):
        natural = d.text("world", 64, width=26)
    assert stage[1].height == pytest.approx(natural.height, rel=1e-3)


# -- real render ------------------------------------------------------------------------
@pytest.mark.render
@pytest.mark.parametrize("theme", ["aurora", "synth", "ink"])
def test_render_every_fx_primitive(tmp_path, theme):
    out = build_fx_video(theme, pace=0.3).render(tmp_path / "fx.mp4", quality="draft")
    assert out.exists() and out.stat().st_size > 10_000
    duration = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out)],
        capture_output=True, text=True, check=True,
    ).stdout
    assert float(duration) > 5
