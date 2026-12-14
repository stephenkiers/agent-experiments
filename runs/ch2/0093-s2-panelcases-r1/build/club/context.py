"""What one unit of work needs: the database, the time and the settings."""
from datetime import timedelta

from . import timeutil


class Context:
    def __init__(self, conn, now, config, templates):
        self.conn = conn
        self.now = now
        self.config = config
        self.templates = templates

    def one(self, sql, *args):
        return self.conn.execute(sql, args).fetchone()

    def all(self, sql, *args):
        return self.conn.execute(sql, args).fetchall()

    def run(self, sql, *args):
        return self.conn.execute(sql, args)

    def when(self, stamped):
        """A stored time, written for people in the club's time zone."""
        return timeutil.friendly(timeutil.parse(stamped), self.config.zone)

    def window_start(self, trip):
        """From this moment freed places are offered rather than handed out."""
        return timeutil.parse(trip["starts_at"]) - timedelta(hours=self.config.late_window_hours)

    def in_late_window(self, trip):
        return self.now >= self.window_start(trip)

    def started(self, trip):
        return self.now >= timeutil.parse(trip["starts_at"])

    def log(self, actor, action, trip_id=None, member_id=None, details=""):
        self.run("INSERT INTO log (at, actor_id, action, trip_id, member_id, details)"
                 " VALUES (?, ?, ?, ?, ?, ?)",
                 timeutil.stamp(self.now), actor["id"] if actor else None,
                 action, trip_id, member_id, details)
