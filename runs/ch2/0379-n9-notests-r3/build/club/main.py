"""Start-up: read the settings, open the data, run the timer and serve HTTP."""

import logging
import os
import sys
import threading
import time

from . import bookings, members, web
from .app import App
from .settings import StartupError

TICK_SECONDS = 0.25


def main():
    try:
        data_dir = os.environ.get("DATA_DIR")
        port = os.environ.get("PORT", "")
        if not data_dir:
            raise StartupError("Set DATA_DIR to the folder where data should be kept.")
        if not port.isdigit():
            raise StartupError("Set PORT to the port number to listen on.")
        os.makedirs(data_dir, exist_ok=True)
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s %(levelname)s %(message)s",
            handlers=[logging.FileHandler(os.path.join(data_dir, "server.log")),
                      logging.StreamHandler()],
        )
        app = App.open(data_dir, os.environ)
        members.ensure_first_organiser(app, os.environ.get("ORGANISER_EMAIL"))
        server = web.make_server(app, int(port))
    except (StartupError, OSError) as problem:
        logging.getLogger().error("Cannot start: %s", problem)
        sys.exit(f"Cannot start: {problem}")

    for target in (run_timer, run_mail):
        threading.Thread(target=target, args=(app,), daemon=True).start()
    logging.info("Listening on 127.0.0.1:%s", port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


def run_timer(app):
    """Do the work that falls due with time: reminders and late offers."""
    while True:
        try:
            bookings.reconcile_upcoming(app)
        except Exception:
            logging.exception("Timed work failed")
        time.sleep(TICK_SECONDS)


def run_mail(app):
    """Send queued mail, including retries. Separate, so a slow mail service delays nothing else."""
    while True:
        app.mail.wake.wait(TICK_SECONDS)
        app.mail.wake.clear()
        try:
            app.mail.deliver_due()
        except Exception:
            logging.exception("Mail delivery failed")
