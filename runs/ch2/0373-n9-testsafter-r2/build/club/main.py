"""Start-up and the timer for reminders and other timed work."""
import os
import sys
import threading
import time

from . import api, config, members, trips
from .core import App, Refused
from .mail import Mailer

TICK_SECONDS = 0.5


def build(data_dir, organiser_email=None, sender_module=None):
    """Set up the application. Raises if the settings are not usable."""
    os.makedirs(data_dir, exist_ok=True)
    app = App(data_dir, config.load(data_dir))
    app.mailer = Mailer(app, sender_module)
    with app.transaction() as db:
        if not db.execute("SELECT 1 FROM members LIMIT 1").fetchone():
            if not organiser_email:
                raise config.ConfigError("Set ORGANISER_EMAIL to the first organiser's address.")
            members.create_first_organiser(app, organiser_email)
    return app


def tick(app):
    """Do whatever has fallen due. Safe to run at any time, any number of times."""
    with app.lock:
        ids = trips.upcoming_ids(app)
    for trip_id in ids:
        try:
            with app.transaction():
                trips.refresh(app, trip_id)
        except Exception:
            app.log_error(f"timed work failed for trip {trip_id}", with_traceback=True)


def run_timer(app):
    while True:
        try:
            tick(app)
            app.mailer.dispatch()
        except Exception:
            app.log_error("timed work failed", with_traceback=True)
        time.sleep(TICK_SECONDS)


def main():
    try:
        port = int(os.environ["PORT"])
        data_dir = os.environ["DATA_DIR"]
        app = build(data_dir, os.environ.get("ORGANISER_EMAIL"), os.environ.get("MAIL_SENDER"))
        server = api.make_server(app, port)
    except KeyError as e:
        sys.exit(f"Cannot start: the environment variable {e.args[0]} is not set.")
    except (config.ConfigError, Refused, ImportError, AttributeError, TypeError, ValueError, OSError) as e:
        sys.exit(f"Cannot start: {e}")
    threading.Thread(target=run_timer, args=(app,), daemon=True).start()
    if app.mailer.send is not None:
        threading.Thread(target=app.mailer.run, daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
