"""What one operation has to hand: the database, the time, the settings, the caller."""

import json

from . import clock


class Context:
    def __init__(self, db, now, config, user=None, session_hash=None):
        self.db = db
        self.now = now
        self.config = config
        self.user = user  # the logged-in member's row, if any
        self.session_hash = session_hash

    def record(self, action, trip_id=None, member_id=None, actor=True, **details):
        """Add a line to the organisers' history."""
        actor_id = self.user["id"] if actor and self.user else None
        self.db.execute(
            "INSERT INTO log (at, actor_id, action, trip_id, member_id, details)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (clock.iso(self.now), actor_id, action, trip_id, member_id, json.dumps(details)),
        )
