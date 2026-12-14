"""v0.5 topic library: templates, `clg library` and Video.from_topic (fast, no render)."""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from colabgram import Video
from colabgram.cli import app
from colabgram.library import CATEGORIES, LEVELS, get_topic, load_topic_file, topics
from colabgram.primitives import ScriptError
from colabgram.script import load_script, normalize_script, serialize_script

runner = CliRunner()
ROOT = Path(__file__).resolve().parents[1]
ANIMG = {
    url.rsplit("/", 1)[1]
    for url in (ROOT / "odd/evidence/animg-library-urls.txt").read_text().split()
}
QUADRATIC = (
    "quadratic_formula        math     high_school  Deducir la fórmula cuadrática"
)

VALID = """\
topic:
  category: math
  level: middle
  title: "Un tema"
  description: "Lo que muestra."
  source: math_middle_percentage_percentages
scenes:
  - title: "Hola"
    say: "Hola."
"""


def write(tmp_path, text, name="un_tema.yaml"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


# --- every shipped template -------------------------------------------------------


@pytest.mark.parametrize("topic_id", sorted(topics()))
def test_template_is_complete_and_round_trips(topic_id):
    topic = get_topic(topic_id)
    assert topic.id == topic_id
    assert topic.category in CATEGORIES and topic.level in LEVELS
    assert topic.title.strip() and topic.description.strip()
    assert topic.source in ANIMG
    assert topic.source.startswith(f"{topic.category}_")
    assert all(scene.get("say") for scene in topic.script["scenes"]), "every scene is narrated"
    assert normalize_script(serialize_script(topic.script)) == topic.script


def test_library_ships_quadratic_formula():
    assert get_topic("quadratic_formula").source == (
        "math_high_school_quadratic_formula_deriving_the_quadratic_formula"
    )


# --- loader errors --------------------------------------------------------------


def test_loader_reads_a_valid_template(tmp_path):
    topic = load_topic_file(write(tmp_path, VALID))
    assert (topic.id, topic.category, topic.level, topic.title) == (
        "un_tema", "math", "middle", "Un tema"
    )
    assert topic.script["scenes"][0]["say"] == "Hola."


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("topic:\n  category: math\n", "topic:\n  category: art\n",
         "un_tema.yaml: unknown category 'art'; valid: math, cs, physics"),
        ("level: middle", "level: phd",
         "un_tema.yaml: unknown level 'phd'; valid: primary, middle, high_school, university, software_engineer"),
        ('  title: "Un tema"\n', "", "un_tema.yaml: topic is missing 'title'"),
        ('  title: "Un tema"\n', '  title: "Un tema"\n  author: me\n',
         "un_tema.yaml: unknown topic key 'author'; valid: category, level, title, description, source"),
        ('description: "Lo que muestra."', 'description: "  "',
         "un_tema.yaml: topic 'description' must be a non-empty text"),
        ("  - title: \"Hola\"", "  - titel: \"Hola\"",
         "un_tema.yaml: scene 1: unknown primitive 'titel'"),
    ],
)
def test_loader_rejects_bad_templates(tmp_path, old, new, message):
    text = VALID.replace(old, new)
    assert text != VALID
    with pytest.raises(ScriptError) as exc:
        load_topic_file(write(tmp_path, text))
    assert str(exc.value).startswith(message)


def test_loader_requires_topic_block(tmp_path):
    with pytest.raises(ScriptError, match=r"^un_tema.yaml: missing 'topic' metadata$"):
        load_topic_file(write(tmp_path, "scenes:\n  - title: Hola\n"))


def test_unknown_topic_id():
    with pytest.raises(ScriptError, match=r"^unknown topic 'fourir'; list them with: clg library$"):
        get_topic("fourir")


# --- CLI ------------------------------------------------------------------------


def test_library_lists_topics():
    result = runner.invoke(app, ["library"])
    assert result.exit_code == 0
    assert QUADRATIC in result.stdout.splitlines()
    assert len(result.stdout.splitlines()) == len(topics())


def test_library_filters_by_category_and_level():
    result = runner.invoke(app, ["library", "--category", "math", "--level", "high_school"])
    assert result.exit_code == 0
    assert QUADRATIC in result.stdout.splitlines()
    assert all(" high_school " in line for line in result.stdout.splitlines())
    result = runner.invoke(app, ["library", "--level", "primary"])
    assert result.exit_code == 0
    assert QUADRATIC not in result.stdout.splitlines()


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["--category", "art"], "error: unknown category 'art'; valid: math, cs, physics\n"),
        (["--level", "phd"],
         "error: unknown level 'phd'; valid: primary, middle, high_school, university, software_engineer\n"),
    ],
)
def test_library_rejects_unknown_filters(args, message):
    result = runner.invoke(app, ["library", *args])
    assert result.exit_code == 1
    assert result.stdout == ""
    assert result.stderr == message


