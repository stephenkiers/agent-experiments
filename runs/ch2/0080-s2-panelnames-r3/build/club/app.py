"""Puts the parts together and runs them."""
import logging
import os
import sys
import threading
from http.server import ThreadingHTTPServer

from . import api, bookings, config, members, trips
from .clock import Clock
from .db import Database
from .errors import Refused
from .mail import Mailer, ModuleSender, OutboxSender

TICK_SECONDS = 0.25


class App:
    def __init__(self, data_dir, sender_name=""):
        os.makedirs(data_dir, exist_ok=True)
        self.config = config.load(data_dir)
        self.clock = Clock(data_dir)
        self.db = Database(data_dir)
        self.default_sender = not sender_name
        sender = ModuleSender(sender_name) if sender_name else OutboxSender(data_dir)
        self.mailer = Mailer(self.db, self.config, self.clock, sender)

    def record(self, actor, action, member=None, trip_id=None):
        """Add to the history. `actor` is None for what the service does by itself."""
        self.db.run("INSERT INTO log (at, actor, action, member, trip_id) VALUES (?, ?, ?, ?, ?)",
                    self.clock.now(), actor["email"] if actor else None, action, member, trip_id)

    def add_first_organiser(self, email):
        """On the very first start only."""
        with self.db.transaction():
            if not self.db.one("SELECT 1 FROM members"):
                members.create_first_organiser(self, email)

    def start_background(self):
        """Start the timed work and mail delivery. Set the returned event to stop them."""
        stop = threading.Event()
        self.threads = [threading.Thread(target=t, args=(stop,), daemon=True)
                        for t in (self.tick_forever, self.mailer.run_forever)]
        for thread in self.threads:
            thread.start()
        return stop

    def run_timed_work(self):
        """Reminders, late-window offers and anything else the passing of time brings."""
        with self.db.lock:
            ids = trips.upcoming_ids(self)
        for trip_id in ids:
            try:
                with self.db.transaction():
                    bookings.settle(self, trip_id)
            except Exception:
                logging.exception("Timed work failed for trip %s", trip_id)

    def tick_forever(self, stop):
        while not stop.is_set():
            try:
                self.run_timed_work()
                self.mailer.wake(wait=False)
            except Exception:
                logging.exception("Timed work failed")
            stop.wait(TICK_SECONDS)


class Server(ThreadingHTTPServer):
    request_queue_size = 64  # many members may click at once when a reminder goes out


def main():
    data_dir = os.environ.get("DATA_DIR")
    port = os.environ.get("PORT", "")
    if not data_dir or not port.isdigit():
        sys.exit("Set DATA_DIR to a folder for the data and PORT to a port number.")
    os.makedirs(data_dir, exist_ok=True)
    logging.basicConfig(
        level=logging.WARNING, format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.FileHandler(os.path.join(data_dir, "server.log"), encoding="utf-8"),
                  logging.StreamHandler()])
    try:
        app = App(data_dir, os.environ.get("MAIL_SENDER", "").strip())
    except config.ConfigError as e:
        sys.exit(str(e))
    except (ImportError, AttributeError, TypeError) as e:
        sys.exit(f"MAIL_SENDER must name a Python module with a send(message) function: {e}")
    try:
        app.add_first_organiser(os.environ.get("ORGANISER_EMAIL"))
    except Refused:
        sys.exit("Set ORGANISER_EMAIL to the first organiser's email address.")

    api.Handler.app = app
    server = Server(("127.0.0.1", int(port)), api.Handler)
    stop = app.start_background()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()
