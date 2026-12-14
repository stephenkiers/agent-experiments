"""Garden expense claims service. Run with: python3 server.py (see README.md)."""
import os
import threading
import time
import traceback
from http.server import ThreadingHTTPServer
from pathlib import Path

from garden import mail, members, settings, timed, web
from garden.clock import Clock
from garden.db import Database

POLL_SECONDS = 0.25          # timed mail must go within 2 seconds of being due
MAIL_RETRY_SECONDS = 60


class App:
    def __init__(self, data_dir):
        self.database = Database(data_dir)
        self.clock = Clock(data_dir)
        self.sender = mail.Sender(self.database, data_dir, os.environ.get("MAIL_COMMAND"))
        self.categories = settings.read_categories(Path(__file__).with_name("categories.txt"))
        with self.database.transaction() as db:
            members.create_first_treasurer(db, os.environ.get("TREASURER_EMAIL"))


def watch_clock(app):
    next_retry = 0
    while True:
        try:
            with app.database.transaction() as db:
                before = db.total_changes
                timed.run_due(db, app.clock.now())
                changed = db.total_changes != before
            if changed or time.monotonic() >= next_retry:
                next_retry = time.monotonic() + MAIL_RETRY_SECONDS
                # On its own thread, so a slow mail host cannot hold up the clock.
                threading.Thread(target=app.sender.deliver, daemon=True).start()
        except Exception:
            traceback.print_exc()
        time.sleep(POLL_SECONDS)


def main():
    port = int(os.environ.get("PORT", "8000"))
    app = App(os.environ.get("DATA_DIR", "data"))
    web.Handler.app = app
    httpd = ThreadingHTTPServer(("127.0.0.1", port), web.Handler)
    threading.Thread(target=watch_clock, args=(app,), daemon=True).start()
    print(f"Listening on http://127.0.0.1:{port}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
