"""Wire the pieces together and serve."""

import logging
import signal
import sys

from . import api, config, members, scheduler
from .db import Database


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    settings = config.load()
    database = Database(settings)
    with database.transaction() as tx:
        members.seed_first_organiser(tx, settings.organiser_email)
    server = api.Server(("127.0.0.1", settings.port), database)
    stop = scheduler.start(database)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    logging.info("Listening on http://127.0.0.1:%s", settings.port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()
