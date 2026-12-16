"""Sending mail without ever losing it or holding up the action that caused it.

`queue()` records a mail inside the caller's transaction, so the change and its
email are saved together or not at all. `deliver_due()` then sends it, outside
any request's transaction, retrying until `mail_retry_hours` have passed.

A sender plug-in (MAIL_SENDER) provides `send(message)`, where message is a dict
with `to`, `subject`, `body`, `kind` and, on some mail, `reply_to` (a list of
addresses). It reports failure by raising, and must time out by itself. If the
server is killed between sending and recording it, the mail is sent again; the
outbox overwrites the same file, so it never holds duplicates.
"""

import json
import logging
import threading
import uuid
from datetime import timedelta

from .clock import iso, parse_time

log = logging.getLogger(__name__)

# Minutes to wait after the 1st, 2nd, ... failure; then the last one repeats.
_BACKOFF = (1, 5, 15, 30, 60)


class Mailer:
    def __init__(self, db, clock, config, templates, outbox, sender=None):
        """`sender` is a plug-in's send function; None means write to the outbox."""
        self._db = db
        self._clock = clock
        self._config = config
        self._templates = templates
        self._outbox = outbox
        self._sender = sender
        self._sending = threading.Lock()
        # Held while one mail is sent and recorded; take it to see no mail that
        # has gone but still looks unsent.
        self.between_sends = threading.Lock()

    @property
    def is_local(self):
        """True when sending is quick enough to do before replying to a request."""
        return self._sender is None

    def queue(self, conn, to, kind, values, reply_to=None, expires_at=None,
              trip_id=None, member_id=None):
        """Record an email to one address, within the transaction `conn`.

        values:     text for the template's placeholders (see templates.py);
                    times should already be in club time (clock.format_local).
        reply_to:   list of addresses, for mail about a trip.
        expires_at: a datetime from which it is no longer worth sending.
        trip_id, member_id: for mail that reminders.withdraw() may need to stop.
        """
        subject, body = self._templates.render(kind, values)
        now = iso(self._clock.now())
        conn.execute(
            "INSERT INTO mail (uid, recipient, subject, body, kind, reply_to,"
            " created_at, expires_at, next_attempt_at, trip_id, member_id)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (uuid.uuid4().hex, to, subject, body, kind,
             None if reply_to is None else json.dumps(list(reply_to)),
             now, expires_at and iso(expires_at), now, trip_id, member_id))

    def deliver_due(self):
        """Try every mail that is due. Safe to call from any thread."""
        with self._sending:  # one delivery at a time, so nothing goes out twice
            with self._db.read() as conn:
                due = conn.execute(
                    "SELECT * FROM mail WHERE gave_up = 0 AND next_attempt_at <= ?"
                    " ORDER BY id", (iso(self._clock.now()),)).fetchall()
            for row in due:
                with self.between_sends:
                    with self._db.read() as conn:  # it may have been withdrawn since
                        wanted = conn.execute(
                            "SELECT 1 FROM mail WHERE id = ? AND gave_up = 0",
                            (row["id"],)).fetchone()
                    if wanted:
                        self._attempt(row)

    def _attempt(self, row):
        now = self._clock.now()
        if row["expires_at"] and iso(now) >= row["expires_at"]:
            with self._db.transaction() as conn:
                conn.execute(
                    "UPDATE mail SET gave_up = 1, last_error = ? WHERE id = ?",
                    (row["last_error"] or "not sent before it was too late", row["id"]))
            return
        message = {"to": row["recipient"], "subject": row["subject"],
                   "body": row["body"], "kind": row["kind"]}
        if row["reply_to"] is not None:
            message["reply_to"] = json.loads(row["reply_to"])
        try:
            if self._sender is None:
                self._outbox.write(message, f"{row['id']:08d}-{row['uid'][:12]}")
            else:
                self._sender(message)
        except Exception as error:  # whatever a plug-in raises, keep the mail
            self._record_failure(row, now, error)
        else:
            with self._db.transaction() as conn:
                conn.execute("DELETE FROM mail WHERE id = ?", (row["id"],))

    def _record_failure(self, row, now, error):
        attempts = row["attempts"] + 1
        deadline = parse_time(row["created_at"]) + timedelta(
            hours=self._config.mail_retry_hours)
        wait = timedelta(minutes=_BACKOFF[min(attempts, len(_BACKOFF)) - 1])
        gave_up = now >= deadline
        log.warning("mail %s (%s) failed, attempt %d%s: %r", row["id"], row["kind"],
                    attempts, ", giving up" if gave_up else "", error)
        with self._db.transaction() as conn:
            conn.execute(
                "UPDATE mail SET attempts = ?, last_error = ?, gave_up = ?,"
                " next_attempt_at = ? WHERE id = ?",
                (attempts, f"{type(error).__name__}: {error}"[:500], int(gave_up),
                 iso(min(now + wait, deadline)), row["id"]))


def failures(conn):
    """Mail that has not gone: still being retried, or given up on. No bodies."""
    rows = conn.execute(
        "SELECT * FROM mail WHERE gave_up = 1 OR attempts > 0 ORDER BY id")
    return [{"to": r["recipient"], "subject": r["subject"], "kind": r["kind"],
             "created_at": r["created_at"], "attempts": r["attempts"],
             "last_error": r["last_error"], "gave_up": bool(r["gave_up"])}
            for r in rows]
