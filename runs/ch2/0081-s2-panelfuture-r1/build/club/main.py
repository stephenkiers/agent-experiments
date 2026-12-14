"""Starting the server: settings, first-time setup, then serve."""
import os
import sys
from pathlib import Path

from . import api, auth, config, records, senders, validate
from .app import App
from .db import insert
from .errors import Refused
from .worker import Worker


def _initialised(app):
    with app.transaction() as tx:
        return tx.one("SELECT 1 FROM meta WHERE key = 'initialised'") is not None


def start_app(data_dir, organiser_email="", import_file=""):
    """Open DATA_DIR, setting it up on the first start from an export or the first organiser."""
    Path(data_dir).mkdir(parents=True, exist_ok=True)
    database_exists = (Path(data_dir) / "club.sqlite3").exists()
    imported = records.read_export(import_file) if import_file and not database_exists else None
    settings = config.load(data_dir, imported["config"] if imported
                           else {"club_contact": organiser_email.strip()})
    app = App(data_dir, settings)
    if _initialised(app):
        if import_file:
            print("DATA_DIR already has data, so IMPORT_FILE was ignored.", flush=True)
        return app
    if import_file and not imported:
        imported = records.read_export(import_file)  # an earlier first start did not finish
    email = None
    if not imported:
        try:
            email = validate.address(organiser_email)
        except Refused:
            raise SystemExit("Set ORGANISER_EMAIL to the first organiser's address.")
    with app.transaction() as tx:
        if imported:
            records.restore(tx, imported)
        else:
            insert(tx.conn, "members", email=email, email_key=email.lower(), name=email,
                   phone="", organiser=1, active=1)
        insert(tx.conn, "meta", key="initialised", value=tx.now_text)
    return app


def main():
    port, data_dir = os.environ.get("PORT"), os.environ.get("DATA_DIR")
    if not port or not data_dir:
        sys.exit("Set PORT and DATA_DIR.")
    app = start_app(data_dir, os.environ.get("ORGANISER_EMAIL", ""),
                    os.environ.get("IMPORT_FILE", ""))
    sender = senders.create(app.config.mail_sender, app.data_dir)
    identity = auth.create(app.config.auth)
    with app.transaction() as tx:  # try waiting mail again straight away after a restart
        tx.run("UPDATE mail SET next_attempt_at = NULL WHERE status = 'pending'")
    worker = Worker(app, sender)
    server = api.Server(("127.0.0.1", int(port)), app, identity, worker)
    worker.start()
    print(f"listening on http://127.0.0.1:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
