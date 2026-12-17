"""Rules the club may swap for its own: a module named in the environment, with one function."""

from __future__ import annotations

import importlib
from typing import Callable

from .settings import StartupProblem


def choose_rule(module_name: str | None, function: str, built_in: Callable, what: str) -> Callable:
    """The built-in rule, or `function` from the named module."""
    if not module_name:
        return built_in
    try:
        module = importlib.import_module(module_name)
    except Exception:
        raise StartupProblem(f"The {what} module {module_name} could not be loaded.")
    chosen = getattr(module, function, None)
    if not callable(chosen):
        raise StartupProblem(f"The {what} module {module_name} has no {function} function.")
    return chosen
