"""v0.4 subtitles: .srt sidecar from `say` timings and `subtitles: burn` (T2: S3, S6)."""

from __future__ import annotations

import math
import re
import subprocess
import wave
from pathlib import Path

import pytest

from colabgram import ScriptError, Video, normalize_script
from colabgram.script import dump_script, load_script, serialize_script
from colabgram.themes import get_theme, resolve_theme
from colabgram.voice.subtitles import Cue, build_cues, burn, split_text, write_srt

SCENES = [{"title": {"text": "Derivadas"}, "say": "Hoy vemos qué es una derivada"}]
LONG = (
    "Hoy vamos a estudiar qué es una derivada, una idea central del cálculo. "
    "La derivada mide cómo cambia una función cuando su entrada cambia muy poco, "
    "y geométricamente es la pendiente de la recta tangente en cada punto de la curva."
)


def norm(**top):
    return normalize_script({"scenes": SCENES, **top})


# -- contract -------------------------------------------------------------------------
def test_subtitles_default_is_srt_and_is_not_serialized():
    script = norm()
    assert script["subtitles"] == "srt"
    assert "subtitles" not in serialize_script(script)


def test_subtitles_burn_round_trips(tmp_path):
    script = norm(subtitles="burn")
    assert script["subtitles"] == "burn"
    assert serialize_script(script)["subtitles"] == "burn"
    path = tmp_path / "v.yaml"
    path.write_text(dump_script(script), encoding="utf-8")
    assert load_script(path) == script
    assert normalize_script(serialize_script(script)) == script


@pytest.mark.parametrize("value", ["hard", 3, ""])
def test_bad_subtitles_mode_fails_before_rendering(value):
    with pytest.raises(ScriptError) as exc:
        norm(subtitles=value)
    assert str(exc.value) == f"unknown subtitles mode '{value}'; valid: srt, burn"


def test_unknown_top_level_key_lists_subtitles():
    with pytest.raises(ScriptError) as exc:
        norm(captions="srt")
    assert str(exc.value) == (
        "unknown top-level key 'captions'; valid: theme, pace, palette, font, background, "
        "music, voice, subtitles, format, export, transition, brand, progress, shorts, scenes"
    )


def test_video_api_subtitles():
    v = Video(subtitles="burn")
    v.title("Hola").say("Hola mundo")
    data = v.to_dict()
    assert data["subtitles"] == "burn"
    assert Video.from_dict(data).to_dict() == data
    plain = Video()
    plain.title("Hola")
    assert "subtitles" not in plain.to_dict()
    with pytest.raises(ScriptError, match="unknown subtitles mode 'hard'; valid: srt, burn"):
        Video(subtitles="hard")


def test_resolve_theme_applies_palette_and_font():
    script = norm(theme="ink", palette={"text": "#ff0000"}, font="Inter")
    theme = resolve_theme(script)
    assert theme.text == "#ff0000"
    assert theme.font == "Inter"
    assert theme.background == get_theme("ink").background
    assert resolve_theme(norm()) == get_theme("aurora")


# -- chunking and timing -------------------------------------------------------------------
def test_short_text_is_one_chunk():
    assert split_text("  Hola   mundo ") == ["Hola mundo"]


def test_long_text_chunks_are_short_whole_words_and_prefer_sentences():
    chunks = split_text(LONG)
    assert len(chunks) > 1
    assert all(len(c) <= 84 for c in chunks)
    assert " ".join(chunks).split() == LONG.split()  # no word cut or lost
    assert chunks == [  # sentences first, then the comma, never mid-clause
        "Hoy vamos a estudiar qué es una derivada, una idea central del cálculo.",
        "La derivada mide cómo cambia una función cuando su entrada cambia muy poco,",
        "y geométricamente es la pendiente de la recta tangente en cada punto de la curva.",
    ]


def test_cues_are_wrapped_contiguous_and_inside_the_scene_window():
    cues = build_cues([LONG, None], [1.5, None], [12.0, None])
    assert len(cues) > 1
    assert cues[0].start == pytest.approx(1.5)
    assert cues[-1].end == pytest.approx(13.5)
    for a, b in zip(cues, cues[1:]):
        assert a.end == pytest.approx(b.start)
    for cue in cues:
        assert cue.start < cue.end
        lines = cue.text.split("\n")
        assert len(lines) <= 2 and all(len(line) <= 42 for line in lines)
    assert " ".join(c.text.replace("\n", " ") for c in cues).split() == LONG.split()


def test_cue_time_is_proportional_to_characters():
    cues = build_cues(["Uno dos tres. " + "x" * 30 + " " + "y" * 40], [0.0], [10.0])
    assert len(cues) == 2
    first = len(cues[0].text)
    second = len(cues[1].text.replace("\n", " "))
    assert cues[0].end == pytest.approx(10.0 * first / (first + second))


