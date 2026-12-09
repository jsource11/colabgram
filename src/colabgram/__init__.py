"""colabgram — simple, themed, script-driven animated videos.

    from colabgram import Video
    v = Video(theme="aurora")
    v.title("Hello")
    v.render("hello.mp4")
"""

from .primitives import PRIMITIVES, ScriptError
from .script import load_script, normalize_script
from .themes import DEFAULT_THEME, THEMES, Theme, get_theme
from .video import QUALITIES, Video

__version__ = "0.4.0"

__all__ = [
    "DEFAULT_THEME",
    "PRIMITIVES",
    "QUALITIES",
    "THEMES",
    "ScriptError",
    "Theme",
    "Video",
    "get_theme",
    "load_script",
    "normalize_script",
]
