"""Start-up: read the settings, open the data and serve."""

import logging
import os
import sys

from . import clock, config, scheduler, transfer, validate, web, wording
from .app import App
from .db import Database
from .mail import Mailer, ModuleSender, OutboxSender


class StartError(Exception):
    pass


def build(environ):
    """Everything but the network, from the environment variables."""
    data_dir = environ.get("DATA_DIR")
    if not data_dir:
        raise StartError("Set DATA_DIR to the folder where data should be kept.")
    data_dir = os.path.abspath(data_dir)
    os.makedirs(data_dir, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", force=True,
        handlers=[logging.FileHandler(os.path.join(data_dir, "server.log")),
                  logging.StreamHandler()])

    organiser = "".join(environ.get("ORGANISER_EMAIL", "").split())
    if organiser and not validate.is_email(organiser):
        raise StartError("ORGANISER_EMAIL is not an email address.")

    database = Database(data_dir)
    with database.transaction() as db:
        empty = not db.execute("SELECT 1 FROM members").fetchone()

    imported = None
    if environ.get("IMPORT_FILE"):
        if empty:
            imported = transfer.read(environ["IMPORT_FILE"])
            transfer.write_files(data_dir, imported)
        else:
            logging.info("IMPORT_FILE ignored: this server already has data.")

    settings = config.load(data_dir, organiser)
    if settings.unknown:
        logging.warning("Unknown settings ignored: %s", ", ".join(settings.unknown))

    module = environ.get("MAIL_SENDER")
    try:
        sender = ModuleSender(module) if module else OutboxSender(data_dir)
    except Exception as error:
        raise StartError(f"Setting MAIL_SENDER is wrong: can't use '{module}' ({error})") from None

    the_clock = clock.Clock(data_dir)
    words = wording.Wording(data_dir)
    app = App(data_dir, settings, the_clock, database, words,
              Mailer(database, settings, the_clock, words, sender))

    with database.transaction() as db:
        if imported:
            transfer.load(db, imported)
        _ensure_organiser(db, organiser)
    return app


def _ensure_organiser(db, address):
    """On the first start, ORGANISER_EMAIL becomes the first organiser."""
    if db.execute("SELECT 1 FROM members WHERE organiser = 1 AND active = 1").fetchone():
        return
    if not address:
        raise StartError("Set ORGANISER_EMAIL to the first organiser's email address.")
    key = validate.email_key(address)
    db.execute("INSERT INTO members (name, email, email_key, phone, organiser)"
               " VALUES ('Organiser', ?, ?, '', 1)"
               " ON CONFLICT (email_key) DO UPDATE SET organiser = 1, active = 1", (address, key))


def main():
    try:
        try:
            port = int(os.environ.get("PORT", ""))
        except ValueError:
            raise StartError("Set PORT to the port number to listen on.") from None
        app = build(os.environ)
        server = web.Server(port, app)
    except (StartError, config.ConfigError, transfer.ImportFailed, OSError) as error:
        logging.error("Not started: %s", error)
        sys.exit(f"Not started: {error}")
    scheduler.start(app)
    logging.info("Listening on 127.0.0.1:%s", port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
