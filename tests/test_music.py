"""Background music: synthesizer, script contract, mixing and CLI (v0.2 S2)."""

from __future__ import annotations

import json
import subprocess
import wave
from pathlib import Path

import numpy as np
import pytest
from typer.testing import CliRunner

from colabgram import ScriptError, Video, normalize_script
from colabgram.audio import PRESETS, SAMPLE_RATE, synthesize, write_wav
from colabgram.audio import mix
from colabgram.cli import app
from colabgram.script import load_script

runner = CliRunner()
SCENES = [{"wait": 1}]
PRESET_NAMES = "ambient, curious, focus, uplifting"


# -- synthesizer ---------------------------------------------------------------
def test_presets_documented_set():
    assert sorted(PRESETS) == ["ambient", "curious", "focus", "uplifting"]
    assert all(p.description for p in PRESETS.values())


@pytest.mark.parametrize("preset", ["ambient", "curious", "focus", "uplifting"])
def test_synth_exact_length_stereo_no_clipping_and_fades(preset):
    audio = synthesize(preset, 3.0, seed=4, fade=1.0)
    assert SAMPLE_RATE == 44100
    assert audio.shape == (3 * 44100, 2)
    assert audio.dtype == np.float32
    assert np.isfinite(audio).all()
    assert float(np.abs(audio).max()) <= 1.0
    assert np.abs(audio[0]).max() < 1e-3 and np.abs(audio[-1]).max() < 1e-3
    middle = audio[44100:88200]
    assert float(np.sqrt(np.mean(middle**2))) > 0.02  # audible, not silence
    assert not np.allclose(audio[:, 0], audio[:, 1])  # real stereo


def test_synth_deterministic_by_seed():
    a = synthesize("curious", 2.5, seed=7)
    b = synthesize("curious", 2.5, seed=7)
    c = synthesize("curious", 2.5, seed=8)
    assert np.array_equal(a, b)
    assert not np.array_equal(a, c)


def test_synth_odd_duration_is_sample_exact():
    assert synthesize("focus", 1.2345).shape == (round(1.2345 * 44100), 2)


def test_synth_zero_fade_still_declicks():
    audio = synthesize("ambient", 1.0, fade=0)
    assert np.abs(audio[0]).max() < 1e-3 and np.abs(audio[-1]).max() < 1e-3


def test_synth_spectrum_is_warm():
    audio = synthesize("uplifting", 8.0, seed=1).mean(axis=1)
    power = np.abs(np.fft.rfft(audio)) ** 2
    freqs = np.fft.rfftfreq(len(audio), 1 / 44100)
    assert power[freqs > 8000].sum() / power.sum() < 0.01


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (("jazz", 1.0), f"unknown music preset 'jazz'; valid presets: {PRESET_NAMES}"),
        (("ambient", 0), "seconds must be a number > 0 and <= 3600"),
        (("ambient", 4000), "seconds must be a number > 0 and <= 3600"),
    ],
)
def test_synth_rejects_bad_arguments(args, message):
    with pytest.raises(ScriptError) as exc:
        synthesize(*args)
    assert str(exc.value) == message


def test_write_wav_format(tmp_path):
    path = tmp_path / "m.wav"
    audio = synthesize("ambient", 1.5, seed=2)
    write_wav(path, audio)
    with wave.open(str(path), "rb") as wav:
        assert wav.getnchannels() == 2
        assert wav.getframerate() == 44100
        assert wav.getsampwidth() == 2
        assert wav.getnframes() == len(audio)


# -- script contract -------------------------------------------------------------
def test_no_music_is_absent_everywhere():
    assert normalize_script({"scenes": SCENES})["music"] is None
    v = Video()
    v.wait(1)
    assert "music" not in v.to_dict()
    assert "music" not in v.to_yaml()


def test_preset_shorthand_normalizes_with_defaults():
    music = normalize_script({"music": "ambient", "scenes": SCENES})["music"]
    assert music == {"source": "ambient", "volume": 0.35, "fade": 2.0, "seed": 0, "path": None}


def test_null_music_means_silence():
    assert normalize_script({"music": None, "scenes": SCENES})["music"] is None


def _bad(tmp_path):
    return tmp_path / "missing.mp3"


