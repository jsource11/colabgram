"""colabgram.bits: binary switches, logic gates and RSA step by step (v0.5.1 T4: S1, S2, S3).

Fast, no video: handlers run on a frameless scene that plays every animation at alpha 0.5
(probing what is drawn) and then at its end.
"""

from __future__ import annotations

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

from conftest import LayoutScene

runner = CliRunner()
ROOT = Path(__file__).resolve().parents[1]
NAMES = ("bits", "bits_gate", "bits_rsa")
TOPICS = {
    "binary_numbers": ("primary", "cs_primary_binary_numbers_binary_numbers"),
    "boolean_logic_gates": ("middle", "cs_middle_boolean_logic_gates_boolean_logic_gates"),
    "rsa_encryption": ("software_engineer", "cs_software_engineer_rsa_encryption_rsa_encryption"),
}
FRAMES = {"landscape": (8 * 16 / 9, 8.0), "vertical": (8.0, 8 * 16 / 9), "square": (8.0, 8.0)}
THEMES = ("aurora", "cyber", "synth", "ink", "neon", "candy")


# -- registration ----------------------------------------------------------------------
def test_bits_primitives_are_registered_listed_and_prefixed():
    assert set(NAMES) <= set(PRIMITIVES)
    from colabgram.bits.spec import PRIMITIVES as OWN

    assert all(p.name == "bits" or p.name.startswith("bits_") for p in OWN)
    result = runner.invoke(app, ["primitives"])
    assert result.exit_code == 0
    for name in NAMES:
        assert f"\n{name} " in "\n" + result.output


# -- shorthand, defaults and round trips --------------------------------------------------
def test_bits_shorthand_and_defaults():
    assert normalize_scene(0, {"bits": 5}) == {
        "type": "bits", "params": {"values": [5], "width": 4, "sum": True, "caption": None},
    }
    assert normalize_scene(0, {"bits": [0, 1, 2, 3]})["params"]["values"] == [0, 1, 2, 3]


def test_bits_gate_shorthand_and_defaults():
    assert normalize_scene(0, {"bits_gate": "nand"}) == {
        "type": "bits_gate", "params": {"gate": "nand", "caption": None},
    }


def test_bits_rsa_shorthand_and_defaults():
    assert normalize_scene(0, {"bits_rsa": "keys"}) == {
        "type": "bits_rsa",
        "params": {"step": "keys", "p": 3, "q": 11, "e": 3, "message": 7,
                   "names": ["Alice", "Bob"], "caption": None},
    }


def test_bits_accepts_bounds():
    assert normalize_scene(0, {"bits": {"values": [255, 0], "width": 8}})["params"]["values"] == [255, 0]
    assert normalize_scene(0, {"bits": {"values": [1] * 8, "width": 1}})["params"]["width"] == 1
    rsa = normalize_scene(0, {"bits_rsa": {"step": "encrypt", "p": 61, "q": 53, "e": 17, "message": 65}})
    assert rsa["params"]["message"] == 65


@pytest.mark.parametrize("raw", [
    {"bits": {"values": [0, 1, 2, 3], "caption": "Contar en binario"}},
    {"bits": {"values": 9, "width": 5, "sum": False}},
    {"bits_gate": {"gate": "or", "caption": "Basta un 1"}},
    {"bits_rsa": {"step": "decrypt", "p": 5, "q": 7, "e": 5, "message": 2, "names": ["Ana", "Beto"]}},
])
def test_bits_scenes_round_trip(raw):
    script = normalize_script({"scenes": [raw]})
    assert normalize_script(serialize_script(script)) == script


# -- validation: exact messages naming the scene -------------------------------------------
VALUES = "parameter 'values' must be a number or a list of 1 to 8 numbers, each between 0 and 255"
PRIME = "must be a prime number between 2 and 97"