def test_write_srt_exact_text(tmp_path):
    cues = build_cues(["Hola mundo", None, "Adiós"], [0.5, None, 3.25], [1.2, None, 2.0])
    path = write_srt(cues, tmp_path / "v.srt")
    assert path.read_text(encoding="utf-8") == (
        "1\n00:00:00,500 --> 00:00:01,700\nHola mundo\n\n"
        "2\n00:00:03,250 --> 00:00:05,250\nAdiós\n"
    )


def test_write_srt_wraps_two_lines_and_formats_hours(tmp_path):
    text = "La pendiente de la recta tangente cambia en cada punto"
    path = write_srt([Cue(3725.0, 3727.5, "\n".join(["a", "b"]))], tmp_path / "h.srt")
    assert path.read_text(encoding="utf-8") == "1\n01:02:05,000 --> 01:02:07,500\na\nb\n"
    (cue,) = build_cues([text], [0.0], [3.0])
    assert cue.text == "La pendiente de la recta tangente cambia\nen cada punto"


# -- burn ------------------------------------------------------------------------------------
def _black_video(path: Path, seconds: float = 2.0) -> Path:
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=c=black:s=320x180:d={seconds}",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)],
        check=True,
    )
    return path


def _brightest(path: Path, at: float) -> int:
    out = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", str(at), "-i", str(path), "-frames:v", "1",
         "-f", "rawvideo", "-pix_fmt", "gray", "-"],
        capture_output=True, check=True,
    )
    assert out.stdout
    return max(out.stdout)


def test_burn_draws_the_cue_into_the_video(tmp_path):
    folder = tmp_path / "a b'c:d,e"  # characters that need filter escaping
    folder.mkdir()
    video = _black_video(folder / "v.mp4")
    srt = write_srt([Cue(0.0, 2.0, "HOLA MUNDO")], folder / "v.srt")
    out = burn(video, srt, get_theme("aurora"), folder / "out.mp4")
    assert out == folder / "out.mp4"
    assert _brightest(video, 1.0) < 40
    assert _brightest(out, 1.0) > 180


def test_burn_ffmpeg_failure_is_a_script_error(tmp_path):
    srt = write_srt([Cue(0.0, 1.0, "x")], tmp_path / "v.srt")
    missing = tmp_path / "missing.mp4"
    with pytest.raises(ScriptError) as exc:
        burn(missing, srt, get_theme("aurora"), tmp_path / "out.mp4")
    assert str(exc.value) == (
        "could not burn subtitles: ffmpeg failed: Error opening input files: No such file or directory"
    )
    assert not (tmp_path / "out.mp4").exists()


# -- render (run with scripts/render_jobs.py) --------------------------------------------------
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


def _fake_tts(monkeypatch):
    from colabgram.voice import tts

    def fake(texts, voice, workdir):
        return [_tone(Path(workdir) / f"{i}.wav", 2.0) if t else None for i, t in enumerate(texts)]

    monkeypatch.setattr(tts, "synthesize_all", fake)
    monkeypatch.setattr(tts, "preflight", lambda voice: None)


SRT_CUE = re.compile(r"1\n(\d\d):(\d\d):(\d\d),(\d{3}) --> (\d\d):(\d\d):(\d\d),(\d{3})\nHOLA MUNDO\n")


def _cue_window(srt: Path) -> tuple[float, float]:
    match = SRT_CUE.fullmatch(srt.read_text(encoding="utf-8"))
    assert match, srt.read_text(encoding="utf-8")
    h1, m1, s1, ms1, h2, m2, s2, ms2 = map(int, match.groups())
    return h1 * 3600 + m1 * 60 + s1 + ms1 / 1000, h2 * 3600 + m2 * 60 + s2 + ms2 / 1000


def _spoken_wait(**video):
    v = Video(background="plain", **video)
    v.wait(0.2).say("HOLA MUNDO")
    return v


@pytest.mark.render
def test_render_writes_srt_next_to_the_video(tmp_path, monkeypatch):
    _fake_tts(monkeypatch)
    out = _spoken_wait().render(tmp_path / "clase.mp4", quality="draft")
    start, end = _cue_window(tmp_path / "clase.srt")
    assert end - start == pytest.approx(2.0, abs=0.01)
    assert _brightest(out, (start + end) / 2) < 60  # srt mode: nothing drawn


@pytest.mark.render
def test_render_burns_subtitles(tmp_path, monkeypatch):
    _fake_tts(monkeypatch)
    out = _spoken_wait(subtitles="burn").render(tmp_path / "redes.mp4", quality="draft")
    start, end = _cue_window(tmp_path / "redes.srt")
    assert _brightest(out, (start + end) / 2) > 180


@pytest.mark.render
def test_render_without_say_writes_no_srt(tmp_path):
    v = Video(subtitles="burn", background="plain")
    v.wait(0.2)
    v.render(tmp_path / "mudo.mp4", quality="draft")
    assert (tmp_path / "mudo.mp4").exists()
    assert not (tmp_path / "mudo.srt").exists()
