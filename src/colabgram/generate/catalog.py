"""The contract catalog sent to the model: primitives, top-level keys and example templates.

Like ``primitives.py`` it does not import manim. The system prompt stays small (S4): core and
style primitives, the primitives of the 2-3 library templates closest to the prompt, and those
templates as examples.
"""

from __future__ import annotations

import json
import re
import unicodedata

from ..audio import PRESETS
from ..fonts import FONTS
from ..library import get_topic, topic_text, topics
from ..primitives import PRIMITIVES
from ..script import (
    BRAND_KEYS,
    BRAND_SIZES,
    EXPORTS,
    FORMATS,
    PROGRESS_KEYS,
    SUBTITLE_MODES,
    TOP_LEVEL_KEYS,
    TRANSITIONS,
)
from ..themes import BACKGROUNDS, DEFAULT_THEME, PALETTE_ROLES, THEMES
from ..voice import ENGINES, SPEED_RANGE

CORE = ("title", "text", "bullets", "equation", "plot", "shape", "wait")
STYLE = (
    "headline", "section", "typewriter", "cardlist", "numbered", "chips", "cta", "hero",
    "tiles", "bignum", "stamp", "highlight", "waveform", "orbit",
)
# One example per category when the prompt matches no topic.
FALLBACK_TEMPLATES = ("derivatives", "bubble_sort", "newtons_second_law")
STOPWORDS = frozenset(
    """
    el la lo los las un una uno unos unas de del al y o u en con por para que como sobre
    se su sus es son mas muy sin entre este esta esto ese esa cual cuando donde
    explica explicar explicame haz hacer crea crear video videos tema corto breve
    the an and or of to in on for with about how what why is are this that
    explain make create short
    """.split()
)


def describe_primitive(name: str) -> str:
    """One header line plus one line per parameter."""
    prim = PRIMITIVES[name]
    head = name + (f" (primary: {prim.primary})" if prim.primary else "") + f": {prim.doc}"
    lines = [head]
    for p in prim.params:
        parts = [p.kind]
        if p.required:
            parts.append("required")
        elif p.default is not None:
            parts.append("default " + json.dumps(p.default, ensure_ascii=False, default=str))
        if p.choices:
            parts.append("one of " + "|".join(p.choices))
        line = f"  - {p.name}: " + ", ".join(parts)
        lines.append(line + (f" — {p.doc}" if p.doc else ""))
    return "\n".join(lines)


def describe_top_level() -> str:
    """Every top-level key with its valid values; music and voice offer no file paths."""
    low, high = SPEED_RANGE
    keys = {
        "theme": f"one of {', '.join(THEMES)} (default {DEFAULT_THEME})",
        "pace": "number > 0, default 1 (2 = twice as slow)",
        "palette": f"optional mapping role -> hex color; roles: {', '.join(PALETTE_ROLES)}",
        "font": f"optional, one of {', '.join(FONTS)}",
        "background": f"style name, one of {', '.join(BACKGROUNDS)}; "
        "or {style, grain: 0-1, vignette: 0-1}",
        "music": f"optional preset name only, one of {', '.join(sorted(PRESETS))}",
        "voice": f"optional engine name only, one of {', '.join(ENGINES)}; "
        f"or {{engine, speed: {low:g}-{high:g}}} (no file paths)",
        "subtitles": f"one of {', '.join(SUBTITLE_MODES)} (default srt)",
        "format": f"one of {', '.join(FORMATS)} (default landscape)",
        "export": f"optional list of {', '.join(EXPORTS)}",
        "transition": f"one of {', '.join(TRANSITIONS)} (default dissolve)",
        "brand": f"optional text, or mapping with {', '.join(BRAND_KEYS)}; "
        f"size one of {', '.join(BRAND_SIZES)}",
        "progress": f"optional true, or mapping with {', '.join(PROGRESS_KEYS)} (hex colors)",
        "shorts": "optional true/false; true needs format: vertical",
        "scenes": "required non-empty list; each item is '- <primitive>: {params}' or "
        "'- <primitive>: <primary value>', plus optional 'say: <narration>' (or a list with "
        "one phrase per step in bullets, flow_steps, flow_sequence, flow_pipeline, "
        "graph_traversal and graph_dijkstra; the count must match), "
        "'pace: <multiplier, 2 = twice as slow>', 'hold: <seconds still at the end>', "
        "'step_hold: <seconds paused between steps, 0 = none>' and "
        "'keep: true' (morphs into the next scene; only between equation, shape, plot and text)",
    }
    return "\n".join(f"- {key}: {keys[key]}" for key in TOP_LEVEL_KEYS)


def _words(text: str) -> set[str]:
    plain = unicodedata.normalize("NFKD", text.lower())
    plain = "".join(c for c in plain if not unicodedata.combining(c))
    out = set()
    for word in re.findall(r"[a-z0-9]+", plain):
        if len(word) < 3 or word in STOPWORDS:
            continue
        out.add(word[:-1] if len(word) > 4 and word.endswith("s") else word)
    return out


def pick_templates(prompt: str, k: int = 3) -> list[str]:
    """Topic ids whose id/title (weight 2) or description (weight 1) share words with the prompt."""
    wanted = _words(prompt)
    scored = []
    for order, (tid, topic) in enumerate(topics().items()):
        score = 2 * len(wanted & _words(f"{tid.replace('_', ' ')} {topic.title}"))
        score += len(wanted & _words(topic.description))
        if score:
            scored.append((-score, order, tid))
    picked = [tid for _, _, tid in sorted(scored)[:k]]
    return picked or list(FALLBACK_TEMPLATES)


def pick_primitives(prompt: str, templates: list[str]) -> list[str]:
    """Core + style primitives, then every primitive the templates use; unique, stable order."""
    names = [*CORE, *STYLE]
    for tid in templates:
        names += [scene["type"] for scene in get_topic(tid).script["scenes"]]
    return [n for n in dict.fromkeys(names) if n in PRIMITIVES]


def build_system_prompt(prompt: str) -> str:
    templates = pick_templates(prompt)
    primitives = pick_primitives(prompt, templates)
    return "\n\n".join(
        [
            "You write colabgram video scripts. Answer with one YAML document only "
            "(no prose). Use only the top-level keys and primitives listed below, exactly "
            "one primitive per scene, and only their listed parameters. Write on-screen "
            "text and the 'say' narration in the language of the user's request. Never "
            "use file paths for music or voice.",
            "## Top-level keys\n" + describe_top_level(),
            "## Primitives\n" + "\n".join(describe_primitive(n) for n in primitives),
            "## Example scripts\n" + "\n".join(topic_text(t) for t in templates),
        ]
    )
