"""Command line: ``colabgram render guion.yaml``."""

from __future__ import annotations

from pathlib import Path

import typer

from .audio import PRESETS, synthesize, write_wav
from .fonts import FONTS
from .primitives import PRIMITIVES, ScriptError
from .script import FORMATS, keep_warnings, load_script, normalize_script, read_script_data
from .themes import BACKGROUNDS, THEMES
from .video import QUALITIES, Video

app = typer.Typer(
    add_completion=False,
    no_args_is_help=True,
    help="colabgram: themed animated videos from simple scripts.",
)

TEMPLATE = """\
# colabgram script — render with: colabgram render {name}
theme: aurora        # aurora | synth | ink | neon | cyber | candy | fruit
# background: aurora # optional: constellation | gradient | aurora | grid | plain | terminal
# font: Inter        # optional: Inter | Montserrat | Space Grotesk | JetBrains Mono | Poppins | Bebas Neue
# brand: tu-marca    # optional header/footer: a text (top left) or {{ top_left: tu-marca, bottom_right: tu-web.dev }}; also top_right (boxed), bottom_left, size: compact | normal
# progress: true     # optional thin bar on the top edge that fills with the video; or {{ color_from: "#8b7cf6", color_to: "#67d4e8" }}
# shorts: true       # optional, needs format: vertical: bigger text, narrower side margins, title lower (short look)
pace: 1.0            # 2.0 = twice as slow
music: ambient       # ambient | curious | uplifting | focus | your licensed file.mp3; remove for silence
scenes:
  - title: {{ text: "My first colabgram", subtitle: "Simple commands, signature motion" }}
  - text: "Every scene is one line. The layout is automatic."
  - bullets: ["Materialize", "Light pen", "Glass cards"]
  - equation: {{ tex: "E = mc^2", highlight: ["c^2"], caption: "Energy and mass" }}
  - plot: {{ fn: "sin(x) * x", range: [-6, 6], label: "x \\\\sin x" }}
  - shape: {{ kind: hexagon, label: "Done" }}
"""


def _fail(message: str) -> None:
    typer.secho(f"error: {message}", fg=typer.colors.RED, err=True)
    raise typer.Exit(code=1)


@app.command()
def render(
    script: Path = typer.Argument(..., help="YAML script to render."),
    output: Path = typer.Option(None, "--output", "-o", help="Output .mp4 (default: <script>.mp4)."),
    quality: str = typer.Option("medium", "--quality", "-q", help=f"One of: {', '.join(QUALITIES)}."),
    music: str = typer.Option(
        None, "--music", help="Override the script's music: a preset or an audio file."
    ),
    no_music: bool = typer.Option(False, "--no-music", help="Render without music."),
    format_: str = typer.Option(
        None, "--format", help=f"Override the script's format: {', '.join(FORMATS)}."
    ),
    gif: bool = typer.Option(False, "--gif", help="Also write <video>.gif (adds to 'export')."),
    thumbnail: bool = typer.Option(
        False, "--thumbnail", help="Also write <video>.png (adds to 'export')."
    ),
) -> None:
    """Validate and render a script to mp4."""
    if music is not None and no_music:
        _fail("use either --music or --no-music, not both")
    try:
        data = read_script_data(script)
        if isinstance(data, dict) and (no_music or music is not None):
            data = {k: v for k, v in data.items() if k != "music"}
            if music is not None:
                # an override file is relative to where the command runs
                is_file = music not in PRESETS and Path(music).suffix
                data["music"] = str(Path(music).expanduser().resolve()) if is_file else music
        if isinstance(data, dict) and format_ is not None:
            data = {**data, "format": format_}
        flags = [name for name, on in (("gif", gif), ("thumbnail", thumbnail)) if on]
        if isinstance(data, dict) and flags and isinstance(data.get("export", []), list):
            data = {**data, "export": [*data.get("export", []), *flags]}
        video = Video.from_script(normalize_script(data, base_dir=script.parent.resolve()))
        target = video.render(output or script.with_suffix(".mp4"), quality=quality)
    except ScriptError as exc:
        _fail(str(exc))
    typer.echo(f"rendered {target}")


@app.command()
def check(script: Path = typer.Argument(..., help="YAML script to validate.")) -> None:
    """Validate a script without rendering."""
    try:
        data = load_script(script)
    except ScriptError as exc:
        _fail(str(exc))
    for message in keep_warnings(data):  # advice only: the script still renders
        typer.secho(f"warning: {message}", fg=typer.colors.YELLOW, err=True)
    typer.echo(f"ok: {len(data['scenes'])} scenes, theme {data['theme']}")


@app.command()
def themes() -> None:
    """List built-in themes."""
    for theme in THEMES.values():
        typer.echo(f"{theme.name:<8} {theme.description}")


@app.command()
def backgrounds() -> None:
    """List the background styles."""
    for name, description in BACKGROUNDS.items():
        typer.echo(f"{name:<14} {description}")


@app.command()
def fonts() -> None:
    """List the bundled fonts (SIL Open Font License)."""
    for font in FONTS.values():
        typer.echo(f"{font.name:<15} {font.description} (OFL)")


