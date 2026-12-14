"""What one unit of work needs: the open transaction, the time and the settings."""
from contextlib import contextmanager

from . import clock


class Tx:
    def __init__(self, app, connection):
        self.settings = app.settings
        self.templates = app.templates
        self.db = connection
        self.time = app.clock.now()
        self.now = clock.stamp(self.time)
        self.mail_ids = []  # mail queued by this unit of work

    def one(self, sql, *args):
        return self.db.execute(sql, args).fetchone()

    def all(self, sql, *args):
        return self.db.execute(sql, args).fetchall()

    def run(self, sql, *args):
        return self.db.execute(sql, args)

    def log(self, actor, action, member_id=None, trip_id=None):
        self.run("INSERT INTO log (at, by_id, action, member_id, trip_id) VALUES (?, ?, ?, ?, ?)",
                 self.now, actor["id"], action, member_id, trip_id)


@contextmanager
def unit_of_work(app):
    with app.db.transaction() as connection:
        yield Tx(app, connection)
