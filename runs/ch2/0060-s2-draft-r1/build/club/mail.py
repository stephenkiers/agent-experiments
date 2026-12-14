"""Delivery of queued mail through the configured sender.

A change and the mail it causes are saved in one transaction. One thread then
hands the messages to the sender, so a slow or failing mail service never
undoes a change, and unsent mail survives a restart.
"""

import importlib
import sys
import threading
import time
import traceback

FIRST_RETRY_SECONDS = 5
LONGEST_RETRY_SECONDS = 3600


def load_sender(name):
    module = importlib.import_module(name)
    if not callable(getattr(module, "send", None)):
        raise RuntimeError("mail sender %r has no send(message) function" % name)
    return module.send


class Mailer:
    def __init__(self, app, send):
        self.app = app
        self.send = send
        self._retry = {}  # mail id -> (time to try again, delay used)
        self._tried_up_to = 0
        self._changed = threading.Condition()
        self._wake = threading.Event()

    def start(self):
        threading.Thread(target=self._run, name="mail", daemon=True).start()

    def wake(self):
        self._wake.set()

    def wait_for(self, mail_id, timeout):
        """Wait until every message up to mail_id has been tried once."""
        with self._changed:
            self._changed.wait_for(lambda: self._tried_up_to >= mail_id, timeout)

    def _run(self):
        while True:
            self._wake.wait(1.0)
            self._wake.clear()
            try:
                self.deliver()
            except Exception:
                traceback.print_exc()

    def deliver(self):
        """Send everything that is due. Only one thread may call this."""
        while True:
            row = self._next()
            if row is None:
                return
            message = {
                "to": row["recipient"],
                "subject": row["subject"],
                "body": row["body"],
                "kind": row["kind"],
            }
            try:
                self.send(message)
            except Exception as error:
                delay = self._retry.get(row["id"], (0, FIRST_RETRY_SECONDS / 2))[1]
                delay = min(delay * 2, LONGEST_RETRY_SECONDS)
                self._retry[row["id"]] = (time.monotonic() + delay, delay)
                print(
                    "mail %d not sent, retrying in %ds: %s" % (row["id"], delay, error),
                    file=sys.stderr,
                )
            else:
                self._retry.pop(row["id"], None)
                with self.app.transaction() as tx:
                    tx.db.execute("DELETE FROM mail WHERE id = ?", (row["id"],))
            with self._changed:
                self._tried_up_to = max(self._tried_up_to, row["id"])
                self._changed.notify_all()

    def _next(self):
        with self.app.transaction() as tx:
            # A reminder is no use once its trip has started, nor an old login link.
            tx.db.execute("DELETE FROM mail WHERE expires_at <= ?", (tx.now,))
            for row in tx.db.execute("SELECT * FROM mail ORDER BY id"):
                if self._retry.get(row["id"], (0, 0))[0] <= time.monotonic():
                    return row
        return None
