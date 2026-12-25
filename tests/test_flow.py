"""colabgram.flow: flowcharts, pipeline, function machine, sequence diagram + CS templates — v0.5.1 T3."""

from __future__ import annotations

from functools import partial

import numpy as np
import pytest
from typer.testing import CliRunner

from colabgram import ScriptError, Video
from colabgram.cli import app
from colabgram.library import get_topic
from colabgram.primitives import PRIMITIVES, normalize_scene
from colabgram.script import normalize_script, serialize_script

runner = CliRunner()
NAMES = ("flow_steps", "flow_decision", "flow_loop", "flow_pipeline", "flow_function", "flow_sequence")
TOPICS = {  # id -> (level, exact source slug)
    "what_is_a_computer": ("primary", "cs_primary_what_is_a_computer_what_is_a_computer"),
    "simple_algorithm": ("primary", "cs_primary_simple_algorithm_algorithms_step_by_step_instructions"),
    "conditionals_loops": ("middle", "cs_middle_conditionals_and_loops_conditionals_loops"),
    "what_is_a_function": ("middle", "cs_middle_what_is_a_function_what_is_a_function"),
    "tcp_handshake": ("software_engineer", "cs_software_engineer_tcp_handshake_tcp_three_way_handshake"),
}


# -- registration ----------------------------------------------------------------------
def test_flow_primitives_are_registered_prefixed_and_listed():
    from colabgram.flow.spec import PRIMITIVES as FLOW

    assert tuple(p.name for p in FLOW) == NAMES
    assert all(name.startswith("flow") for name in NAMES)
    assert set(NAMES) <= set(PRIMITIVES)
    result = runner.invoke(app, ["primitives"])
    assert result.exit_code == 0
    for name in NAMES:
        assert f"\n{name} " in "\n" + result.output


# -- shorthand and defaults --------------------------------------------------------------
@pytest.mark.parametrize(
    ("raw", "params"),
    [
        ({"flow_steps": ["a", "b"]},
         {"steps": ["a", "b"], "start": "Inicio", "end": "Fin", "caption": None}),
        ({"flow_decision": {"question": "¿Llueve?", "if_yes": "Paraguas", "if_no": "Gafas"}},
         {"question": "¿Llueve?", "if_yes": "Paraguas", "if_no": "Gafas", "answer": True, "caption": None}),
        ({"flow_loop": 5}, {"limit": 5, "var": "contador", "initial": 0, "caption": None}),
        ({"flow_pipeline": [["2 + 3", "sumar", "5"]]},
         {"examples": [["2 + 3", "sumar", "5"]], "labels": ["Entrada", "Proceso", "Salida"], "caption": None}),
        ({"flow_function": "2*x"}, {"rule": "2*x", "name": "f", "inputs": [1, 2, 3], "caption": None}),
        ({"flow_sequence": ["-> SYN", "<- ACK"]},
         {"messages": ["-> SYN", "<- ACK"], "left": "Cliente", "right": "Servidor", "caption": None}),
    ],
)
def test_shorthand_and_defaults(raw, params):
    assert normalize_scene(0, raw) == {"type": next(iter(raw)), "params": params}


def test_flow_accepts_bounds():
    assert normalize_scene(0, {"flow_steps": ["x" * 32] * 5})["params"]["steps"] == ["x" * 32] * 5
    assert normalize_scene(0, {"flow_loop": {"limit": 99, "initial": 93}})["params"]["initial"] == 93
    assert normalize_scene(0, {"flow_loop": {"limit": 1, "var": "abcdefghij"}})["params"]["var"] == "abcdefghij"
    params = normalize_scene(0, {"flow_function": {"rule": "x/2", "inputs": [-1000, 1000, 2.5, 0]}})["params"]
    assert params["inputs"] == [-1000, 1000, 2.5, 0]
    assert [type(v) for v in params["inputs"]] == [int, int, float, int]
    msgs = ["-> " + "m" * 28, "<-ACK", "-> a", "<- b"]
    assert normalize_scene(0, {"flow_sequence": msgs})["params"]["messages"] == msgs
    examples = [["a" * 24, "b", "c"]] * 3
    assert normalize_scene(0, {"flow_pipeline": examples})["params"]["examples"] == examples


