"""v0.4 voice-over: `voice` key, per-scene `say`, TTS engines, narration mixing (T1: S1, S2, S6)."""

from __future__ import annotations

import json
import math
import subprocess
import sys
import wave
from pathlib import Path

import pytest
from typer.testing import CliRunner

from colabgram import ScriptError, Video, normalize_script
from colabgram.cli import app
from colabgram.script import dump_script, load_script, serialize_script

runner = CliRunner()
SAY_SCENES = [
    {"title": {"text": "Derivadas"}, "say": "Hoy vemos qué es una derivada"},
    {"plot": {"fn": "x**2"}, "say": "La pendiente cambia en cada punto"},
]


def norm(**top):
    return normalize_script({"scenes": SAY_SCENES, **top})


# -- S1 contract: say per scene ------------------------------------------------------
def test_say_is_kept_per_scene_and_round_trips(tmp_path):
    script = norm()
    assert [s["say"] for s in script["scenes"]] == [
        "Hoy vemos qué es una derivada",
        "La pendiente cambia en cada punto",
    ]
    assert serialize_script(script)["scenes"] == SAY_SCENES
    path = tmp_path / "v.yaml"
    path.write_text(dump_script(script), encoding="utf-8")
    assert load_script(path) == script


def test_scene_without_say_is_unchanged():
    scene = normalize_script({"scenes": [{"title": "Hola"}]})["scenes"][0]
    assert "say" not in scene
    assert serialize_script(normalize_script({"scenes": [{"title": "Hola"}]}))["scenes"] == [
        {"title": {"text": "Hola"}}
    ]


@pytest.mark.parametrize(
    ("scene", "message"),
    [
        ({"title": "Hola", "say": ""}, "scene 1 (title): 'say' must be a non-empty text"),
        ({"title": "Hola", "say": 3}, "scene 1 (title): 'say' must be a non-empty text"),
        ({"say": "solo voz"}, "scene 1: must be a mapping with exactly one primitive"),
        ({"title": "Hola", "plot": "x", "say": "a"}, "scene 1: must be a mapping with exactly one primitive"),
    ],
)
def test_bad_say_fails_before_rendering(scene, message):
    with pytest.raises(ScriptError, match=message.replace("(", r"\(").replace(")", r"\)")):
        normalize_script({"scenes": [scene]})


# -- S1/S2 contract: voice -------------------------------------------------------------
def test_voice_defaults_and_shorthands():
    assert norm()["voice"] is None
    assert norm(voice="edge")["voice"] == {"engine": "edge", "voice": "es-MX-DaliaNeural"}
    assert norm(voice="piper")["voice"] == {"engine": "piper", "voice": "es_MX-ald-medium"}
    custom = norm(voice={"engine": "edge", "voice": "es-AR-ElenaNeural"})["voice"]
    assert custom == {"engine": "edge", "voice": "es-AR-ElenaNeural"}


def test_voice_round_trips_and_collapses_defaults():
    assert serialize_script(norm(voice={"engine": "piper"}))["voice"] == "piper"
    custom = {"engine": "edge", "voice": "es-AR-ElenaNeural"}
    assert serialize_script(norm(voice=custom))["voice"] == custom
    assert "voice" not in serialize_script(norm())


def test_piper_model_path_resolves_relative_to_script(tmp_path):
    (tmp_path / "voz.onnx").write_bytes(b"x")
    (tmp_path / "voz.onnx.json").write_text("{}")
    (tmp_path / "v.yaml").write_text(
        "voice: { engine: piper, voice: voz.onnx }\nscenes:\n  - title: Hola\n    say: Hola\n",
        encoding="utf-8",
    )
    script = load_script(tmp_path / "v.yaml")
    assert script["voice"] == {"engine": "piper", "voice": str((tmp_path / "voz.onnx").resolve())}


