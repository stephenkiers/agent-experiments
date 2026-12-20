"""Who did what and when, for GET /log."""
from . import clock


class History:
    def __init__(self, db):
        self.db = db

    def record(self, now, actor, action, member=None, trip_id=None):
        """actor and member are member rows; no actor means the service did it by itself."""
        self.db.run("INSERT INTO log (at, by, action, member, trip_id) VALUES (?,?,?,?,?)",
                    clock.stamp(now), actor["email"] if actor else None, action,
                    member["email"] if member else None, trip_id)

    def entries(self):
        return [dict(row) for row in self.db.all(
            "SELECT at, by, action, member, trip_id FROM log ORDER BY id")]
