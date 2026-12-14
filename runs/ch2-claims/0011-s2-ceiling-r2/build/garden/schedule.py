"""Work that happens at a set time, with nobody asking: the evening digest and
the reminder about approved claims that have not been paid."""

import logging
import time
from datetime import timedelta

from . import messages
from .clock import UK, parse_time

DIGEST_HOUR = 18  # UK clock time
OVERDUE_AFTER = timedelta(days=10)
log = logging.getLogger("garden.schedule")


class Schedule:
    def __init__(self, db, clock, mailer, members, claims):
        self._db = db
        self._clock = clock
        self._mailer = mailer
        self._members = members
        self._claims = claims

    def run(self):
        while True:
            try:
                self.run_due()
            except Exception:
                log.exception("Timed work failed")
            time.sleep(0.5)

    def run_due(self):
        now = self._clock.now()
        self._digest(now.astimezone(UK))
        self._overdue(now)

    def _tell_treasurers(self, message):
        for treasurer in self._members.treasurers():
            self._mailer.queue(treasurer["email"], *message)

    def _digest(self, local):
        """Once a day. If the server was down at 18:00 it goes later that
        evening; a day that was missed altogether is not made up."""
        today = local.date().isoformat()
        with self._db.transaction():
            if local.hour < DIGEST_HOUR or (self._db.get_meta("last_digest") or "") >= today:
                return
            self._db.set_meta("last_digest", today)
            waiting = self._claims.rows("submitted")
            if waiting:
                self._tell_treasurers(messages.digest(waiting))

    def _overdue(self, now):
        with self._db.transaction():
            for row in self._claims.rows("approved"):
                if row["overdue_sent"] or now - parse_time(row["approved_at"]) < OVERDUE_AFTER:
                    continue
                self._db.execute("UPDATE claims SET overdue_sent = 1 WHERE id = ?", row["id"])
                self._tell_treasurers(messages.overdue(row))
