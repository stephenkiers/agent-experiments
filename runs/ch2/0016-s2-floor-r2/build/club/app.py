"""Reads the settings, wires the parts together and runs the server."""
import logging
import os
import sys
import threading

from . import mail, members, reminders
from .clock import Clock
from .db import Database
from .errors import Refused
from .web import Server

log = logging.getLogger(__name__)

TICK_SECONDS = 0.5  # timed work must happen within 2 seconds of falling due


def run_timed_work(db, clock, deliver_mail, stop):
    while True:
        try:
            with db.transaction() as conn:
                reminders.send_due(conn, clock.now())
        except Exception:
            log.exception("could not send reminders; will try again")
        deliver_mail()  # also retries anything that failed to send earlier
        if stop.wait(TICK_SECONDS):
            return


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    port = int(os.environ.get("PORT", "8000"))
    data_dir = os.environ.get("DATA_DIR", "data")
    organiser = os.environ.get("ORGANISER_EMAIL", "")

    db = Database(data_dir)
    try:
        with db.transaction() as conn:
            if organiser:
                members.ensure_first_organiser(conn, organiser)
            if not members.has_organiser(conn):
                sys.exit("Set ORGANISER_EMAIL to the first organiser's email address.")
    except Refused as refusal:
        sys.exit(f"ORGANISER_EMAIL: {refusal.message}")

    def deliver_mail():
        try:
            mail.deliver(db, data_dir)
        except Exception:
            log.exception("could not write mail; will try again")

    clock = Clock(data_dir)
    server = Server(("127.0.0.1", port), db, clock, deliver_mail)
    stop = threading.Event()
    timer = threading.Thread(target=run_timed_work, args=(db, clock, deliver_mail, stop),
                             daemon=True)
    timer.start()
    log.info("listening on http://127.0.0.1:%d, data in %s", port, data_dir)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()
        timer.join()
        db.close()