@pytest.mark.parametrize(
    ("music", "message"),
    [
        (5, "'music' must be a preset name, an audio file path or a mapping with 'source'"),
        ("", "'music' must be a preset name, an audio file path or a mapping with 'source'"),
        (
            "jazz",
            f"'music' unknown preset 'jazz'; valid presets: {PRESET_NAMES} (or give an audio file path)",
        ),
        (
            "notes.txt",
            "'music' file 'notes.txt' is not a supported audio format; "
            "use one of: .aac, .flac, .m4a, .mp3, .ogg, .opus, .wav",
        ),
        ({"volume": 0.5}, "'music' mapping needs 'source' (a preset name or an audio file path)"),
        (
            {"source": "ambient", "gain": 1},
            "'music' has unknown key 'gain'; valid: source, volume, fade, seed",
        ),
        ({"source": ""}, "'music.source' must be a preset name or an audio file path"),
        ({"source": 3}, "'music.source' must be a preset name or an audio file path"),
        ({"source": "ambient", "volume": 1.5}, "'music.volume' must be a number between 0 and 1"),
        ({"source": "ambient", "volume": -0.1}, "'music.volume' must be a number between 0 and 1"),
        ({"source": "ambient", "volume": True}, "'music.volume' must be a number between 0 and 1"),
        ({"source": "ambient", "volume": "loud"}, "'music.volume' must be a number between 0 and 1"),
        ({"source": "ambient", "fade": -1}, "'music.fade' must be a number of seconds >= 0"),
        ({"source": "ambient", "fade": "x"}, "'music.fade' must be a number of seconds >= 0"),
        ({"source": "ambient", "seed": -1}, "'music.seed' must be an integer >= 0"),
        ({"source": "ambient", "seed": 1.5}, "'music.seed' must be an integer >= 0"),
        ({"source": "ambient", "seed": True}, "'music.seed' must be an integer >= 0"),
    ],
)
def test_invalid_music_messages(music, message):
    with pytest.raises(ScriptError) as exc:
        normalize_script({"music": music, "scenes": SCENES})
    assert str(exc.value) == message


def test_missing_file_message_names_resolved_path(tmp_path):
    with pytest.raises(ScriptError) as exc:
        normalize_script({"music": "missing.mp3", "scenes": SCENES}, base_dir=tmp_path)
    assert str(exc.value) == f"'music' file not found: '{tmp_path / 'missing.mp3'}'"


def test_seed_rejected_for_files(tmp_path):
    song = tmp_path / "song.wav"
    write_wav(song, synthesize("focus", 0.5))
    with pytest.raises(ScriptError) as exc:
        normalize_script({"music": {"source": str(song), "seed": 3}, "scenes": SCENES})
    assert str(exc.value) == "'music.seed' only applies to preset music"


def test_unknown_top_level_lists_music():
    with pytest.raises(ScriptError) as exc:
        normalize_script({"scenes": SCENES, "fps": 60})
    assert str(exc.value) == "unknown top-level key 'fps'; valid: theme, pace, palette, font, background, music, voice, subtitles, format, export, transition, brand, progress, shorts, scenes"


def test_round_trip_preset_mapping_and_yaml(tmp_path):
    v = Video(theme="ink", music={"source": "focus", "volume": 0.2, "fade": 3, "seed": 9})
    v.title("Hi")
    data = v.to_dict()
    assert data == {
        "theme": "ink",
        "music": {"source": "focus", "volume": 0.2, "fade": 3.0, "seed": 9},
        "scenes": [{"title": {"text": "Hi"}}],
    }
    assert list(data) == ["theme", "music", "scenes"]
    assert Video.from_dict(data).to_dict() == data
    path = tmp_path / "s.yaml"
    path.write_text(v.to_yaml(), encoding="utf-8")
    assert Video.from_yaml(path).to_dict() == data


def test_round_trip_defaults_collapse_to_shorthand():
    v = Video(music={"source": "ambient", "volume": 0.35, "fade": 2, "seed": 0})
    v.wait(1)
    assert v.to_dict()["music"] == "ambient"
    assert "music: ambient\n" in v.to_yaml()


