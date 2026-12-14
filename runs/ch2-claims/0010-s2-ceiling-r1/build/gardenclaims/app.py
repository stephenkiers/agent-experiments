"""Reading the configuration and starting everything."""
import logging
import os
import sys
import threading
import time
from dataclasses import dataclass

from . import claims, members, settings, timed, web
from .clock import Clock
from .mail import Mailer
from .store import Store

log = logging.getLogger(__name__)

CATEGORIES_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "categories.txt")


@dataclass
class App:
    store: Store
    clock: Clock
    mailer: Mailer
    categories: list


class StartupError(Exception):
    pass


def _initial_state(clock, treasurer_email):
    state = {
        "members": {}, "next_member_id": 1,
        "claims": {}, "counters": {},
        "settings": settings.defaults(),
        "logins": {}, "sessions": {},
        "outbox": [], "next_mail_id": 1,
        "digest_done": timed.digest_mark(clock.now()),
    }
    members.create(state, treasurer_email, "Treasurer", treasurer=True)
    return state


def read_categories(path=CATEGORIES_FILE):
    try:
        with open(path, encoding="utf-8-sig") as handle:
            names = [line.strip() for line in handle if line.strip()]
    except (OSError, UnicodeError) as error:
        raise StartupError(f"Cannot read the list of categories: {error}") from None
    return list(dict.fromkeys(names))


def build(environ):
    email = environ.get("TREASURER_EMAIL", "").strip()
    if not members.valid_email(email):
        raise StartupError("Set TREASURER_EMAIL to the first treasurer's email address.")
    data_dir = environ.get("DATA_DIR")
    if not data_dir:
        raise StartupError("Set DATA_DIR to the folder where the data should be kept.")
    data_dir = os.path.abspath(data_dir)
    categories = read_categories()
    os.makedirs(data_dir, exist_ok=True)
    clock = Clock(data_dir)
    store = Store(data_dir, lambda: _initial_state(clock, email), claims.view)
    mailer = Mailer(store, clock, environ.get("MAIL_COMMAND"))
    return App(store, clock, mailer, categories)


def _run_timer(app):
    while True:
        try:
            timed.run_due(app.store, app.clock.now())
        except Exception:
            log.exception("Timed work failed; will try again")
        time.sleep(0.5)


def main(environ=os.environ):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        port = environ.get("PORT", "")
        if not port.isdigit():
            raise StartupError("Set PORT to the port number to listen on.")
        app = build(environ)
        server = web.Server(int(port), app)
    except (StartupError, OSError, OverflowError) as error:
        print(error, file=sys.stderr)
        return 1
    app.mailer.start()
    threading.Thread(target=_run_timer, args=(app,), name="timer", daemon=True).start()
    log.info("Listening on http://127.0.0.1:%s", port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0
