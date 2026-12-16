"""What the club's rules need while handling one request or timed job."""
from dataclasses import dataclass
from datetime import datetime

from .clock import stamp
from .db import one


@dataclass
class Context:
    db: object          # sqlite3 connection, inside a transaction
    config: object
    templates: object
    now: datetime

    def record(self, actor, action, member_id=None, trip_id=None):
        """Add to the organisers' log. Nothing ever edits or removes these."""
        self.db.execute(
            "INSERT INTO log (at, by_id, action, member_id, trip_id) VALUES (?, ?, ?, ?, ?)",
            (stamp(self.now), actor["id"] if actor else None, action, member_id, trip_id))

    def club_contact(self):
        """The configured address, otherwise the first organiser's."""
        if self.config.club_contact:
            return self.config.club_contact
        row = one(self.db,
                  "SELECT email FROM members WHERE active AND organiser AND email IS NOT NULL "
                  "ORDER BY id != (SELECT value FROM meta WHERE key = 'first_organiser'), id")
        return row["email"] if row else None
