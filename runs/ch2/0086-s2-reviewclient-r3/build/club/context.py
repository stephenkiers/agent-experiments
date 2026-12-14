"""What one unit of work needs: an open transaction, the time and the settings."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from typing import Iterator

from .clock import Clock
from .config import Config, ConfigFile
from .db import Database
from .mail import Mailer
from .store import Store


@dataclass(frozen=True)
class Work:
    """One open transaction with the time and settings that apply to it."""

    store: Store
    now: int
    config: Config


@dataclass(frozen=True)
class App:
    """The long-lived parts of a running server."""

    db: Database
    clock: Clock
    config_file: ConfigFile
    mailer: Mailer

    @contextmanager
    def work(self) -> Iterator[Work]:
        """One transaction, committed if the block succeeds. Do not nest.

        Raises ClockError, ConfigError or sqlite3.Error.
        """
        with self.db.transaction() as store:
            yield Work(store, self.clock.now(), self.config_file.load())