# -- validation: every invalid parameter names the scene ---------------------------------------
STEPS = "parameter 'steps' must be a list of 2 to 5 non-empty texts of at most 32 characters"
NAME16 = "must be a non-empty text of at most 16 characters"
TEXT30 = "must be a non-empty text of at most 30 characters"
COUNT = "must be an integer between 0 and 99"
VAR = "must be a name of at most 10 characters (letters, digits, _)"
EXAMPLES = ("parameter 'examples' must be a list of 1 to 3 examples, each [input, process, output] "
            "with texts of at most 24 characters")
INPUTS = "parameter 'inputs' must be a list of 1 to 4 numbers between -1000 and 1000"
MESSAGES = ("parameter 'messages' must be a list of 1 to 4 messages like '-> SYN' or '<- ACK' "
            "(text of at most 28 characters)")
FS, FD, FL = "scene 1 (flow_steps): ", "scene 1 (flow_decision): ", "scene 1 (flow_loop): "
FP, FF, FQ = "scene 1 (flow_pipeline): ", "scene 1 (flow_function): ", "scene 1 (flow_sequence): "
DECISION = {"question": "q", "if_yes": "y", "if_no": "n"}


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ({"flow_steps": None}, FS + "missing required parameter 'steps'"),
        ({"flow_steps": ["solo"]}, FS + STEPS),
        ({"flow_steps": list("abcdef")}, FS + STEPS),
        ({"flow_steps": ["a", "x" * 33]}, FS + STEPS),
        ({"flow_steps": ["a", " "]}, FS + STEPS),
        ({"flow_steps": "ab"}, FS + STEPS),
        ({"flow_steps": {"steps": ["a", "b"], "start": "x" * 17}}, FS + "parameter 'start' " + NAME16),
        ({"flow_steps": {"steps": ["a", "b"], "end": 3}}, FS + "parameter 'end' " + NAME16),
        ({"flow_steps": {"steps": ["a", "b"], "loop": True}},
         FS + "unknown parameter 'loop'; valid: steps, start, end, caption"),
        ({"flow_decision": {"if_yes": "y", "if_no": "n"}}, FD + "missing required parameter 'question'"),
        ({"flow_decision": {**DECISION, "question": "q" * 31}}, FD + "parameter 'question' " + TEXT30),
        ({"flow_decision": {**DECISION, "if_yes": ""}}, FD + "parameter 'if_yes' " + TEXT30),
        ({"flow_decision": {**DECISION, "answer": "no"}}, FD + "parameter 'answer' must be true or false"),
        ({"flow_decision": {**DECISION, "maybe": 1}},
         FD + "unknown parameter 'maybe'; valid: question, if_yes, if_no, answer, caption"),
        ({"flow_loop": None}, FL + "missing required parameter 'limit'"),
        ({"flow_loop": 100}, FL + "parameter 'limit' " + COUNT),
        ({"flow_loop": 2.5}, FL + "parameter 'limit' " + COUNT),
        ({"flow_loop": True}, FL + "parameter 'limit' " + COUNT),
        ({"flow_loop": {"limit": 5, "initial": -1}}, FL + "parameter 'initial' " + COUNT),
        ({"flow_loop": {"limit": 5, "var": "2x"}}, FL + "parameter 'var' " + VAR),
        ({"flow_loop": {"limit": 5, "var": "contadorxyz"}}, FL + "parameter 'var' " + VAR),
        ({"flow_loop": {"limit": 3, "initial": 3}}, FL + "'limit' 3 must be greater than 'initial' 3"),
        ({"flow_loop": 7}, FL + "0 to 7 is 7 turns; at most 6 fit in a loop"),
        ({"flow_pipeline": None}, FP + "missing required parameter 'examples'"),
        ({"flow_pipeline": []}, FP + EXAMPLES),
        ({"flow_pipeline": [["a", "b"]]}, FP + EXAMPLES),
        ({"flow_pipeline": [["a", "b", "c"]] * 4}, FP + EXAMPLES),
        ({"flow_pipeline": [["a", "b", "c" * 25]]}, FP + EXAMPLES),
        ({"flow_pipeline": {"examples": [["a", "b", "c"]], "labels": ["a", "b"]}},
         FP + "parameter 'labels' must be 3 non-empty texts of at most 16 characters"),
        ({"flow_function": None}, FF + "missing required parameter 'rule'"),
        ({"flow_function": "import os"}, FF + "parameter 'rule' invalid expression 'import os': invalid syntax"),
        ({"flow_function": {"rule": "2*x", "inputs": []}}, FF + INPUTS),
        ({"flow_function": {"rule": "2*x", "inputs": [1, 2, 3, 4, 5]}}, FF + INPUTS),
        ({"flow_function": {"rule": "2*x", "inputs": [1001]}}, FF + INPUTS),
        ({"flow_function": {"rule": "2*x", "inputs": [True]}}, FF + INPUTS),
        ({"flow_function": {"rule": "2*x", "name": "doble x"}}, FF + "parameter 'name' " + VAR),
        ({"flow_function": {"rule": "1/x", "inputs": [2, 0]}}, FF + "'rule' has no value within ±1e+06 at x = 0"),
        ({"flow_function": {"rule": "x**3", "inputs": [1000]}},
         FF + "'rule' has no value within ±1e+06 at x = 1000"),
        ({"flow_sequence": None}, FQ + "missing required parameter 'messages'"),
        ({"flow_sequence": ["SYN"]}, FQ + MESSAGES),
        ({"flow_sequence": ["->  "]}, FQ + MESSAGES),
        ({"flow_sequence": ["-> a"] * 5}, FQ + MESSAGES),
        ({"flow_sequence": ["-> " + "m" * 29]}, FQ + MESSAGES),
        ({"flow_sequence": {"messages": ["-> a"], "left": ""}}, FQ + "parameter 'left' " + NAME16),
    ],
)
def test_invalid_flow_params(raw, message):
    with pytest.raises(ScriptError) as exc:
        normalize_scene(0, raw)
    assert str(exc.value) == message