@pytest.mark.parametrize(
    ("voice", "message"),
    [
        ("google", "unknown voice engine 'google'; valid: edge, piper"),
        ({"engine": "edge", "pitch": 2}, "'voice' has unknown key 'pitch'; valid: engine, voice, speed"),
        ({"engine": "edge", "speed": "fast"}, "'voice.speed' must be a number from 0.5 to 2, got 'fast'"),
        ({"engine": "piper", "speed": 0.4}, "'voice.speed' must be a number from 0.5 to 2, got 0.4"),
        ({"engine": "edge", "speed": 2.5}, "'voice.speed' must be a number from 0.5 to 2, got 2.5"),
        ({"engine": "edge", "speed": True}, "'voice.speed' must be a number from 0.5 to 2, got True"),
        ({"voice": "es-MX-DaliaNeural"}, "'voice' needs an 'engine': edge, piper"),
        ({"engine": "edge", "voice": "Dalia"}, "edge voice 'Dalia' must look like 'es-MX-DaliaNeural'"),
        ({"engine": "piper", "voice": "dalia"}, "piper voice 'dalia' must be a name like 'es_MX-ald-medium' or a path to a .onnx model"),
        ({"engine": "piper", "voice": "/no/such/voz.onnx"}, "piper model not found: '/no/such/voz.onnx'"),
        (3, "'voice' must be an engine name (edge, piper) or a mapping with: engine, voice, speed"),
    ],
)
def test_bad_voice_fails_before_rendering(voice, message):
    with pytest.raises(ScriptError) as exc:
        norm(voice=voice)
    assert str(exc.value) == message


# -- S7 speed (T1) -------------------------------------------------------------------------
def test_speed_is_kept_only_when_not_default_and_round_trips():
    fast = norm(voice={"engine": "edge", "speed": 1.25})
    assert fast["voice"] == {"engine": "edge", "voice": "es-MX-DaliaNeural", "speed": 1.25}
    assert normalize_script(serialize_script(fast))["voice"] == fast["voice"]
    plain = norm(voice={"engine": "piper", "speed": 1})
    assert plain["voice"] == {"engine": "piper", "voice": "es_MX-ald-medium"}
    assert serialize_script(plain)["voice"] == "piper"
    assert norm(voice={"engine": "edge", "speed": 0.5})["voice"]["speed"] == 0.5
    assert norm(voice={"engine": "edge", "speed": 2})["voice"]["speed"] == 2


@pytest.mark.parametrize(("speed", "rate"), [(None, "+0%"), (1.25, "+25%"), (0.9, "-10%")])
def test_edge_speed_becomes_rate(monkeypatch, tmp_path, speed, rate):
    from colabgram.voice import tts

    calls = []
    monkeypatch.setattr(tts, "_edge_save", lambda text, voice, path, rate: calls.append(rate))
    voice = {"engine": "edge", "voice": "es-MX-DaliaNeural"}
    if speed is not None:
        voice["speed"] = speed
    tts.synthesize_all(["Hola"], voice, tmp_path)
    assert calls == [rate]


@pytest.mark.parametrize(("speed", "scale"), [(None, None), (1.25, 0.8), (0.8, 1.25)])
def test_piper_speed_scales_the_model_length(monkeypatch, tmp_path, speed, scale):
    import piper_tts

    from colabgram.voice import tts

    configs = []

    class FakeVoice:
        config = type("Config", (), {"length_scale": 1.0})()

        def synthesize_wav(self, text, wav_file, syn_config=None):
            configs.append(syn_config)
            wav_file.setnchannels(1), wav_file.setsampwidth(2), wav_file.setframerate(22050)
            wav_file.writeframes(b"\0\0")

    model = tmp_path / "voz.onnx"
    monkeypatch.setattr(piper_tts.PiperVoice, "load", staticmethod(lambda path: FakeVoice()))
    voice = {"engine": "piper", "voice": str(model)}
    if speed is not None:
        voice["speed"] = speed
    tts.synthesize_all(["Hola"], voice, tmp_path)
    assert [c and round(c.length_scale, 6) for c in configs] == [scale]


def test_unknown_top_level_lists_voice():
    with pytest.raises(ScriptError, match="valid: .*voice"):
        normalize_script({"scenes": SAY_SCENES, "narrator": "x"})


def test_cli_check_rejects_bad_voice(tmp_path):
    path = tmp_path / "v.yaml"
    path.write_text("voice: google\nscenes:\n  - title: Hola\n", encoding="utf-8")
    result = runner.invoke(app, ["render", str(path), "-q", "draft"])
    assert result.exit_code != 0
    assert "unknown voice engine 'google'" in result.output


# -- S1 Video API ----------------------------------------------------------------------------
def test_video_api_say_and_voice_round_trip():
    v = Video(voice="piper")
    v.title("Derivadas").say("Hoy vemos qué es una derivada")
    v.plot("x**2").say("La pendiente cambia en cada punto").set(label="f")
    data = v.to_dict()
    assert data["voice"] == "piper"
    assert data["scenes"][0] == SAY_SCENES[0]
    assert data["scenes"][1] == {"plot": {"fn": "x**2", "label": "f"}, "say": SAY_SCENES[1]["say"]}
    assert Video.from_dict(data).to_dict() == data


