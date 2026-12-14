"""Writing emails from templates, queueing them and getting them sent.

An email is queued in the same transaction as the change it reports, so it
cannot be lost, and a mail service that is down never stops a sign-up.
"""
import importlib
import json
import os
import string
import threading

from . import wording
from .clock import local_text

SITE = "https://club.example"
TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "templates")
FIELDS = ("name", "trip_title", "starts_at", "old_starts_at", "meeting_point", "link",
          "position", "reason", "member_name", "news")
# Kinds that must not be sent once they are out of date.
PERISHABLE = ("reminder", "place_offered")


def render(kind, values, log):
    """(subject, body) for a kind of email, falling back to the standard wording."""
    fields = {**dict.fromkeys(FIELDS, ""), **values}
    try:
        with open(os.path.join(TEMPLATE_DIR, f"{kind}.txt"), encoding="utf-8-sig") as handle:
            return _fill(kind, handle.read(), fields)
    except (OSError, ValueError, KeyError) as error:
        log(f"templates/{kind}.txt is broken, standard wording used: {error!r}")
        return _fill(kind, wording.STANDARD[kind], fields)


def _fill(kind, template, fields):
    first, _, rest = template.partition("\n")
    gap, _, body = rest.partition("\n")
    if not first.startswith("Subject:") or gap.strip() or not body.strip():
        raise ValueError("it needs a 'Subject:' line, a blank line, then the message")
    if kind == "login" and "$link" not in body and "${link}" not in body:
        raise ValueError("the login email must contain $link")
    subject = string.Template(first[len("Subject:"):].strip()).substitute(fields)
    body = string.Template(body).substitute(fields)
    return " ".join(subject.split()), body


def trip_reply_to(ctx, trip_id):
    contacts = [row["email"] for row in contacts_of(ctx, trip_id)]
    return contacts or club_reply_to(ctx)


def contacts_of(ctx, trip_id):
    return ctx.all("SELECT m.id, m.email FROM trip_contacts c JOIN members m ON m.id = c.member_id"
                   " WHERE c.trip_id = ? AND m.active = 1 ORDER BY m.id", trip_id)


def club_reply_to(ctx):
    return [ctx.config.club_contact] if ctx.config.club_contact else []


class Mailer:
    """The queue of outgoing mail and whatever delivers it."""

    def __init__(self, data_dir, sender_module, log):
        self.log = log
        self.outbox = os.path.join(data_dir, "outbox")
        self.wake = threading.Event()
        self._sending = threading.Lock()
        # The outbox is quick, so requests deliver to it before replying. A real
        # mail service is only ever called from the background.
        self.immediate = not sender_module
        self._send = None
        if sender_module:
            self._send = getattr(importlib.import_module(sender_module), "send", None)
            if not callable(self._send):
                raise ImportError(f"MAIL_SENDER module {sender_module!r} has no send(message)")
        else:
            os.makedirs(self.outbox, exist_ok=True)

    def queue(self, ctx, kind, to, values, member_id=None, trip=None, reply_to=None):
        values = dict(values)
        values.setdefault("link", f"{SITE}/login")
        if trip is not None:
            values.setdefault("trip_title", trip["title"])
            values.setdefault("starts_at", local_text(trip["starts_at"], ctx.config.zone))
            values.setdefault("meeting_point", trip["meeting_point"] or "not set")
            if reply_to is None:
                reply_to = trip_reply_to(ctx, trip["id"])
        if reply_to is None:
            reply_to = club_reply_to(ctx)
        subject, body = render(kind, values, self.log)
        ctx.run("INSERT INTO mail (recipient, subject, body, kind, reply_to, member_id, trip_id,"
                " trip_starts_at, next_attempt_at) VALUES (?,?,?,?,?,?,?,?,?)",
                to, subject, body, kind, json.dumps(reply_to), member_id,
                trip and trip["id"], trip and trip["starts_at"], ctx.now)

    def deliver_due(self, context):
        """Send everything that is due. `context()` opens a transaction."""
        with self._sending:
            with context() as ctx:
                due = [row["id"] for row in ctx.all(
                    "SELECT id FROM mail WHERE next_attempt_at <= ? ORDER BY id", ctx.now)]
            for mail_id in due:
                self._deliver(context, mail_id)

    def _deliver(self, context, mail_id):
        with context() as ctx:
            row = ctx.one("SELECT * FROM mail WHERE id = ?", mail_id)
            if row is None:
                return
            if row["kind"] in PERISHABLE and _out_of_date(ctx, row):
                ctx.run("DELETE FROM mail WHERE id = ?", mail_id)
                return
        message = {"to": row["recipient"], "subject": row["subject"], "body": row["body"],
                   "kind": row["kind"], "reply_to": json.loads(row["reply_to"])}
        # The database is not locked while sending, so a slow service holds nobody up.
        try:
            if self._send:
                self._send(message)
            else:
                self._write_to_outbox(mail_id, message)
        except Exception as error:
            self._failed(context, mail_id, repr(error))
        else:
            with context() as ctx:
                ctx.run("DELETE FROM mail WHERE id = ?", mail_id)

    def _write_to_outbox(self, mail_id, message):
        # Named after the queue row: if we stop before marking it sent, sending
        # it again overwrites the same file instead of making a second one.
        path = os.path.join(self.outbox, f"{mail_id:08d}.json")
        os.makedirs(self.outbox, exist_ok=True)
        with open(path + ".tmp", "w", encoding="utf-8") as handle:
            json.dump(message, handle, indent=2)
        os.replace(path + ".tmp", path)

    def _failed(self, context, mail_id, error):
        with context() as ctx:
            row = ctx.one("SELECT * FROM mail WHERE id = ?", mail_id)
            if row is None:
                return
            attempts = row["attempts"] + 1
            first = row["first_failed_at"] if row["first_failed_at"] is not None else ctx.now
            deadline = first + ctx.config.mail_retry_hours * 3600
            # 1, 2, 4, 8 ... minutes, at most an hour apart.
            delay = min(60 * 2 ** min(attempts - 1, 10), 3600)
            again = None if ctx.now >= deadline else min(ctx.now + delay, deadline)
            ctx.run("UPDATE mail SET attempts = ?, first_failed_at = ?, last_error = ?,"
                    " next_attempt_at = ? WHERE id = ?",
                    attempts, first, error[:500], again, mail_id)
        self.log(f"mail {mail_id} could not be sent (attempt {attempts}): {error}")


def _out_of_date(ctx, row):
    trip = ctx.one("SELECT * FROM trips WHERE id = ?", row["trip_id"])
    if (trip is None or trip["cancelled"] or trip["starts_at"] <= ctx.now
            or trip["starts_at"] != row["trip_starts_at"]):
        return True
    booking = ctx.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                      row["trip_id"], row["member_id"])
    if booking is None:
        return True
    if row["kind"] == "reminder":
        return booking["status"] != "going"
    return not booking["offered"]


def failures(ctx):
    return ctx.all("SELECT * FROM mail WHERE attempts > 0 ORDER BY id")
