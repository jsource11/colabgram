"""The fluent, one-call-per-idea Python API."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable

from .primitives import (
    SCENE_KEYS,
    ScriptError,
    check_scene_key,
    normalize_scene,
    with_scene_keys,
)
from .script import (
    DEFAULT_TRANSITION,
    dump_script,
    load_script,
    normalize_music,
    normalize_script,
    serialize_script,
)
from .themes import DEFAULT_THEME

QUALITIES = ("draft", "medium", "high", "4k")


class SceneRef:
    """Handle returned by every primitive so a call can be refined afterwards."""

    def __init__(self, video: "Video", index: int) -> None:
        self._video = video
        self._index = index

    @property
    def scene(self) -> dict[str, Any]:
        return self._video._scenes[self._index]

    def set(self, **params: Any) -> "SceneRef":
        merged = {**self.scene["params"], **params}
        raw: dict[str, Any] = {self.scene["type"]: merged}
        raw.update((key, self.scene[key]) for key in SCENE_KEYS if key in self.scene)
        self._video._scenes[self._index] = normalize_scene(self._index, raw)
        return self

    def say(self, text: str) -> "SceneRef":
        """Voice-over spoken during this scene; the scene lasts at least as long as the voice."""
        return self._scene_key("say", text)

    def pace(self, factor: float) -> "SceneRef":
        """This scene's speed as a multiplier of the video's pace (2 = twice as slow)."""
        return self._scene_key("pace", factor)

    def hold(self, seconds: float) -> "SceneRef":
        """Extra seconds the scene stays still at its end (scaled by the pace)."""
        return self._scene_key("hold", seconds)

    def step_hold(self, seconds: float) -> "SceneRef":
        """Seconds paused between the steps of a step primitive (scaled by the pace; 0 = none)."""
        return self._scene_key("step_hold", seconds)

    def keep(self, flag: bool = True) -> "SceneRef":
        """Carry this scene's stage into the next scene, which morphs it into its content."""
        return self._scene_key("keep", flag)

    def camera(
        self,
        view: str | None = None,
        phi: float | None = None,
        theta: float | None = None,
        orbit: bool | None = None,
        zoom: float | None = None,
    ) -> "SceneRef":
        """Camera of a 3D scene: view iso|top|side|front, phi/theta in degrees, orbit, zoom."""
        spec = {"view": view, "phi": phi, "theta": theta, "orbit": orbit, "zoom": zoom}
        return self._scene_key("camera", {k: v for k, v in spec.items() if v is not None})

    def _scene_key(self, key: str, value: Any) -> "SceneRef":
        where = f"scene {self._index + 1} ({self.scene['type']})"
        check_scene_key(where, key, value)  # None fails here: the API has no "unset" call
        extras = {k: self.scene[k] for k in SCENE_KEYS if k in self.scene}
        extras[key] = value
        self._video._scenes[self._index] = with_scene_keys(where, self.scene, extras)
        return self


class EquationRef(SceneRef):
    def highlight(self, *parts: str) -> "EquationRef":
        """Spotlight one or more substrings of the equation."""
        self.set(highlight=[*self.scene["params"]["highlight"], *parts])
        return self


