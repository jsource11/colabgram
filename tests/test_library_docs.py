"""v0.5.x library docs: docs/library.md, README section and version (fast, no render)."""

from __future__ import annotations

import re
from pathlib import Path

from colabgram.library import CATEGORIES, LEVELS, META_KEYS, topics

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs/library.md"


def test_library_doc_lists_every_shipped_topic_with_level_and_title():
    doc = DOC.read_text(encoding="utf-8")
    for tid, topic in topics().items():
        row = f"| `{tid}` | `{topic.level}` | {topic.title} |"
        assert row in doc, row


def test_library_doc_covers_commands_template_keys_and_choices():
    doc = DOC.read_text(encoding="utf-8")
    for name in (*META_KEYS, *LEVELS, *CATEGORIES, "topic:", "--category", "--level", "--force"):
        assert f"`{name}`" in doc, name
    for usage in ("clg library", "clg library new", "Video.from_topic("):
        assert usage in doc, usage


def test_library_doc_links_every_engine_doc():
    doc = DOC.read_text(encoding="utf-8")
    engines = sorted((ROOT / "docs/engines").glob("*.md"))
    assert engines
    for page in engines:
        assert f"](engines/{page.name})" in doc, page.name
    for link in re.findall(r"\]\(([^)#:]+)\)", doc):
        assert (DOC.parent / link).exists(), link


def test_library_doc_roadmap_names_the_next_categories():
    doc = DOC.read_text(encoding="utf-8")
    for release in ("0.5.1", "0.5.2", "0.5.3"):
        assert release in doc, release


def test_readme_links_library_doc_and_mentions_the_command():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "docs/library.md" in readme
    assert "clg library" in readme
    for release in ("0.5.0", "0.5.1", "0.5.2", "0.5.3"):
        assert f"**{release}**" in readme, release
    assert readme.count("*(this release)*") == 1
    line = next(l for l in readme.splitlines() if "*(this release)*" in l)
    assert "**0.8.0**" in line


def test_readme_roadmap_order_puts_0_5_3_last():
    """v0.6.0 L4-L5: 0.6 -> 0.7 generate -> 0.8 motion -> 1.0 Studio -> 0.5.3."""
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    roadmap = readme.split("## Roadmap", 1)[1].split("\n## ", 1)[0]
    order = [roadmap.index(f"**{r}**") for r in ("0.6", "0.7", "0.8", "1.0", "0.5.3")]
    assert order == sorted(order)


def test_version_is_0_8_0():
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert re.search(r'^version = "0\.8\.0"$', pyproject, re.M)
    import colabgram

    assert colabgram.__version__ == "0.8.0"
