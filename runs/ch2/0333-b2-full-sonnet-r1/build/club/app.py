"""Start-up, and the timed work (reminders and mail retries)."""
import logging
import os
import sys
import threading
import time

from . import api, auth, bookings, config, transfer, validate, wording
from .clock import Clock
from .core import Club
from .db import Database
from .mail import Mailer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TICK_SECONDS = 0.5


def initialise(club, organiser_email, import_file):
    """Set up a new, empty server. Does nothing on later starts."""
    db = club.db
    with db.transaction():
        if db.one("SELECT 1 FROM meta WHERE key = 'initialised'"):
            if import_file:
                logging.warning("IMPORT_FILE ignored: this server already has data")
            return
        if import_file:
            transfer.load(club, import_file)
        if not organiser_email:
            raise ValueError("ORGANISER_EMAIL must be set when the server is first started")
        address = validate.email(organiser_email)
        key = validate.email_key(address)
        existing = db.one("SELECT * FROM members WHERE email_key = ?", key)
        if existing is None:
            organiser_id = db.insert("members", name="Organiser", email=address, email_key=key,
                                     phone="", organiser=1, active=1)
        else:
            organiser_id = existing["id"]
            if not db.one("SELECT 1 FROM members WHERE active = 1 AND organiser = 1"):
                db.run("UPDATE members SET active = 1, organiser = 1 WHERE id = ?", organiser_id)
        db.insert("meta", key="first_organiser", value=str(organiser_id))
        db.insert("meta", key="initialised", value="1")


def build(environ):
    data_dir = environ.get("DATA_DIR")
    if not data_dir:
        raise ValueError("DATA_DIR must be set")
    os.makedirs(data_dir, exist_ok=True)
    method = environ.get("AUTH") or "link"
    if method not in auth.METHODS:
        raise ValueError(f"AUTH must be one of: {', '.join(auth.METHODS)}")
    settings = config.load(data_dir)
    now = Clock(data_dir).now
    db = Database(data_dir)
    mailer = Mailer(db, now, settings.mail_retry_hours, data_dir, environ.get("MAIL_SENDER"))
    club = Club(db, settings, now, mailer, wording.load(os.path.join(ROOT, "templates")))
    initialise(club, environ.get("ORGANISER_EMAIL"), environ.get("IMPORT_FILE"))
    return api.Service(club, auth.METHODS[method](club))


def _repeat(work, pause):
    while True:
        try:
            work()
        except Exception:
            logging.exception("Timed work failed; it will be tried again")
        pause()


def start_timers(club):
    def reminders():
        with club.db.transaction():
            bookings.queue_due_reminders(club)

    def mail_pause():
        club.mailer.wake.wait(TICK_SECONDS)
        club.mailer.wake.clear()

    # Separate threads, so that a slow mail service does not hold up reminders.
    for work, pause in ((reminders, lambda: time.sleep(TICK_SECONDS)),
                        (club.mailer.send_due, mail_pause)):
        threading.Thread(target=_repeat, args=(work, pause), daemon=True).start()


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        port = int(os.environ.get("PORT") or "")
        service = build(os.environ)
        server = api.Server(("127.0.0.1", port), service)
    except Exception as e:
        sys.exit(f"Cannot start: {type(e).__name__}: {e}")
    start_timers(service.club)
    logging.info("Listening on 127.0.0.1:%s", port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
