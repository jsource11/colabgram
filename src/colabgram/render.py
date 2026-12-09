"""Rendering: build a Manim scene from a normalized script and write an mp4."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import Any

from manim import Scene, tempconfig

from .audio.mix import add_music, preflight
from .director import Director
from .fonts import register_fonts

MANIM_QUALITY = {
    "draft": "low_quality",
    "medium": "medium_quality",
    "high": "high_quality",
    "4k": "fourk_quality",
}


class ColabgramScene(Scene):
    def __init__(self, script: dict[str, Any], **kwargs: Any) -> None:
        self.script = script
        super().__init__(**kwargs)

    def construct(self) -> None:
        Director(self, self.script).run(self.script["scenes"])


def render_script(script: dict[str, Any], output: str | Path, quality: str) -> Path:
    target = Path(output).expanduser().resolve()
    if target.suffix.lower() != ".mp4":
        target = target.with_suffix(".mp4")
    target.parent.mkdir(parents=True, exist_ok=True)
    music = script.get("music")
    if music is not None:
        preflight(music)  # missing ffmpeg or audio file fails before any rendering
    register_fonts()
    with tempfile.TemporaryDirectory(prefix="colabgram-") as media:
        settings = {
            "quality": MANIM_QUALITY[quality],
            "media_dir": media,
            "output_file": target.stem,
            "disable_caching": True,
            "write_to_movie": True,
            "preview": False,
            "verbosity": "WARNING",
            "progress_bar": "none",
        }
        with tempconfig(settings):
            scene = ColabgramScene(script)
            scene.render()
            produced = Path(scene.renderer.file_writer.movie_file_path)
        if music is None:
            shutil.move(str(produced), target)
        else:
            add_music(produced, music, target)
    return target
