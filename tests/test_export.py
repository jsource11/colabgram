"""v0.4 extra outputs: `export: [gif, thumbnail]` and CLI --gif/--thumbnail (T4: S5, S6)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from typer.testing import CliRunner

from colabgram import ScriptError, Video, normalize_script
from colabgram.cli import app
from colabgram.script import dump_script, load_script, serialize_script

runner = CliRunner()
SCENES = [{"title": {"text": "Derivadas"}}]
VALID_KEYS = (
    "theme, pace, palette, font, background, music, voice, subtitles, format, export, transition, brand, progress, shorts, scenes"
)


# -- S5/S6 contract ---------------------------------------------------------------------------
def test_export_defaults_to_empty_and_is_omitted_when_serialized():
    script = normalize_script({"scenes": SCENES})
    assert script["export"] == []
    assert "export" not in serialize_script(script)
    v = Video()
    v.title("Hola")
    assert v.export == []
    assert "export" not in v.to_dict()
    assert "export" not in v.to_yaml()


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (["gif"], ["gif"]),
        (["thumbnail"], ["thumbnail"]),
        (["gif", "thumbnail"], ["gif", "thumbnail"]),
        (["thumbnail", "gif", "gif"], ["gif", "thumbnail"]),
    ],
)
def test_export_round_trips(tmp_path, value, expected):
    script = normalize_script({"export": value, "scenes": SCENES})
    assert script["export"] == expected
    data = serialize_script(script)
    assert data["export"] == expected
    assert list(data) == ["theme", "export", "scenes"]
    path = tmp_path / "v.yaml"
    path.write_text(dump_script(script), encoding="utf-8")
    assert load_script(path) == script
    v = Video(export=value)
    v.title("Derivadas")
    assert v.export == expected
    assert v.to_dict() == {"theme": "aurora", "export": expected, "scenes": SCENES}
    again = Video.from_dict(v.to_dict())
    assert again.export == expected
    assert again.to_dict() == v.to_dict()
    path.write_text(v.to_yaml(), encoding="utf-8")
    assert Video.from_yaml(path).export == expected


@pytest.mark.parametrize("value", [["webm"], ["gif", "png"], [3], [None]])
def test_unknown_export_fails_listing_valid_values(value):
    bad = next(v for v in value if v != "gif")
    with pytest.raises(ScriptError) as exc:
        normalize_script({"export": value, "scenes": SCENES})
    assert str(exc.value) == f"unknown export '{bad}'; valid: gif, thumbnail"


@pytest.mark.parametrize("value", ["gif", {"gif": True}, 1])
def test_export_must_be_a_list(value):
    with pytest.raises(ScriptError) as exc:
        normalize_script({"export": value, "scenes": SCENES})
    assert str(exc.value) == "'export' must be a list of: gif, thumbnail"


def test_video_rejects_unknown_export():
    with pytest.raises(ScriptError) as exc:
        Video(export=["mov"])
    assert str(exc.value) == "unknown export 'mov'; valid: gif, thumbnail"


def test_unknown_top_level_key_lists_export():
    with pytest.raises(ScriptError) as exc:
        normalize_script({"exports": ["gif"], "scenes": SCENES})
    assert str(exc.value) == f"unknown top-level key 'exports'; valid: {VALID_KEYS}"


# -- S5 CLI flags -------------------------------------------------------------------------------
def _capture_render(monkeypatch):
    seen = {}

    def fake(self, output="colabgram.mp4", quality="medium"):
        seen.update(export=self.export, format=self.format, output=Path(output))
        return Path(output)

    monkeypatch.setattr(Video, "render", fake)
    return seen


@pytest.mark.parametrize(
    ("script_export", "flags", "expected"),
    [
        (None, [], []),
        (None, ["--gif"], ["gif"]),
        (None, ["--thumbnail"], ["thumbnail"]),
        (None, ["--gif", "--thumbnail"], ["gif", "thumbnail"]),
        ("[thumbnail]", [], ["thumbnail"]),
        ("[thumbnail]", ["--gif"], ["gif", "thumbnail"]),
        ("[gif]", ["--gif"], ["gif"]),
    ],
)
def test_cli_flags_add_to_the_script_export(tmp_path, monkeypatch, script_export, flags, expected):
    seen = _capture_render(monkeypatch)
    path = tmp_path / "v.yaml"
    head = f"export: {script_export}\n" if script_export else ""
    path.write_text(head + "scenes:\n  - title: Hola\n", encoding="utf-8")
    result = runner.invoke(app, ["render", str(path), *flags])
    assert result.exit_code == 0, result.output
    assert result.stdout == f"rendered {tmp_path / 'v.mp4'}\n"
    assert seen == {"export": expected, "format": "landscape", "output": tmp_path / "v.mp4"}
    assert path.read_text(encoding="utf-8") == head + "scenes:\n  - title: Hola\n"


def test_cli_invalid_script_export_fails_before_rendering(tmp_path, monkeypatch):
    seen = _capture_render(monkeypatch)
    path = tmp_path / "v.yaml"
    path.write_text("export: [webm]\nscenes:\n  - title: Hola\n", encoding="utf-8")
    result = runner.invoke(app, ["render", str(path), "--gif"])
    assert result.exit_code == 1
    assert result.stdout == ""
    assert result.stderr == "error: unknown export 'webm'; valid: gif, thumbnail\n"
    assert seen == {}
    assert not (tmp_path / "v.mp4").exists()


def test_cli_format_override_still_works_with_export_flags(tmp_path, monkeypatch):
    seen = _capture_render(monkeypatch)
    path = tmp_path / "v.yaml"
    path.write_text("scenes:\n  - title: Hola\n", encoding="utf-8")
    result = runner.invoke(app, ["render", str(path), "--format", "square", "--thumbnail"])
    assert result.exit_code == 0, result.output
    assert seen["format"] == "square"
    assert seen["export"] == ["thumbnail"]


def test_cli_help_lists_export_flags():
    result = runner.invoke(app, ["render", "--help"])
    assert result.exit_code == 0
    assert "--gif" in result.stdout
    assert "--thumbnail" in result.stdout


# -- S5 ffmpeg steps on tiny synthetic videos ----------------------------------------------------
def _probe(path: Path, count: bool = False) -> dict:
    entries = "stream=width,height,avg_frame_rate" + (",nb_read_frames" if count else "")
    out = subprocess.run(
        ["ffprobe", "-v", "error", *(["-count_frames"] if count else []), "-select_streams",
         "v:0", "-show_entries", entries, "-of", "json", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout
    return json.loads(out)["streams"][0]


def _two_colors(path: Path) -> Path:
    """320x180 at 10 fps: red for 0.5 s, then blue for 0.5 s."""
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-nostdin",
         "-f", "lavfi", "-i", "color=c=red:s=320x180:r=10:d=0.5",
         "-f", "lavfi", "-i", "color=c=blue:s=320x180:r=10:d=0.5",
         "-filter_complex", "[0:v][1:v]concat=n=2:v=1[v]", "-map", "[v]",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)],
        check=True,
    )
    return path


def _pixel(path: Path) -> tuple[int, int, int]:
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-vf", "crop=1:1:160:90",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        capture_output=True, check=True,
    ).stdout
    return raw[0], raw[1], raw[2]


def test_gif_is_the_whole_video_at_its_resolution_and_fps(tmp_path):
    from colabgram.export import write_gif

    video = _two_colors(tmp_path / "v.mp4")
    gif = write_gif(video, tmp_path / "v.gif")
    assert gif == tmp_path / "v.gif"
    info = _probe(gif, count=True)
    assert (info["width"], info["height"]) == (320, 180)
    assert int(info["nb_read_frames"]) == int(_probe(video, count=True)["nb_read_frames"]) == 10


def test_thumbnail_is_the_first_frame_at_or_after_the_given_time(tmp_path):
    from colabgram.export import write_thumbnail

    video = _two_colors(tmp_path / "v.mp4")
    red = write_thumbnail(video, 0.35, tmp_path / "red.png")  # frame at 0.4 s
    blue = write_thumbnail(video, 0.45, tmp_path / "blue.png")  # frame at 0.5 s
    assert (_probe(red)["width"], _probe(red)["height"]) == (320, 180)
    r, g, b = _pixel(red)
    assert r > 200 and g < 60 and b < 60
    r, g, b = _pixel(blue)
    assert b > 200 and r < 60 and g < 60


def test_export_ffmpeg_errors_are_actionable(tmp_path):
    from colabgram.export import write_gif, write_thumbnail

    missing = tmp_path / "missing.mp4"
    with pytest.raises(ScriptError, match=r"^could not export gif: ffmpeg failed: .+"):
        write_gif(missing, tmp_path / "v.gif")
    with pytest.raises(ScriptError, match=r"^could not export thumbnail: ffmpeg failed: .+"):
        write_thumbnail(missing, 0.0, tmp_path / "v.png")
    assert not (tmp_path / "v.gif").exists()
    assert not (tmp_path / "v.png").exists()


# -- render (run with scripts/render_jobs.py, one test per process) ------------------------------
@pytest.mark.render
def test_render_exports_gif_and_thumbnail_at_video_size(tmp_path):
    v = Video(format="square", export=["gif", "thumbnail"], background="plain")
    v.title("Derivadas")
    v.text("Una idea")
    out = v.render(tmp_path / "redes.mp4", quality="draft")
    size = (_probe(out)["width"], _probe(out)["height"])
    gif = _probe(tmp_path / "redes.gif", count=True)
    assert (gif["width"], gif["height"]) == size
    assert int(gif["nb_read_frames"]) == int(_probe(out, count=True)["nb_read_frames"]) > 1
    png = _probe(tmp_path / "redes.png")
    assert (png["width"], png["height"]) == size


@pytest.mark.render
def test_render_cli_gif_and_thumbnail_flags(tmp_path):
    path = tmp_path / "v.yaml"
    path.write_text("background: plain\nscenes:\n  - title: Hola\n", encoding="utf-8")
    result = runner.invoke(app, ["render", str(path), "-q", "draft", "--gif", "--thumbnail"])
    assert result.exit_code == 0, result.output
    size = (_probe(tmp_path / "v.mp4")["width"], _probe(tmp_path / "v.mp4")["height"])
    for name in ("v.gif", "v.png"):
        info = _probe(tmp_path / name)
        assert (info["width"], info["height"]) == size



@pytest.mark.parametrize("value", ["0", "false", "''", "{}"])
def test_cli_flags_do_not_hide_an_invalid_export_value(tmp_path, monkeypatch, value):
    rendered = []
    monkeypatch.setattr(Video, "render", lambda self, *a, **k: rendered.append(1))
    path = tmp_path / "v.yaml"
    path.write_text(f'export: {value}\nscenes:\n  - title: {{ text: "Hola" }}\n', encoding="utf-8")
    result = runner.invoke(app, ["render", str(path), "--gif"])
    assert result.exit_code != 0
    assert "'export' must be a list of: gif, thumbnail" in result.output
    assert rendered == []
