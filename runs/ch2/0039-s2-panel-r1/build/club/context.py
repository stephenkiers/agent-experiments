"""What one operation works with: a transaction, one reading of the clock and the settings."""
from . import clock


class Context:
    def __init__(self, db, now, settings):
        self.db = db
        self.time = now
        self.now = clock.iso(now)
        self.settings = settings

    def one(self, sql, *args):
        return self.db.execute(sql, args).fetchone()

    def all(self, sql, *args):
        return self.db.execute(sql, args).fetchall()

    def run(self, sql, *args):
        return self.db.execute(sql, args)

    def log(self, actor, action, trip_id=None, member_id=None, detail=""):
        self.run(
            "INSERT INTO log (at, actor_id, action, trip_id, member_id, detail)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            self.now, actor["id"] if actor else None, action, trip_id, member_id, detail,
        )