def test_video_api_rejects_bad_say_and_voice():
    with pytest.raises(ScriptError, match="'say' must be a non-empty text"):
        Video().title("Hola").say("  ")
    with pytest.raises(ScriptError, match="unknown voice engine"):
        Video(voice="google")


# -- engines: failures happen before rendering -------------------------------------------------
def test_missing_engine_package_is_actionable(monkeypatch):
    from colabgram.voice import tts

    monkeypatch.setitem(sys.modules, "edge_tts", None)
    with pytest.raises(ScriptError) as exc:
        tts.preflight({"engine": "edge", "voice": "es-MX-DaliaNeural"})
    assert str(exc.value) == (
        "voice engine 'edge' needs the 'edge-tts' package: pip install 'colabgram[voice]'"
    )


def test_piper_download_failure_is_actionable(monkeypatch, tmp_path):
    from urllib.error import URLError

    from colabgram.voice import tts

    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))

    def offline(name, directory):
        raise URLError("no network")

    monkeypatch.setattr(tts, "_download_piper_voice", offline)
    with pytest.raises(ScriptError) as exc:
        tts.preflight({"engine": "piper", "voice": "es_MX-ald-medium"})
    assert str(exc.value) == (
        f"could not download piper voice 'es_MX-ald-medium' to '{tmp_path / 'colabgram' / 'piper'}': "
        "<urlopen error no network>; connect to the internet once or set voice to a .onnx model path"
    )


def test_piper_cached_model_needs_no_download(monkeypatch, tmp_path):
    from colabgram.voice import tts

    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    folder = tmp_path / "colabgram" / "piper"
    folder.mkdir(parents=True)
    (folder / "es_MX-ald-medium.onnx").write_bytes(b"x")
    (folder / "es_MX-ald-medium.onnx.json").write_text("{}")
    monkeypatch.setattr(tts, "_download_piper_voice", lambda *a: pytest.fail("downloaded"))
    assert tts.preflight({"engine": "piper", "voice": "es_MX-ald-medium"}) == folder / "es_MX-ald-medium.onnx"


def test_edge_network_failure_is_actionable(monkeypatch, tmp_path):
    from colabgram.voice import tts

    def broken(text, voice, path, rate):
        raise OSError("Cannot connect to host speech.platform.bing.com")

    monkeypatch.setattr(tts, "_edge_save", broken)
    with pytest.raises(ScriptError) as exc:
        tts.synthesize_all(["Hola"], {"engine": "edge", "voice": "es-MX-DaliaNeural"}, tmp_path)
    assert str(exc.value) == (
        "edge-tts could not speak scene 1: Cannot connect to host speech.platform.bing.com; "
        "check your internet connection or use voice: piper (offline)"
    )


# -- narration mixing (ffmpeg, no TTS) -------------------------------------------------------------
def _tone(path: Path, seconds: float, freq: float = 440.0) -> Path:
    rate = 22050
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        frames = bytearray()
        for i in range(int(rate * seconds)):
            value = int(12000 * math.sin(2 * math.pi * freq * i / rate))
            frames += value.to_bytes(2, "little", signed=True)
        wf.writeframes(bytes(frames))
    return path


def _silent_video(path: Path, seconds: float) -> Path:
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=c=black:s=160x90:d={seconds}",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)],
        check=True,
    )
    return path


def _streams(path: Path) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration", "-of", "json", str(path)],
        capture_output=True, text=True, check=True,
    )
    return {s["codec_type"]: float(s["duration"]) for s in json.loads(out.stdout)["streams"]}