@pytest.mark.parametrize(("raw", "message"), [
    ({"bits": -1}, f"scene 1 (bits): {VALUES}"),
    ({"bits": 256}, f"scene 1 (bits): {VALUES}"),
    ({"bits": []}, f"scene 1 (bits): {VALUES}"),
    ({"bits": [1] * 9}, f"scene 1 (bits): {VALUES}"),
    ({"bits": [True]}, f"scene 1 (bits): {VALUES}"),
    ({"bits": [1.5]}, f"scene 1 (bits): {VALUES}"),
    ({"bits": {"values": 1, "width": 0}}, "scene 1 (bits): parameter 'width' must be an integer between 1 and 8"),
    ({"bits": {"values": 1, "width": 9}}, "scene 1 (bits): parameter 'width' must be an integer between 1 and 8"),
    ({"bits": {"values": [3, 16]}}, "scene 1 (bits): value 16 needs more than 4 switches (at most 15)"),
    ({"bits": {"values": 1, "sum": "yes"}}, "scene 1 (bits): parameter 'sum' must be true or false"),
    ({"bits_gate": "xor"}, "scene 1 (bits_gate): parameter 'gate' must be one of: and, or, not, nand"),
    ({"bits_gate": {}}, "scene 1 (bits_gate): missing required parameter 'gate'"),
    ({"bits_rsa": "sign"}, "scene 1 (bits_rsa): parameter 'step' must be one of: keys, encrypt, decrypt"),
    ({"bits_rsa": {"step": "keys", "p": 4}}, f"scene 1 (bits_rsa): parameter 'p' {PRIME}"),
    ({"bits_rsa": {"step": "keys", "q": 101}}, f"scene 1 (bits_rsa): parameter 'q' {PRIME}"),
    ({"bits_rsa": {"step": "keys", "p": 3.0}}, f"scene 1 (bits_rsa): parameter 'p' {PRIME}"),
    ({"bits_rsa": {"step": "keys", "e": -3}}, "scene 1 (bits_rsa): parameter 'e' must be an integer >= 0"),
    ({"bits_rsa": {"step": "keys", "message": "hola"}},
     "scene 1 (bits_rsa): parameter 'message' must be an integer >= 0"),
    ({"bits_rsa": {"step": "keys", "p": 11}}, "scene 1 (bits_rsa): 'p' and 'q' must be different primes"),
    ({"bits_rsa": {"step": "keys", "e": 20}}, "scene 1 (bits_rsa): 'e' 20 must be between 2 and φ(n) - 1 = 19"),
    ({"bits_rsa": {"step": "keys", "p": 2, "q": 3}},
     "scene 1 (bits_rsa): 'e' 3 must be between 2 and φ(n) - 1 = 1"),
    ({"bits_rsa": {"step": "keys", "e": 4}},
     "scene 1 (bits_rsa): 'e' 4 shares a factor with φ(n) = 20; pick e with gcd(e, 20) = 1"),
    ({"bits_rsa": {"step": "keys", "message": 33}}, "scene 1 (bits_rsa): 'message' 33 must be smaller than n = 33"),
    ({"bits_rsa": {"step": "keys", "names": ["Alice"]}},
     "scene 1 (bits_rsa): 'names' must be two names: the sender and the receiver"),
    ({"bits_rsa": {"step": "decrypt", "p": 61, "q": 53, "e": 17, "message": 65}},
     "scene 1 (bits_rsa): exponent d = 2753 needs 15 steps; at most 6 fit on screen "
     "(choose smaller primes or another e)"),
])
def test_invalid_parameters_name_the_scene(raw, message):
    with pytest.raises(ScriptError) as exc:
        normalize_scene(0, raw)
    assert str(exc.value) == message


def test_long_exponent_only_matters_for_the_step_that_uses_it():
    big = {"p": 61, "q": 53, "e": 17, "message": 65}
    for step in ("keys", "encrypt"):
        assert normalize_scene(0, {"bits_rsa": {"step": step, **big}})["params"]["step"] == step


# -- values the renderer draws (plain ints, mathtext) -------------------------------------
def test_place_values_and_sums():
    from colabgram.bits.spec import bit_digits, place_sum, place_values

    assert place_values(4) == [8, 4, 2, 1]
    assert bit_digits(5, 4) == [0, 1, 0, 1]
    assert [place_sum(v, 4) for v in (0, 1, 2, 3, 13)] == ["0", "1", "2", "2 + 1 = 3", "8 + 4 + 1 = 13"]
    assert all(type(b) is int for b in bit_digits(255, 8))


@pytest.mark.parametrize(("gate", "outputs"), [
    ("and", [0, 0, 0, 1]), ("or", [0, 1, 1, 1]), ("not", [1, 0]), ("nand", [1, 1, 1, 0]),
])
def test_truth_tables(gate, outputs):
    from colabgram.bits.spec import truth_table

    rows = truth_table(gate)
    assert [q for _, q in rows] == outputs
    assert [list(i) for i, _ in rows] == ([[0], [1]] if gate == "not" else [[0, 0], [0, 1], [1, 0], [1, 1]])


