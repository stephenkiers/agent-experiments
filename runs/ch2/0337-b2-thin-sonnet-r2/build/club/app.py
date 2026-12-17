"""Ties the settings, clock and database together."""
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime

from . import accounts, api, timed
from .clock import Clock
from .config import Config
from .store import Store


@dataclass
class Context:
    """What one request, or one timer tick, works with."""
    db: object
    config: Config
    now: datetime
    first_organiser: str


class App:
    def __init__(self, data_dir, config, first_organiser):
        self.config = config
        self.first_organiser = first_organiser.strip().lower()
        self.store = Store(data_dir)
        self.clock = Clock(data_dir)
        with self.store.transaction() as db:
            accounts.ensure_first_organiser(db, self.first_organiser)

    @contextmanager
    def context(self):
        with self.store.transaction() as db:
            yield Context(db, self.config, self.clock.now(), self.first_organiser)

    def handle(self, method, path, request):
        with self.context() as ctx:
            return api.handle(ctx, method, path, request)

    def tick(self):
        with self.context() as ctx:
            timed.run_due(ctx)
