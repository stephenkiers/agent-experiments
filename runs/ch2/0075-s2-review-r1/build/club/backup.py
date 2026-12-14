"""Regular copies of the database. restore.py puts one back."""

from datetime import datetime, timedelta, timezone

PATTERN = "club-%Y%m%dT%H%M%SZ.sqlite3"


class Backups:
    def __init__(self, database, directory, every_hours, keep):
        self.database, self.directory, self.keep = database, directory, keep
        self.every = timedelta(hours=every_hours)

    def _existing(self):
        """(time taken, path), oldest first."""
        found = []
        for path in self.directory.glob("club-*.sqlite3"):
            try:
                taken = datetime.strptime(path.name, PATTERN).replace(tzinfo=timezone.utc)
            except ValueError:
                continue  # not one of ours
            found.append((taken, path))
        return sorted(found)

    def run_if_due(self, now):
        self.directory.mkdir(parents=True, exist_ok=True)
        existing = self._existing()
        if existing and now - existing[-1][0] < self.every:
            return
        self.database.copy_to(self.directory / now.strftime(PATTERN))
        for _, old in self._existing()[: -self.keep]:
            old.unlink()