def test_rsa_keys_and_square_and_multiply_steps():
    from colabgram.bits.spec import modpow_steps, rsa_exchange, rsa_key_lines, rsa_keys

    assert rsa_keys(3, 11, 3) == {"n": 33, "phi": 20, "e": 3, "d": 7}
    assert rsa_keys(61, 53, 17)["d"] == 2753
    assert rsa_key_lines(3, 11, 3)[0] == "n = p \\cdot q = 3 \\cdot 11 = 33"
    lines, result = modpow_steps(13, 7, 33)
    assert result == 7 and type(result) is int
    assert lines == [
        "13^{2} = 169 \\equiv 4",
        "13^{4} \\equiv 4^{2} = 16",
        "13^{6} \\equiv 16 \\cdot 4 = 64 \\equiv 31",
        "13^{7} \\equiv 31 \\cdot 13 = 403 \\equiv 7",
    ]
    assert modpow_steps(65, 17, 3233)[1] == 2790
    enc = rsa_exchange("encrypt", 3, 11, 3, 7)
    dec = rsa_exchange("decrypt", 3, 11, 3, 7)
    assert (enc["given"], enc["result"], dec["given"], dec["result"]) == ("m = 7", "c = 13", "c = 13", "m = 7")
    parser = MathTextParser("path")
    for tex in [*rsa_key_lines(3, 11, 3), enc["head"], *enc["lines"], dec["head"], *dec["lines"],
                enc["given"], dec["result"]]:
        parser.parse(f"${tex}$")


# -- handlers on a frameless scene -------------------------------------------------------
class ProbeScene(LayoutScene):
    """Plays every animation at alpha 0.5, records what is drawn then, then finishes it.

    ``retired``: parts the handler took off the scene (replaced values). Manim draws the
    family it collected at begin(), so a retired part must never be in that family."""

    def __init__(self):
        super().__init__()
        self.retired: dict[int, object] = {}  # id -> part (kept alive: ids are never reused)
        self.ghosts: list = []
        self.leaks: list = []
        self.plays = 0

    def add(self, *mobs):
        for mob in mobs:
            for part in mob.get_family():
                self.retired.pop(id(part), None)
            if mob in self.mobjects:
                self.mobjects.remove(mob)
            self.mobjects.append(mob)

    def remove(self, *mobs):
        def strip(group):  # as Scene.remove: a removed part also leaves the groups holding it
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
        on_scene = {id(p) for m in self.mobjects for p in m.get_family()}
        self.retired.update({id(p): p for m in mobs for p in m.get_family() if id(p) not in on_scene})

    bring_to_front = add

    def wait(self, duration=1.0, **_):
        self.renderer.time += duration

    def play(self, *anims, run_time=None, **_):
        from manim.animation.animation import prepare_animation
        from manim.utils.family import extract_mobject_family_members

        prepared = [prepare_animation(a) for a in anims]
        for anim in prepared:
            anim._setup_scene(self)
            anim.begin()
            if anim.mobject not in self.get_mobject_family_members():  # as Scene.play does
                self.add(anim.mobject)
        moving = extract_mobject_family_members(self.mobjects)  # kept for the whole play()
        for anim in prepared:
            anim.interpolate(0.5)
        drawn = {id(m) for m in extract_mobject_family_members(moving, only_those_with_points=True)}
        self.ghosts.extend(drawn & self.retired.keys())
        for anim in prepared:
            anim.interpolate(1.0)
            anim.finish()
            anim.clean_up_from_scene(self)
        self.plays += 1
        self.renderer.time += run_time or 1.0


@pytest.fixture(scope="module")
def media(tmp_path_factory):
    return tmp_path_factory.mktemp("media")  # shared text cache, removed by pytest


