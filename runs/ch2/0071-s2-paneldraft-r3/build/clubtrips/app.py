"""Ties the pieces together. Each request or timer tick runs in one `Tx`."""
from contextlib import contextmanager


class Tx:
    """One transaction: the database, one reading of the clock, and somewhere to put mail."""

    def __init__(self, app, db):
        self.app = app
        self.db = db
        self.config = app.config
        self.clock = app.clock
        self.now = app.clock.now()

    def one(self, sql, *args):
        return self.db.execute(sql, args).fetchone()

    def all(self, sql, *args):
        return self.db.execute(sql, args).fetchall()

    def run(self, sql, *args):
        return self.db.execute(sql, args)

    def mail(self, kind, recipient, reply_to=None, **values):
        self.app.mailer.queue(self, kind, recipient, reply_to or [self.config["club_contact"]], values)

    def log(self, actor, action, trip_id=None, member_id=None, details=""):
        self.run("INSERT INTO log (at, actor_id, action, trip_id, member_id, details) VALUES (?,?,?,?,?,?)",
                 self.now, actor["id"] if actor else None, action, trip_id, member_id, details)


class App:
    def __init__(self, config, clock, database, mailer):
        self.config = config
        self.clock = clock
        self.database = database
        self.mailer = mailer

    @contextmanager
    def tx(self):
        with self.database.transaction() as db:
            yield Tx(self, db)
