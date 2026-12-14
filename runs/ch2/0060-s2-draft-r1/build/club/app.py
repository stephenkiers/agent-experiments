"""The pieces of the running service, and the unit of work they share."""

import threading
from contextlib import contextmanager


class Tx:
    """One transaction: the database, the time it is happening at, and the settings."""

    def __init__(self, db, config, now):
        self.db = db
        self.config = config
        self.now = now
        self.last_mail_id = 0

    def one(self, sql, *args):
        return self.db.execute(sql, args).fetchone()

    def all(self, sql, *args):
        return self.db.execute(sql, args).fetchall()

    def run(self, sql, *args):
        return self.db.execute(sql, args)

    def mail(self, to, subject, body, kind, trip_id=None, expires_at=None):
        self.last_mail_id = self.run(
            "INSERT INTO mail (recipient, subject, body, kind, trip_id, expires_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            to, subject, body, kind, trip_id, expires_at,
        ).lastrowid


class App:
    def __init__(self, db, config, clock):
        self.db = db
        self.config = config
        self.clock = clock
        self.mailer = None
        self._lock = threading.RLock()

    @contextmanager
    def transaction(self):
        with self._lock:
            tx = Tx(self.db, self.config, self.clock.now())
            self.db.execute("BEGIN IMMEDIATE")
            try:
                yield tx
                self.db.execute("COMMIT")
            except BaseException:
                self.db.execute("ROLLBACK")
                raise
