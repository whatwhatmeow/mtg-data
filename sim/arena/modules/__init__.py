"""Deck modules: hand-written cards the Oracle-text parser can't read.

Each module registers hooks into engine.HOOKS by card name (see engine.py's docstring).
Every .py file here is imported by load_all(), so a card's hooks work in any deck that runs it.
"""
import importlib, os, pkgutil


def load_all():
    here = os.path.dirname(__file__)
    for m in pkgutil.iter_modules([here]):
        importlib.import_module(f"modules.{m.name}")
