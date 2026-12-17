"""Puts the parts together and runs each piece of work as one transaction."""

import logging
import os
import threading
import time

from . import auth, members, timed, transfer
from .clock import Clock
from .config import load_config
from .errors import Refused, SetupError
from .fields import clean_email, email_key
from .mail import Mailer, load_sender, load_templates
from .store import Store

TICK_SECONDS = 0.5


class App:
    def __init__(self, data_dir, code_dir, organiser_email="", sender="", auth_method="",
                 import_file=""):
        try:
            first_organiser = clean_email(organiser_email) if organiser_email.strip() else ""
        except Refused:
            raise SetupError("ORGANISER_EMAIL is not a valid email address.")
        try:
            os.makedirs(data_dir, exist_ok=True)
        except OSError as error:
            raise SetupError(f"The data folder cannot be made ({error}).")
        self.config = load_config(data_dir, first_organiser)
        templates = load_templates(os.path.join(code_dir, "templates"))
        self.auth = auth.choose(auth_method)
        self.clock = Clock(data_dir)
        self.store = Store(data_dir)
        self.mail = Mailer(self.store, templates, load_sender(sender, data_dir))
        with self.store.transaction():
            self._set_up(first_organiser, import_file)
        self.config.club_contact = self.config.club_contact or self._any_organiser()

    @classmethod
    def from_environment(cls, env, code_dir):
        return cls(
            data_dir=env.get("DATA_DIR") or "data",
            code_dir=code_dir,
            organiser_email=env.get("ORGANISER_EMAIL", ""),
            sender=env.get("MAIL_SENDER", ""),
            auth_method=env.get("AUTH", ""),
            import_file=env.get("IMPORT_FILE", ""),
        )

    def _set_up(self, organiser_email, import_file):
        """First start: import if asked, and make sure there is an organiser."""
        first_start = not self.store.meta("set_up")
        if first_start and import_file:
            transfer.load(self, import_file)
        if organiser_email and (first_start or not self._any_organiser()):
            key = email_key(organiser_email)
            if self.store.one("SELECT 1 FROM members WHERE email_key = ?", key):
                self.store.run(
                    "UPDATE members SET organiser = 1, active = 1 WHERE email_key = ?", key
                )
            else:
                members.insert(self, organiser_email, "Organiser", "", True)
        if not self._any_organiser():
            raise SetupError("Set ORGANISER_EMAIL to the address of the first organiser.")
        self.store.run("INSERT OR IGNORE INTO meta VALUES ('set_up', 'yes')")

    def _any_organiser(self):
        row = self.store.one(
            "SELECT email FROM members WHERE organiser AND active ORDER BY id LIMIT 1"
        )
        return row["email"] if row else ""

    def perform(self, work):
        """Run `work(now)` with the time-based state up to date, then send mail."""
        with self.store.transaction():
            now = self.clock.now()
            timed.run_due(self, now)
            result = work(now)
            timed.run_due(self, now)
        self.mail.flush()
        return result

    def start_background_work(self):
        self.mail.start()
        threading.Thread(target=self._tick, daemon=True).start()

    def _tick(self):
        while True:
            try:
                self.perform(lambda now: None)
            except Exception:
                logging.exception("Timed work failed; it will be tried again")
            time.sleep(TICK_SECONDS)
