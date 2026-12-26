"""v0.4 social formats: `format: landscape|vertical|square` with re-layout (T3: S4, S6)."""

from __future__ import annotations

import json
import math
import subprocess
import wave
from pathlib import Path

import pytest
from typer.testing import CliRunner

from colabgram import ScriptError, Video, normalize_script
from colabgram.cli import app
from colabgram.script import dump_script, load_script, serialize_script

runner = CliRunner()
SCENES = [{"title": {"text": "Derivadas"}}]
VALID_KEYS = "theme, pace, palette, font, background, music, voice, subtitles, format, export, transition, brand, progress, shorts, scenes"


# -- S4/S6 contract ---------------------------------------------------------------------------
def test_format_defaults_to_landscape_and_is_omitted_when_serialized():
    script = normalize_script({"scenes": SCENES})
    assert script["format"] == "landscape"
    assert "format" not in serialize_script(script)
    v = Video()
    v.title("Hola")
    assert v.format == "landscape"
    assert "format" not in v.to_dict()
    assert "format" not in v.to_yaml()


@pytest.mark.parametrize("fmt", ["vertical", "square"])
def test_format_round_trips(tmp_path, fmt):
    script = normalize_script({"format": fmt, "scenes": SCENES})
    assert script["format"] == fmt
    data = serialize_script(script)
    assert data["format"] == fmt
    assert list(data) == ["theme", "format", "scenes"]
    path = tmp_path / "v.yaml"
    path.write_text(dump_script(script), encoding="utf-8")
    assert load_script(path) == script
    v = Video(format=fmt)
    v.title("Derivadas")
    assert v.format == fmt
    assert v.to_dict() == {"theme": "aurora", "format": fmt, "scenes": SCENES}
    again = Video.from_dict(v.to_dict())
    assert again.format == fmt
    assert again.to_dict() == v.to_dict()
    path.write_text(v.to_yaml(), encoding="utf-8")
    assert Video.from_yaml(path).format == fmt


@pytest.mark.parametrize("value", ["portrait", "16:9", 9, None, ""])
def test_unknown_format_fails_listing_valid_values(value):
    with pytest.raises(ScriptError) as exc:
        normalize_script({"format": value, "scenes": SCENES})
    assert str(exc.value) == f"unknown format '{value}'; valid: landscape, vertical, square"


def test_video_rejects_unknown_format():
    with pytest.raises(ScriptError) as exc:
        Video(format="portrait")
    assert str(exc.value) == "unknown format 'portrait'; valid: landscape, vertical, square"


def test_unknown_top_level_key_lists_format():
    with pytest.raises(ScriptError) as exc:
        normalize_script({"aspect": "9:16", "scenes": SCENES})
    assert str(exc.value) == f"unknown top-level key 'aspect'; valid: {VALID_KEYS}"


# -- S4 CLI override ----------------------------------------------------------------------------
def _capture_render(monkeypatch):
    seen = {}

    def fake(self, output="colabgram.mp4", quality="medium"):
        seen.update(format=self.format, output=Path(output), quality=quality)
        return Path(output)

    monkeypatch.setattr(Video, "render", fake)
    return seen


@pytest.mark.parametrize(
    ("script_format", "flag", "expected"),
    [
        (None, [], "landscape"),
        ("square", [], "square"),
        (None, ["--format", "vertical"], "vertical"),
        ("square", ["--format", "landscape"], "landscape"),
        ("vertical", ["--format", "square"], "square"),
    ],
)
def test_cli_format_overrides_the_script(tmp_path, monkeypatch, script_format, flag, expected):
    seen = _capture_render(monkeypatch)
    path = tmp_path / "v.yaml"
    head = f"format: {script_format}\n" if script_format else ""
    path.write_text(head + "scenes:\n  - title: Hola\n", encoding="utf-8")
    result = runner.invoke(app, ["render", str(path), "-q", "draft", *flag])
    assert result.exit_code == 0, result.output
    assert result.stdout == f"rendered {tmp_path / 'v.mp4'}\n"
    assert seen == {"format": expected, "output": tmp_path / "v.mp4", "quality": "draft"}


