"""The parts the club can swap for its own by naming a module in the server's environment."""

from __future__ import annotations

import importlib
from typing import Callable

from .settings import StartupProblem


def load_part(module_name: str, function: str, label: str) -> Callable:
    try:
        module = importlib.import_module(module_name)
    except Exception:
        raise StartupProblem(f"The {label} module {module_name} could not be loaded.")
    found = getattr(module, function, None)
    if not callable(found):
        raise StartupProblem(f"The {label} module {module_name} has no {function} function.")
    return found
