"""What every part of the service shares."""
import threading
from contextlib import contextmanager

from .clock import Clock
from .db import connect
from .mail import Mailer


class App:
    def __init__(self, data_dir, categories, mail_command=None,
                 base_url="https://garden.example"):
        self.db = connect(data_dir)
        self.clock = Clock(data_dir)
        self.categories = categories
        self.base_url = base_url.rstrip("/")
        self.lock = threading.RLock()
        self.mailer = Mailer(self, data_dir, mail_command)

    @contextmanager
    def transaction(self):
        """One change at a time: commits on success, rolls back on any error."""
        with self.lock:
            with self.db:
                yield self.db
