"""Preparing the data on the first start."""
import logging

from . import transfer, validate
from .settings import BadSetting


def prepare(app):
    """On an empty server: load IMPORT_FILE if given, and make sure ORGANISER_EMAIL
    is an organiser. A server that already has members is left alone."""
    settings = app.settings
    with app.db.transaction():
        if app.db.one("SELECT 1 FROM members"):
            if settings.import_file:
                logging.info("IMPORT_FILE ignored: this server already has data")
            return
        if settings.import_file:
            transfer.load_file(app, settings.import_file)
        address = settings.organiser_email
        if not address:
            raise BadSetting("ORGANISER_EMAIL is needed to set up a new server")
        key = validate.email_key(address)
        existing = app.db.one("SELECT id FROM members WHERE email_key = ?", key)
        if existing:
            member_id = existing["id"]
            app.db.run("UPDATE members SET organiser = 1, active = 1 WHERE id = ?", member_id)
        else:
            member_id = app.db.run(
                "INSERT INTO members (email, email_key, name, organiser) VALUES (?, ?, ?, 1)",
                address, key, address.partition("@")[0]).lastrowid
        app.db.run("INSERT OR IGNORE INTO meta (key, value) VALUES ('first_organiser_id', ?)",
                   str(member_id))
