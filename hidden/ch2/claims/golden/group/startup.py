"""Reads the environment and puts the parts together."""

from __future__ import annotations

import threading
from pathlib import Path

from .access import Access
from .clock import Clock
from .membership import Members
from .office import Office
from .post import Post
from .reversals import reversed_is
from .settings import Settings
from .storage import Store

BUILT_IN_CATEGORIES = ["seeds and plants", "tools", "hall hire", "refreshments", "printing",
                       "travel", "other"]
CATEGORY_FILE = Path(__file__).resolve().parent.parent / "categories.txt"


class StartupProblem(Exception):
    """Something in the environment stops the service from starting. Said in plain words."""


class Group:
    def __init__(self, environ):
        try:
            self.port = int(environ.get("PORT") or 8000)
        except ValueError:
            raise StartupProblem("PORT must be a number.")
        if not (environ.get("DATA_DIR") or "").strip():
            raise StartupProblem("DATA_DIR is not set. It is the folder where claims are kept.")
        treasurer = (environ.get("TREASURER_EMAIL") or "").strip()
        if "@" not in treasurer and not reversed_is("C7"):
            # C7: with no treasurer nobody could ever log in and approve.
            raise StartupProblem("TREASURER_EMAIL is not set. "
                                 "It is the email address of the first treasurer.")
        self.lock = threading.RLock()
        self.store = Store(Path(environ["DATA_DIR"]))
        self.clock = Clock(self.store.dir)
        self.settings = Settings(self.store)
        self.members = Members(self.store, treasurer if "@" in treasurer else None)
        self.post = Post(self.store, environ)
        self.access = Access(self.store, self.members, self.post, self.clock)
        self.office = Office(self.store, self.settings, self.members, self.post, self.clock,
                             read_categories())


def read_categories() -> list[str]:
    """S4: one category per line in `categories.txt`, so the list changes without code."""
    if reversed_is("S4"):
        return list(BUILT_IN_CATEGORIES)
    try:
        lines = [line.strip() for line in CATEGORY_FILE.read_text().splitlines()]
    except OSError:
        raise StartupProblem("categories.txt is missing. It lists the spending categories.")
    return [line for line in lines if line and not line.startswith("#")]


def open_group(environ) -> Group:
    return Group(environ)
