"""Ties the settings, clock, database and outbox together."""

from contextlib import contextmanager

from . import accounts, clock, config, mail, schedule, store


class App:
    def __init__(self, data_dir, organiser_email):
        self.data_dir = data_dir
        self.store = store.Store(data_dir)
        self.config = config.load(data_dir, organiser_email)
        self.clock = clock.Clock(data_dir)
        with self.work() as ctx:
            accounts.ensure_first_organiser(ctx, organiser_email)

    @contextmanager
    def work(self):
        """One transaction: everything done inside happens completely or not at all."""
        with self.store.transaction() as db:
            yield store.Context(db, self.clock.now(), self.config)

    def tick(self):
        """Send whatever has fallen due and write out any queued email."""
        with self.work() as ctx:
            schedule.run_due(ctx)
        mail.deliver(self.store, self.data_dir)
