"""v0.6.0 T3 (review R3): render passes the Director's footer_lift to subtitles.burn.

Fast, no video: the Manim render, the voice and the mix are replaced; only the wiring runs.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from colabgram import render as render_module
from colabgram.script import normalize_script

FULL = {"top_left": "// tu-marca", "top_right": "sistemas", "bottom_left": "tu-marca",
        "bottom_right": "tu-web.dev"}


def _render_burned(monkeypatch, tmp_path, fmt, brand):
    """Run render_script with subtitles burn; return (lift given to burn, the Director)."""
    from colabgram.voice import subtitles, tts

    seen = {}

    def synthesize_all(texts, _voice, workdir):
        clip = tmp_path / "voice.mp3"
        clip.write_bytes(b"")
        return [clip if text else None for text in texts]

    def fake_render(scene):  # the Director is built (frame and layout), nothing is drawn
        scene.director = render_module.Director(scene, scene.script, scene.voice_seconds)
        scene.director.voice_starts = [0.0]
        movie = Path(scene.renderer.file_writer.movie_file_path)  # inside render's temp dir
        movie.parent.mkdir(parents=True, exist_ok=True)
        movie.write_bytes(b"")
        seen["director"] = scene.director

    def burn(_video, _srt, _theme, output, size=None, lift=0.0):
        seen["lift"] = lift
        open(output, "wb").close()

    monkeypatch.setattr(tts, "synthesize_all", synthesize_all)
    monkeypatch.setattr(render_module, "media_duration", lambda _clip: 1.0)
    monkeypatch.setattr(render_module.ColabgramScene, "render", fake_render)
    monkeypatch.setattr(render_module, "mix_audio", lambda _p, _m, _n, target: open(target, "wb").close())
    monkeypatch.setattr(subtitles, "burn", burn)
    raw = {"format": fmt, "subtitles": "burn", "voice": "edge",
           "scenes": [{"text": "hola", "say": "Hola."}]}
    if brand is not None:
        raw["brand"] = brand
    render_module.render_script(normalize_script(raw), tmp_path / "out.mp4", "draft")
    return seen["lift"], seen["director"]


@pytest.mark.parametrize("fmt", ["landscape", "vertical", "square"])
def test_burn_gets_the_directors_footer_lift(fmt, monkeypatch, tmp_path):
    from manim import tempconfig

    from colabgram.render import frame_settings

    lift, director = _render_burned(monkeypatch, tmp_path, fmt, FULL)
    assert lift == director.footer_lift and lift > 0
    with tempconfig(frame_settings(fmt, "draft")):
        from manim import config

        height = config.frame_height
    assert lift == pytest.approx((director.footer_rule.get_y() + height / 2) / height)


@pytest.mark.parametrize("brand", [None, {"top_left": "// tu-marca", "top_right": "sistemas"}])
def test_burn_lift_is_zero_without_a_footer(brand, monkeypatch, tmp_path):
    lift, director = _render_burned(monkeypatch, tmp_path, "landscape", brand)
    assert lift == 0.0 and director.footer_lift == 0.0
