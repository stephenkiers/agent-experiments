"""Reading the environment, wiring the parts together and running them."""
import logging
import os
import sys
import threading
import time
from http.server import ThreadingHTTPServer

from . import config
from .api import make_handler
from .bookings import Bookings
from .clock import Clock
from .db import Database
from .mail import Mailer
from .members import Members
from .trips import Trips

TICK = 0.5  # seconds between looks at the clock; timed work is promised within 2


class App:
    def __init__(self, data_dir, mail_module):
        settings = config.load(data_dir)
        clock = Clock(data_dir)
        self.db = Database(data_dir)
        self.mail = Mailer(self.db, clock, settings, data_dir, mail_module)
        self.bookings = Bookings(clock, settings, self.mail)
        self.members = Members(clock, settings, self.mail, self.bookings)
        self.trips = Trips(clock, settings, self.mail, self.bookings)


def _every_tick(job):
    """Run a job for ever on its own thread; a failure is logged and tried again."""
    def loop():
        while True:
            try:
                job()
            except Exception:
                logging.exception("Background work failed")
            time.sleep(TICK)

    threading.Thread(target=loop, daemon=True).start()


def main():
    data_dir = os.environ.get("DATA_DIR") or "data"
    os.makedirs(data_dir, exist_ok=True)
    logging.basicConfig(
        level=logging.ERROR,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(os.path.join(data_dir, "error.log"), encoding="utf-8"),
        ],
    )
    try:
        port = int(os.environ.get("PORT") or 8000)
        app = App(data_dir, os.environ.get("MAIL_SENDER"))
        with app.db.transaction() as conn:
            app.members.ensure_first_organiser(conn, os.environ.get("ORGANISER_EMAIL", ""))
        ThreadingHTTPServer.request_queue_size = 128
        server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(app))
    except Exception as e:
        logging.error("The service could not start: %s", e)
        sys.exit(1)

    def timed_work():
        with app.db.transaction() as conn:
            app.bookings.run_timed_work(conn)

    # Separate threads, so that a slow mail service cannot delay the timed work.
    _every_tick(timed_work)
    _every_tick(app.mail.deliver_due)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
