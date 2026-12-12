"""Stage layout under a title (T8b, S6): a glass card, margin included, never covers the subtitle.

Layout only: a fake scene finishes every animation at once, no frame is drawn.
"""

from __future__ import annotations

from functools import partial
from types import SimpleNamespace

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


class _LayoutScene:
    def __init__(self):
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


def _run(fmt, raw):
    """Director after the title and the ``raw`` scene, laid out in ``fmt``."""
    from manim import tempconfig
    from manim.animation.animation import prepare_animation

    from colabgram.director import Director
    from colabgram.fonts import register_fonts
    from colabgram.handlers import HANDLERS
    from colabgram.render import frame_settings

    register_fonts()  # as render does: Pango must see the bundled fonts before any Text
    script = normalize_script({"format": fmt, "scenes": [{"title": {"text": TITLE[0], "subtitle": TITLE[1]}}]})
    script["scenes"].append(normalize_scene(1, raw))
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
            (builtin or partial(HANDLERS[item["type"]], d))(**item["params"])
    return d, d.stage


@pytest.mark.parametrize("fmt", FORMATS)
@pytest.mark.parametrize("raw", TALL_CARDS, ids=lambda raw: next(iter(raw)))
def test_tall_card_stays_below_the_subtitle(fmt, raw):
    d, stage = _run(fmt, raw)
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
def test_wide_formula_keeps_a_readable_caption_inside_card_and_frame(fmt, raw):
    from manim import config, tempconfig

    from colabgram.render import frame_settings

    d, stage = _run(fmt, raw)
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
