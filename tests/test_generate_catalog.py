"""v0.7.0 generate, T1 (S4): the contract catalog sent to the model (fast, no network)."""

from __future__ import annotations

import pytest

from colabgram.generate.catalog import (
    CORE,
    FALLBACK_TEMPLATES,
    STYLE,
    build_system_prompt,
    describe_primitive,
    describe_top_level,
    pick_primitives,
    pick_templates,
)
from colabgram.library import topic_script, topics
from colabgram.primitives import PRIMITIVES
from colabgram.script import TOP_LEVEL_KEYS

PROMPT_LIMIT = 40_000
SAMPLES = (
    "explica la derivada",
    "bubble sort",
    "la segunda ley de Newton con bloques",
)


@pytest.mark.parametrize("name", list(PRIMITIVES))
def test_every_primitive_describes_with_all_its_params(name):
    text = describe_primitive(name)
    prim = PRIMITIVES[name]
    assert text.splitlines()[0].startswith(f"{name}")
    if prim.primary:
        assert f"primary: {prim.primary}" in text.splitlines()[0]
    for param in prim.params:
        line = next(l for l in text.splitlines() if l.strip().startswith(f"- {param.name}:"))
        assert param.kind in line
        if param.required:
            assert "required" in line
        for choice in param.choices:
            assert choice in line


def test_describe_top_level_lists_every_key_and_enum_values():
    text = describe_top_level()
    for key in TOP_LEVEL_KEYS:
        assert any(l.startswith(f"- {key}:") for l in text.splitlines()), key
    for value in ("aurora", "cyber", "vertical", "dissolve", "gif", "Inter", "focus", "edge", "burn"):
        assert value in text
    assert ".onnx" not in text and ".mp3" not in text


def test_pick_templates_matches_topics_and_is_deterministic():
    assert pick_templates("explica la derivada")[0] == "derivatives"
    sorting = pick_templates("bubble sort")
    assert sorting[0] == "bubble_sort"
    assert 1 <= len(sorting) <= 3
    assert len(pick_templates("explica la derivada", k=2)) == 2
    assert pick_templates("Explica la DERIVADA") == pick_templates("explica la derivada")
    assert pick_templates("numeros binarios")[0] == "binary_numbers"
    assert pick_templates("Números BINARIOS") == pick_templates("numeros binarios")
    assert pick_templates("bubble sort") == sorting


def test_pick_templates_falls_back_when_nothing_matches():
    assert pick_templates("zzz qqq xyzzy") == list(FALLBACK_TEMPLATES)
    assert pick_templates("") == list(FALLBACK_TEMPLATES)
    assert set(FALLBACK_TEMPLATES) <= set(topics())


def test_pick_primitives_has_core_style_and_template_primitives():
    templates = pick_templates("bubble sort")
    names = pick_primitives("bubble sort", templates)
    assert names[: len(CORE)] == list(CORE)
    assert set(STYLE) <= set(names)
    used = {s["type"] for t in templates for s in topic_script(t)["scenes"]}
    assert used <= set(names)
    assert "array_bubble" in names
    assert set(names) <= set(PRIMITIVES)
    assert len(names) == len(set(names))
    assert pick_primitives("bubble sort", templates) == names


@pytest.mark.parametrize("prompt", SAMPLES)
def test_build_system_prompt_has_templates_and_stays_small(prompt):
    text = build_system_prompt(prompt)
    assert "topic:" not in text
    assert "YAML" in text
    for tid in pick_templates(prompt):
        for scene in topic_script(tid)["scenes"]:
            assert f"- {scene['type']}:" in text
    for name in pick_primitives(prompt, pick_templates(prompt)):
        assert describe_primitive(name) in text
    assert describe_top_level() in text
    assert len(text) < PROMPT_LIMIT