def test_cli_invalid_format_fails_before_rendering(tmp_path, monkeypatch):
    seen = _capture_render(monkeypatch)
    path = tmp_path / "v.yaml"
    path.write_text("scenes:\n  - title: Hola\n", encoding="utf-8")
    result = runner.invoke(app, ["render", str(path), "--format", "portrait"])
    assert result.exit_code == 1
    assert result.stdout == ""
    assert result.stderr == "error: unknown format 'portrait'; valid: landscape, vertical, square\n"
    assert seen == {}
    assert not (tmp_path / "v.mp4").exists()


def test_cli_music_override_still_works_with_format(tmp_path, monkeypatch):
    seen = {}

    def fake(self, output="colabgram.mp4", quality="medium"):
        seen.update(music=self._music["source"], format=self.format)
        return Path(output)

    monkeypatch.setattr(Video, "render", fake)
    path = tmp_path / "v.yaml"
    path.write_text("music: ambient\nscenes:\n  - title: Hola\n", encoding="utf-8")
    result = runner.invoke(app, ["render", str(path), "--music", "focus", "--format", "square"])
    assert result.exit_code == 0, result.output
    assert seen == {"music": "focus", "format": "square"}


# -- S4 layout without rendering ----------------------------------------------------------------
@pytest.mark.parametrize(
    ("fmt", "quality", "pixels", "frame"),
    [
        ("vertical", "draft", (480, 854), (8.0, 8 * 16 / 9)),
        ("vertical", "high", (1080, 1920), (8.0, 8 * 16 / 9)),
        ("square", "draft", (480, 480), (8.0, 8.0)),
        ("square", "4k", (2160, 2160), (8.0, 8.0)),
    ],
)
def test_frame_settings_per_format(fmt, quality, pixels, frame):
    from manim import config, tempconfig

    from colabgram.render import frame_settings

    with tempconfig(frame_settings(fmt, quality)):
        assert (config.pixel_width, config.pixel_height) == pixels
        assert (config.frame_width, config.frame_height) == pytest.approx(frame)


@pytest.mark.parametrize("quality", ["draft", "medium", "high", "4k"])
def test_landscape_frame_settings_are_unchanged(quality):
    from colabgram.render import MANIM_QUALITY, frame_settings

    assert frame_settings("landscape", quality) == {"quality": MANIM_QUALITY[quality]}


@pytest.mark.parametrize(
    ("frame_width", "expected"),
    [(8 * 16 / 9, [44, 70, 200, 16]), (8.0, [25, 39, 112, 9])],
)
def test_text_wraps_to_the_frame_width(frame_width, expected):
    from colabgram.director import wrap_width

    assert [wrap_width(w, frame_width) for w in (44, 70, 200, 16)] == expected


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

    def play(self, *anims, **kwargs):
        from manim.animation.animation import prepare_animation

        for anim in map(prepare_animation, anims):
            anim.begin()
            anim.finish()

    def wait(self, *args, **kwargs):
        pass


LONG_SUBTITLE = "Todo se reacomoda al cuadro y un subtítulo largo se parte en varias líneas"


