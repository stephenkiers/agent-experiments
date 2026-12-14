"""Wire the pieces together and run the server."""

import logging
import os
import sys
import threading
from pathlib import Path

from . import members, trips
from .api import make_server
from .app import App
from .config import ConfigError, load_config

TICK_SECONDS = 0.5

log = logging.getLogger("club")


def run_timed_work(app, stop):
    """Send due reminders (and retry unsent mail) without waiting for a request."""
    while not stop.wait(TICK_SECONDS):
        try:
            app.tick()
        except Exception:  # keep ticking: the next pass may well succeed
            log.exception("timed work failed")


def build_app(data_dir, organiser_email):
    """Load settings and data, creating the first organiser on the very first start."""
    data_dir.mkdir(parents=True, exist_ok=True)
    try:
        config = load_config(data_dir)
    except ConfigError as error:
        sys.exit(f"Bad config.json: {error}")

    app = App(data_dir, config)
    with app.transaction() as tx:
        if not tx.state["members"]:
            if not organiser_email:
                sys.exit("Set ORGANISER_EMAIL: it is needed on the first start.")
            members.create_first_organiser(tx, organiser_email)
        # The settings may have changed since the last run.
        trips.settle_all(tx)
    return app


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        port = int(os.environ["PORT"])
        data_dir = Path(os.environ["DATA_DIR"])
    except (KeyError, ValueError):
        sys.exit("Set PORT (a number) and DATA_DIR (a folder).")

    app = build_app(data_dir, os.environ.get("ORGANISER_EMAIL", ""))
    server = make_server(app, port)
    stop = threading.Event()
    threading.Thread(target=run_timed_work, args=(app, stop), daemon=True).start()
    log.info("listening on 127.0.0.1:%s", port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()
