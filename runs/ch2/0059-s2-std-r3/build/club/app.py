"""Puts storage, clock and mail together, and runs one piece of work at a time."""

from collections.abc import Iterator
from contextlib import contextmanager

from club import accounts, timed
from club.action import Action
from club.clock import Clock
from club.config import Settings
from club.mailbox import Mailbox
from club.store import Store

DATABASE_FILE = "club.db"


class App:
    def __init__(self, settings: Settings) -> None:
        """Open the data folder and make sure the first organiser exists.

        Raises sqlite3.Error, OSError or ClockError if that is not possible.
        """
        self.config = settings.club
        self._clock = Clock(settings.data_dir)
        self._store = Store(settings.data_dir / DATABASE_FILE)
        self._mailbox = Mailbox(settings.data_dir, self._store)
        with self.action() as action:
            accounts.ensure_first_organiser(action, settings.organiser_email)

    @contextmanager
    def action(self) -> Iterator[Action]:
        """One transaction with one reading of the clock; queued mail is sent after it.

        If the block raises, nothing is saved or sent. Raises sqlite3.Error, OSError or
        ClockError. An error while sending leaves the work saved and the mail queued.
        """
        with self._store.transaction() as tx:
            yield Action(tx, self.config, self._clock.now())
        self._mailbox.deliver()

    def run_due(self) -> None:
        """Do the timed work. Raises as ``action`` does."""
        with self.action() as action:
            timed.run_due(action)
