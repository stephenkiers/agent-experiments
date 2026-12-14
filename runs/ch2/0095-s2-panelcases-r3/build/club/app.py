"""Puts the parts together and starts the server."""
import logging
import os
import sys
import threading
import time

from . import config as config_file
from .bookings import Bookings
from .clock import Clock
from .db import Database
from .mail import Delivery, Mailbox, make_sender
from .members import Members
from .trips import Trips
from .validate import clean_email, email_key
from .web import make_server


class StartupError(Exception):
    pass


def first_organiser(db, address):
    """Creates the first organiser on the very first start, and never again."""
    row = db.one("SELECT value FROM meta WHERE key = 'first_organiser'")
    if row:
        return row["value"]
    cleaned = clean_email(address or "")
    if cleaned is None:
        raise StartupError("ORGANISER_EMAIL must be set to the first organiser's email address.")
    with db.transaction():
        db.run("INSERT INTO members (email, email_key, organiser) VALUES (?, ?, 1)", cleaned, email_key(cleaned))
        db.run("INSERT INTO meta (key, value) VALUES ('first_organiser', ?)", cleaned)
    return cleaned


class App:
    def __init__(self, data_dir, organiser_email, mail_sender=None):
        os.makedirs(data_dir, exist_ok=True)
        self.config = config_file.load(data_dir)
        self.db = Database(data_dir)
        self.clock = Clock(data_dir)
        fallback = first_organiser(self.db, organiser_email)
        try:
            sender = make_sender(mail_sender, data_dir)
        except Exception as error:
            raise StartupError(f"MAIL_SENDER cannot be used: {error}") from error
        self.mailbox = Mailbox(self.db, self.config, fallback)
        self.bookings = Bookings(self.db, self.config, self.mailbox)
        self.trips = Trips(self.db, self.config, self.bookings, self.mailbox)
        self.members = Members(self.db, self.config, self.bookings, self.mailbox)
        self.delivery = Delivery(self.db, self.mailbox, self.clock, sender)

    def run_due(self):
        with self.db.transaction():
            self.bookings.run_due(self.clock.now())

    def start_background(self):
        def timer():
            while True:
                try:
                    self.run_due()
                except Exception:
                    logging.exception("timed work failed")
                time.sleep(0.25)

        self.delivery.start()
        threading.Thread(target=timer, daemon=True, name="timer").start()


def main():
    data_dir = os.environ.get("DATA_DIR")
    try:
        if not data_dir:
            raise StartupError("DATA_DIR must be set to the folder for the club's data.")
        try:
            port = int(os.environ.get("PORT", ""))
        except ValueError:
            raise StartupError("PORT must be set to a port number.") from None
        os.makedirs(data_dir, exist_ok=True)
        logging.basicConfig(
            level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
            handlers=[logging.StreamHandler(),
                      logging.FileHandler(os.path.join(data_dir, "server.log"), encoding="utf-8")])
        app = App(data_dir, os.environ.get("ORGANISER_EMAIL"), os.environ.get("MAIL_SENDER"))
        server = make_server(app, port)
    except (StartupError, config_file.ConfigError, OSError) as error:
        logging.error("cannot start: %s", error)
        return f"cannot start: {error}"
    app.start_background()
    logging.info("listening on 127.0.0.1:%s", port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0