def test_invalid_scene_index_in_script():
    with pytest.raises(ScriptError, match=r"^scene 2 \(flow_loop\): parameter 'limit'"):
        normalize_script({"scenes": [{"flow_steps": ["a", "b"]}, {"flow_loop": 100}]})


def test_clg_check_reports_flow_error(tmp_path):
    path = tmp_path / "bad.yaml"
    path.write_text("scenes:\n  - flow_loop: 9\n", encoding="utf-8")
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 1
    assert result.stdout == ""
    assert result.stderr == "error: scene 1 (flow_loop): 0 to 9 is 9 turns; at most 6 fit in a loop\n"


def test_rejected_api_call_leaves_video_unchanged():
    v = Video()
    v.flow_steps(["a", "b"])
    with pytest.raises(ScriptError, match=r"^scene 2 \(flow_function\): 'rule' has no value"):
        v.flow_function("1/x", inputs=[0])
    assert v.to_dict()["scenes"] == [{"flow_steps": {"steps": ["a", "b"]}}]


# -- round trips -------------------------------------------------------------------------
SCRIPT = {
    "theme": "cyber",
    "format": "square",
    "scenes": [
        {"flow_steps": {"steps": ["a", "b", "c"], "end": "Listo"}, "say": "Pasos."},
        {"flow_decision": {"question": "¿Llueve?", "if_yes": "Paraguas", "if_no": "Gafas", "answer": False}},
        {"flow_loop": {"limit": 5, "var": "i", "initial": 2, "caption": "c"}},
        {"flow_pipeline": {"examples": [["2 + 3", "sumar", "5"]], "labels": ["In", "Do", "Out"]}},
        {"flow_function": {"rule": "x/2", "name": "mitad", "inputs": [3, 2.5]}},
        {"flow_sequence": {"messages": ["-> SYN", "<- SYN-ACK", "-> ACK"], "right": "Web"}},
    ],
}


def test_round_trip_to_dict_from_dict_and_yaml(tmp_path):
    v = Video.from_dict(SCRIPT)
    assert v.to_dict() == SCRIPT
    assert Video.from_dict(v.to_dict()).to_dict() == SCRIPT
    path = tmp_path / "t.yaml"
    path.write_text(v.to_yaml(), encoding="utf-8")
    assert Video.from_yaml(path).to_dict() == SCRIPT


