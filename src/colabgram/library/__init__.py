"""Topic library: ready-made, narrated scripts (one YAML template per topic).

A template is an ordinary colabgram script plus a ``topic`` metadata block::

    topic:
      category: math
      level: high_school
      title: "Deducir la fórmula cuadrática"
      description: "Completar el cuadrado paso a paso."
      source: math_high_school_quadratic_formula_deriving_the_quadratic_formula
    theme: aurora
    scenes: [...]

Templates live in ``library/<category>/<id>.yaml``; the file name is the topic id.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from ..primitives import ScriptError
from ..script import dump_script, normalize_script, read_script_data

CATEGORIES = ("math", "cs", "physics")
LEVELS = ("primary", "middle", "high_school", "university", "software_engineer")
META_KEYS = ("category", "level", "title", "description", "source")
LIBRARY_DIR = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Topic:
    id: str
    category: str
    level: str
    title: str
    description: str
    source: str  # slug of the reference topic the template is based on
    script: dict[str, Any]  # normalized script


def check_choice(kind: str, value: Any, valid: tuple[str, ...]) -> str:
    if value not in valid:
        raise ScriptError(f"unknown {kind} '{value}'; valid: {', '.join(valid)}")
    return value


def load_topic_file(path: str | Path) -> Topic:
    """Read and validate one template; errors name the file."""
    path = Path(path)
    try:
        data = read_script_data(path)
        if not isinstance(data, dict) or "topic" not in data:
            raise ScriptError("missing 'topic' metadata")
        meta = data["topic"]
        if not isinstance(meta, dict):
            raise ScriptError("'topic' must be a mapping")
        for key in meta:
            if key not in META_KEYS:
                raise ScriptError(f"unknown topic key '{key}'; valid: {', '.join(META_KEYS)}")
        for key in META_KEYS:
            if key not in meta:
                raise ScriptError(f"topic is missing '{key}'")
            if not isinstance(meta[key], str) or not meta[key].strip():
                raise ScriptError(f"topic '{key}' must be a non-empty text")
        check_choice("category", meta["category"], CATEGORIES)
        check_choice("level", meta["level"], LEVELS)
        script = normalize_script(
            {k: v for k, v in data.items() if k != "topic"}, base_dir=path.parent
        )
    except ScriptError as exc:
        raise ScriptError(f"{path.name}: {exc}") from None
    return Topic(
        id=path.stem,
        category=meta["category"],
        level=meta["level"],
        title=meta["title"].strip(),
        description=meta["description"].strip(),
        source=meta["source"].strip(),
        script=script,
    )


@lru_cache(maxsize=1)
def _load_all() -> dict[str, Topic]:
    found: dict[str, Topic] = {}
    for path in sorted(LIBRARY_DIR.glob("*/*.yaml")):
        topic = load_topic_file(path)
        if topic.category != path.parent.name:
            raise ScriptError(f"{path.name}: category '{topic.category}' but stored under '{path.parent.name}'")
        found[topic.id] = topic
    order = {level: i for i, level in enumerate(LEVELS)}
    return dict(
        sorted(found.items(), key=lambda kv: (CATEGORIES.index(kv[1].category), order[kv[1].level], kv[0]))
    )


def topics(category: str | None = None, level: str | None = None) -> dict[str, Topic]:
    """Shipped topics by id, ordered by category, level and id; optional filters."""
    if category is not None:
        check_choice("category", category, CATEGORIES)
    if level is not None:
        check_choice("level", level, LEVELS)
    return {
        tid: topic
        for tid, topic in _load_all().items()
        if category in (None, topic.category) and level in (None, topic.level)
    }


def get_topic(topic_id: str) -> Topic:
    topic = _load_all().get(topic_id)
    if topic is None:
        raise ScriptError(f"unknown topic '{topic_id}'; list them with: clg library")
    return topic


def topic_script(topic_id: str) -> dict[str, Any]:
    """A private copy of the topic's normalized script, safe to edit."""
    return copy.deepcopy(get_topic(topic_id).script)


def topic_text(topic_id: str) -> str:
    """The topic as an editable YAML script (without the metadata block)."""
    topic = get_topic(topic_id)
    return (
        f"# {topic.title} — colabgram library topic {topic.id}\n"
        f"# {topic.description}\n"
        f"# render with: clg render <this file>\n"
        + dump_script(topic.script)
    )
