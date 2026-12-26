"""T4.0: the four v0.6.0 effect packages are registered and start empty (S2)."""

from __future__ import annotations

import importlib
import sys

from colabgram.primitives import EXTENSIONS, PRIMITIVES

# ``icons`` lives in ``icons_pkg``: ``colabgram/icons.py`` is the line-icon module.
NEW_PACKAGES = ("typo", "panels", "icons_pkg", "motionfx")


def test_new_packages_are_registered_last_in_order():
    # v0.8.2 appends ``three_d`` after them; the four stay together, in order.
    assert EXTENSIONS[-5:-1] == NEW_PACKAGES
    assert EXTENSIONS[-1] == "three_d"


def test_new_packages_declare_their_planned_primitives():
    planned = {
        "typo": ("headline", "section", "typewriter"),
        "panels": ("cardlist", "numbered", "chips", "cta"),
        "icons_pkg": ("hero", "tiles", "bignum", "stamp", "highlight"),
        "motionfx": ("waveform", "orbit"),
    }
    for package in NEW_PACKAGES:
        spec = importlib.import_module(f"colabgram.{package}.spec")
        assert tuple(p.name for p in spec.PRIMITIVES) == planned[package]


def test_new_handler_modules_load_without_handlers():
    from colabgram.handlers import HANDLERS, load_extensions

    load_extensions()
    for package in NEW_PACKAGES:
        assert f"colabgram.{package}.handlers" in sys.modules
    assert set(HANDLERS) <= set(PRIMITIVES)


def test_icon_module_is_not_shadowed_by_a_package():
    icons = importlib.import_module("colabgram.icons")
    assert icons.ICONS[0] == "cpu"
