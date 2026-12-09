"""Command line: ``colabgram render guion.yaml``."""

from __future__ import annotations

from pathlib import Path

import typer

from .audio import PRESETS, synthesize, write_wav
from .fonts import FONTS
from .primitives import PRIMITIVES, ScriptError
from .script import FORMATS, load_script, normalize_script, read_script_data
from .themes import BACKGROUNDS, THEMES
from .video import QUALITIES, Video

app = typer.Typer(
    add_completion=False,
    no_args_is_help=True,
    help="colabgram: themed animated videos from simple scripts.",
)

TEMPLATE = """\
# colabgram script — render with: colabgram render {name}
theme: aurora        # aurora | synth | ink | neon | cyber | candy
# background: aurora # optional: constellation | gradient | aurora | grid | plain
# font: Inter        # optional: Inter | Montserrat | Space Grotesk | JetBrains Mono | Poppins | Bebas Neue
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
        if isinstance(data, dict) and flags and isinstance(data.get("export") or [], list):
            data = {**data, "export": [*(data.get("export") or []), *flags]}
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


if __name__ == "__main__":
    app()
