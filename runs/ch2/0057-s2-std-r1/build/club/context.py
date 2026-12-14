"""What every use case needs."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime

from club.clock import Clock
from club.config import Config
from club.mail import Writer
from club.outbox import Outbox
from club.store import Database, Records


@dataclass(frozen=True)
class Context:
    config: Config
    clock: Clock
    database: Database
    outbox: Outbox
    writer: Writer

    @contextmanager
    def work(self) -> Iterator[tuple[Records, datetime]]:
        """One transaction at one moment; its email is sent once it has committed.

        Raises ClockError, OSError or sqlite3.Error. If sending fails the change
        stands and the email stays queued for the next attempt.
        """
        with self.database.transaction() as records:
            yield records, self.clock.now()
        self.outbox.flush()
