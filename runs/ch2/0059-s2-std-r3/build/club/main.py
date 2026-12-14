"""Start-up and shut-down."""

import logging
import os
import sqlite3

from club.api import Api
from club.app import App
from club.clock import ClockError
from club.config import ConfigError, load_settings
from club.scheduler import Scheduler
from club.web import ClubServer

_log = logging.getLogger(__name__)


def main() -> int:
    """Run until interrupted. Returns the process exit code."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        settings = load_settings(os.environ)
        app = App(settings)
        server = ClubServer(settings.port, Api(app))
    except (ConfigError, ClockError, OSError, sqlite3.Error) as error:
        _log.error("cannot start: %s", error)
        return 2
    scheduler = Scheduler(app, on_give_up=server.shutdown)
    with server:
        scheduler.start()
        _log.info("listening on 127.0.0.1:%d", settings.port)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            _log.info("stopping")
        finally:
            scheduler.stop()
    return 1 if scheduler.gave_up else 0