def _run(scenes, fmt="landscape", theme="aurora", media=None, title=None):
    """Run ``scenes`` through the Director (title retire and stage exits included); return
    (director, stage left by each scene)."""
    from manim import tempconfig

    from colabgram.director import Director
    from colabgram.fonts import register_fonts
    from colabgram.handlers import HANDLERS

    register_fonts()
    data = {"theme": theme, "format": fmt, "scenes": ([{"title": title}] if title else []) + scenes}
    script = normalize_script(data)
    width, height = FRAMES[fmt]
    stages = []
    with tempconfig({"frame_width": width, "frame_height": height, "media_dir": str(media)}):
        d = Director(ProbeScene(), script)
        backdrop = {id(p) for m in d.scene.mobjects for p in m.get_family()}
        for item in script["scenes"]:
            if item["type"] == "title":
                d._title(**item["params"])
                continue
            d.retire_title()
            HANDLERS[item["type"]](d, **item["params"])
            live = {id(part) for part in d.stage.get_family()}
            d.scene.leaks.extend(live & d.scene.retired.keys())  # a retired part kept on stage
            drawn = {id(p) for m in d.scene.mobjects for p in m.get_family() if p.has_points()}
            d.scene.leaks.extend(drawn - live - backdrop)  # a replaced part left on the scene
            stages.append(d.stage.copy())  # the next scene's exit moves the stage itself
        d.clear_stage()
    return d, stages


SAMPLES = [
    {"bits": {"values": [0, 1, 2, 3], "caption": "Contar en binario con 4 interruptores"}},
    {"bits": {"values": [5, 255, 0], "width": 8}},
    {"bits": {"values": 1, "width": 1, "sum": False}},
    {"bits_gate": {"gate": "and", "caption": "Solo da 1 si las dos entradas son 1"}},
    {"bits_gate": "or"},
    {"bits_gate": "not"},
    {"bits_gate": {"gate": "nand", "caption": "NAND = NOT(AND)"}},
    {"bits_rsa": {"step": "keys", "caption": "Bob publica (e, n) y guarda d"}},
    {"bits_rsa": {"step": "encrypt", "caption": "Alice cifra con la clave pública de Bob"}},
    {"bits_rsa": {"step": "decrypt", "caption": "Solo Bob, con d, recupera el mensaje"}},
    {"bits_rsa": {"step": "encrypt", "p": 61, "q": 53, "e": 17, "message": 65}},
]


@pytest.mark.parametrize(("fmt", "theme"), [(f, THEMES[(2 * i + k) % len(THEMES)])
                                           for i, f in enumerate(FRAMES) for k in (0, 1)])
def test_every_primitive_builds_and_replaced_values_never_stay_drawn(fmt, theme, media):
    """Every format and theme. v0.5.0 L23: a replaced digit, sum, badge or chip must not stay
    drawn mid-play (probed at alpha 0.5) and must not come back with the stage exit."""
    d, stages = _run(SAMPLES, fmt, theme, media)
    assert len(stages) == len(SAMPLES)
    assert d.scene.plays > len(SAMPLES)
    assert d.scene.retired  # values were replaced
    assert not d.scene.ghosts and not d.scene.leaks


def _texts(mob):
    from manim import Text

    return [m for m in mob.get_family() if isinstance(m, Text)]


def test_switches_end_on_the_last_value_with_its_sum(media, monkeypatch):
    from colabgram.bits import handlers

    built = _tag_equations(monkeypatch, handlers)
    _, (stage,) = _run([{"bits": {"values": [0, 1, 2, 3, 6]}}], media=media)
    digits = [t.text for t in _texts(stage) if t.text in ("0", "1") and getattr(t, "bits_role", None) == "digit"]
    assert digits == ["0", "1", "1", "0"]
    assert [e.tex for e in _equations(stage)] == ["4 + 2 = 6"]
    assert {"0", "1", "2 + 1 = 3", "4 + 2 = 6"} <= set(built)


def test_gate_table_shows_every_row_and_its_output(media):
    _, stages = _run([{"bits_gate": "and"}, {"bits_gate": "not"}], media=media)
    texts = [t.text for t in _texts(stages[0])]
    assert texts.count("A") == 2 and texts.count("B") == 2 and texts.count("Q") == 2  # wire + header
    cells = [t.text for t in _texts(stages[0]) if getattr(t, "bits_role", None) == "out"]
    assert cells == ["0", "0", "0", "1"]
    cells = [t.text for t in _texts(stages[1]) if getattr(t, "bits_role", None) == "out"]
    assert cells == ["1", "0"]