def test_generic_video_methods():
    v = Video()
    v.flow_loop(5, var="i")
    v.flow_sequence(["-> SYN"], left="A")
    assert v.to_dict()["scenes"] == [
        {"flow_loop": {"limit": 5, "var": "i"}},
        {"flow_sequence": {"messages": ["-> SYN"], "left": "A"}},
    ]


# -- manim-free helpers the renderer draws ---------------------------------------------------
def test_number_text_and_outputs_are_plain_python():
    from colabgram.flow.spec import function_outputs, number_text

    assert [number_text(v) for v in (6.0, np.float64(6.0), 2.5, 1 / 3, -4, 1e6)] == [
        "6", "6", "2.5", "0.333", "-4", "1000000",
    ]
    outs = function_outputs("2*x", [3, 2.5])
    assert outs == [6.0, 5.0] and all(type(v) is float for v in outs)


def test_rule_text_loop_texts_and_messages():
    from colabgram.flow.spec import loop_texts, parse_message, rule_text

    assert rule_text("2*x") == "2 × x"
    assert rule_text("x**2 + 1") == "x^2 + 1"
    assert rule_text("x/2-3") == "x / 2 - 3"
    assert loop_texts("contador", 0, 5) == ("contador = 0", "¿contador < 5?", "contador = contador + 1")
    assert parse_message("-> SYN seq=100") == ("right", "SYN seq=100")
    assert parse_message("<-ACK") == ("left", "ACK")


# -- templates (S1-S3): reference content, Spanish narration on every scene, aurora/cyber ----------
def _scenes(topic_id, kind):
    return [s["params"] for s in get_topic(topic_id).script["scenes"] if s["type"] == kind]


@pytest.mark.parametrize("topic_id", sorted(TOPICS))
def test_template_is_a_narrated_cs_topic_and_checks(topic_id, tmp_path):
    topic = get_topic(topic_id)
    level, slug = TOPICS[topic_id]
    assert (topic.category, topic.level, topic.source) == ("cs", level, slug)
    script = topic.script
    assert script["theme"] in ("aurora", "cyber")
    assert script["voice"]["engine"] == "edge"
    assert script["music"] is not None
    assert script["scenes"][0]["type"] == "title"
    assert all(scene.get("say") for scene in script["scenes"])
    assert any(scene["type"].startswith("flow") for scene in script["scenes"])
    assert normalize_script(serialize_script(script)) == script
    path = tmp_path / f"{topic_id}.yaml"
    assert runner.invoke(app, ["library", "new", topic_id, str(path)]).exit_code == 0
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 0, result.output


def test_templates_show_the_reference_worked_examples():
    pipes = [e for p in _scenes("what_is_a_computer", "flow_pipeline") for e in p["examples"]]
    assert len(pipes) >= 2  # a calculator and a video game
    assert any("5" == e[2] for e in pipes)
    steps = [s for p in _scenes("simple_algorithm", "flow_steps") for s in p["steps"]]
    assert any("mantequilla de maní" in s for s in steps)
    decisions = _scenes("conditionals_loops", "flow_decision")
    assert any("llov" in p["question"].lower() for p in decisions)
    assert {p["answer"] for p in decisions} == {True, False}
    assert any(p["limit"] == 5 for p in _scenes("conditionals_loops", "flow_loop"))
    functions = _scenes("what_is_a_function", "flow_function")
    assert any(p["name"] == "doble" and p["rule"] == "2*x" and len(p["inputs"]) >= 3 for p in functions)
    messages = [m.split()[1] for p in _scenes("tcp_handshake", "flow_sequence") for m in p["messages"]]
    assert messages[:3] == ["SYN", "SYN-ACK", "ACK"]
    assert messages.count("FIN") == 2 and messages[-4:] == ["FIN", "ACK", "FIN", "ACK"]


def test_template_equations_parse_with_mathtext():
    from matplotlib.mathtext import MathTextParser

    parser = MathTextParser("path")
    texts = [p["tex"] for topic_id in TOPICS for p in _scenes(topic_id, "equation")]
    assert texts
    for tex in texts:
        parser.parse(f"${tex}$")


