"""Start-up: read the environment, prepare the data folder, serve."""
import logging
import os
import signal
import sys

from . import members, scheduler, web
from .app import App
from .config import ConfigError
from .errors import Refused

TEMPLATES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")


def main():
    data_dir = os.environ.get("DATA_DIR")
    port = os.environ.get("PORT", "")
    if not data_dir or not port.isdigit():
        sys.exit("Set DATA_DIR (where to keep data) and PORT (port number to listen on).")
    os.makedirs(data_dir, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[logging.FileHandler(os.path.join(data_dir, "server.log")),
                  logging.StreamHandler()],
    )
    try:
        app = App(data_dir, TEMPLATES)
        with app.transaction() as ctx:
            members.ensure_first_organiser(ctx, os.environ.get("ORGANISER_EMAIL"))
    except ConfigError as error:
        logging.error("cannot start: %s", error)
        sys.exit(1)
    except Refused:
        logging.error("cannot start: set ORGANISER_EMAIL to the first organiser's email address")
        sys.exit(1)

    server = web.Server(app, int(port))
    stop = scheduler.start(app)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    logging.info("listening on 127.0.0.1:%s", port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()
