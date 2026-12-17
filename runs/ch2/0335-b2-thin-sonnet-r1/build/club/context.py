"""What a request handler is given."""
from dataclasses import dataclass, field
from datetime import datetime
import sqlite3

from . import rules
from .config import Config
from .errors import Refused
from .messages import Mailer


@dataclass
class Context:
    db: sqlite3.Connection
    config: Config
    now: datetime
    mailer: Mailer
    body: dict = field(default_factory=dict)
    query: dict = field(default_factory=dict)
    user: sqlite3.Row = None  # the logged-in member, if the route needs one

    def member(self, member_id):
        """An active member by id."""
        row = None
        if type(member_id) is int and 0 < member_id < 2**62:
            row = self.db.execute("SELECT * FROM members WHERE id = ? AND active",
                                  (member_id,)).fetchone()
        if row is None:
            raise Refused(404, "no such member")
        return row

    def trip(self, trip_id):
        row = None
        if trip_id < 2**62:
            row = self.db.execute("SELECT * FROM trips WHERE id = ?",
                                  (trip_id,)).fetchone()
        if row is None:
            raise Refused(404, "no such trip")
        return row

    def settle(self, trip_id):
        rules.settle(self.db, self.mailer, self.config, self.now, trip_id)
