"""Reading the settings, preparing the data folder and running the server."""

import logging
import os
import sqlite3
import sys
import threading
import time

from . import api, auth, config, fields, members, portability
from .clock import Clock
from .db import Database
from .errors import StartupError
from .mail import Outbox, Postman, Templates, load_sender
from .service import Service
from .web import Server

TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "templates")


def build(env):
    """Check every setting and return a ready App. Raises StartupError."""
    data_dir = env.get("DATA_DIR")
    if not data_dir:
        raise StartupError("Set DATA_DIR to the folder where the data should be kept.")
    auth_name = env.get("AUTH", "")
    if auth_name not in auth.METHODS:
        raise StartupError(f"Unknown AUTH setting {auth_name!r}: use 'header' or 'link'.")
    organiser = env.get("ORGANISER_EMAIL", "").strip()
    if organiser and not fields.is_email(organiser):
        raise StartupError("ORGANISER_EMAIL is not an email address.")

    os.makedirs(data_dir, exist_ok=True)
    settings = config.load(os.path.join(data_dir, "config.json"))
    templates = Templates(TEMPLATE_DIR)
    custom_send = load_sender(env.get("MAIL_SENDER"))
    clock = Clock(os.path.join(data_dir, "now.txt"))
    try:
        clock.now()
    except (OSError, ValueError) as error:
        raise StartupError(f"Cannot read now.txt: {error}") from error

    db = Database(os.path.join(data_dir, "club.db"))
    try:
        service = _prepare(env, settings, db, clock, templates, organiser)
    except BaseException:
        db.close()
        raise
    outbox = Outbox(data_dir)
    return api.App(service, auth.METHODS[auth_name](), Postman(db, outbox, custom_send))


def _prepare(env, settings, db, clock, templates, organiser):
    """Import if asked to, and make sure there is a first organiser."""
    empty = db.one("SELECT 1 FROM members") is None
    if empty and env.get("IMPORT_FILE"):
        portability.import_file(db, env["IMPORT_FILE"])
    elif env.get("IMPORT_FILE"):
        logging.warning("IMPORT_FILE ignored: there is already data in DATA_DIR.")

    if not organiser:
        first = db.one("SELECT email FROM members WHERE organiser = 1 AND active = 1 ORDER BY id")
        if first is None:
            raise StartupError("Set ORGANISER_EMAIL to the first organiser's address.")
        organiser = first["email"]
    service = Service(settings, db, clock, templates, organiser)
    # Only on a new (or just imported) store: a removed organiser stays removed.
    if empty and not db.one("SELECT 1 FROM members WHERE email_key = ?",
                            fields.email_key(organiser)):
        with db.transaction():
            members.insert(service, organiser, organiser.split("@")[0], "", True)
    return service


def _keep_time(app):
    while True:
        try:
            app.tick()
        except Exception:
            logging.exception("Timed work failed")
        time.sleep(0.5)


def main(env=os.environ):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        try:
            port = int(env.get("PORT", ""))
        except ValueError:
            raise StartupError("Set PORT to the number of the port to listen on.") from None
        app = build(env)
        try:
            server = Server(port, app)
        except (OSError, OverflowError) as error:
            raise StartupError(f"Cannot listen on port {port}: {error}") from error
    except (StartupError, OSError, sqlite3.Error) as error:
        print(" ".join(str(error).split()), file=sys.stderr)
        return 1
    app.postman.start()
    threading.Thread(target=_keep_time, args=(app,), daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0
