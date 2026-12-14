"""Wording emails from templates/, queueing them and delivering the queue.

Mail is queued in the same transaction as the change it reports, so neither can
happen without the other, and a mail failure never loses a sign-up.
"""

import json
import secrets
import sys
import threading
from datetime import timedelta
from pathlib import Path
from string import Template

from . import clock

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"
RETRY_MINUTES = (1, 5, 30, 120, 360)  # then every 6 hours until the mail expires
KEEP_TRYING = timedelta(days=3)
POINTLESS_WHEN_LATE = ("login", "reminder", "offer")  # never sent after they expire


def render(kind, values):
    """Fill in templates/<kind>.txt: a 'Subject:' line, a blank line, the body."""
    try:
        text = (TEMPLATES / f"{kind}.txt").read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as error:
        print(f"warning: template {kind}.txt: {error}", file=sys.stderr)
        text = "Subject: News from $club_name\n\n$trip $when\n$link"
    first, _, rest = text.partition("\n")
    if first.lower().startswith("subject:"):
        subject, body = first[len("subject:"):], rest.lstrip("\r\n")
    else:
        subject, body = "News from $club_name", text
    if "link" in values and "$link" not in body and "${link}" not in body:
        body += "\n$link\n"  # a login email without its link is useless
    subject = Template(subject.strip()).safe_substitute(values)
    return " ".join(subject.split()), Template(body).safe_substitute(values)


class Mailer:
    def __init__(self, db, config, time_source, sender):
        self.db = db
        self.config = config
        self.clock = time_source
        self.sender = sender
        self._wake = threading.Event()
        self._idle = threading.Condition()
        self._requested = 0
        self._completed = 0

    def queue(self, tx, kind, to, values, reply_to=(), expires_at=None,
              trip_id=None):
        """Add one email to the queue, as part of the transaction `tx`."""
        now = self.clock.now()
        values = {"club_name": self.config["club_name"],
                  "site_url": self.config["site_url"], **values}
        subject, body = render(kind, values)
        tx.execute(
            "INSERT INTO mail (uid, recipient, subject, body, kind, trip_id, reply_to,"
            " queued_at, expires_at, next_attempt_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (secrets.token_hex(6), to, subject, body, kind, trip_id,
             json.dumps(list(reply_to)),
             clock.iso(now), clock.iso(expires_at or now + KEEP_TRYING), clock.iso(now)),
        )

    def withdraw(self, tx, trip_id):
        """Drop unsent reminders and offers for a trip that has moved or been cancelled."""
        tx.execute("UPDATE mail SET next_attempt_at = NULL WHERE trip_id = ?"
                   " AND kind IN ('reminder', 'offer') AND sent_at IS NULL", (trip_id,))

    def deliver_due(self):
        """Try every queued email whose time has come."""
        now = self.clock.now()
        with self.db.transaction() as tx:
            due = tx.execute(
                "SELECT * FROM mail WHERE next_attempt_at <= ? ORDER BY id", (clock.iso(now),)
            ).fetchall()
        for row in due:
            if row["kind"] in POINTLESS_WHEN_LATE and row["expires_at"] <= clock.iso(now):
                with self.db.transaction() as tx:
                    tx.execute("UPDATE mail SET next_attempt_at = NULL WHERE id = ?", (row["id"],))
            else:
                self._attempt(row, now)

    def _attempt(self, row, now):
        message = {"id": f"{row['id']:08d}-{row['uid']}", "to": row["recipient"],
                   "subject": row["subject"], "body": row["body"], "kind": row["kind"]}
        if json.loads(row["reply_to"]):
            message["reply_to"] = json.loads(row["reply_to"])
        try:
            self.sender.send(message)  # outside any transaction: it may be slow
        except Exception as error:  # any sender failure is recorded, never fatal
            print(f"warning: mail {row['id']} not sent: {error}", file=sys.stderr)
            attempts = row["attempts"] + 1
            delay = RETRY_MINUTES[min(attempts, len(RETRY_MINUTES)) - 1]
            retry = clock.iso(now + timedelta(minutes=delay))
            with self.db.transaction() as tx:
                tx.execute(
                    "UPDATE mail SET attempts = ?, last_attempt_at = ?, error = ?,"
                    " next_attempt_at = ? WHERE id = ?",
                    (attempts, clock.iso(now), str(error) or type(error).__name__,
                     retry if retry < row["expires_at"] else None, row["id"]),
                )
            return
        with self.db.transaction() as tx:
            # A sent login link is not kept: it would let a reader of the database log in.
            tx.execute(
                "UPDATE mail SET sent_at = ?, next_attempt_at = NULL, error = NULL,"
                " body = CASE kind WHEN 'login' THEN '' ELSE body END WHERE id = ?",
                (clock.iso(now), row["id"]),
            )

    def start(self):
        threading.Thread(target=self._run, daemon=True, name="mail").start()

    def _run(self):
        while True:
            self._wake.wait(timeout=0.5)
            self._wake.clear()
            with self._idle:
                serving = self._requested
            try:
                self.deliver_due()
            except Exception as error:
                print(f"error: mail delivery: {error!r}", file=sys.stderr)
            with self._idle:
                self._completed = serving
                self._idle.notify_all()

    def flush(self):
        """Deliver now. Waits briefly if the sender is local, never for a remote one."""
        with self._idle:
            self._requested += 1
            mine = self._requested
            self._wake.set()
            if getattr(self.sender, "local", False):
                self._idle.wait_for(lambda: self._completed >= mine, timeout=2)

    def failures(self, tx):
        rows = tx.execute(
            "SELECT * FROM mail WHERE sent_at IS NULL AND error IS NOT NULL ORDER BY id"
        ).fetchall()
        # Bodies are left out: a login email's body would let the reader log in.
        return [{"to": row["recipient"], "subject": row["subject"], "kind": row["kind"],
                 "error": row["error"], "attempts": row["attempts"],
                 "queued_at": row["queued_at"], "last_attempt_at": row["last_attempt_at"],
                 "gave_up": row["next_attempt_at"] is None} for row in rows]