def _loudness(path: Path, start: float, length: float, band: str = "") -> float:
    out = subprocess.run(
        ["ffmpeg", "-v", "info", "-ss", str(start), "-t", str(length), "-i", str(path),
         "-af", f"{band}volumedetect", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    line = next(l for l in out.stderr.splitlines() if "mean_volume" in l)
    return float(line.split("mean_volume:")[1].split()[0])


def test_narration_clips_land_at_their_start_times(tmp_path):
    from colabgram.audio.mix import mix_audio

    video = _silent_video(tmp_path / "v.mp4", 4)
    clip = _tone(tmp_path / "say.wav", 1.0)
    out = mix_audio(video, None, [(clip, 2.0)], tmp_path / "out.mp4")
    streams = _streams(out)
    assert abs(streams["audio"] - streams["video"]) < 0.1
    assert _loudness(out, 0.2, 1.5) < -60  # silence before the clip starts
    assert _loudness(out, 2.2, 0.6) > -30  # the voice at 2.0 s


def test_music_is_ducked_under_the_voice(tmp_path):
    from colabgram.audio.mix import mix_audio
    from colabgram.script import normalize_music

    video = _silent_video(tmp_path / "v.mp4", 6)
    music_file = _tone(tmp_path / "m.wav", 6, freq=220)
    music = normalize_music({"source": str(music_file), "volume": 0.8, "fade": 0})
    plain = mix_audio(video, music, [], tmp_path / "plain.mp4")
    clip = _tone(tmp_path / "say.wav", 2.0, freq=880)
    voiced = mix_audio(video, music, [(clip, 3.0)], tmp_path / "voiced.mp4")
    music_band = "lowpass=f=400,lowpass=f=400,"  # 220 Hz music, 880 Hz voice filtered out
    # before the voice the music is untouched
    assert _loudness(voiced, 0.5, 2, music_band) == pytest.approx(
        _loudness(plain, 0.5, 2, music_band), abs=1.0
    )
    # while the voice speaks the music drops clearly
    assert _loudness(voiced, 3.5, 1.0, music_band) < _loudness(plain, 3.5, 1.0, music_band) - 6


# -- real renders (run with scripts/render_jobs.py) ----------------------------------------------------
@pytest.mark.render
def test_render_stretches_scene_to_the_voice(tmp_path, monkeypatch):
    from colabgram.voice import tts

    def fake(texts, voice, workdir):
        return [_tone(Path(workdir) / f"{i}.wav", 4.0) if t else None for i, t in enumerate(texts)]

    monkeypatch.setattr(tts, "synthesize_all", fake)
    monkeypatch.setattr(tts, "preflight", lambda voice: None)
    v = Video()
    v.title("Hola").say("cuatro segundos de voz")
    out = v.render(tmp_path / "say.mp4", quality="draft")
    streams = _streams(out)
    assert streams["video"] >= 4.0
    assert abs(streams["audio"] - streams["video"]) < 0.15
    assert _loudness(out, 0.3, 3.0) > -30


@pytest.mark.render
@pytest.mark.parametrize("engine", ["piper", "edge"])
def test_render_with_real_engine(tmp_path, engine):
    v = Video(voice=engine)
    v.title("Derivadas").say("Hoy vemos qué es una derivada")
    out = v.render(tmp_path / f"{engine}.mp4", quality="draft")
    assert _loudness(out, 0.3, 1.5) > -40


# -- verifier/review follow-ups: piper model files and failure ordering ---------------------------
def test_piper_model_path_needs_its_json(tmp_path):
    (tmp_path / "solo.onnx").write_bytes(b"x")
    with pytest.raises(ScriptError) as exc:
        norm(voice={"engine": "piper", "voice": str(tmp_path / "solo.onnx")})
    assert str(exc.value) == (
        f"piper model config not found: '{tmp_path / 'solo.onnx.json'}' "
        "(download it next to the .onnx model)"
    )


def test_broken_piper_model_is_actionable(tmp_path):
    from colabgram.voice import tts

    (tmp_path / "roto.onnx").write_bytes(b"not a model")
    (tmp_path / "roto.onnx.json").write_text("{}")
    voice = {"engine": "piper", "voice": str(tmp_path / "roto.onnx")}
    with pytest.raises(ScriptError) as exc:
        tts.synthesize_all(["Hola"], voice, tmp_path)
    assert str(exc.value).startswith(f"piper could not use model '{tmp_path / 'roto.onnx'}': ")
    assert str(exc.value).endswith("; use a voice name like 'es_MX-ald-medium' or a valid model")


def test_piper_failed_download_leaves_no_files(monkeypatch, tmp_path):
    import io

    import piper_tts.download_voices as dv

    from colabgram.voice import tts

    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))

    class Short(io.BytesIO):
        headers = {"Content-Length": "999"}

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    monkeypatch.setattr(dv, "urlopen", lambda url: Short(b"short"))
    with pytest.raises(ScriptError, match="could not download piper voice"):
        tts.preflight({"engine": "piper", "voice": "es_MX-ald-medium"})
    assert list((tmp_path / "colabgram" / "piper").iterdir()) == []


def test_edge_failure_happens_before_render(monkeypatch, tmp_path):
    from colabgram import render as rendering
    from colabgram.voice import tts

    def offline(*args):
        raise OSError("offline")

    monkeypatch.setattr(tts, "_edge_save", offline)
    monkeypatch.setattr(rendering.ColabgramScene, "render", lambda self: pytest.fail("rendered"))
    v = Video()
    v.title("Hola").say("Hola")
    with pytest.raises(ScriptError, match="edge-tts could not speak scene 1: offline"):
        v.render(tmp_path / "o.mp4", quality="draft")
    assert not (tmp_path / "o.mp4").exists()