def test_library_new_writes_an_editable_script(tmp_path):
    path = tmp_path / "cuadratica.yaml"
    result = runner.invoke(app, ["library", "new", "quadratic_formula", str(path)])
    assert result.exit_code == 0
    assert result.stdout == f"created {path} from topic quadratic_formula\n"
    text = path.read_text(encoding="utf-8")
    assert text.startswith("# Deducir la fórmula cuadrática — colabgram library topic quadratic_formula\n")
    assert load_script(path) == get_topic("quadratic_formula").script
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 0


def test_library_new_defaults_to_topic_id_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    result = runner.invoke(app, ["library", "new", "quadratic_formula"])
    assert result.exit_code == 0
    assert result.stdout == "created quadratic_formula.yaml from topic quadratic_formula\n"
    assert (tmp_path / "quadratic_formula.yaml").exists()


def test_library_new_refuses_overwrite_and_unknown_topic(tmp_path):
    path = tmp_path / "mine.yaml"
    path.write_text("mine", encoding="utf-8")
    result = runner.invoke(app, ["library", "new", "quadratic_formula", str(path)])
    assert result.exit_code == 1
    assert result.stderr == f"error: '{path}' already exists (use --force to overwrite)\n"
    assert path.read_text(encoding="utf-8") == "mine"
    result = runner.invoke(app, ["library", "new", "quadratic_formula", str(path), "--force"])
    assert result.exit_code == 0
    other = tmp_path / "other.yaml"
    result = runner.invoke(app, ["library", "new", "fourir", str(other)])
    assert result.exit_code == 1
    assert result.stderr == "error: unknown topic 'fourir'; list them with: clg library\n"
    assert not other.exists()


# --- Python API -----------------------------------------------------------------


def test_video_from_topic():
    video = Video.from_topic("quadratic_formula")
    assert video.to_dict() == serialize_script(get_topic("quadratic_formula").script)
    video.title("Extra")  # editing the video never touches the library copy
    assert len(get_topic("quadratic_formula").script["scenes"]) == len(video.to_dict()["scenes"]) - 1


def test_existing_cli_commands_unchanged():
    result = runner.invoke(app, ["primitives"])
    assert result.exit_code == 0
    assert "params: tex*, highlight, caption" in result.stdout


# --- v0.5.1: Computer Science category and the software_engineer level ------------


def test_cs_category_and_software_engineer_level_are_known_in_order():
    assert CATEGORIES[:2] == ("math", "cs")
    assert LEVELS == ("primary", "middle", "high_school", "university", "software_engineer")


def test_loader_accepts_a_cs_software_engineer_template(tmp_path):
    folder = tmp_path / "cs"
    folder.mkdir()
    text = VALID.replace("category: math", "category: cs").replace("level: middle", "level: software_engineer")
    assert text != VALID
    topic = load_topic_file(write(folder, text))
    assert (topic.category, topic.level) == ("cs", "software_engineer")


def test_topics_filter_by_cs_and_software_engineer():
    cs = topics(category="cs")
    assert all(t.category == "cs" for t in cs.values())
    assert all(t.level == "software_engineer" for t in topics(level="software_engineer").values())
    math = topics(category="math")
    physics = topics(category="physics")
    assert list(topics()) == [*math, *cs, *physics]  # math, cs, physics, each in level order


# --- v0.5.2: Physics category ---------------------------------------------------------


def test_physics_category_follows_math_and_cs():
    assert CATEGORIES == ("math", "cs", "physics")


def test_loader_accepts_a_physics_university_template(tmp_path):
    folder = tmp_path / "physics"
    folder.mkdir()
    text = VALID.replace("category: math", "category: physics").replace("level: middle", "level: university")
    assert text != VALID
    topic = load_topic_file(write(folder, text))
    assert (topic.category, topic.level) == ("physics", "university")


def test_library_cli_filters_physics_without_error():
    result = runner.invoke(app, ["library", "-c", "physics"])
    assert result.exit_code == 0
    assert result.stderr == ""
    assert all(" physics " in line for line in result.stdout.splitlines())


@pytest.mark.parametrize("args", [["--category", "cs"], ["-c", "cs", "-l", "software_engineer"]])
def test_library_cli_filters_cs_without_error(args):
    result = runner.invoke(app, ["library", *args])
    assert result.exit_code == 0
    assert result.stderr == ""
    assert all(" cs " in line for line in result.stdout.splitlines())
