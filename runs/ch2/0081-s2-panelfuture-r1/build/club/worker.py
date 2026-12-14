"""The background thread: does timed work and delivers mail."""
import sys
import threading
import traceback

from . import bookings, mail

EVERY = 0.5  # seconds


class Worker(threading.Thread):
    def __init__(self, app, sender):
        super().__init__(daemon=True)
        self.app, self.sender = app, sender
        self._wake = threading.Event()
        self._turn = threading.Condition()
        self._asked = self._done = 0

    def flush(self, patience=1.5):
        """Deliver now, waiting briefly. A slow mail service carries on in the background."""
        with self._turn:
            self._asked += 1
            mine = self._asked
            self._wake.set()
            self._turn.wait_for(lambda: self._done >= mine, patience)

    def run(self):
        while True:
            self._wake.wait(EVERY)
            self._wake.clear()
            with self._turn:
                serving = self._asked
            try:
                with self.app.transaction() as tx:
                    bookings.settle(tx)
                mail.deliver_pending(self.app, self.sender)
            except Exception:  # never let timed work stop for good
                traceback.print_exc(file=sys.stderr)
            with self._turn:
                self._done = serving
                self._turn.notify_all()
