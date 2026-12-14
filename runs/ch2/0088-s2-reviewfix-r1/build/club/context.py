"""What one unit of work needs: the database, a single 'now' and the settings."""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from . import clock
from .config import Config, ConfigSource
from .models import Action, Member
from .storage import Db, Store


class App:
    def __init__(self, data_dir: Path, store: Store, settings: ConfigSource,
                 mail_sender_override: str, organiser_email: str) -> None:
        self.data_dir = data_dir
        self.store = store
        self.settings = settings
        self.clock = clock.Clock(data_dir)
        self.mail_sender_override = mail_sender_override
        self.organiser_email = organiser_email

    @contextmanager
    def work(self) -> Iterator[Work]:
        """One transaction. Raises ClockError or sqlite3.Error; either undoes it."""
        with self.store.transaction() as db:
            yield Work(self, db, self.clock.now(), self.settings.current())


class Work:
    def __init__(self, app: App, db: Db, now: int, config: Config) -> None:
        self.app = app
        self.db = db
        self.now = now
        self.config = config

    def when(self, seconds: int) -> str:
        return clock.local(seconds, self.config.zone)

    def log(self, actor: Member | None, action: Action, trip_id: int | None = None,
            member_id: int | None = None, detail: dict[str, Any] | None = None) -> None:
        self.db.add_log(self.now, actor.id if actor else None, action, trip_id, member_id,
                        detail or {})