# -- layout: no screen coordinates, readable at 854x480, nothing overlaps ----------------------
CASES = [
    ("flow_steps", {"steps": ["Sacar dos rebanadas de pan", "Untar mantequilla de maní",
                              "Untar mermelada", "Juntar las dos rebanadas"],
                    "caption": "Un algoritmo: pasos precisos, en orden"}),
    ("flow_steps", {"steps": ["Poner el pan en el plato grande"] * 5, "start": "Empezar ahora", "end": "Terminar ya"}),
    ("flow_decision", {"question": "¿Está lloviendo?", "if_yes": "Llevar paraguas",
                       "if_no": "Llevar gafas de sol", "caption": "IF / ELSE: una sola rama se ejecuta"}),
    ("flow_decision", {"question": "q" * 30, "if_yes": "y" * 30, "if_no": "n" * 30, "answer": False}),
    ("flow_loop", {"limit": 5, "caption": "WHILE: repite mientras la condición sea verdadera"}),
    ("flow_loop", {"limit": 99, "initial": 93, "var": "abcdefghij"}),
    ("flow_pipeline", {"examples": [["2 + 3", "Sumar", "5"], ["Botón ▶", "Mover al personaje", "¡Salta!"]],
                       "caption": "Entra información, se procesa, sale un resultado"}),
    ("flow_pipeline", {"examples": [["a" * 24, "b" * 24, "c" * 24]] * 3}),
    ("flow_function", {"rule": "2*x", "name": "doble", "inputs": [3, 5, 10, 7],
                       "caption": "La misma máquina sirve para cualquier entrada"}),
    ("flow_function", {"rule": "x**2 + 1", "name": "abcdefghij", "inputs": [-999, 2.5]}),
    ("flow_sequence", {"messages": ["-> SYN seq=100", "<- SYN-ACK seq=300 ack=101", "-> ACK seq=101 ack=301"],
                       "caption": "Saludo de tres vías"}),
    ("flow_sequence", {"messages": ["-> FIN seq=201 ack=351", "<- ACK ack=202",
                                    "<- FIN seq=351 ack=202", "-> ACK seq=202 ack=352"]}),
    ("flow_sequence", {"messages": ["-> SYN-ACK seq=3000 ack=1001 xy"] * 4, "left": "Navegador web 01",
                       "right": "Servidor central"}),
]
FORMATS = ["landscape", "vertical", "square"]


def _run(make, fmt, kind, raw, theme="aurora", play=None):
    """Director after the ``kind`` scene laid out in ``fmt`` (the stage has the whole frame)."""
    from manim import config, tempconfig

    from colabgram.handlers import HANDLERS
    from colabgram.render import frame_settings

    script = normalize_script({"format": fmt, "theme": theme, "scenes": [{kind: raw}]})
    with tempconfig(frame_settings(fmt, "draft")):
        d = make(script)
        if play is not None:
            d.play = partial(play, d)
        HANDLERS[kind](d, **script["scenes"][0]["params"])
        frame = (config.frame_width, config.frame_height)
    return d, frame


def _texts(mob):
    from manim import Text

    return [m for m in mob.get_family() if isinstance(m, Text)]


def _strokes(mob):
    """Points along every drawn non-text part (outlines, connectors, heads, lifelines)."""
    glyphs = {id(g) for t in _texts(mob) for g in t.get_family()}
    out = []
    for part in mob.get_family():
        if id(part) in glyphs or not part.has_points():
            continue
        pts = part.points
        steps = np.linspace(0, 1, 9)[:, None, None]
        out.append((pts[:-1][None] * (1 - steps) + pts[1:][None] * steps).reshape(-1, 3))
    return np.concatenate(out)


def _box(m, pad=0.0):
    return (m.get_left()[0] - pad, m.get_bottom()[1] - pad, m.get_right()[0] + pad, m.get_top()[1] + pad)


def _size(d, text):
    """Font size ``text`` shows at after the fit, from its first glyph."""
    return 100 * text[0].height / d.text(text.text[0], 100).height


