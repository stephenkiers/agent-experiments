"""What every part of the service shares: storage, settings, time, mail and the history log."""
import logging
import os

from . import config, mail
from .clock import Clock, stamp
from .db import Database
from .validate import email_key


class Club:
    def __init__(self, data_dir, organiser_email, sender_name=None):
        os.makedirs(data_dir, exist_ok=True)
        self.config = config.load(data_dir)
        self.clock = Clock(data_dir)
        sender = mail.load_sender(sender_name)
        self.db = Database(data_dir)
        self.mail = mail.Mailer(self.db, self.clock, self.config, sender)
        self._create_first_organiser(organiser_email)

    def _create_first_organiser(self, address):
        with self.db.transaction():
            if self.db.one("SELECT 1 FROM members"):
                return
            address = "".join((address or "").split())
            if "@" not in address:
                raise config.ConfigError("ORGANISER_EMAIL must be set for the first start")
            first = self.db.run(
                "INSERT INTO members (email, email_key, name, organiser) VALUES (?, ?, ?, 1)",
                address, email_key(address), "Organiser").lastrowid
            self.db.run("INSERT INTO meta VALUES ('first_organiser', ?)", str(first))
        logging.getLogger("club").info("Created the first organiser")

    def club_contact(self):
        if self.config["club_contact"].strip():
            return self.config["club_contact"].strip()
        return self.db.one(
            "SELECT email FROM members WHERE id = "
            "(SELECT value FROM meta WHERE key = 'first_organiser')")["email"]

    def record(self, action, by=None, member=None, trip_id=None):
        """Add to the history. by and member are member rows; by is None for automatic moves."""
        self.db.run(
            "INSERT INTO log (at, by, action, member, trip_id) VALUES (?, ?, ?, ?, ?)",
            stamp(self.clock.now()), by and by["email"], action, member and member["email"],
            trip_id)

    def history(self):
        return [dict(row) for row in self.db.all(
            "SELECT at, by, action, member, trip_id FROM log ORDER BY id")]