class Video:
    """Collects scenes; nothing is rendered until :meth:`render`.

    >>> v = Video(theme="aurora")
    >>> v.title("Hello")  # doctest: +ELLIPSIS
    <...SceneRef...>
    """

    def __init__(
        self,
        theme: str = DEFAULT_THEME,
        pace: float = 1.0,
        music: Any = None,
        palette: dict[str, str] | None = None,
        font: str | None = None,
        background: Any = None,
        voice: Any = None,
        subtitles: str = "srt",
        format: str = "landscape",  # noqa: A002 - mirrors the script key
        export: list[str] | None = None,
        transition: str = DEFAULT_TRANSITION,
        brand: Any = None,
        progress: Any = None,
        shorts: Any = False,
    ) -> None:
        # Validate theme/pace/palette/font/background/music/voice/subtitles/format/export/
        # transition/brand/progress/shorts through the script contract.
        script = normalize_script(
            {
                "theme": theme,
                "pace": pace,
                "palette": palette,
                "font": font,
                "background": background,
                "music": music,
                "voice": voice,
                "subtitles": subtitles,
                "format": format,
                "export": export,
                "transition": transition,
                "brand": brand,
                "progress": progress,
                "shorts": shorts,
                "scenes": [{"wait": 0}],
            }
        )
        self.theme = theme
        self.pace = float(pace)
        self.palette: dict[str, str] | None = script["palette"]
        self.font: str | None = script["font"]
        self.background: dict[str, Any] = script["background"]
        self._music: dict[str, Any] | None = script["music"]
        self.voice: dict[str, str] | None = script["voice"]
        self.subtitles: str = script["subtitles"]
        self.format: str = script["format"]
        self.export: list[str] = script["export"]
        self.transition: str = script["transition"]
        self.brand: dict[str, Any] | None = script.get("brand")
        self.progress: dict[str, Any] | None = script.get("progress")
        self.shorts: bool = script.get("shorts", False)
        self._scenes: list[dict[str, Any]] = []

    def music(
        self,
        source: str | None,
        volume: float | None = None,
        fade: float | None = None,
        seed: int | None = None,
    ) -> "Video":
        """Set background music: a preset (``"ambient"``) or an audio file; ``None`` = silence."""
        if source is None:
            self._music = None
            return self
        spec = {"source": source, "volume": volume, "fade": fade, "seed": seed}
        self._music = normalize_music({k: v for k, v in spec.items() if v is not None})
        return self

    # -- primitives ---------------------------------------------------------
    def _add(self, primitive_: str, ref: type[SceneRef] = SceneRef, **params: Any) -> SceneRef:
        params = {k: v for k, v in params.items() if v is not None}
        self._scenes.append(normalize_scene(len(self._scenes), {primitive_: params}))
        return ref(self, len(self._scenes) - 1)

    def title(self, text: str, subtitle: str | None = None) -> SceneRef:
        return self._add("title", text=text, subtitle=subtitle)

    def text(self, text: str, size: str = "medium") -> SceneRef:
        return self._add("text", text=text, size=size)

    def bullets(self, *items: str) -> SceneRef:
        return self._add("bullets", items=list(items))

    def equation(
        self, tex: str, highlight: Iterable[str] = (), caption: str | None = None
    ) -> EquationRef:
        return self._add(  # type: ignore[return-value]
            "equation", EquationRef, tex=tex, highlight=list(highlight), caption=caption
        )

    def plot(
        self,
        fn: str,
        range: tuple[float, float] = (-3, 3),  # noqa: A002 - mirrors the script key
        label: str | None = None,
        color: str = "primary",
    ) -> SceneRef:
        return self._add("plot", fn=fn, range=list(range), label=label, color=color)

    def shape(self, kind: str, label: str | None = None, color: str = "secondary") -> SceneRef:
        return self._add("shape", kind=kind, label=label, color=color)

    def wait(self, seconds: float = 1.0) -> SceneRef:
        return self._add("wait", seconds=seconds)

    def add(self, primitive: str, *value: Any, **params: Any) -> SceneRef:
        """Add any registered primitive; one positional value fills its primary param."""
        from .primitives import PRIMITIVES

        if primitive not in PRIMITIVES:
            raise ScriptError(
                f"unknown primitive '{primitive}'; valid primitives: {', '.join(PRIMITIVES)}"
            )
        if len(value) > 1:
            raise ScriptError(f"{primitive}() takes at most one positional value")
        primary = PRIMITIVES[primitive].primary
        if value:
            if primary is None:
                raise ScriptError(f"{primitive}() takes keyword parameters only")
            params[primary] = value[0]
        return self._add(primitive, **params)

    def __getattr__(self, name: str) -> Any:
        # Extension primitives (fx, neural, ...) become methods: v.network([3, 5, 2])
        from .primitives import PRIMITIVES

        if not name.startswith("_") and name in PRIMITIVES:
            return lambda *value, **params: self.add(name, *value, **params)
        raise AttributeError(f"'Video' object has no attribute '{name}'")

    # -- script contract ----------------------------------------------------
    def _script(self) -> dict[str, Any]:
        if not self._scenes:
            raise ScriptError("the video has no scenes yet")
        script = {
            "theme": self.theme,
            "pace": self.pace,
            "palette": self.palette,
            "font": self.font,
            "background": self.background,
            "music": self._music,
            "voice": self.voice,
            "subtitles": self.subtitles,
            "format": self.format,
            "export": list(self.export),
            "transition": self.transition,
            "scenes": list(self._scenes),
        }
        if self.brand is not None:
            script["brand"] = self.brand
        if self.progress is not None:
            script["progress"] = self.progress
        if self.shorts:
            script["shorts"] = True
        return script

    def to_dict(self) -> dict[str, Any]:
        return serialize_script(self._script())

    def to_yaml(self) -> str:
        return dump_script(self._script())

    @classmethod
    def from_script(cls, script: dict[str, Any]) -> "Video":
        """Build from an already normalized script (see :func:`normalize_script`)."""
        video = cls(theme=script["theme"], pace=script["pace"])
        video.palette = script.get("palette")
        video.font = script.get("font")
        video.background = script["background"]
        video._music = script.get("music")
        video.voice = script.get("voice")
        video.subtitles = script.get("subtitles", "srt")
        video.format = script.get("format", "landscape")
        video.export = list(script.get("export") or [])
        video.transition = script.get("transition", DEFAULT_TRANSITION)
        video.brand = script.get("brand")
        video.progress = script.get("progress")
        video.shorts = script.get("shorts", False)
        video._scenes = script["scenes"]
        return video

    @classmethod
    def from_dict(cls, data: Any, base_dir: str | Path | None = None) -> "Video":
        return cls.from_script(normalize_script(data, base_dir=base_dir))

    @classmethod
    def from_yaml(cls, path: str | Path) -> "Video":
        return cls.from_script(load_script(path))

    @classmethod
    def from_topic(cls, topic_id: str) -> "Video":
        """Start from a library topic (see ``clg library``); edits never touch the library."""
        from .library import topic_script

        return cls.from_script(topic_script(topic_id))

    # -- output -------------------------------------------------------------
    def render(self, output: str | Path = "colabgram.mp4", quality: str = "medium") -> Path:
        """Render to an mp4 file and return its path."""
        if quality not in QUALITIES:
            raise ScriptError(f"unknown quality '{quality}'; valid: {', '.join(QUALITIES)}")
        from .render import render_script  # manim is imported only when rendering

        return render_script(self._script(), output, quality)
