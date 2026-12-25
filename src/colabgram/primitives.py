"""Primitive registry and validation.

This module is the single contract shared by the Python API, YAML scripts, the CLI and
(future) AI generators and the canvas Studio. It does not import manim, so scripts can be
validated instantly before any rendering happens.

A normalized scene is ``{"type": <primitive>, "params": {...}}`` with defaults filled in.
The serialized (script) form is ``{<primitive>: {...explicit params...}}`` or
``{<primitive>: <value of the primary param>}``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Callable

from .safe_math import ExpressionError, compile_expression, sample_domain

COLOR_ROLES = ("primary", "secondary", "accent")
RANGE_LIMIT = 1e6
MIN_RANGE_SPAN = 1e-6


class ScriptError(ValueError):
    """A script or API call that does not match the primitive contract."""


@dataclass(frozen=True)
class Param:
    name: str
    kind: str  # str | number | bool | str_list | range | choice | expression
    required: bool = False
    default: Any = None
    choices: tuple[str, ...] = ()
    doc: str = ""
    # Extension hook: returns the normalized value or raises ValueError(<message>);
    # the message is reported as "scene N (<type>): parameter '<name>' <message>".
    check: Callable[[Any], Any] | None = field(default=None, compare=False)


@dataclass(frozen=True)
class Primitive:
    name: str
    primary: str | None
    params: tuple[Param, ...]
    doc: str
    # Cross-parameter hook: receives the normalized params, raises ValueError("<msg>")
    # reported as "scene N (<type>): <msg>".
    check: Callable[[dict[str, Any]], None] | None = field(default=None, compare=False)
    param_map: dict[str, Param] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "param_map", {p.name: p for p in self.params})


PRIMITIVES: dict[str, Primitive] = {
    p.name: p
    for p in (
        Primitive(
            "title",
            "text",
            (
                Param("text", "str", required=True, doc="Headline, shown in tracked caps."),
                Param("subtitle", "str", doc="Optional smaller line under the accent bar."),
            ),
            "Section headline pinned at the top; a new title morphs the previous one.",
        ),
        Primitive(
            "text",
            "text",
            (
                Param("text", "str", required=True),
                Param("size", "choice", default="medium", choices=("small", "medium", "large")),
            ),
            "A paragraph on a glass card.",
        ),
        Primitive(
            "bullets",
            "items",
            (Param("items", "str_list", required=True, doc="One string per point."),),
            "Points that materialize one after another.",
        ),
        Primitive(
            "equation",
            "tex",
            (
                Param("tex", "str", required=True, doc="LaTeX math, without $ delimiters."),
                Param("highlight", "str_list", default=[], doc="Substrings to spotlight."),
                Param("caption", "str", doc="Short explanation under the equation."),
            ),
            "Math on a glass card; highlighted parts get a breathing spotlight.",
        ),
        Primitive(
            "plot",
            "fn",
            (
                Param("fn", "expression", required=True, doc="Expression in x, e.g. 'sin(x)*x'."),
                Param("range", "range", default=[-3.0, 3.0], doc="[x_min, x_max]."),
                Param("label", "str", doc="LaTeX label for the curve."),
                Param("color", "choice", default="primary", choices=COLOR_ROLES),
            ),
            "Function graph traced by the light pen, then a comet runs along it.",
        ),
        Primitive(
            "shape",
            "kind",
            (
                Param(
                    "kind",
                    "choice",
                    required=True,
                    choices=("circle", "square", "triangle", "hexagon", "star"),
                ),
                Param("label", "str"),
                Param("color", "choice", default="secondary", choices=COLOR_ROLES),
            ),
            "A geometric shape traced by the light pen and filled with light.",
        ),
        Primitive(
            "wait",
            "seconds",
            (Param("seconds", "number", default=1.0),),
            "Hold the current frame (the background keeps drifting).",
        ),
    )
}


def _where(index: int, kind: str | None) -> str:
    return f"scene {index + 1}" + (f" ({kind})" if kind else "")


def _check_value(where: str, param: Param, value: Any) -> Any:
    def fail(msg: str) -> ScriptError:
        return ScriptError(f"{where}: parameter '{param.name}' {msg}")

    if param.check is not None:
        try:
            return param.check(value)
        except ValueError as exc:
            raise fail(str(exc)) from None

    if param.kind in ("str", "expression"):
        if not isinstance(value, str) or not value.strip():
            raise fail("must be a non-empty string")
        if param.kind == "expression":
            try:
                compile_expression(value)
            except ExpressionError as exc:
                raise fail(str(exc)) from None
        return value
    if param.kind == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
            raise fail("must be a number >= 0")
        return float(value)
    if param.kind == "bool":
        if not isinstance(value, bool):
            raise fail("must be true or false")
        return value
    if param.kind == "choice":
        if value not in param.choices:
            raise fail(f"must be one of: {', '.join(param.choices)}")
        return value
    if param.kind == "str_list":
        if isinstance(value, str):
            value = [value]
        if (
            not isinstance(value, (list, tuple))
            or not all(isinstance(v, str) and v.strip() for v in value)
        ):
            raise fail("must be a list of non-empty strings")
        if param.required and not value:
            raise fail("must not be empty")
        return list(value)
    if param.kind == "range":
        if (
            not isinstance(value, (list, tuple))
            or len(value) != 2
            or not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in value)
            or not value[0] < value[1]
            or max(abs(value[0]), abs(value[1])) > RANGE_LIMIT
            or value[1] - value[0] < MIN_RANGE_SPAN
        ):
            raise fail(
                f"must be [min, max] with min < max, within ±{RANGE_LIMIT:g} "
                f"and at least {MIN_RANGE_SPAN:g} apart"
            )
        return [float(value[0]), float(value[1])]
    raise AssertionError(param.kind)


SCENE_KEYS = ("say", "pace", "hold", "step_hold", "keep")  # optional keys next to a scene's primitive


def normalize_scene(index: int, raw: Any) -> dict[str, Any]:
    """Validate one serialized scene and return its normalized form.

    Besides its primitive, a scene may carry ``say`` (the voice-over spoken during it),
    ``pace`` (a multiplier of the script's pace), ``hold`` (seconds held at its end),
    ``step_hold`` (seconds paused between the steps of a step primitive) and ``keep`` (its
    stage morphs into the next scene's content).
    """
    extras: dict[str, Any] = {}
    if isinstance(raw, dict) and any(key in raw for key in SCENE_KEYS):
        raw = dict(raw)
        extras = {key: raw.pop(key) for key in SCENE_KEYS if key in raw}
    if not isinstance(raw, dict) or len(raw) != 1:
        raise ScriptError(
            f"{_where(index, None)}: must be a mapping with exactly one primitive, "
            f"e.g. '- title: Hello'; primitives: {', '.join(PRIMITIVES)}"
        )
    (kind, body), = raw.items()
    if kind not in PRIMITIVES:
        raise ScriptError(
            f"{_where(index, None)}: unknown primitive '{kind}'; "
            f"valid primitives: {', '.join(PRIMITIVES)}"
        )
    prim = PRIMITIVES[kind]
    where = _where(index, kind)
    if body is None:
        body = {}
    elif not isinstance(body, dict):
        if prim.primary is None:
            raise ScriptError(f"{where}: expects a mapping of parameters")
        body = {prim.primary: body}
    unknown = sorted(set(body) - set(prim.param_map))
    if unknown:
        raise ScriptError(
            f"{where}: unknown parameter '{unknown[0]}'; valid: {', '.join(prim.param_map)}"
        )
    params: dict[str, Any] = {}
    for param in prim.params:
        if param.name in body and body[param.name] is not None:
            params[param.name] = _check_value(where, param, body[param.name])
        elif param.required:
            raise ScriptError(f"{where}: missing required parameter '{param.name}'")
        else:
            default = param.default
            params[param.name] = list(default) if isinstance(default, list) else default
    if prim.check is not None:
        try:
            prim.check(params)
        except ValueError as exc:
            raise ScriptError(f"{where}: {exc}") from None
    if kind == "plot":
        try:
            sample_domain(params["fn"], *params["range"])
        except ExpressionError as exc:
            raise ScriptError(f"{where}: parameter 'fn' {exc}") from None
    scene = {"type": kind, "params": params}
    return with_scene_keys(where, scene, extras)


def with_scene_keys(where: str, scene: dict[str, Any], extras: dict[str, Any]) -> dict[str, Any]:
    """``scene`` plus the validated optional keys of ``extras``; defaults are left out."""
    scene = {key: value for key, value in scene.items() if key not in SCENE_KEYS}
    for key in SCENE_KEYS:  # fixed order, so serialized scenes read the same every time
        if extras.get(key) is not None:  # a YAML null means "not set", as for say before
            value = check_scene_key(where, key, extras[key])
            if value is not None:
                scene[key] = value
    if isinstance(scene.get("say"), list):
        check_say_steps(where, scene)
    return scene


def check_scene_key(where: str, key: str, value: Any) -> Any:
    """The normalized value of one optional scene key, or None for its default."""
    if key == "say":
        return check_say(where, value)
    if key == "pace":
        if not _finite_number(value) or value <= 0:
            raise ScriptError(f"{where}: 'pace' must be a number > 0 (2 = twice as slow)")
        return float(value) if value != 1 else None
    if key == "hold":
        if not _finite_number(value) or value < 0:
            raise ScriptError(f"{where}: 'hold' must be a number of seconds >= 0")
        return float(value) if value > 0 else None
    if key == "step_hold":  # kept at 0 too: 0 means "no pause", unset means the primitive's own
        if not _finite_number(value) or value < 0:
            raise ScriptError(f"{where}: 'step_hold' must be a number of seconds >= 0")
        return float(value)
    if key == "keep":
        if not isinstance(value, bool):
            raise ScriptError(f"{where}: 'keep' must be true or false")
        return True if value else None
    raise KeyError(key)


def _finite_number(value: Any) -> bool:
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value))


def check_say(where: str, say: Any) -> str | list[str]:
    """A text, or a list of texts: one phrase per step (counted in ``check_say_steps``)."""
    if isinstance(say, list):
        if not say or not all(isinstance(p, str) and p.strip() for p in say):
            raise ScriptError(f"{where}: 'say' as a list must hold one non-empty text per step")
        return [p.strip() for p in say]
    if not isinstance(say, str) or not say.strip():
        raise ScriptError(f"{where}: 'say' must be a non-empty text")
    return say.strip()


def _traversal_steps(params: dict[str, Any]) -> int:
    from .graph.spec import bfs_steps, dfs_steps, graph_nodes

    names = graph_nodes(params["nodes"], params["edges"])
    walk = bfs_steps if params["mode"] == "bfs" else dfs_steps
    return len(walk(names, params["edges"], params["start"] or names[0]))


def _dijkstra_steps(params: dict[str, Any]) -> int:
    from .graph.spec import dijkstra_steps, graph_nodes

    names = graph_nodes(params["nodes"], params["edges"])
    start = params["start"] or names[0]
    return len(dijkstra_steps(names, params["edges"], start, params["directed"])[0])


# The steps of each step primitive: one per Director.step_pause call of its handler.
STEP_COUNTS: dict[str, Callable[[dict[str, Any]], int]] = {
    "bullets": lambda p: len(p["items"]),
    "flow_steps": lambda p: len(p["steps"]) + 1,  # each step, then the end pill
    "flow_sequence": lambda p: len(p["messages"]),
    "flow_pipeline": lambda p: len(p["examples"]),
    "graph_traversal": _traversal_steps,
    "graph_dijkstra": _dijkstra_steps,
}


def check_say_steps(where: str, scene: dict[str, Any]) -> None:
    """A list ``say`` needs a step primitive with exactly one step per phrase."""
    if scene["type"] not in STEP_COUNTS:
        raise ScriptError(
            f"{where}: 'say' as a list needs a primitive with steps: {', '.join(STEP_COUNTS)}"
        )
    phrases, steps = len(scene["say"]), STEP_COUNTS[scene["type"]](scene["params"])
    if phrases != steps:
        raise ScriptError(
            f"{where}: 'say' has {phrases} phrase{'s' if phrases != 1 else ''} "
            f"but the scene has {steps} step{'s' if steps != 1 else ''}"
        )


def serialize_scene(scene: dict[str, Any]) -> dict[str, Any]:
    """Inverse of normalize_scene: drop defaults, keep the explicit contract."""
    prim = PRIMITIVES[scene["type"]]
    explicit = {
        name: value
        for name, value in scene["params"].items()
        if value is not None and value != prim.param_map[name].default
    }
    out: dict[str, Any] = {scene["type"]: explicit}
    out.update((key, scene[key]) for key in SCENE_KEYS if key in scene)
    return out


EXTENSIONS = (
    "fx", "neural", "numberline", "grid", "axes", "plane", "geometry", "tree",
    "array", "graph", "flow", "bits", "stack",
    "motion", "wave", "field", "box", "apparatus",
    # v0.6.0 effects; ``icons`` lives in ``icons_pkg`` (``icons.py`` is the line-icon set).
    "typo", "panels", "icons_pkg", "motionfx",
)


def _register_extensions() -> None:
    import importlib

    for package in EXTENSIONS:
        spec = importlib.import_module(f"{__package__}.{package}.spec")
        _register(spec.PRIMITIVES)


def _register(prims: Any) -> None:
    for prim in prims:
        if prim.name in PRIMITIVES:
            raise ValueError(f"duplicate primitive '{prim.name}'")
        PRIMITIVES[prim.name] = prim


_register_extensions()
