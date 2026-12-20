"""What one piece of work needs: the database, the time and the settings."""
import contextlib
import datetime as dt
import zoneinfo

from .clock import format_time


class Context:
    def __init__(self, connection, now, settings):
        self.db = connection
        self.moment = now
        self.now = format_time(now)
        self.settings = settings

    def later(self, **delta):
        return format_time(self.moment + dt.timedelta(**delta))

    @property
    def zone(self):
        return zoneinfo.ZoneInfo(self.settings["timezone"])

    def one(self, sql, *args):
        return self.db.execute(sql, args).fetchone()

    def all(self, sql, *args):
        return self.db.execute(sql, args).fetchall()

    def run(self, sql, *args):
        return self.db.execute(sql, args)

    def record(self, actor_id, action, member_id=None, trip_id=None):
        """Add a line to the history that organisers read at GET /log."""
        self.run("INSERT INTO log (at, actor_id, action, member_id, trip_id) VALUES (?,?,?,?,?)",
                 self.now, actor_id, action, member_id, trip_id)


class ContextFactory:
    def __init__(self, database, clock, config):
        self.database, self.clock, self.config = database, clock, config

    @contextlib.contextmanager
    def __call__(self):
        with self.database.transaction() as connection:
            yield Context(connection, self.clock.now(), self.config.current())