def test_file_relative_to_yaml_script(tmp_path):
    write_wav(tmp_path / "song.wav", synthesize("focus", 0.5))
    path = tmp_path / "s.yaml"
    path.write_text("music: {source: song.wav, volume: 0.5}\nscenes:\n  - wait: 1\n", encoding="utf-8")
    script = load_script(path)
    assert script["music"] == {
        "source": "song.wav",
        "volume": 0.5,
        "fade": 2.0,
        "seed": None,
        "path": str(tmp_path / "song.wav"),
    }
    video = Video.from_yaml(path)
    assert video.to_dict()["music"] == {"source": "song.wav", "volume": 0.5}


def test_video_music_method_sets_validates_and_clears():
    v = Video()
    v.wait(1)
    assert v.music("curious", volume=0.5) is v
    assert v.to_dict()["music"] == {"source": "curious", "volume": 0.5}
    with pytest.raises(ScriptError, match=r"^'music.volume' must be a number between 0 and 1$"):
        v.music("curious", volume=2)
    assert v.to_dict()["music"] == {"source": "curious", "volume": 0.5}  # unchanged
    v.music(None)
    assert "music" not in v.to_dict()


def test_video_constructor_rejects_bad_music():
    with pytest.raises(ScriptError, match=r"^'music' unknown preset 'disco'"):
        Video(music="disco")


# -- mixing (no manim) -------------------------------------------------------------
def test_preflight_requires_ffmpeg(monkeypatch):
    monkeypatch.setattr(mix.shutil, "which", lambda name: None)
    music = normalize_script({"music": "ambient", "scenes": SCENES})["music"]
    with pytest.raises(ScriptError) as exc:
        mix.preflight(music)
    assert str(exc.value) == (
        "ffmpeg (with ffprobe) is required to add music but was not found on PATH; "
        "install ffmpeg or render without music"
    )


def test_preflight_rechecks_file(tmp_path):
    song = tmp_path / "song.wav"
    write_wav(song, synthesize("focus", 0.5))
    music = normalize_script({"music": str(song), "scenes": SCENES})["music"]
    song.unlink()
    with pytest.raises(ScriptError) as exc:
        mix.preflight(music)
    assert str(exc.value) == f"'music' file not found: '{song}'"


def test_ffmpeg_failure_is_a_clear_error(tmp_path):
    fake = tmp_path / "not_a_video.mp4"
    fake.write_text("nope", encoding="utf-8")
    music = normalize_script({"music": "ambient", "scenes": SCENES})["music"]
    with pytest.raises(ScriptError, match=r"^could not add music: ffprobe failed on "):
        mix.add_music(fake, music, tmp_path / "out.mp4")
    assert not (tmp_path / "out.mp4").exists()


# -- CLI ---------------------------------------------------------------------------
def test_cli_music_preview_writes_wav(tmp_path):
    out = tmp_path / "preview.wav"
    result = runner.invoke(app, ["music", "focus", "-o", str(out), "--seconds", "1.5", "--seed", "3"])
    assert result.exit_code == 0
    assert result.stdout == f"wrote {out} (1.5 s, preset focus, seed 3)\n"
    with wave.open(str(out), "rb") as wav:
        assert wav.getnframes() == round(1.5 * 44100)


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["jazz"], f"unknown music preset 'jazz'; valid presets: {PRESET_NAMES}"),
        (["ambient", "--seconds", "0"], "seconds must be a number > 0 and <= 3600"),
    ],
)
def test_cli_music_errors(tmp_path, args, message):
    out = tmp_path / "x.wav"
    result = runner.invoke(app, ["music", *args, "-o", str(out)])
    assert result.exit_code == 1
    assert result.stdout == ""
    assert result.stderr == f"error: {message}\n"
    assert not out.exists()


def _script(tmp_path, body="scenes:\n  - wait: 1\n"):
    path = tmp_path / "s.yaml"
    path.write_text(body, encoding="utf-8")
    return path


def test_cli_render_missing_music_file_fails_before_render(tmp_path):
    path = _script(tmp_path)
    missing = tmp_path / "nope.mp3"
    result = runner.invoke(app, ["render", str(path), "-q", "draft", "--music", str(missing)])
    assert result.exit_code == 1
    assert result.stdout == ""
    assert result.stderr == f"error: 'music' file not found: '{missing}'\n"
    assert not (tmp_path / "s.mp4").exists()


