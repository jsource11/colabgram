"""T4.0: the four v0.6.0 effect packages are registered and start empty (S2)."""

from __future__ import annotations

import importlib
import sys

from colabgram.primitives import EXTENSIONS, PRIMITIVES

# ``icons`` lives in ``icons_pkg``: ``colabgram/icons.py`` is the line-icon module.
NEW_PACKAGES = ("typo", "panels", "icons_pkg", "motionfx")


def test_new_packages_are_registered_last_in_order():
    assert EXTENSIONS[-4:] == NEW_PACKAGES


def test_new_packages_declare_no_primitives_yet():
    for package in NEW_PACKAGES:
        spec = importlib.import_module(f"colabgram.{package}.spec")
        assert spec.PRIMITIVES == ()


def test_new_handler_modules_load_without_handlers():
    from colabgram.handlers import HANDLERS, load_extensions

    load_extensions()
    for package in NEW_PACKAGES:
        assert f"colabgram.{package}.handlers" in sys.modules
    assert set(HANDLERS) <= set(PRIMITIVES)


def test_icon_module_is_not_shadowed_by_a_package():
    icons = importlib.import_module("colabgram.icons")
    assert icons.ICONS[0] == "cpu"
