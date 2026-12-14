"""Start-up: read settings, prepare the data, then serve."""
import logging
import os
import signal
import sys

from . import api, auth, bookings, scheduler, settings as config, transfer, validate
from .clock import Clock
from .errors import Refused, StartupError
from .mailer import Mailer
from .store import Store


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    os.umask(0o077)  # the data holds phone numbers: keep it to the account running the server
    try:
        server = build(config.load())
    except (StartupError, OSError) as error:
        sys.exit(f"Cannot start: {error}")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    logging.info("listening on 127.0.0.1:%s", server.server_port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


def build(settings):
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    store = Store(settings, Clock(settings.data_dir))
    prepare(store, settings)
    mailer = Mailer(store, settings.send_mail)
    # Listen before starting the threads: a second copy of the server stops here, sending nothing.
    server = api.Server(settings.port, store, mailer, auth.METHODS[settings.auth]())
    mailer.start()
    scheduler.start(store, mailer)
    return server


def prepare(store, settings):
    """First start: load IMPORT_FILE if given and make sure the first organiser exists."""
    data = fingerprint = None
    if settings.import_file:
        data, fingerprint = transfer.read(settings.import_file)
    with store.transaction() as tx:
        if tx.one("SELECT 1 FROM meta WHERE key = 'initialised'"):
            imported = tx.one("SELECT value FROM meta WHERE key = 'imported'")
            if fingerprint and (not imported or imported["value"] != fingerprint):
                raise StartupError("DATA_DIR already holds other data. An IMPORT_FILE is only "
                                   "loaded into a new, empty DATA_DIR.")
            # Settings may have changed while we were stopped.
            for trip in tx.all("SELECT id FROM trips WHERE cancelled = 0 AND starts_at > ?",
                               tx.now):
                bookings.settle(tx, trip["id"])
            return
        if data is not None:
            transfer.load(tx, data)
            tx.run("INSERT INTO meta VALUES ('imported', ?)", fingerprint)
        _first_organiser(tx, settings.organiser_email)
        tx.run("INSERT INTO meta VALUES ('initialised', ?)", tx.now)


def _first_organiser(tx, address):
    if not address:
        if tx.one("SELECT 1 FROM members WHERE organiser = 1 AND active = 1"):
            return
        raise StartupError("Set ORGANISER_EMAIL to the first organiser's email address.")
    try:
        address = validate.email(address, "ORGANISER_EMAIL")
    except Refused as refusal:
        raise StartupError(refusal.message)
    key = validate.email_key(address)
    tx.run("INSERT INTO members (email, email_key, name, phone, organiser) "
           "VALUES (?, ?, ?, '', 1) ON CONFLICT (email_key) "
           "DO UPDATE SET organiser = 1, active = 1", address, key, address.partition("@")[0])
