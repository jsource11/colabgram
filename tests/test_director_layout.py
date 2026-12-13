"""Stage layout under a title (T8b, S6): a glass card, margin included, never covers the subtitle.

Layout only: a fake scene finishes every animation at once, no frame is drawn.
"""

from __future__ import annotations

from functools import partial
import pytest

from colabgram.primitives import normalize_scene
from colabgram.script import normalize_script

FORMATS = ["landscape", "vertical", "square"]
# A one-line subtitle whose title ends lower than most (prime_factorization's title).
TITLE = ("Factorización prima", "Árboles de factores")
TALL_CARDS = [
    {"text": {"text": " ".join(["palabra"] * 60), "size": "large"}},
    {"bullets": ["uno dos tres cuatro cinco seis siete ocho nueve diez once doce"] * 6},
    {"equation": {"tex": "\\frac{\\frac{a}{b}}{\\frac{c}{d}}=\\frac{\\frac{x}{y}}{\\frac{z}{w}}",
                  "caption": "una leyenda larga " * 12}},
    {"counter": {"to": 1000000, "label": "una etiqueta larga " * 12}},
]


def _run(make, fmt, raw):
    """Director after the title and the ``raw`` scene, laid out in ``fmt``."""
    from manim import tempconfig

    from colabgram.handlers import HANDLERS
    from colabgram.render import frame_settings

    script = normalize_script({"format": fmt, "scenes": [{"title": {"text": TITLE[0], "subtitle": TITLE[1]}}]})
    script["scenes"].append(normalize_scene(1, raw))
    with tempconfig(frame_settings(fmt, "draft")):
        d = make(script)
        for item in script["scenes"]:
            builtin = getattr(d, f"_{item['type']}", None)
            (builtin or partial(HANDLERS[item["type"]], d))(**item["params"])
    return d, d.stage


@pytest.mark.parametrize("fmt", FORMATS)
@pytest.mark.parametrize("raw", TALL_CARDS, ids=lambda raw: next(iter(raw)))
def test_tall_card_stays_below_the_subtitle(fmt, raw, layout_director):
    d, stage = _run(layout_director, fmt, raw)
    assert stage.get_top()[1] <= d.title.get_bottom()[1] - 0.1, (stage.get_top()[1], d.title.get_bottom()[1])


# -- captions keep their size under a wide formula (T8e, S6) --------------------------------
FOURIER = "f(x) = \\frac{4}{\\pi}\\left(\\sin x + \\frac{\\sin 3x}{3} + \\frac{\\sin 5x}{5} + \\cdots\\right)"
WIDE_CAPTIONED = [
    {"equation": {"tex": FOURIER, "caption": "Solo armónicos impares, con amplitud 4/(nπ)"}},
    {"equation": {"tex": "|\\vec{v}| = \\sqrt{3^2 + 2^2} = \\sqrt{13} \\approx 3.61",
                  "highlight": ["\\sqrt{13}"], "caption": "El módulo sale del teorema de Pitágoras"}},
    {"equation": {"tex": FOURIER, "caption": "una leyenda larga " * 8}},
    {"morph": {"steps": [FOURIER, "f(x) = \\frac{4}{\\pi}\\sin x"], "caption": "Solo armónicos impares, con amplitud 4/(nπ)"}},
]


def _caption(raw, stage):
    """(card, caption) of a laid-out equation or morph stage."""
    if "morph" in raw:
        return stage[0], stage[2]
    if raw["equation"].get("highlight"):  # (card + content), then the spotlight rings
        stage = stage[0]
    return stage[0], stage[1][1]


@pytest.mark.parametrize("fmt", FORMATS)
@pytest.mark.parametrize("raw", WIDE_CAPTIONED, ids=lambda raw: next(iter(raw)))
def test_wide_formula_keeps_a_readable_caption_inside_card_and_frame(fmt, raw, layout_director):
    from manim import config, tempconfig

    from colabgram.render import frame_settings

    d, stage = _run(layout_director, fmt, raw)
    card, caption = _caption(raw, stage)
    params = raw[next(iter(raw))]
    with tempconfig(frame_settings("landscape", "draft")):  # a size-26 caption at 854x480
        natural = d.text(params["caption"], 26, d.theme.muted, width=56)
    assert caption.height >= natural.height * (1 - 1e-3), (caption.height, natural.height)
    assert card.get_left()[0] <= caption.get_left()[0] and caption.get_right()[0] <= card.get_right()[0]
    assert card.get_bottom()[1] <= caption.get_bottom()[1] and caption.get_top()[1] <= card.get_top()[1]
    with tempconfig(frame_settings(fmt, "draft")):
        half_w, half_h = config.frame_width / 2, config.frame_height / 2
    assert -half_w <= card.get_left()[0] and card.get_right()[0] <= half_w
    assert -half_h <= card.get_bottom()[1] and card.get_top()[1] <= half_h
    assert card.get_top()[1] <= d.title.get_bottom()[1] - 0.1


