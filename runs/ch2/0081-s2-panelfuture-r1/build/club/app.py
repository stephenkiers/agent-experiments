"""Holds the settings, clock and database, and hands out one `Tx` for each piece of work."""
from contextlib import contextmanager
from pathlib import Path

from . import clock
from .db import Database


class Tx:
    def __init__(self, app, conn):
        self.app = app
        self.conn = conn
        self.config = app.config
        self.now = app.clock.now()  # one time for the whole piece of work
        self.now_text = clock.text(self.now)

    def one(self, sql, *args):
        return self.conn.execute(sql, args).fetchone()

    def all(self, sql, *args):
        return self.conn.execute(sql, args).fetchall()

    def run(self, sql, *args):
        return self.conn.execute(sql, args)


class App:
    def __init__(self, data_dir, config):
        self.data_dir = Path(data_dir)
        self.config = config
        self.clock = clock.Clock(data_dir)
        self.db = Database(self.data_dir / "club.sqlite3")

    @contextmanager
    def transaction(self):
        with self.db.transaction() as conn:
            yield Tx(self, conn)
