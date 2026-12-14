"""Ties storage, clock, mail and timed work together."""

import logging
import threading

from . import mail, members, reminders, settings as settings_module
from .context import Context
from .store import Store

TICK_SECONDS = 0.5


class App:
    def __init__(self, settings):
        self.settings = settings
        self.store = Store(settings.data_dir / "club.db")
        self.run(members.seed_first_organiser)

    def run(self, operation):
        """Run `operation(ctx)` as one transaction, then send what it queued.

        Due reminders are queued in the same transaction, so someone given a
        place late hears at once.
        """
        with self.store.transaction() as db:
            ctx = Context(db, self.settings, settings_module.now(self.settings))
            result = operation(ctx)
            reminders.send_due(ctx)
        try:
            mail.deliver(self.store, self.settings)
        except OSError:
            # The change is saved and the mail still queued; the ticker retries.
            logging.exception("Could not write mail")
        return result

    def start_ticker(self):
        stop = threading.Event()

        def tick():
            while not stop.wait(TICK_SECONDS):
                try:
                    self.run(lambda ctx: None)
                except Exception:
                    logging.exception("Timed work failed; will try again")

        threading.Thread(target=tick, daemon=True).start()
        return stop