# -- S5 the title shows only at its start; then the stage takes the whole frame -------------------
SAFE = 0.9  # free frame margin around the full-frame stage
CARD_MARGIN = 0.45  # a glass card reaches this far outside the stage fit area


def _snapshots(make, fmt, scenes, subtitles="srt"):
    """(director, snapshot taken as each scene starts and once after the last) of a full run."""
    from manim import config, tempconfig

    from colabgram.render import frame_settings
    from colabgram.voice.subtitles import burn_band

    script = normalize_script({"format": fmt, "subtitles": subtitles, "scenes": [*scenes, {"wait": 0.1}]})
    shots = []
    with tempconfig(frame_settings(fmt, "draft")):
        d = make(script)

        def shoot(_index=None, _item=None):
            on_scene = {id(part) for part in d.scene.get_mobject_family_members()}
            shots.append({
                "title": d.title,  # its exit moves it later: boxes are taken now
                "title_box": d.title and (d.title.get_bottom()[1], d.title.get_top()[1]),
                "title_on_scene": d.title is not None and id(d.title[0]) in on_scene,
                "stage": d.stage and (d.stage.get_bottom()[1], d.stage.get_top()[1]),
                "band": (d.stage_center[1] - d.max_h / 2, d.stage_center[1] + d.max_h / 2, d.max_w),
            })

        d.on_scene = shoot
        d.run(script["scenes"])
        shoot()
        frame = (config.frame_width, config.frame_height, burn_band(config.frame_width, config.frame_height))
    return d, shots, frame


def _full_band(frame, subtitles):
    fw, fh, burned = frame
    bottom = -fh / 2 + SAFE
    if subtitles == "burn":
        bottom = max(bottom, -fh / 2 + burned + CARD_MARGIN)
    return pytest.approx((bottom, fh / 2 - SAFE, fw - 2 * 0.8))


@pytest.mark.parametrize("subtitles", ["srt", "burn"])
@pytest.mark.parametrize("fmt", FORMATS)
def test_title_leaves_when_the_next_scene_starts_and_the_stage_takes_the_whole_frame(fmt, subtitles, layout_director):
    scenes = [{"title": {"text": TITLE[0], "subtitle": TITLE[1]}}, TALL_CARDS[0]]
    d, shots, frame = _snapshots(layout_director, fmt, scenes, subtitles)
    at_title, at_text, at_wait, after = shots
    assert at_title["title"] is None and at_title["band"] == _full_band(frame, subtitles)
    assert at_text["title"] is not None and at_text["title_on_scene"]  # the title shows in its own scene
    assert at_wait["title"] is None  # ...and left when the text scene started
    assert all(id(part) not in {id(m) for m in d.scene.get_mobject_family_members()}
               for part in at_text["title"].get_family())
    assert at_wait["band"] == _full_band(frame, subtitles)
    bottom, top, _ = at_wait["band"]
    stage_bottom, stage_top = at_wait["stage"]
    assert stage_top > at_text["title_box"][0]  # the text uses the room the title had
    assert bottom - CARD_MARGIN - 1e-6 <= stage_bottom and stage_top <= top + CARD_MARGIN + 1e-6
    assert after["title"] is None


@pytest.mark.parametrize("fmt", FORMATS)
def test_a_later_title_shows_at_the_top_and_leaves_the_same_way(fmt, layout_director):
    scenes = [{"title": "Uno"}, {"text": "hola"}, {"title": {"text": "Dos", "subtitle": "otra parte"}},
              {"text": "adiós"}]
    _, shots, frame = _snapshots(layout_director, fmt, scenes)
    second = shots[3]["title"]  # as the text after the second title starts
    assert second is not None and shots[3]["title_on_scene"]
    assert shots[2]["title"] is None  # the first title had already left
    title_bottom, title_top = shots[3]["title_box"]
    assert title_top == pytest.approx(frame[1] / 2 - 0.45)
    assert shots[3]["band"][1] < title_bottom  # while it shows, the stage stays below it
    assert shots[4]["title"] is None and shots[4]["band"] == _full_band(frame, "srt")
