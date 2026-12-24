"""Shorts layout (v0.6.0 T5, S1-S3): the optional top-level ``shorts`` key.

Fast, no video: contract (validation, serialization, Video, CLI with a stubbed render step) and
the Director on the frameless layout scene (``layout_director``): without ``shorts`` every
layout value is the one pinned from the code before T5 (S2); with it, vertical text grows,
the side margins narrow, the title sits lower and every library template stays inside the
stage band.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from colabgram import ScriptError, Video
from colabgram.cli import TEMPLATE, app
from colabgram.script import TOP_LEVEL_KEYS, dump_script, normalize_script, serialize_script

ROOT = Path(__file__).resolve().parents[1]
FORMATS = ("landscape", "vertical", "square")
COMPACT_BRAND = {"top_left": "// tu-marca", "bottom_right": "tu-web.dev"}
runner = CliRunner()


def _error(raw) -> str:
    with pytest.raises(ScriptError) as exc:
        normalize_script(raw)
    return str(exc.value)


# -- validation (exact messages) ------------------------------------------------------------
@pytest.mark.parametrize("value", ["yes", 1, 0, 1.0, [True], {"on": True}, "true"])
def test_shorts_must_be_a_bool(value):
    assert _error({"format": "vertical", "shorts": value, "scenes": [{"wait": 1}]}) == (
        "'shorts' must be true or false"
    )


@pytest.mark.parametrize("fmt", [None, "landscape", "square"])
def test_shorts_needs_vertical(fmt):
    raw = {"shorts": True, "scenes": [{"wait": 1}]}
    if fmt:
        raw["format"] = fmt
    assert _error(raw) == "'shorts' needs format: vertical"


def test_shorts_is_listed_after_progress_in_the_top_level_keys():
    assert TOP_LEVEL_KEYS[-3:] == ("progress", "shorts", "scenes")
    assert _error({"short": True, "scenes": [{"wait": 1}]}) == (
        "unknown top-level key 'short'; valid: theme, pace, palette, font, background, music, "
        "voice, subtitles, format, export, transition, brand, progress, shorts, scenes"
    )


# -- normalized form and serialization ------------------------------------------------------
@pytest.mark.parametrize("fmt", FORMATS)
@pytest.mark.parametrize("raw", [None, False])
def test_without_shorts_the_script_is_exactly_as_before(fmt, raw):
    data = {"theme": "fruit", "format": fmt, "brand": COMPACT_BRAND, "progress": True,
            "scenes": [{"title": "Hola"}]}
    before = normalize_script(data)
    script = normalize_script({**data, "shorts": raw})
    assert "shorts" not in script and script == before
    assert "shorts" not in serialize_script(script)
    assert dump_script(script) == dump_script(before)


def test_shorts_true_normalizes_serializes_after_progress_and_round_trips():
    script = normalize_script({"format": "vertical", "shorts": True, "progress": True,
                               "brand": COMPACT_BRAND, "scenes": [{"wait": 1}]})
    assert script["shorts"] is True
    out = serialize_script(script)
    assert out["shorts"] is True
    assert list(out)[-4:] == ["brand", "progress", "shorts", "scenes"]
    text = dump_script(script)
    assert "shorts: true\n" in text
    assert normalize_script(yaml.safe_load(text)) == script


def test_video_shorts_round_trips():
    v = Video(theme="fruit", format="vertical", shorts=True)
    v.title("Hola")
    assert v.shorts is True
    assert v.to_dict()["shorts"] is True
    again = Video.from_dict(yaml.safe_load(v.to_yaml()))
    assert again.shorts is True and again.to_dict() == v.to_dict()
    plain = Video(format="vertical")
    plain.wait(1)
    assert plain.shorts is False and "shorts" not in plain.to_dict()
    with pytest.raises(ScriptError) as exc:
        Video(format="vertical", shorts="on")
    assert str(exc.value) == "'shorts' must be true or false"
    with pytest.raises(ScriptError) as exc:
        Video(shorts=True)
    assert str(exc.value) == "'shorts' needs format: vertical"


# -- CLI ------------------------------------------------------------------------------------
SHORTS_YAML = "format: vertical\nshorts: true\nscenes:\n  - title: Hola\n"


def test_check_accepts_a_shorts_script(tmp_path):
    path = tmp_path / "short.yaml"
    path.write_text(SHORTS_YAML, encoding="utf-8")
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 0
    assert result.stdout == "ok: 1 scenes, theme aurora\n"


def test_check_rejects_shorts_outside_vertical(tmp_path):
    path = tmp_path / "bad.yaml"
    path.write_text("format: square\nshorts: true\nscenes:\n  - wait: 1\n", encoding="utf-8")
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 1
    assert result.stdout == ""
    assert result.stderr == "error: 'shorts' needs format: vertical\n"


def _stub_render(monkeypatch):
    calls = []

    def fake_render(self, output="colabgram.mp4", quality="medium"):
        calls.append((self.format, self.shorts))
        return Path(output)

    monkeypatch.setattr(Video, "render", fake_render)
    return calls


@pytest.mark.parametrize("fmt", ["landscape", "square"])
def test_render_format_override_away_from_vertical_fails_before_rendering(tmp_path, monkeypatch, fmt):
    calls = _stub_render(monkeypatch)
    path = tmp_path / "short.yaml"
    path.write_text(SHORTS_YAML, encoding="utf-8")
    result = runner.invoke(app, ["render", str(path), "--format", fmt, "-q", "draft"])
    assert result.exit_code == 1
    assert result.stdout == ""
    assert result.stderr == "error: 'shorts' needs format: vertical\n"
    assert calls == []
    assert not (tmp_path / "short.mp4").exists()


def test_render_keeps_a_vertical_shorts_script(tmp_path, monkeypatch):
    calls = _stub_render(monkeypatch)
    path = tmp_path / "short.yaml"
    path.write_text(SHORTS_YAML, encoding="utf-8")
    result = runner.invoke(app, ["render", str(path), "--format", "vertical", "-q", "draft"])
    assert result.exit_code == 0, result.output
    assert calls == [("vertical", True)]


def test_render_bad_shorts_value_fails_before_rendering(tmp_path, monkeypatch):
    calls = _stub_render(monkeypatch)
    path = tmp_path / "bad.yaml"
    path.write_text("format: vertical\nshorts: yes please\nscenes:\n  - wait: 1\n", encoding="utf-8")
    result = runner.invoke(app, ["render", str(path), "-q", "draft"])
    assert result.exit_code == 1
    assert result.stderr == "error: 'shorts' must be true or false\n"
    assert calls == []


def test_template_shows_a_commented_shorts_line_after_progress():
    text = TEMPLATE.format(name="x.yaml")
    lines = text.splitlines()
    index = next(i for i, l in enumerate(lines) if l.startswith("# shorts:"))
    assert lines[index - 1].startswith("# progress:")
    assert "vertical" in lines[index]
    data = yaml.safe_load(text.replace(lines[index], lines[index][2:]))
    assert data["shorts"] is True
    assert normalize_script({**data, "format": "vertical"})["shorts"] is True
    assert "shorts" not in normalize_script(yaml.safe_load(text))


# -- docs and example ---------------------------------------------------------------------------
def test_style_doc_has_a_shorts_section_and_readme_mentions_the_key():
    doc = (ROOT / "docs/style.md").read_text(encoding="utf-8")
    section = doc.split("## `shorts`", 1)[1].split("\n## ", 1)[0]
    for text in ("'shorts' must be true or false", "'shorts' needs format: vertical", "--format",
                 "`vertical`"):
        assert text in section, text
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "`shorts`" in readme


def test_showcase_example():
    from colabgram.script import load_script

    script = load_script(ROOT / "examples/shorts_showcase.yaml")
    assert script["format"] == "vertical" and script["shorts"] is True
    assert script["theme"] == "fruit" and script["brand"]["size"] == "compact"
    assert script["progress"] is not None
    kinds = [s["type"] for s in script["scenes"]]
    assert {"section", "hero", "headline", "cardlist", "chips", "stamp"} <= set(kinds)
    assert any(s["type"] == "headline" and s["params"]["gradient"] for s in script["scenes"])


def test_showcase_example_builds_inside_the_band(layout_director):
    from colabgram.script import load_script

    script = load_script(ROOT / "examples/shorts_showcase.yaml")
    assert _template_problems(layout_director, script) == []


# -- Director without shorts: pinned from the code before T5 (S2) ----------------------------------
# (max_w, max_h, stage_center y, stage_top, stage_bottom), d.text(SAMPLE, 30) (width, height),
# after _title(*TITLE): (title top, title bottom, title width, max_h, stage_center y)
SAMPLE = "Cada escena es una línea y el diseño es automático"
TITLE = ("Cómo funciona una caché", "subtítulo")
BEFORE = {
    ("landscape", "srt", False): ((12.622222, 6.2, 0.0, 3.1, -3.1), (7.597998, 0.916406), (3.55, 2.392187, 12.204346, 5.1, -0.55)),
    ("landscape", "srt", True): ((12.622222, 6.16, 0.0, 3.08, -3.08), (7.597998, 0.916406), (3.53, 2.372187, 12.204346, 5.06, -0.55)),
    ("landscape", "burn", False): ((12.622222, 5.261111, 0.469444, 3.1, -2.161111), (7.597998, 0.916406), (3.55, 2.392187, 12.204346, 4.161111, -0.080556)),
    ("landscape", "burn", True): ((12.622222, 4.921111, 0.619444, 3.08, -1.841111), (7.597998, 0.916406), (3.53, 2.372187, 12.204346, 3.821111, 0.069444)),
    ("vertical", "srt", False): ((6.4, 12.422222, 0.0, 6.211111, -6.211111), (4.934619, 1.0125), (6.661111, 5.740725, 6.4, 11.322222, -0.55)),
    ("vertical", "srt", True): ((6.4, 12.362222, 0.0, 6.181111, -6.181111), (4.934619, 1.0125), (6.631111, 5.710725, 6.4, 11.262222, -0.55)),
    ("vertical", "burn", False): ((6.4, 11.267284, 0.577469, 6.211111, -5.056173), (4.934619, 1.0125), (6.661111, 5.740725, 6.4, 10.167284, 0.027469)),
    ("vertical", "burn", True): ((6.4, 10.907284, 0.727469, 6.181111, -4.726173), (4.934619, 1.0125), (6.631111, 5.710725, 6.4, 9.807284, 0.177469)),
    ("square", "srt", False): ((6.4, 6.2, 0.0, 3.1, -3.1), (4.934619, 1.0125), (3.55, 2.629614, 6.4, 5.1, -0.55)),
    ("square", "srt", True): ((6.4, 6.14, 0.0, 3.07, -3.07), (4.934619, 1.0125), (3.52, 2.599614, 6.4, 5.04, -0.55)),
    ("square", "burn", False): ((6.4, 5.261111, 0.469444, 3.1, -2.161111), (4.934619, 1.0125), (3.55, 2.629614, 6.4, 4.161111, -0.080556)),
    ("square", "burn", True): ((6.4, 4.901111, 0.619444, 3.07, -1.831111), (4.934619, 1.0125), (3.52, 2.599614, 6.4, 3.801111, 0.069444)),
}


def _measure(make, fmt, subs, brand, **top):
    from manim import tempconfig

    from colabgram.render import frame_settings

    raw = {"format": fmt, "subtitles": subs, "scenes": [{"wait": 0}], **top}
    if brand:
        raw["brand"] = dict(COMPACT_BRAND)
    with tempconfig(frame_settings(fmt, "draft")):
        d = make(normalize_script(raw))
        empty = (d.max_w, d.max_h, d.stage_center[1], d.stage_top, d.stage_bottom)
        sample = d.text(SAMPLE, 30)
        d._title(*TITLE)
        titled = (d.title.get_top()[1], d.title.get_bottom()[1], d.title.width, d.max_h,
                  d.stage_center[1])
        return d, empty, (sample.width, sample.height), titled


@pytest.mark.parametrize(("fmt", "subs", "brand"), list(BEFORE))
def test_without_shorts_every_director_value_is_as_before(fmt, subs, brand, layout_director):
    pinned = BEFORE[fmt, subs, brand]
    for top in ({}, {"shorts": False}):
        _, empty, sample, titled = _measure(layout_director, fmt, subs, brand, **top)
        assert empty == pytest.approx(pinned[0], abs=1e-6)
        assert sample == pytest.approx(pinned[1], abs=1e-6)
        assert titled == pytest.approx(pinned[2], abs=1e-6)


# -- Director with shorts (vertical) ----------------------------------------------------------------
@pytest.mark.parametrize("subs", ["srt", "burn"])
@pytest.mark.parametrize("brand", [False, True], ids=["no-brand", "brand"])
def test_shorts_grows_text_narrows_margins_and_lowers_the_title(brand, subs, layout_director):
    from manim import config, tempconfig

    from colabgram.director import SHORTS_TEXT_SCALE
    from colabgram.render import frame_settings

    assert 1.25 <= SHORTS_TEXT_SCALE <= 1.35
    plain, plain_empty, _, plain_titled = _measure(layout_director, "vertical", subs, brand)
    d, empty, _, titled = _measure(layout_director, "vertical", subs, brand, shorts=True)
    with tempconfig(frame_settings("vertical", "draft")):
        assert d.max_w == pytest.approx(config.frame_width - 1.0)
        assert plain.max_w == pytest.approx(config.frame_width - 1.6)
        # one line, no wrapping: the helper's text is SHORTS_TEXT_SCALE times taller
        small, big = plain.text("Hola mundo", 30), d.text("Hola mundo", 30)
        assert big.height / small.height == pytest.approx(SHORTS_TEXT_SCALE, rel=0.03)
        assert big.width / small.width == pytest.approx(SHORTS_TEXT_SCALE, rel=0.03)
        # a long text wraps sooner, so its lines still fit the (wider) stage
        long = d.text(SAMPLE * 2, 30)
        assert long.width <= d.max_w + 1e-6
        # the stage band itself (top/bottom) does not move without a title
        assert empty[1:] == pytest.approx(plain_empty[1:], abs=1e-6)
        # the title sits lower, with more air above it, and stays under the header rule
        assert titled[0] < plain_titled[0] - 0.2
        if brand:
            assert d.title.get_top()[1] < d.header_rule.get_y()
        assert d.stage_center[1] + d.max_h / 2 < d.title.get_bottom()[1]
        # a short title (not width-capped) is SHORTS_TEXT_SCALE times taller
        plain._title("Hola", None)
        d._title("Hola", None)
        assert d.title[0].height / plain.title[0].height == pytest.approx(SHORTS_TEXT_SCALE, rel=0.03)


# -- every library template, vertical + shorts + compact brand: inside the band ------------------
def _template_problems(make, script):
    """Run ``script``'s scenes as Director.run does; after each scene every visible part must sit
    inside the band the Director reserves for the stage (the fit area plus CARD_MARGIN on every
    side: ``stage_top``/``stage_bottom`` keep that margin free for a card) and the title inside
    the frame, under the header rule. Returns [(scene number, type, part, box)]."""
    from manim import config, tempconfig

    from colabgram.director import CARD_MARGIN
    from colabgram.handlers import HANDLERS
    from colabgram.render import frame_settings

    problems = []
    room = CARD_MARGIN + 1e-6
    with tempconfig(frame_settings(script["format"], "draft")):
        d = make(script)
        keep = {id(p) for m in d.scene.mobjects for p in m.get_family()}  # backdrop, frame, bar
        hw = config.frame_width / 2
        for index, item in enumerate(script["scenes"]):
            if item["type"] != "title":
                d.retire_title()
            builtin = getattr(d, f"_{item['type']}", None)
            if builtin is not None:
                builtin(**item["params"])
            else:
                HANDLERS[item["type"]](d, **item["params"])
            titled = {id(p) for p in d.title.get_family()} if d.title is not None else set()
            low, high = d.stage_center[1] - d.max_h / 2, d.stage_center[1] + d.max_h / 2
            left, right = d.stage_center[0] - d.max_w / 2, d.stage_center[0] + d.max_w / 2
            ceiling = d.header_rule.get_y() if d.header_rule is not None else config.frame_height / 2
            for part in d.scene.get_mobject_family_members():
                if id(part) in keep or not part.has_points():
                    continue
                if part.get_stroke_opacity() == 0 and part.get_fill_opacity() == 0:
                    continue
                box = (part.get_left()[0], part.get_bottom()[1], part.get_right()[0],
                       part.get_top()[1])
                if id(part) in titled:
                    inside = -hw <= box[0] and box[2] <= hw and box[3] < ceiling
                else:
                    inside = (left - room <= box[0] and box[2] <= right + room
                              and low - room <= box[1] and box[3] <= high + room)
                if not inside:
                    problems.append((index + 1, item["type"], type(part).__name__,
                                     tuple(round(float(v), 3) for v in box)))
                    break
    return problems


def _topic_ids():
    from colabgram.library import topics

    return list(topics())


@pytest.mark.parametrize("subtitles", ["srt", "burn"])
@pytest.mark.parametrize("topic_id", _topic_ids())
def test_library_template_in_shorts_stays_inside_the_band(topic_id, subtitles, layout_director):
    from colabgram.library import topic_script

    raw = {**serialize_script(topic_script(topic_id)), "format": "vertical", "shorts": True,
           "brand": dict(COMPACT_BRAND), "subtitles": subtitles}
    problems = _template_problems(layout_director, normalize_script(raw))
    assert problems == [], problems
