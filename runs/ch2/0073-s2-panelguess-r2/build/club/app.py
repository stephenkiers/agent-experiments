"""The shared pieces of a running service, and the transaction every change runs in."""
import os
import threading
from contextlib import contextmanager

from . import clock, config, db, mail


class Ctx:
    """One transaction: the database, the settings and a single 'now'."""

    def __init__(self, app, now):
        self.db = app.db
        self.config = app.config
        self.templates_dir = app.templates_dir
        self.now = now

    def one(self, sql, *params):
        return self.db.execute(sql, params).fetchone()

    def all(self, sql, *params):
        return self.db.execute(sql, params).fetchall()

    def run(self, sql, *params):
        return self.db.execute(sql, params)


class App:
    def __init__(self, data_dir, templates_dir):
        os.makedirs(data_dir, exist_ok=True)
        self.data_dir = data_dir
        self.templates_dir = templates_dir
        self.config = config.load(data_dir)
        self.clock = clock.Clock(data_dir)
        self.db = db.connect(os.path.join(data_dir, "club.db"))
        self.lock = threading.RLock()
        self.mailer = mail.Mailer(self, mail.load_sender(self.config["MAIL_SENDER"], data_dir))

    @contextmanager
    def transaction(self):
        """All reads and writes happen here, one at a time, so places can't be oversold."""
        with self.lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                yield Ctx(self, self.clock.now())
            except BaseException:
                self.db.execute("ROLLBACK")
                raise
            self.db.execute("COMMIT")