@pytest.mark.parametrize("fmt", FORMATS)
@pytest.mark.parametrize(("kind", "raw"), CASES)
def test_stage_fits_the_frame_and_no_label_overlaps(kind, raw, fmt, layout_director):
    d, (fw, fh) = _run(layout_director, fmt, kind, raw)
    stage = d.stage
    assert -fw / 2 <= stage.get_left()[0] and stage.get_right()[0] <= fw / 2
    assert -fh / 2 <= stage.get_bottom()[1] and stage.get_top()[1] <= fh / 2
    texts = _texts(stage)
    assert texts
    boxes = [_box(t) for t in texts]
    for i, a in enumerate(boxes):  # no label overlaps another label
        for b in boxes[i + 1:]:
            assert a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1], (a, b)
    pts = _strokes(stage)
    for text, (x0, y0, x1, y1) in zip(texts, boxes):  # ...nor a connector, outline or node edge
        inside = (pts[:, 0] > x0 - 0.02) & (pts[:, 0] < x1 + 0.02) & (pts[:, 1] > y0 - 0.02) & (pts[:, 1] < y1 + 0.02)
        assert not inside.any(), (text.original_text, pts[inside][:3])


@pytest.mark.parametrize(("kind", "raw"), CASES)
def test_labels_and_captions_stay_readable_in_landscape(kind, raw, layout_director):
    d, _ = _run(layout_director, "landscape", kind, raw)
    caption = "".join(raw.get("caption", "").split())
    texts = _texts(d.stage)
    assert any(t.text == caption for t in texts) == bool(caption)
    for text in texts:
        floor = 28 if caption and text.text == caption else 24
        assert _size(d, text) >= floor - 1e-6, (text.original_text, _size(d, text))


@pytest.mark.parametrize("theme", ["aurora", "synth", "ink", "neon", "cyber", "candy"])
def test_every_primitive_builds_in_every_theme(theme, layout_director):
    from colabgram.themes import get_theme

    colors = {c.lower() for c in vars(get_theme(theme)).values() if isinstance(c, str) and c.startswith("#")}
    for kind, raw in CASES[::2]:
        d, _ = _run(layout_director, "square", kind, raw, theme=theme)
        for part in d.stage.get_family():
            if part.has_points() and part.get_stroke_width() > 0 and part.get_stroke_opacity() > 0:
                assert part.get_stroke_color().to_hex().lower() in colors | {"#ffffff"}, (kind, part)


# -- live parts: what a running animation replaces is not left drawn (v0.5.0 L22/L23) -------------
def _probe(record, d, *anims, run_time=None):
    """Play like manim's Cairo renderer: the family captured at begin() is drawn every frame;
    record what is drawn at alpha 0.5."""
    from manim.animation.animation import prepare_animation
    from manim.utils.family import extract_mobject_family_members

    prepared = [prepare_animation(a) for a in anims]
    for anim in prepared:
        anim._setup_scene(d.scene)
        anim.begin()
        if anim.mobject not in d.scene.mobjects:
            d.scene.add(anim.mobject)
    moving = extract_mobject_family_members(d.scene.mobjects)
    for anim in prepared:
        anim.interpolate(0.5)
    drawn = {id(m) for m in extract_mobject_family_members(moving, only_those_with_points=True)}
    record.append([t for t in _texts(VGroupOf(moving)) if any(id(g) in drawn for g in t.get_family())])
    for anim in prepared:
        anim.interpolate(1.0)
        anim.finish()
        anim.clean_up_from_scene(d.scene)


def VGroupOf(mobs):  # noqa: N802
    from manim import Group

    return Group(*mobs)


def _numbers(texts):
    return [t for t in texts if t.text.lstrip("-").replace(".", "").isdigit()]


def test_loop_counter_shows_only_the_live_value(layout_director):
    seen = []
    d, _ = _run(layout_director, "landscape", "flow_loop", {"limit": 5, "initial": 1},
                play=partial(_probe, seen))
    counts = [len({id(t) for t in _numbers(texts)}) for texts in seen]
    assert max(counts) <= 2
    assert counts.count(2) == 4  # only while each of the 4 increments crosses over
    final = _numbers(_texts(VGroupOf(d.scene.mobjects)))
    assert [t.text for t in final] == ["5"]
    assert [t.text for t in _numbers(_texts(d.stage))] == ["5"]


