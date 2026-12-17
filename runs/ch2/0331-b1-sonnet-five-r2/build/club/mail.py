"""Sending email.

Call mailer.queue() inside the transaction that makes the change. The email is
then saved with the change (or not at all) and a background thread delivers it,
retrying for mail_retry_hours. Mail being down never stops the change.

MAIL_SENDER names an importable module with send(message); raising means "not
sent". message has id, to, subject, body, kind and sometimes reply_to (a list).
The id stays the same across retries, so a sender can spot a repeat. A sender
should set its own network timeout: one that hangs holds up the other mail.
"""
import importlib
import json
import logging
import secrets
import threading
from datetime import datetime, timedelta
from functools import partial

from . import emails, outbox, templates
from .clock import format_local, parse_iso, to_iso
from .errors import StartupError

log = logging.getLogger(__name__)

POLL_SECONDS = 0.25
LONGEST_BACKOFF = timedelta(minutes=15)


def load_sender(module_name, data_dir):
    """The send function for MAIL_SENDER; the outbox if it is unset."""
    if not module_name or module_name == "outbox":
        return partial(outbox.send, data_dir=data_dir)
    try:
        send = importlib.import_module(module_name).send
    except Exception as e:
        raise StartupError(f"MAIL_SENDER: cannot load send() from module {module_name!r}: {e}")
    if not callable(send):
        raise StartupError(f"MAIL_SENDER: {module_name}.send is not a function")
    return send


def withdraw(db, about, kind=None):
    """Drop unsent mail labelled `about` (optionally only one kind) that is now out of date.

    Returns how many were dropped.
    """
    dropped = 0
    for row in db.execute("SELECT id, message FROM mail WHERE about = ? AND gave_up = 0", (about,)).fetchall():
        if kind is None or json.loads(row["message"])["kind"] == kind:
            db.execute("DELETE FROM mail WHERE id = ?", (row["id"],))
            dropped += 1
    return dropped


def discard(db, address):
    """Forget all unsent and failed mail to `address`, for erasing a member."""
    for row in db.execute("SELECT id, message FROM mail").fetchall():
        if emails.key(json.loads(row["message"])["to"]) == emails.key(address):
            db.execute("DELETE FROM mail WHERE id = ?", (row["id"],))


def failures(db):
    """Mail that has failed at least once. No bodies: they can hold login links."""
    result = []
    for row in db.execute("SELECT * FROM mail WHERE attempts > 0 OR gave_up = 1 ORDER BY id"):
        message = json.loads(row["message"])
        result.append({
            "to": message["to"], "subject": message["subject"], "kind": message["kind"],
            "created_at": row["created_at"], "attempts": row["attempts"],
            "last_error": row["last_error"], "gave_up": bool(row["gave_up"]),
        })
    return result


class Mailer:
    def __init__(self, store, clock, config, send, wording):
        self._store = store
        self._clock = clock
        self._config = config
        self._send = send
        self._wait_on_flush = getattr(send, "func", None) is outbox.send
        self._wording = wording
        self._cond = threading.Condition()
        self._requested = self._served = 0

    def queue(self, db, kind, to, values=None, reply_to=None, expires_at=None, about=None):
        """Save an email of `kind` (a template name) to be sent.

        values fill the placeholders; datetimes are written in club time. Give
        reply_to (a list) on trip mail, and expires_at where the email is
        pointless after some time (reminders and offers: the trip's start).
        """
        values = {name: format_local(value, self._config.timezone) if isinstance(value, datetime) else value
                  for name, value in (values or {}).items()}
        subject, body = templates.render(self._wording, kind, values)
        now = self._clock.now()
        message = {"id": f"{now:%Y%m%dT%H%M%S}-{secrets.token_hex(8)}",
                   "to": to, "subject": subject, "body": body, "kind": kind}
        if reply_to is not None:
            message["reply_to"] = list(reply_to)
        db.execute("INSERT INTO mail (message, about, created_at, expires_at, next_attempt_at) "
                   "VALUES (?, ?, ?, ?, ?)",
                   (json.dumps(message), about, to_iso(now),
                    to_iso(expires_at) if expires_at else None, to_iso(now)))

    def start(self):
        threading.Thread(target=self._loop, name="mail", daemon=True).start()

    def flush(self, timeout=1.0):
        """Start delivering the mail queued so far.

        For the outbox, also wait (briefly) until it is written. A real mail
        service is not waited for: a slower reply to a login request would show
        that the address belongs to a member.
        """
        with self._cond:
            self._requested += 1
            wanted = self._requested
            self._cond.notify_all()
            if self._wait_on_flush:
                self._cond.wait_for(lambda: self._served >= wanted, timeout)

    def _loop(self):
        while True:
            with self._cond:
                self._cond.wait_for(lambda: self._requested > self._served, POLL_SECONDS)
                serving = self._requested
            try:
                self.deliver_due()
            except Exception:
                log.exception("mail delivery failed")
            with self._cond:
                self._served = serving
                self._cond.notify_all()

    def deliver_due(self):
        with self._store.transaction() as db:
            due = [row["id"] for row in db.execute(
                "SELECT id FROM mail WHERE gave_up = 0 AND next_attempt_at <= ? ORDER BY id",
                (to_iso(self._clock.now()),))]
        for mail_id in due:
            self._deliver(mail_id)

    def _deliver(self, mail_id):
        now = self._clock.now()
        with self._store.transaction() as db:
            row = db.execute("SELECT * FROM mail WHERE id = ?", (mail_id,)).fetchone()
            if row is None:  # withdrawn meanwhile
                return
            retry_until = parse_iso(row["created_at"]) + timedelta(hours=self._config.mail_retry_hours)
            expired = row["expires_at"] is not None and row["expires_at"] <= to_iso(now)
            # Mail never yet tried gets one go however late it is.
            if expired or (row["attempts"] and now > retry_until):
                db.execute("UPDATE mail SET gave_up = 1, last_error = COALESCE(last_error, ?) WHERE id = ?",
                           ("too late to send", mail_id))
                return

        # Sent outside any transaction, so a slow mail service blocks no requests.
        # Being killed between sending and deleting means one repeat, same id.
        try:
            self._send(json.loads(row["message"]))
        except Exception as e:
            attempts = row["attempts"] + 1
            wait = min(timedelta(minutes=2 ** min(attempts - 1, 10)), LONGEST_BACKOFF)
            gave_up = now >= retry_until
            log.warning("email %s not sent (attempt %d%s): %s",
                        mail_id, attempts, ", giving up" if gave_up else "", e)
            with self._store.transaction() as db:
                db.execute("UPDATE mail SET attempts = ?, last_error = ?, next_attempt_at = ?, gave_up = ? "
                           "WHERE id = ?",
                           (attempts, f"{type(e).__name__}: {e}"[:500], to_iso(min(now + wait, max(retry_until, now))),
                            int(gave_up), mail_id))
        else:
            with self._store.transaction() as db:
                db.execute("DELETE FROM mail WHERE id = ?", (mail_id,))
