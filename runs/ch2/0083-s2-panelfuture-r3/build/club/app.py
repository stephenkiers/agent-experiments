"""Putting the parts together, and the background worker."""
import logging
import os
import threading

from . import (auditlog, bookings, clock, config, mailer, members, notify, senders, transfer)
from .db import Database
from .errors import Refused, StartupError
from .templates import Templates

TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "templates")


class App:
    def __init__(self, data_dir, organiser_email="", mail_sender="", import_file=""):
        os.makedirs(data_dir, exist_ok=True)
        self.data_dir = data_dir
        self.clock = clock.Clock(data_dir)
        self.db = Database(data_dir)
        self.templates = Templates(TEMPLATE_DIR, data_dir)
        self.sender = senders.create(mail_sender, data_dir)
        self.worker = Worker(self)
        self._set_up(organiser_email.strip(), import_file)

    def _set_up(self, organiser_email, import_file):
        fresh = not self.db.initialised()
        imported = None
        if import_file and fresh:
            imported = transfer.read(import_file)
        elif import_file:
            logging.warning("IMPORT_FILE ignored: %s already holds data", self.data_dir)

        if fresh and imported is None:
            try:
                organiser_email = members.normalise_email(organiser_email)
            except Refused:
                raise StartupError("set ORGANISER_EMAIL to the first organiser's email "
                                   "address") from None
        self.config = config.load(self.data_dir, organiser_email,
                                  imported.get("settings") if imported else None)
        if not fresh:
            return
        with self.db.transaction():
            if imported:
                transfer.load(self, imported)
                transfer.restore_wording(self, imported.get("email_wording", {}))
                auditlog.record(self, None, "data_imported")
            else:
                self.db.insert("members", email=organiser_email,
                               email_key=members.key(organiser_email), name="Organiser",
                               phone="", organiser=1, active=1)
            self.db.mark_initialised()

    def catch_up(self):
        """Run once at start: apply the rules to anything that changed while off."""
        with self.db.transaction():
            for trip in self.db.all("SELECT * FROM trips"):
                bookings.settle(self, trip)

    def tick(self):
        """Timed work: reminders that have fallen due, and mail waiting to go."""
        with self.db.transaction():
            notify.queue_due_reminders(self)
            now = clock.iso(self.clock.now())
            self.db.run("DELETE FROM sessions WHERE expires_at <= ?", now)
            self.db.run("DELETE FROM login_tokens WHERE expires_at <= ?", now)
        mailer.deliver(self)


class Worker(threading.Thread):
    """One thread does all timed work and sending, several times a second."""

    INTERVAL = 0.25

    def __init__(self, app):
        super().__init__(daemon=True, name="worker")
        self.app = app
        self.changed = threading.Condition()
        self.requested = self.completed = 0
        self.stopping = False

    def run(self):
        while not self.stopping:
            with self.changed:
                self.changed.wait_for(lambda: self.requested > self.completed or self.stopping,
                                      self.INTERVAL)
                target = self.requested
            try:
                self.app.tick()
            except Exception:
                logging.exception("Timed work failed; will try again")
                threading.Event().wait(1)
            with self.changed:
                self.completed = target
                self.changed.notify_all()

    def flush(self, timeout=2):
        """Send queued mail now. A slow mail service delays a reply only briefly."""
        with self.changed:
            self.requested += 1
            target = self.requested
            self.changed.notify_all()
            self.changed.wait_for(lambda: self.completed >= target, timeout)

    def stop(self):
        self.stopping = True
        with self.changed:
            self.changed.notify_all()
        self.join(5)
