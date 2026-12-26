"""Rendering: build a Manim scene from a normalized script and write an mp4."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import Any, Callable

from manim import Scene, config, tempconfig
from manim.constants import QUALITIES

from .audio.mix import media_duration, mix_audio, preflight
from .director import Director
from .export import write_gif, write_thumbnail
from .fonts import register_fonts
from .progress import RenderProgress
from .themes import resolve_theme
from .voice import DEFAULT_VOICES, subtitles, tts

MANIM_QUALITY = {
    "draft": "low_quality",
    "medium": "medium_quality",
    "high": "high_quality",
    "4k": "fourk_quality",
}


FRAME_WIDTH = 8.0  # scene units across a vertical or square frame (landscape: 8 tall)


def frame_settings(fmt: str, quality: str) -> dict[str, Any]:
    """Manim size settings: the quality's short side is kept, the frame follows the format."""
    if fmt == "landscape":
        return {"quality": MANIM_QUALITY[quality]}
    preset = QUALITIES[MANIM_QUALITY[quality]]
    short, long = preset["pixel_height"], preset["pixel_width"]
    height, frame_height = (long, FRAME_WIDTH * 16 / 9) if fmt == "vertical" else (short, FRAME_WIDTH)
    return {
        "pixel_width": short,
        "pixel_height": height,
        "frame_rate": preset["frame_rate"],
        "frame_width": FRAME_WIDTH,
        "frame_height": frame_height,
    }


class ColabgramScene(Scene):
    def __init__(
        self,
        script: dict[str, Any],
        voice_seconds: list[float | None],
        on_scene: Callable[[int, dict[str, Any]], None] | None = None,
        **kwargs: Any,
    ) -> None:
        self.script = script
        self.director: Director | None = None
        self.voice_seconds = voice_seconds
        self.on_scene = on_scene
        super().__init__(**kwargs)

    def construct(self) -> None:
        self.director = Director(self, self.script, self.voice_seconds, on_scene=self.on_scene)
        self.director_ready(self.director)
        self.director.run(self.script["scenes"])

    def director_ready(self, director: Director) -> None:
        """Hook between building the Director and running the scenes: nothing in 2D (the 3D
        scene class pins its frame layers and gives its stages a light exit here)."""


def scene_class(script: dict[str, Any]) -> type[Scene]:
    """The 3D scene class only when a scene is of the 3D family; else the 2D one, as before."""
    from .three_d.spec import uses_3d

    if not uses_3d(script["scenes"]):
        return ColabgramScene
    from .three_d.scene import ColabgramScene3D

    return ColabgramScene3D


def render_script(script: dict[str, Any], output: str | Path, quality: str) -> Path:
    target = Path(output).expanduser().resolve()
    if target.suffix.lower() != ".mp4":
        target = target.with_suffix(".mp4")
    target.parent.mkdir(parents=True, exist_ok=True)
    music = script.get("music")
    if music is not None:
        preflight(music)  # missing ffmpeg or audio file fails before any rendering
    scenes = script["scenes"]
    texts = [scene.get("say") for scene in scenes]
    spoken = sum(1 for text in texts if text)
    export = script.get("export") or []
    burn = bool(spoken) and script.get("subtitles") == "burn"
    mixed = [name for name, on in (("música", music is not None), ("voz", spoken)) if on]
    stages = bool(spoken) + len(scenes) + bool(mixed) + burn
    stages += ("gif" in export) + ("thumbnail" in export)
    register_fonts()
    with (
        tempfile.TemporaryDirectory(prefix="colabgram-") as media,
        RenderProgress(stages) as progress,
    ):
        clips: list[Path | None] = []
        if spoken:  # speak first: engine, network or model problems fail before rendering
            voice = script.get("voice") or {"engine": "edge", "voice": DEFAULT_VOICES["edge"]}
            engine = voice["engine"]
            if engine == "omnivoice" and tts.omnivoice_device() == "cpu":
                engine += ", CPU: lento"  # no NVIDIA GPU: it works, but slowly
            progress.start(f"voz ({engine}) · {spoken} clip{'s' if spoken > 1 else ''}")
            clips = tts.synthesize_all(texts, voice, media)
        seconds = [media_duration(clip) if clip else None for clip in clips]
        fmt = script.get("format", "landscape")
        frame = frame_settings(fmt, quality)
        settings = {
            **frame,
            "media_dir": media,
            "output_file": target.stem,
            "disable_caching": True,
            "write_to_movie": True,
            "preview": False,
            "verbosity": "WARNING",
            "progress_bar": "none",
        }
        with tempconfig(settings):
            scene = scene_class(script)(
                script,
                seconds,
                on_scene=lambda i, item: progress.start(
                    f"escena {i + 1}/{len(scenes)} · {item['type']}"
                ),
            )
            scene.render()
            progress.finish()  # the last scene includes the outro and Manim's encoding
            produced = Path(scene.renderer.file_writer.movie_file_path)
            frame_seconds = 1 / config.frame_rate
        starts = scene.director.voice_starts if scene.director else []
        narration = [(clip, start) for clip, start in zip(clips, starts) if clip and start is not None]
        if music is None and not narration:
            shutil.move(str(produced), target)
        else:
            progress.start(f"mezcla ({' + '.join(mixed)})")
            mix_audio(produced, music, narration, target)
            progress.finish()
        if spoken:  # always a .srt next to the video; burn it in on request
            srt = subtitles.write_srt(
                subtitles.build_cues(texts, starts, seconds), target.with_suffix(".srt")
            )
            if burn:
                progress.start("subtítulos")
                burned = Path(media) / "burned.mp4"
                size = None if fmt == "landscape" else (frame["pixel_width"], frame["pixel_height"])
                subtitles.burn(target, srt, resolve_theme(script), burned, size=size,
                               lift=scene.director.footer_lift if scene.director else 0.0)
                shutil.move(str(burned), target)
        if "gif" in export:
            progress.start("GIF")
            write_gif(target, target.with_suffix(".gif"))
        if "thumbnail" in export:  # the last frame of the first scene, from the final video
            progress.start("miniatura")
            ends = scene.director.scene_ends if scene.director else []
            # ffmpeg takes the first frame at or after `at`: 1.5 frames back is the scene's last
            at = ends[0] - frame_seconds * 1.5 if ends else 0.0
            write_thumbnail(target, at, target.with_suffix(".png"))
    return target
