"""Wires the pieces together and runs the server."""

import logging
import os
import sys
import threading

from .app import App
from .config import ConfigError, load_config
from .errors import Refused
from .web import make_server

TICK_SECONDS = 0.5


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        port = int(os.environ["PORT"])
        data_dir = os.environ["DATA_DIR"]
        organiser_email = os.environ["ORGANISER_EMAIL"]
    except (KeyError, ValueError):
        sys.exit("Set PORT (a number), DATA_DIR and ORGANISER_EMAIL before starting.")

    os.makedirs(data_dir, exist_ok=True)
    try:
        config = load_config(data_dir, organiser_email)
    except ConfigError as error:
        sys.exit(f"Bad config.json: {error}")

    try:
        app = App(data_dir, organiser_email, config)
    except Refused as refusal:  # only the first start can do this
        sys.exit(f"Bad ORGANISER_EMAIL: {refusal.message}")
    server = make_server(app, port)

    stop = threading.Event()
    threading.Thread(target=run_timer, args=(app, stop), daemon=True).start()
    logging.info("Listening on 127.0.0.1:%s", port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()


def run_timer(app, stop):
    """Do timed work (reminders) without waiting for a request."""
    while not stop.is_set():
        try:
            app.tick()
        except Exception:  # the timer must survive anything, or reminders stop
            logging.exception("Timed work failed; will try again")
        stop.wait(TICK_SECONDS)
