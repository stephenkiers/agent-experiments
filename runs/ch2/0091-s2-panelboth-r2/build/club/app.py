"""The shared parts of a running server, and small things most modules need."""

from . import clock


class App:
    def __init__(self, data_dir, config, the_clock, database, words, mailer):
        self.data_dir = data_dir
        self.config = config
        self.clock = the_clock
        self.database = database
        self.words = words
        self.mailer = mailer

    def now(self):
        return self.clock.now()

    def reminder_due(self, starts_at):
        return clock.reminder_due(starts_at, self.config.reminder_days,
                                  self.config.reminder_hour, self.config.zone)

    def when(self, seconds):
        """A time as written in emails."""
        return clock.local_text(seconds, self.config.zone)

    def record(self, db, by_id, action, member_id=None, trip_id=None):
        """Add to the history that organisers read at GET /log."""
        db.execute("INSERT INTO log (at, by_id, action, member_id, trip_id) VALUES (?,?,?,?,?)",
                   (self.now(), by_id, action, member_id, trip_id))
