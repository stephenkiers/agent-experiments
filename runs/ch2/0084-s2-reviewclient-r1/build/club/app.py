"""Ties the clock, settings and database together."""

from __future__ import annotations

import contextlib
import datetime as dt
import os
import sqlite3
import threading
from collections.abc import Iterator

from . import db, times
from .config import Config, Settings
from .errors import StartupError
from .models import Action, Member
from .store import Store


class Unit:
    """One piece of work: a transaction, with a single view of the time and settings."""

    def __init__(self, store: Store, now: dt.datetime, settings: Settings,
                 request_id: str) -> None:
        self.store = store
        self.now = now
        self.settings = settings
        self.request_id = request_id

    def now_iso(self) -> str:
        """The current time as it is stored."""
        return times.iso(self.now)

    def iso_from_now(self, *, days: int = 0, hours: int = 0) -> str:
        """Stored form of a time this far from now; negative values look back."""
        return times.iso(self.now + dt.timedelta(days=days, hours=hours))

    def log(self, actor: Member | None, action: Action, member_id: int | None = None,
            trip_id: int | None = None, details: dict[str, object] | None = None) -> None:
        """Add to the history organisers read at GET /log. `actor` None means the service.

        `details` must be JSON-serialisable. Raises sqlite3.Error.
        """
        self.store.add_log(self.now_iso(), actor.id if actor else None, action,
                           member_id, trip_id, details or {})


class App:
    def __init__(self, data_dir: str, organiser_email: str) -> None:
        """Prepare the data folder, check the settings and open the database.

        The arguments must already be validated. Raises ConfigError for a bad
        config.json, and StartupError if the folder or database cannot be used.
        """
        try:
            os.makedirs(data_dir, exist_ok=True)
            self.clock = times.Clock(data_dir)
            self.config = Config(data_dir, organiser_email)
            self.config.write_defaults_if_missing()
            self.config.load()  # a bad file must stop us here
            self._conn = db.connect(os.path.join(data_dir, "club.db"))
        except OSError as error:
            raise StartupError(f"cannot use DATA_DIR: {error.strerror}") from None
        except sqlite3.Error as error:
            raise StartupError(f"cannot open the database in DATA_DIR: {error}") from None
        self._lock = threading.RLock()

    @contextlib.contextmanager
    def transaction(self) -> Iterator[Store]:
        """Commits if the block succeeds, rolls everything back if it raises."""
        with self._lock, self._conn:
            yield Store(self._conn)

    @contextlib.contextmanager
    def unit(self, request_id: str = "timer") -> Iterator[Unit]:
        """A transaction with the time and settings.

        Raises ConfigError or ClockError, before anything is done, if either is unusable.
        """
        with self.transaction() as store:
            yield Unit(store, self.clock.now(), self.config.load(), request_id)

    def close(self) -> None:
        """Close the database, after any work in progress."""
        with self._lock:
            self._conn.close()
