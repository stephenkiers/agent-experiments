"""Shared application state and small helpers used by every module."""

import contextlib
import json
import threading


class ApiError(Exception):
    """A refused request: becomes a 4xx reply with a plain message."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


class App:
    def __init__(self, settings, clock, conn, mailer_factory):
        self.settings = settings
        self.clock = clock
        self.db = conn
        self.lock = threading.RLock()  # one change at a time; the club is small
        self.mailer = mailer_factory(self)

    @contextlib.contextmanager
    def transaction(self):
        with self.lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                yield
                self.db.execute("COMMIT")
            except BaseException:
                self.db.execute("ROLLBACK")
                raise

    def one(self, sql, *args):
        return self.db.execute(sql, args).fetchone()

    def all(self, sql, *args):
        return self.db.execute(sql, args).fetchall()

    def run(self, sql, *args):
        return self.db.execute(sql, args)

    def record(self, action, actor=None, trip_id=None, member_id=None, **details):
        """Add a line to the history that organisers read at GET /log."""
        self.run(
            "INSERT INTO log (at, actor_id, action, trip_id, member_id, details)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            self.clock.now(), actor["id"] if actor else None, action, trip_id,
            member_id, json.dumps(details),
        )


def clean_text(value, field, max_length=200, required=True):
    """Tidy a single line of user text (no control characters)."""
    if not isinstance(value, str):
        raise ApiError(400, f"{field} must be text")
    value = " ".join("".join(c if c.isprintable() else " " for c in value).split())
    if required and not value:
        raise ApiError(400, f"{field} is needed")
    if len(value) > max_length:
        raise ApiError(400, f"{field} is too long")
    return value
