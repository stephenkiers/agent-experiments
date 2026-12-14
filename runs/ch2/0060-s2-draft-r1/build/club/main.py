"""Start-up: read the environment and settings, then serve."""

import os
import sys
import threading
import time
import traceback

from . import api, clock, config, db, http, mail, members
from .app import App

TICK_SECONDS = 0.25


def build_app(data_dir, organiser_email, mail_sender=None):
    """Everything but the network and the background threads."""
    conn = db.connect(data_dir)
    os.makedirs(os.path.join(data_dir, "outbox"), exist_ok=True)
    settings = config.load(data_dir)
    app = App(conn, settings, clock.Clock(data_dir))
    with app.transaction() as tx:
        if not tx.one("SELECT 1 FROM members LIMIT 1"):
            if not organiser_email:
                raise config.ConfigError("Set ORGANISER_EMAIL for the first start.")
            members.ensure_first_organiser(tx, organiser_email)
    app.mailer = mail.Mailer(app, mail.load_sender(mail_sender or settings.mail_sender))
    return app


def _keep_time(app):
    while True:
        try:
            api.run_timed_work(app)
        except Exception:
            traceback.print_exc()
        time.sleep(TICK_SECONDS)


def main():
    try:
        port = int(os.environ["PORT"])
        data_dir = os.path.abspath(os.environ["DATA_DIR"])
    except (KeyError, ValueError):
        sys.exit("Set PORT (a number) and DATA_DIR before starting.")
    os.environ["DATA_DIR"] = data_dir  # the outbox sender reads it
    try:
        app = build_app(data_dir, os.environ.get("ORGANISER_EMAIL"),
                        os.environ.get("MAIL_SENDER"))
    except Exception as error:
        sys.exit("Cannot start: %s" % error)
    server = http.Server(("127.0.0.1", port), app)
    app.mailer.start()
    threading.Thread(target=_keep_time, args=(app,), name="clock", daemon=True).start()
    print("Listening on 127.0.0.1:%d, data in %s" % (port, data_dir), file=sys.stderr)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