def test_rsa_steps_show_their_lines(media, monkeypatch):
    from colabgram.bits import handlers
    from colabgram.bits.spec import rsa_exchange, rsa_key_lines

    _tag_equations(monkeypatch, handlers)
    _, stages = _run([{"bits_rsa": "keys"}, {"bits_rsa": "encrypt"}, {"bits_rsa": "decrypt"}], media=media)
    shown = [[e.tex for e in _equations(s)] for s in stages]
    assert rsa_key_lines(3, 11, 3) == shown[0][:4]
    assert "(e, n) = (3, 33)" in shown[0] and "(d, n) = (7, 33)" in shown[0]
    for step, lines in zip(("encrypt", "decrypt"), shown[1:]):
        ex = rsa_exchange(step, 3, 11, 3, 7)
        assert [ex["head"], *ex["lines"]] == [t for t in lines if t in [ex["head"], *ex["lines"]]]
        assert ex["result"] in lines  # decrypt: the ciphertext chip became the message
        assert (ex["given"] in lines) == (step == "encrypt")
    assert {"Alice", "Bob"} <= {t.text for t in _texts(stages[1])}


# -- layout and readability (v0.5.0 L18) ----------------------------------------------------
def _tag_equations(monkeypatch, module):
    real = module.build_equation
    built = []

    def tagged(tex, *args, **kwargs):
        eq, found = real(tex, *args, **kwargs)
        eq.tex, eq.natural = tex, eq.height / kwargs.get("scale", 1.8)
        built.append(tex)
        return eq, found

    monkeypatch.setattr(module, "build_equation", tagged)
    return built


def _equations(mob):
    return [m for m in mob.get_family() if hasattr(m, "tex")]


def _labels(stage):
    return _texts(stage) + _equations(stage)


def _shapes(stage, labels):
    """Strokes that a label must not cover: wires, gates, switches, bulbs, arrows.
    Cards, chips and halos (faint strokes) are backgrounds."""
    from manim import VMobject

    text_parts = {id(p) for label in labels for p in label.get_family()}
    card = {id(p) for p in stage[0].get_family()}
    return [
        m for m in stage.get_family()
        if isinstance(m, VMobject) and m.has_points() and not m.submobjects
        and id(m) not in text_parts and id(m) not in card
        and m.get_stroke_width() >= 1 and m.get_stroke_opacity() >= 0.5
    ]


def _overlap(a, b, pad=0.0):
    return not (
        a.get_right()[0] + pad <= b.get_left()[0] or b.get_right()[0] + pad <= a.get_left()[0]
        or a.get_top()[1] + pad <= b.get_bottom()[1] or b.get_top()[1] + pad <= a.get_bottom()[1]
    )


def _inside(mob, fmt):
    width, height = FRAMES[fmt]
    return (mob.get_left()[0] >= -width / 2 and mob.get_right()[0] <= width / 2
            and mob.get_bottom()[1] >= -height / 2 and mob.get_top()[1] <= height / 2)


@pytest.mark.parametrize("fmt", FRAMES)
def test_labels_never_overlap_labels_or_strokes_and_stay_in_frame(fmt, media, monkeypatch):
    from colabgram.bits import handlers

    _tag_equations(monkeypatch, handlers)
    _, stages = _run(SAMPLES, fmt, "aurora", media)
    for raw, stage in zip(SAMPLES, stages):
        labels = _labels(stage)
        assert labels, raw
        clashes = [(a, b) for i, a in enumerate(labels) for b in labels[i + 1:]
                   if b not in a.get_family() and a not in b.get_family() and _overlap(a, b)]
        assert not clashes, (raw, [(getattr(a, "text", getattr(a, "tex", "")),
                                    getattr(b, "text", getattr(b, "tex", ""))) for a, b in clashes])
        covered = [(getattr(label, "text", getattr(label, "tex", "")), type(shape).__name__)
                   for label in labels for shape in _shapes(stage, labels) if _overlap(label, shape)]
        assert not covered, (raw, covered)
        assert _inside(stage, fmt), raw


def _font_size(mob, d) -> float:
    """Text: its font size; equation: the font size whose digit height matches its glyphs."""
    from colabgram.mathtext import build_equation

    if hasattr(mob, "tex"):
        one, _ = build_equation("0", "#ffffff", [], "#ffffff", scale=1.0)
        per_scale = 24 * one.height / d.text("0", 24).height  # a scale-1 equation's font size
        return per_scale * mob.height / mob.natural
    return mob.font_size


