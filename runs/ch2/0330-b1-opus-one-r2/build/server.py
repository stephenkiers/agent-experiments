"""Walking club trip service. Start with:  PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

See README.md for the settings and how it all fits together.
"""

import json
import logging
import os
import sys
import threading

from club.api import Api, make_server
from club.clock import Clock
from club.mail import Mailer, make_sender
from club.service import Club
from club.settings import ConfigError, load_settings
from club.store import Store
from club.templates import Templates

log = logging.getLogger("club")

TEMPLATES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates")
TICK_SECONDS = 0.5


def build(environ):
    settings = load_settings(environ)
    clock = Clock(settings.data_dir)
    store = Store(settings.data_dir)
    mailer = Mailer(store, Templates(TEMPLATES_DIR),
                    make_sender(settings.mail_sender, settings.data_dir),
                    clock, settings.config["mail_retry_hours"])
    club = Club(store, settings.config, clock, mailer, settings.auth)

    import_data = None
    if settings.import_file and not store.exists():
        try:
            with open(settings.import_file, encoding="utf-8") as f:
                import_data = json.load(f)
        except (OSError, ValueError) as e:
            raise ConfigError(f"IMPORT_FILE could not be read: {e}") from e
    elif settings.import_file:
        log.warning("IMPORT_FILE ignored: %s already holds data", settings.data_dir)
    try:
        club.start(settings.organiser_email, import_data)
    except (ValueError, KeyError, TypeError) as e:
        raise ConfigError(f"IMPORT_FILE is not a usable export: {e}") from e
    return settings, club, mailer


def run_timed_work(club, mailer, stop):
    """Reminders, place handling as the clock moves, and mail retries, twice a second."""
    while not stop.wait(TICK_SECONDS):
        try:
            club.tick()
            mailer.deliver_due()
        except Exception:
            log.exception("timed work failed; will try again")


def main():
    logging.basicConfig(level=logging.INFO, stream=sys.stderr,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    try:
        settings, club, mailer = build(os.environ)
    except ConfigError as e:
        print(f"Cannot start: {e}", file=sys.stderr)
        sys.exit(2)

    try:
        server = make_server(Api(club, mailer), settings.port)
    except OSError as e:
        print(f"Cannot start: could not listen on 127.0.0.1:{settings.port}: {e}", file=sys.stderr)
        sys.exit(2)

    mailer.deliver_due()  # anything left over from before a restart
    stop = threading.Event()
    threading.Thread(target=run_timed_work, args=(club, mailer, stop),
                     name="timed-work", daemon=True).start()
    log.info("listening on 127.0.0.1:%s, data in %s", settings.port, settings.data_dir)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()


if __name__ == "__main__":
    main()