def _layout(tmp_path, fmt, subtitles="srt"):
    """(stage boxes, frame size, director) of a mixed script laid out in ``fmt``.

    Boxes are (left, right, bottom, top) in scene order: bullets, plot, network, equation, text.
    The title has left by then (S5): no box shares the frame with it.
    """
    from manim import config, tempconfig

    from colabgram.director import Director
    from colabgram.fonts import register_fonts
    from colabgram.render import frame_settings

    register_fonts()  # as render does: Pango must see the bundled fonts before any Text
    v = Video(format=fmt, subtitles=subtitles)
    v.title("Derivadas en formato redes", subtitle=LONG_SUBTITLE)
    v.bullets("Una idea larga que debe partirse en varias líneas", "Otra idea")
    v.plot("x**2", range=(-3, 3), label="x^2")
    v.network([3, 5, 2], labels=["entrada", "oculta", "salida"], caption="Una red pequeña")
    v.equation(r"f'(x)=\lim_{h\to 0}\frac{f(x+h)-f(x)}{h}", caption="La definición de derivada")
    v.text("Un texto largo que tiene que verse bien en cualquier formato sin salirse", size="large")
    boxes: list[tuple[float, float, float, float]] = []
    with tempconfig({**frame_settings(fmt, "draft"), "media_dir": str(tmp_path)}):
        d = Director(_LayoutScene(), normalize_script(v.to_dict()))
        original = d.clear_stage

        def clear_stage(*args, **kwargs):
            if d.stage is not None:
                s = d.stage
                assert d.title is None
                boxes.append((s.get_left()[0], s.get_right()[0], s.get_bottom()[1], s.get_top()[1]))
            original(*args, **kwargs)

        d.clear_stage = clear_stage
        d.run(normalize_script(v.to_dict())["scenes"])
        frame = (config.frame_width, config.frame_height)
    return boxes, frame, d


@pytest.mark.parametrize("fmt", ["vertical", "square"])
def test_stage_is_laid_out_inside_the_frame(tmp_path, fmt):
    boxes, (fw, fh), _ = _layout(tmp_path, fmt)
    assert len(boxes) == 5
    for left, right, bottom, top in boxes:
        assert -fw / 2 < left and right < fw / 2, (left, right)
        assert -fh / 2 < bottom and top < fh / 2, (bottom, top)


@pytest.mark.parametrize("fmt", ["landscape", "vertical", "square"])
def test_stage_area_is_the_whole_frame_after_the_title(tmp_path, fmt):
    from manim import ORIGIN

    _, (fw, fh), d = _layout(tmp_path, fmt)
    assert d.stage_center == pytest.approx(ORIGIN)  # S5: was DOWN * 0.55 under a landscape title
    assert d.max_h == pytest.approx(fh - 1.8)  # was fh - 2.9
    assert d.max_w == pytest.approx(fw - 1.6)


# Landscape without burned subtitles. v0.5.1 S5 (intended change): the title leaves when the
# next scene starts, so the stage area grew from y -3.1..2.0 to the whole frame, -3.1..3.1; the
# boxes before it (L10 rules, v0.5 equation caption) were (-4.945, 4.945, -1.857, 0.757),
# (-5.049, 5.364, -2.718, 2.0), (-5.715, 5.602, -2.892, 2.177), (-6.761, 6.761, -2.492, 1.392)
# and (-5.021, 5.021, -2.106, 1.006).
LANDSCAPE_BOXES = [
    (-4.945, 4.945, -1.307, 1.307),  # bullets
    (-5.049, 5.364, -2.635, 2.635),  # plot: its label sits inside the axes (v0.8.1)
    (-5.715, 5.617, -2.892, 3.292),  # network
    (-6.761, 6.761, -1.942, 1.942),  # equation
    (-5.021, 5.021, -1.556, 1.556),  # text
]


def test_landscape_layout_without_burn_is_pinned(tmp_path):
    boxes, _, _ = _layout(tmp_path, "landscape")
    assert [b[:4] for b in boxes] == [pytest.approx(b, abs=2e-3) for b in LANDSCAPE_BOXES]


