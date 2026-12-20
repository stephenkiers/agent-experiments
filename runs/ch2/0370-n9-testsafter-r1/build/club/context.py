"""One unit of work: a transaction plus the time and settings it runs under."""
from zoneinfo import ZoneInfo


class Context:
    def __init__(self, db, now, settings, templates):
        self.db = db
        self.now = now
        self.settings = settings
        self.templates = templates
        self.zone = ZoneInfo(settings["timezone"])

    def one(self, sql, *values):
        return self.db.execute(sql, values).fetchone()

    def all(self, sql, *values):
        return self.db.execute(sql, values).fetchall()

    def run(self, sql, *values):
        return self.db.execute(sql, values)
