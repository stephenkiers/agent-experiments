"""What every operation needs, and how one is refused."""

from dataclasses import dataclass
from datetime import datetime
from sqlite3 import Connection

from .settings import Settings


@dataclass
class Context:
    db: Connection          # inside a transaction
    settings: Settings
    now: datetime           # fixed for the length of one operation

    def one(self, sql, *args):
        return self.db.execute(sql, args).fetchone()

    def all(self, sql, *args):
        return self.db.execute(sql, args).fetchall()

    def run(self, sql, *args):
        return self.db.execute(sql, args)


class Refused(Exception):
    """A request we turn down: becomes a 4xx reply with a plain message."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message
