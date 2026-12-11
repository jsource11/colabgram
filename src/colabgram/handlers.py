"""Render-handler registry for extension primitives.

Extension packages (``colabgram.fx``, ``colabgram.neural``) declare their primitive
*specs* in a manim-free ``spec.py`` and their render code in ``handlers.py``::

    from colabgram.handlers import handler

    @handler("network")
    def network(director, layers, ...):  # director: colabgram.director.Director
        ...
"""

from __future__ import annotations

from typing import Any, Callable

HANDLERS: dict[str, Callable[..., Any]] = {}


def handler(name: str) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    def register(fn: Callable[..., Any]) -> Callable[..., Any]:
        if name in HANDLERS:
            raise ValueError(f"duplicate handler for primitive '{name}'")
        HANDLERS[name] = fn
        return fn

    return register


def load_extensions() -> None:
    """Import extension handler modules so they register themselves."""
    import importlib

    from .primitives import EXTENSIONS

    for package in EXTENSIONS:
        importlib.import_module(f"{__package__}.{package}.handlers")
