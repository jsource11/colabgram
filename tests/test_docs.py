"""v0.4 docs and example: docs/voice.md, README and examples/social_vertical.yaml (fast, no render)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

from colabgram.primitives import ScriptError
from colabgram.script import EXPORTS, FORMATS, SUBTITLE_MODES, load_script, normalize_script
from colabgram.voice import DEFAULT_VOICES, ENGINES, VOICE_KEYS

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs/voice.md"


def _error(data: dict) -> str:
    with pytest.raises(ScriptError) as exc:
        normalize_script(data)
    return str(exc.value)


def test_social_example_uses_every_v04_key():
    script = load_script(ROOT / "examples/social_vertical.yaml")
    assert script["format"] == "vertical"
    assert script["subtitles"] == "burn"
    assert script["export"] == ["gif", "thumbnail"]
    assert all(scene.get("say") for scene in script["scenes"])


def test_voice_doc_covers_every_key_value_and_flag():
    doc = DOC.read_text(encoding="utf-8")
    names = [
        *VOICE_KEYS, *ENGINES, *DEFAULT_VOICES.values(), *SUBTITLE_MODES, *FORMATS, *EXPORTS,
        "say", "subtitles", "format", "export", "--format", "--gif", "--thumbnail",
    ]
    for name in names:
        assert f"`{name}`" in doc, name
    assert "pip install 'colabgram[voice]'" in doc
    assert "pip install 'colabgram[omnivoice]'" in doc
    assert "`450`" in doc  # the pause_ms default
    assert "~/.cache/colabgram" in doc
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "docs/voice.md" in readme
    assert "colabgram[omnivoice]" in readme


def test_readme_version_badge_matches_pyproject():
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    version = re.search(r'^version = "([^"]+)"', pyproject, re.M).group(1)
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"badge/version-{version}-" in readme
    import colabgram

    assert colabgram.__version__ == version


def _slug(heading: str) -> str:
    return re.sub(r"[^a-z0-9 -]", "", heading.strip().lower()).replace(" ", "-")


def test_readme_local_assets_and_nav_anchors_resolve():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    links = re.findall(r'(?:src|href)="([^"#:]+)"', readme) + re.findall(r"\]\(([^)#:]+)\)", readme)
    for link in links:
        assert (ROOT / link).exists(), link
    headings = {_slug(h) for h in re.findall(r"^#+ (.+)$", readme, re.M)}
    for anchor in re.findall(r'href="#([^"]+)"', readme):
        assert anchor in headings, anchor


def test_voice_doc_scripts_validate():
    doc = DOC.read_text(encoding="utf-8")
    blocks = [b for b in re.findall(r"```yaml\n(.*?)```", doc, re.S) if "scenes:" in b]
    assert blocks
    for block in blocks:
        normalize_script(yaml.safe_load(block))


def test_voice_doc_quotes_the_real_errors():
    doc = DOC.read_text(encoding="utf-8")
    scenes = [{"title": "Hola"}]
    for message in (
        _error({"voice": "azure", "scenes": scenes}),
        _error({"voice": {"engine": "omnivoice", "voice": "mivoz"}, "scenes": scenes}),
        _error({"voice": {"engine": "omnivoice", "voice": "voces/mia.pt"}, "scenes": scenes}),
        _error({"voice": {"engine": "omnivoice", "pause_ms": 5000}, "scenes": scenes}),
        _error({"voice": {"engine": "edge", "pause_ms": 300}, "scenes": scenes}),
        _error({"subtitles": "on", "scenes": scenes}),
        _error({"format": "portrait", "scenes": scenes}),
        _error({"export": ["mp3"], "scenes": scenes}),
        _error({"scenes": [{"title": "Hola", "say": ""}]}),
    ):
        assert message in doc, message


def test_clg_is_a_short_alias_of_the_colabgram_command():
    from importlib.metadata import entry_points

    scripts = {ep.name: ep.value for ep in entry_points(group="console_scripts") if ep.value.startswith("colabgram.")}
    assert scripts == {"colabgram": "colabgram.cli:app", "clg": "colabgram.cli:app"}
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "`clg`" in readme
