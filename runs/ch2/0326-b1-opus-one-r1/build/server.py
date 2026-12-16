"""Start the walking club booking service: ``python3 server.py``.

See README.md for the settings. Errors go to the log on standard error.
"""

import logging
import os
import sys
import threading

from club.api import App, make_server, start_worker
from club.clock import Clock
from club.config import ConfigError, load_settings
from club.db import Transaction, connect, is_empty
from club.mailer import Mailer, load_templates, make_sender
from club.service import Club
from club.transfer import TransferError, import_all

HERE = os.path.dirname(os.path.abspath(__file__))
log = logging.getLogger("club")


def build(env):
    """Check the settings, open the data and return a ready App. Raises ConfigError."""
    settings = load_settings(env, log)
    try:
        sender = make_sender(settings.mail_sender, settings.data_dir)
    except ValueError as e:
        raise ConfigError(str(e))
    clock = Clock(settings.data_dir)
    templates = load_templates(os.path.join(HERE, "templates"))
    mailer = Mailer(settings, clock, templates, sender)
    conn = connect(settings.data_dir)
    club = Club(settings, conn, clock, mailer)

    with Transaction(conn):
        if is_empty(conn):
            if settings.import_file:
                try:
                    import_all(conn, settings.import_file, clock.now_str())
                except TransferError as e:
                    raise ConfigError(str(e))
                log.info("Loaded %s into the new server", settings.import_file)
            club.ensure_first_organiser()
        elif settings.import_file:
            log.warning("IMPORT_FILE is ignored because %s already holds data", settings.data_dir)
    return App(club, mailer, threading.Lock())


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    sys.path.insert(0, os.getcwd())  # so MAIL_SENDER can name a module next to the server
    try:
        app = build(os.environ)
    except ConfigError as e:
        log.error("Not starting: %s", e)
        sys.exit(1)
    server = make_server(app, app.club.settings.port)
    start_worker(app)
    log.info("Listening on http://127.0.0.1:%d", app.club.settings.port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