@app.command()
def primitives() -> None:
    """List the scene primitives and their parameters."""
    for prim in PRIMITIVES.values():
        params = ", ".join(
            f"{p.name}{'*' if p.required else ''}" for p in prim.params
        )
        typer.echo(f"{prim.name:<9} {prim.doc}\n{'':<9} params: {params}")


@app.command("music")
def music_preview(
    preset: str = typer.Argument(
        ..., help=f"Preset to synthesize: {', '.join(sorted(PRESETS))}."
    ),
    output: Path = typer.Option(None, "--output", "-o", help="Output .wav (default: <preset>.wav)."),
    seconds: float = typer.Option(30.0, "--seconds", "-s", help="Length in seconds."),
    seed: int = typer.Option(0, "--seed", min=0, help="Variation seed (same seed = same music)."),
    fade: float = typer.Option(2.0, "--fade", min=0, help="Fade in/out seconds."),
) -> None:
    """Preview the original music synthesizer as a WAV file."""
    target = output or Path(f"{preset}.wav")
    try:
        samples = synthesize(preset, seconds, seed=seed, fade=fade)
    except ScriptError as exc:
        _fail(str(exc))
    write_wav(target, samples)
    typer.echo(f"wrote {target} ({seconds:g} s, preset {preset}, seed {seed})")


library_app = typer.Typer(
    help="Topic library: ready-made narrated scripts (list them, copy one to edit).",
)
app.add_typer(library_app, name="library")


@library_app.callback(invoke_without_command=True)
def library(
    ctx: typer.Context,
    category: str = typer.Option(None, "--category", "-c", help="Only this category."),
    level: str = typer.Option(
        None, "--level", "-l", help="Only this level: primary, middle, high_school, university, software_engineer."
    ),
) -> None:
    """List the library topics (id, category, level, title)."""
    if ctx.invoked_subcommand is not None:
        return
    from .library import topics

    try:
        found = topics(category=category, level=level)
    except ScriptError as exc:
        _fail(str(exc))
    for topic in found.values():
        typer.echo(f"{topic.id:<24} {topic.category:<8} {topic.level:<12} {topic.title}")


@library_app.command("new")
def library_new(
    topic_id: str = typer.Argument(..., help="Topic id from 'clg library'."),
    script: Path = typer.Argument(None, help="File to create (default: <topic id>.yaml)."),
    force: bool = typer.Option(False, "--force", help="Overwrite an existing file."),
) -> None:
    """Copy a topic to an editable script."""
    from .library import topic_text

    target = script or Path(f"{topic_id}.yaml")
    try:
        text = topic_text(topic_id)
    except ScriptError as exc:
        _fail(str(exc))
    if target.exists() and not force:
        _fail(f"'{target}' already exists (use --force to overwrite)")
    target.write_text(text, encoding="utf-8")
    typer.echo(f"created {target} from topic {topic_id}")


@app.command()
def new(
    script: Path = typer.Argument(Path("guion.yaml"), help="File to create."),
    force: bool = typer.Option(False, "--force", help="Overwrite an existing file."),
) -> None:
    """Create a starter script."""
    if script.exists() and not force:
        _fail(f"'{script}' already exists (use --force to overwrite)")
    script.write_text(TEMPLATE.format(name=script.name), encoding="utf-8")
    typer.echo(f"created {script}")


@app.command()
def generate(
    prompt: str = typer.Argument(..., help="What the video is about, in any language."),
    output: Path = typer.Option(Path("guion.yaml"), "--output", "-o", help="File to create."),
    force: bool = typer.Option(False, "--force", help="Overwrite an existing file."),
    provider: str = typer.Option(
        "anthropic", "--provider", help="LLM provider: anthropic, openai or ollama."
    ),
    model: str = typer.Option(None, "--model", help="Model name (default: the provider's)."),
    theme: str = typer.Option(None, "--theme", help="Theme for the script (see 'themes')."),
    format_: str = typer.Option(None, "--format", help=f"One of: {', '.join(FORMATS)}."),
) -> None:
    """Write a validated script from a prompt with an LLM (see docs/generate.md)."""
    from .generate.loop import GenerateError, generate as generate_script

    if output.exists() and not force:
        _fail(f"'{output}' already exists (use --force to overwrite)")
    if output.parent.exists() and not output.parent.is_dir():
        _fail(f"'{output.parent}' is not a directory")
    if not output.parent.is_dir():
        _fail(f"directory '{output.parent}' does not exist")
    try:
        text, script, calls = generate_script(
            prompt, provider, model=model, theme=theme, fmt=format_,
            base_dir=output.parent.resolve(),
        )
    except GenerateError as exc:
        _fail(str(exc))
    output.write_text(text, encoding="utf-8")
    typer.echo(
        f"ok: wrote {output} ({len(script['scenes'])} scenes, theme {script['theme']}) "
        f"after {calls} attempt(s)"
    )
    typer.echo(f"render with: clg render {output}")


if __name__ == "__main__":
    app()