def test_pipeline_shows_one_example_at_a_time(layout_director):
    examples = [["uno", "dos", "tres"], ["cuatro", "cinco", "seis"], ["siete", "ocho", "nueve"]]
    which = {text: i for i, ex in enumerate(examples) for text in ex}
    seen = []
    d, _ = _run(layout_director, "landscape", "flow_pipeline", {"examples": examples},
                play=partial(_probe, seen))
    shown = [sorted({which[t.text] for t in texts if t.text in which}) for texts in seen]
    assert all(len(s) <= 1 for s in shown), shown
    order = [s[0] for s in shown if s]
    assert order == sorted(order) and set(order) == {0, 1, 2}
    on_scene = {t.text for t in _texts(VGroupOf(d.scene.mobjects))}
    assert {"siete", "ocho", "nueve"} <= on_scene and not (set(which) - {"siete", "ocho", "nueve"}) & on_scene
    assert {t.text for t in _texts(d.stage)} & set(which) == {"siete", "ocho", "nueve"}


def test_function_machine_keeps_one_input_and_one_output_chip(layout_director):
    seen = []
    d, _ = _run(layout_director, "landscape", "flow_function",
                {"rule": "2*x", "name": "doble", "inputs": [3, 5, 10]}, play=partial(_probe, seen))
    assert max(len({id(t) for t in _numbers(texts)}) for texts in seen) <= 2
    final = _texts(VGroupOf(d.scene.mobjects))
    assert [t.text for t in _numbers(final)] == ["20"]
    calls = [t.original_text for t in final if t.original_text.startswith("doble(")]
    assert calls[-3:] == ["doble(3) = 6", "doble(5) = 10", "doble(10) = 20"]
    assert not any("np." in t.original_text or "float" in t.original_text for t in final)


@pytest.mark.parametrize("fmt", FORMATS)
def test_function_calls_line_up_on_their_column_edge(fmt, layout_director):
    """Calls of different widths in one column share their left edge, like rows of a table."""
    d, _ = _run(layout_director, fmt, "flow_function", {"rule": "2*x", "name": "doble", "inputs": [0, 7, 25]})
    calls = [t for t in _texts(d.stage) if t.original_text.startswith("doble(") and " = " in t.original_text]
    assert [t.original_text for t in calls] == ["doble(0) = 0", "doble(7) = 14", "doble(25) = 50"]
    assert calls[0].get_left()[0] == pytest.approx(calls[2].get_left()[0], abs=1e-3)  # first column
    assert calls[1].get_left()[0] > calls[0].get_right()[0]  # second column, beside it


@pytest.mark.parametrize("answer", [True, False])
def test_dimmed_branch_connector_stays_a_line(answer, layout_director):
    """The branch not taken dims to a faint line, never a filled wedge at its corner."""
    from manim import VMobject

    d, _ = _run(layout_director, "landscape", "flow_decision",
                {"question": "¿Está lloviendo?", "if_yes": "Llevar paraguas", "if_no": "Llevar gafas de sol",
                 "answer": answer})
    connectors = [m for m in d.stage.get_family() if type(m) is VMobject and m.has_points()]
    assert len(connectors) == 2
    assert sorted(round(m.get_stroke_opacity(), 2) for m in connectors) == [0.3, 0.9]
    assert [m.get_fill_opacity() for m in connectors] == [0, 0]


# -- docs ---------------------------------------------------------------------------------
def test_engine_doc_covers_primitives_templates_and_its_example_validates():
    import re
    from pathlib import Path

    import yaml

    doc = (Path(__file__).resolve().parents[1] / "docs/engines/flow.md").read_text(encoding="utf-8")
    for name in (*NAMES, *TOPICS):
        assert f"`{name}`" in doc, name
    for name in NAMES:
        for param in PRIMITIVES[name].param_map:
            assert f"| `{param}` |" in doc, (name, param)
    blocks = re.findall(r"```yaml\n(.*?)```", doc, re.S)
    assert blocks
    script = normalize_script(yaml.safe_load(blocks[0]))
    assert {s["type"] for s in script["scenes"]} >= set(NAMES)