@pytest.mark.parametrize("raw", SAMPLES, ids=lambda raw: f"{next(iter(raw))}")
def test_text_stays_readable_at_480p(raw, media, monkeypatch):
    """Labels keep font size 24 at the 854x480 landscape draft, captions 28."""
    from colabgram.bits import handlers

    _tag_equations(monkeypatch, handlers)
    d, (stage,) = _run([raw], "landscape", "aurora", media,
                       title={"text": "Números binarios", "subtitle": "Interruptores de luz"})
    for label in _labels(stage):
        assert _font_size(label, d) >= 23.9, getattr(label, "text", getattr(label, "tex", ""))
    caption = next(iter(raw.values())).get("caption") if isinstance(next(iter(raw.values())), dict) else None
    if caption:
        cap = next(t for t in _texts(stage) if t.text.replace("\n", "") == "".join(caption.split()))
        assert cap.font_size >= 28


# -- templates -----------------------------------------------------------------------------
def _math(script):
    from colabgram.bits.spec import rsa_exchange, rsa_key_lines

    for scene in script["scenes"]:
        p = scene["params"]
        if scene["type"] == "equation":
            yield p["tex"]
        if scene["type"] == "bits_rsa":
            yield from rsa_key_lines(p["p"], p["q"], p["e"])
            if p["step"] != "keys":
                ex = rsa_exchange(p["step"], p["p"], p["q"], p["e"], p["message"])
                yield from (ex["head"], *ex["lines"], ex["given"], ex["result"])


@pytest.mark.parametrize("topic_id", TOPICS)
def test_template_metadata_voice_theme_and_math(topic_id, tmp_path):
    topic = get_topic(topic_id)
    level, source = TOPICS[topic_id]
    assert (topic.category, topic.level, topic.source) == ("cs", level, source)
    script = topic.script
    assert script["theme"] in ("aurora", "cyber")
    assert script["voice"]["engine"] == "edge" and script["voice"]["voice"] == "es-MX-JorgeNeural"
    assert script["music"]
    assert all(scene.get("say") for scene in script["scenes"])
    assert any(scene["type"].startswith("bits") for scene in script["scenes"])
    parser = MathTextParser("path")
    for tex in _math(script):
        parser.parse(f"${tex}$")
    path = tmp_path / f"{topic_id}.yaml"
    assert runner.invoke(app, ["library", "new", topic_id, str(path)]).exit_code == 0
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 0, result.output


def test_templates_alternate_dark_and_blue_themes():
    assert {get_topic(t).script["theme"] for t in TOPICS} == {"aurora", "cyber"}


def _scenes(topic_id, kind):
    return [s["params"] for s in get_topic(topic_id).script["scenes"] if s["type"] == kind]


def test_binary_numbers_counts_0_to_3_on_four_switches():
    shown = _scenes("binary_numbers", "bits")
    assert any(p["values"] == [0, 1, 2, 3] and p["width"] == 4 for p in shown)
    assert all(p["width"] == 4 for p in shown)


def test_logic_gates_cover_and_or_not_and_bonus_nand():
    assert [p["gate"] for p in _scenes("boolean_logic_gates", "bits_gate")] == ["and", "or", "not", "nand"]


def test_rsa_walks_keys_encrypt_decrypt_and_factoring():
    steps = _scenes("rsa_encryption", "bits_rsa")
    assert [p["step"] for p in steps] == ["keys", "encrypt", "decrypt"]
    assert len({(p["p"], p["q"], p["e"], p["message"]) for p in steps}) == 1  # one worked example
    says = " ".join(s["say"] for s in get_topic("rsa_encryption").script["scenes"]).lower()
    assert "factoriz" in says and "alice" in says and "bob" in says


@pytest.mark.parametrize("topic_id", TOPICS)
def test_template_bits_scenes_build_in_every_format(topic_id, media):
    data = yaml.safe_load((ROOT / "src/colabgram/library/cs" / f"{topic_id}.yaml").read_text("utf-8"))
    scenes = [s for s in data["scenes"] if next(iter(k for k in s if k != "say")).startswith("bits")]
    scenes = [{k: v for k, v in s.items() if k != "say"} for s in scenes]
    for fmt in FRAMES:
        d, _ = _run(scenes, fmt, data["theme"], media)
        assert not d.scene.ghosts and not d.scene.leaks
