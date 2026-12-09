"""Command line: ``colabgram render guion.yaml``."""

from __future__ import annotations

from pathlib import Path

import typer

from .primitives import PRIMITIVES, ScriptError
from .script import load_script
from .themes import THEMES
from .video import QUALITIES, Video

app = typer.Typer(
    add_completion=False,
    no_args_is_help=True,
    help="colabgram: themed animated videos from simple scripts.",
)

TEMPLATE = """\
# colabgram script — render with: colabgram render {name}
theme: aurora        # aurora | synth | ink
pace: 1.0            # 2.0 = twice as slow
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
) -> None:
    """Validate and render a script to mp4."""
    try:
        video = Video.from_yaml(script)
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
def primitives() -> None:
    """List the scene primitives and their parameters."""
    for prim in PRIMITIVES.values():
        params = ", ".join(
            f"{p.name}{'*' if p.required else ''}" for p in prim.params
        )
        typer.echo(f"{prim.name:<9} {prim.doc}\n{'':<9} params: {params}")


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
