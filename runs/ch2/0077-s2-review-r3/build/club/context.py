"""What every operation is given: the database, the time, the settings, the caller."""


class Context:
    def __init__(self, db, now, settings, actor=None):
        self.db = db
        self.now = now
        self.settings = settings
        self.actor = actor  # the logged-in member's row; None for the service itself

    @property
    def actor_id(self):
        return self.actor["id"] if self.actor else None

    def record(self, action, trip_id=None, member_id=None, detail=""):
        """Add a line to the history."""
        self.db.execute(
            "INSERT INTO history (at, actor_id, action, trip_id, member_id, detail) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (self.now, self.actor_id, action, trip_id, member_id, detail),
        )

    def organisers(self, excluding=()):
        """Current organisers, leaving out the caller and anyone listed."""
        rows = self.db.execute(
            "SELECT * FROM members WHERE organiser = 1 AND removed = 0 ORDER BY id"
        ).fetchall()
        skip = {self.actor_id, *excluding}
        return [row for row in rows if row["id"] not in skip]