# -- L10 "Limitar alto ≈ ancho": a plot keeps natural proportions in a tall stage -------------
@pytest.mark.parametrize("fmt", ["vertical", "square"])
def test_plot_height_is_capped_at_about_its_width(tmp_path, fmt):
    boxes, _, d = _layout(tmp_path, fmt)
    left, right, bottom, top = boxes[1]
    assert top - bottom <= (right - left) * 1.1, (right - left, top - bottom)
    area_bottom, area_top = d.stage_center[1] - d.max_h / 2, d.stage_center[1] + d.max_h / 2
    assert area_bottom - 0.1 < bottom and top < area_top + 0.1
    assert (bottom + top) / 2 == pytest.approx(d.stage_center[1], abs=0.4)  # centered in the area


# -- L10 "Reservar solo si hay subtítulos": burned subtitles get the bottom band ---------------
def _subtitle_zone_top(fw: float, fh: float) -> float:
    """Top of two burned lines + margin, with the sizing burn uses (libass 16/288 font, 10/288 margin)."""
    font = min(fw, fh) * 16 / 288
    return -fh / 2 + fh * 10 / 288 + 2 * 1.2 * font


@pytest.mark.parametrize("fmt", ["landscape", "vertical", "square"])
def test_burned_subtitles_keep_the_bottom_band_free(tmp_path, fmt):
    boxes, (fw, fh), _ = _layout(tmp_path, fmt, subtitles="burn")
    assert len(boxes) == 5
    zone = _subtitle_zone_top(fw, fh)
    for left, right, bottom, top in boxes:
        assert bottom > zone, (bottom, zone)
        assert -fw / 2 < left and right < fw / 2 and top < fh / 2


@pytest.mark.parametrize("fmt", ["landscape", "vertical", "square"])
def test_stage_bottom_is_unchanged_without_burn(tmp_path, fmt):
    _, (fw, fh), d = _layout(tmp_path, fmt)
    assert d.stage_center[1] - d.max_h / 2 == pytest.approx(-fh / 2 + 0.9)


# -- S4 burned subtitles stay readable in a vertical frame ------------------------------------
def _bright_box(path: Path, size: tuple[int, int], at: float) -> tuple[int, int, int, int]:
    w, h = size
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", str(at), "-i", str(path), "-frames:v", "1",
         "-f", "rawvideo", "-pix_fmt", "gray", "-"],
        capture_output=True, check=True,
    ).stdout
    points = [(i % w, i // w) for i, v in enumerate(raw) if v > 128]
    assert points
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return min(xs), max(xs), min(ys), max(ys)


def test_burn_sizes_text_to_the_short_side_of_a_vertical_video(tmp_path):
    from colabgram.themes import get_theme
    from colabgram.voice.subtitles import Cue, burn, write_srt

    w, h = 180, 320
    video = tmp_path / "v.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=c=black:s={w}x{h}:d=1",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", str(video)],
        check=True,
    )
    srt = write_srt([Cue(0.0, 1.0, "HOLA")], tmp_path / "v.srt")
    out = burn(video, srt, get_theme("aurora"), tmp_path / "out.mp4", size=(w, h))
    x0, x1, y0, y1 = _bright_box(out, (w, h), 0.5)
    font = w / 18  # same font as a landscape video whose height is this width
    assert font * 0.4 <= y1 - y0 + 1 <= font  # capitals: ~0.7 of the font size
    assert h * 10 / 288 - 2 <= h - 1 - y1 <= h * 10 / 288 + font * 0.5  # bottom margin ∝ height
    assert 0 < x0 and x1 < w - 1


@pytest.mark.parametrize("size", [(320, 180), (180, 320), (240, 240)])
def test_burn_band_covers_two_burned_lines(tmp_path, size):
    from colabgram.themes import get_theme
    from colabgram.voice.subtitles import Cue, burn, burn_band, write_srt

    w, h = size
    video = tmp_path / "v.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=c=black:s={w}x{h}:d=1",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", str(video)],
        check=True,
    )
    srt = write_srt([Cue(0.0, 1.0, "Hola gjy\nOtra Ágil")], tmp_path / "v.srt")
    landscape = w > h
    out = burn(video, srt, get_theme("aurora"), tmp_path / "out.mp4", size=None if landscape else size)
    _, _, y0, _ = _bright_box(out, size, 0.5)
    band = burn_band(w, h)
    assert h - band <= y0, (y0, h - band)  # both lines inside the band
    assert band <= (h - y0) * 1.5  # and the band is not much taller than them


