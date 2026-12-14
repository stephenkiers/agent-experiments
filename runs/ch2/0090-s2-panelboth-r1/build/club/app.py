"""Start-up: read the environment and settings, open the data, start the threads."""
import logging
import os
import sys
import threading
import time
from types import SimpleNamespace

from . import api, auth, clock, config, mail, members, reminders, transfer, validate, wording
from .context import unit_of_work
from .db import Database

TEMPLATES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")


class StartError(Exception):
    """A setting that stops the service starting. The message names it."""


def build(environ):
    data_dir = environ.get("DATA_DIR")
    if not data_dir:
        raise StartError("DATA_DIR is not set")
    os.makedirs(data_dir, exist_ok=True)

    method = environ.get("AUTH") or "link"
    if method not in auth.METHODS:
        raise StartError("AUTH must be one of: %s" % ", ".join(sorted(auth.METHODS)))
    module = environ.get("MAIL_SENDER")
    try:
        sender = mail.ModuleSender(module) if module else mail.OutboxSender(data_dir)
    except Exception as error:
        raise StartError("MAIL_SENDER %r cannot be used: %s" % (module, error))
    try:
        settings = config.load(data_dir)
    except config.ConfigError as error:
        raise StartError(str(error))

    app = SimpleNamespace(settings=settings, templates=wording.Templates(TEMPLATES),
                          clock=clock.Clock(data_dir), auth=auth.METHODS[method](),
                          db=Database(os.path.join(data_dir, "club.db")))
    app.delivery = mail.Delivery(app, sender)
    _first_start(app, environ)
    return app


def _first_start(app, environ):
    """On an empty server, load IMPORT_FILE or create the first organiser."""
    with unit_of_work(app) as tx:
        if tx.one("SELECT 1 FROM members"):
            return
        path = environ.get("IMPORT_FILE")
        if path:
            try:
                transfer.load(tx, path)
            except Exception as error:
                raise StartError("IMPORT_FILE could not be loaded: %r" % error)
            return
        email = validate.clean_email(environ.get("ORGANISER_EMAIL"))
        if not email:
            raise StartError("ORGANISER_EMAIL must be the first organiser's email address")
        members.insert(tx, email, "Organiser", organiser=True)


def timed_work(app):
    while True:
        try:
            with unit_of_work(app) as tx:
                reminders.send_due(tx)
            if tx.mail_ids:
                app.delivery.wake.set()
        except Exception:
            logging.exception("Timed work failed; it will be tried again")
        time.sleep(0.25)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    os.umask(0o077)  # the data holds phone numbers
    try:
        port = os.environ.get("PORT", "")
        if not port.isdigit() or not 0 < int(port) < 65536:
            raise StartError("PORT must be a port number")
        app = build(os.environ)
        server = api.Server(int(port), app)
    except (StartError, OSError) as error:
        sys.exit("Cannot start: %s" % error)
    app.delivery.start()
    threading.Thread(target=timed_work, args=(app,), daemon=True, name="timed").start()
    logging.info("Listening on http://127.0.0.1:%s", port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
