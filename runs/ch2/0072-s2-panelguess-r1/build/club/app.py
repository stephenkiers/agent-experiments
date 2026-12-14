"""Puts the pieces together and runs them."""
import logging
import os
import signal
import sys
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

from . import api, clock, config, mail, members
from .bookings import Bookings
from .db import Database


class App:
    iso = staticmethod(clock.iso)

    def __init__(self, data_dir, environ):
        self.config = config.load(data_dir)
        self.clock = clock.Clock(data_dir)
        self.times = clock.ClubTime(self.config["zone"])
        self.db = Database(data_dir)
        sender = environ.get("MAIL_SENDER") or self.config["mail_sender"]
        self.mail = mail.Mailer(self, mail.make_sender(sender, data_dir))
        self.bookings = Bookings(self)
        members.ensure_first_organiser(self, environ.get("ORGANISER_EMAIL"))

    def run_timed_work(self, stop):
        while not stop.wait(0.25):
            try:
                with self.db.transaction():
                    self.bookings.catch_up()
            except Exception:
                logging.exception("timed work failed; will try again")


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128


def main():
    data_dir = Path(os.environ.get("DATA_DIR") or "data")
    data_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.StreamHandler(), logging.FileHandler(data_dir / "error.log")])
    try:
        port = int(os.environ["PORT"])
    except (KeyError, ValueError):
        sys.exit("PORT must be set to a port number")
    try:
        app = App(data_dir, os.environ)
    except config.BadConfig as error:
        logging.error("%s", error)
        sys.exit(1)

    api.Handler.app = app
    server = Server(("127.0.0.1", port), api.Handler)
    stop = threading.Event()
    for work in (app.run_timed_work, app.mail.run_forever):
        threading.Thread(target=work, args=(stop,), daemon=True).start()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()