# -- render (run with scripts/render_jobs.py, one test per process) ------------------------------
def _video_size(path: Path) -> tuple[int, int]:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=width,height", "-of", "json", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout
    stream = json.loads(out)["streams"][0]
    return stream["width"], stream["height"]


def _record_bounds(monkeypatch):
    """Bounding boxes of every stage and title right before the director clears them."""
    from manim import config

    from colabgram.director import Director

    boxes: list[tuple[str, float, float, float, float, float, float]] = []
    original = Director.clear_stage

    def clear_stage(self, *args, **kwargs):
        for name, mob in (("stage", self.stage), ("title", self.title)):
            if mob is not None:
                boxes.append((name, mob.get_left()[0], mob.get_right()[0], mob.get_bottom()[1],
                              mob.get_top()[1], config.frame_width, config.frame_height))
        original(self, *args, **kwargs)

    monkeypatch.setattr(Director, "clear_stage", clear_stage)
    return boxes


@pytest.mark.render
@pytest.mark.parametrize(("fmt", "ratio"), [("vertical", 9 / 16), ("square", 1.0)])
def test_render_relayouts_content_inside_the_frame(tmp_path, monkeypatch, fmt, ratio):
    boxes = _record_bounds(monkeypatch)
    v = Video(format=fmt, pace=0.3)
    v.title("Derivadas en formato redes", subtitle=LONG_SUBTITLE)
    v.bullets("Una idea larga que debe partirse en varias líneas", "Otra idea")
    v.plot("x**2", range=(-3, 3), label="x^2")
    v.network([3, 5, 2], labels=["entrada", "oculta", "salida"], caption="Una red pequeña")
    out = v.render(tmp_path / f"{fmt}.mp4", quality="draft")
    width, height = _video_size(out)
    assert width / height == pytest.approx(ratio, abs=0.01)
    assert width == 480
    assert [b[0] for b in boxes].count("stage") == 3
    for name, left, right, bottom, top, fw, fh in boxes:
        assert (fw, fh) == pytest.approx((8.0, 8 / ratio))
        assert -fw / 2 < left and right < fw / 2, (name, left, right)
        assert -fh / 2 < bottom and top < fh / 2, (name, bottom, top)
    assert "title" not in [b[0] for b in boxes]  # S5: the title left before any content showed


def _tone(path: Path, seconds: float) -> Path:
    rate = 22050
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(b"".join(
            int(12000 * math.sin(2 * math.pi * 440 * i / rate)).to_bytes(2, "little", signed=True)
            for i in range(int(rate * seconds))
        ))
    return path


@pytest.mark.render
def test_render_vertical_with_voice_and_burned_subtitles(tmp_path, monkeypatch):
    from colabgram.voice import tts

    def fake(texts, voice, workdir):
        return [_tone(Path(workdir) / f"{i}.wav", 2.0) if t else None for i, t in enumerate(texts)]

    monkeypatch.setattr(tts, "synthesize_all", fake)
    monkeypatch.setattr(tts, "preflight", lambda voice: None)
    v = Video(format="vertical", subtitles="burn", background="plain")
    v.wait(0.2).say("HOLA MUNDO")
    out = v.render(tmp_path / "redes.mp4", quality="draft")
    assert _video_size(out) == (480, 854)
    assert (tmp_path / "redes.srt").exists()
    x0, x1, y0, y1 = _bright_box(out, (480, 854), 1.0)
    assert 0 < x0 and x1 < 479 and y1 < 853
    assert y1 - y0 + 1 <= 480 / 18  # burned at the short-side size, not the height