def test_cli_render_bad_preset_override(tmp_path):
    path = _script(tmp_path)
    result = runner.invoke(app, ["render", str(path), "--music", "disco"])
    assert result.exit_code == 1
    assert result.stderr == (
        f"error: 'music' unknown preset 'disco'; valid presets: {PRESET_NAMES} "
        "(or give an audio file path)\n"
    )
    assert not (tmp_path / "s.mp4").exists()


def test_cli_render_music_and_no_music_conflict(tmp_path):
    path = _script(tmp_path)
    result = runner.invoke(app, ["render", str(path), "--music", "ambient", "--no-music"])
    assert result.exit_code == 1
    assert result.stdout == ""
    assert result.stderr == "error: use either --music or --no-music, not both\n"


def test_cli_check_reports_music_error(tmp_path):
    path = _script(tmp_path, "music: {source: ambient, volume: 3}\nscenes:\n  - wait: 1\n")
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 1
    assert result.stdout == ""
    assert result.stderr == "error: 'music.volume' must be a number between 0 and 1\n"


def test_cli_render_no_music_ignores_script_music(tmp_path, monkeypatch):
    path = _script(tmp_path, "music: missing.mp3\nscenes:\n  - wait: 1\n")
    seen = {}

    def fake_render(self, output, quality="medium"):
        seen["script"] = self._script()
        return Path(output)

    monkeypatch.setattr(Video, "render", fake_render)
    result = runner.invoke(app, ["render", str(path), "--no-music"])
    assert result.exit_code == 0
    assert result.stdout == f"rendered {tmp_path / 's.mp4'}\n"
    assert seen["script"]["music"] is None


def test_cli_render_music_override_replaces_script_music(tmp_path, monkeypatch):
    path = _script(tmp_path, "music: {source: focus, volume: 0.1}\nscenes:\n  - wait: 1\n")
    seen = {}

    def fake_render(self, output, quality="medium"):
        seen["music"] = self._script()["music"]
        return Path(output)

    monkeypatch.setattr(Video, "render", fake_render)
    result = runner.invoke(app, ["render", str(path), "--music", "uplifting"])
    assert result.exit_code == 0
    assert seen["music"] == {
        "source": "uplifting", "volume": 0.35, "fade": 2.0, "seed": 0, "path": None
    }


def test_cli_new_template_shows_music(tmp_path):
    path = tmp_path / "g.yaml"
    assert runner.invoke(app, ["new", str(path)]).exit_code == 0
    assert load_script(path)["music"]["source"] == "ambient"


# -- real render -------------------------------------------------------------------
def _probe(path, stream):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", stream, "-show_entries",
         "stream=codec_type,codec_name,duration", "-of", "json", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout
    return json.loads(out)["streams"]


@pytest.mark.render
def test_render_draft_with_music_has_matching_audio(tmp_path):
    v = Video(theme="synth", pace=0.3, music={"source": "curious", "fade": 0.5, "seed": 2})
    v.title("Music")
    v.wait(1)
    out = v.render(tmp_path / "m.mp4", quality="draft")
    video = _probe(out, "v")
    audio = _probe(out, "a")
    assert len(video) == 1 and len(audio) == 1
    assert audio[0]["codec_name"] == "aac"
    assert abs(float(audio[0]["duration"]) - float(video[0]["duration"])) <= 0.2


@pytest.mark.render
def test_render_draft_with_short_user_file_is_looped(tmp_path):
    song = tmp_path / "loop.wav"
    write_wav(song, synthesize("focus", 0.7, fade=0.1))
    v = Video(theme="ink", pace=0.3, music={"source": str(song), "volume": 0.6, "fade": 0.3})
    v.title("Loop")
    v.wait(1)
    out = v.render(tmp_path / "f.mp4", quality="draft")
    video = _probe(out, "v")
    audio = _probe(out, "a")
    assert abs(float(audio[0]["duration"]) - float(video[0]["duration"])) <= 0.2
    assert float(video[0]["duration"]) > 0.7  # longer than the file, so it was looped
