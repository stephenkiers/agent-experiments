"""Writing emails, sending them, and retrying the ones that fail.

Mail is queued in the same transaction as the change that caused it, so neither
can be lost without the other. It is sent afterwards, outside the transaction.

How it leaves the building is chosen by the ``MAIL_SENDER`` environment
variable: ``outbox`` (the default) or ``some.module:function``. A sender is
called with ``(data_dir)`` and returns a function taking one message dict
(``id``, ``to``, ``subject``, ``body``, ``kind``, ``reply_to``) which raises an
exception if the message could not be sent.
"""
import importlib
import json
import logging
import os
import threading
from datetime import timedelta
from pathlib import Path

from . import timeutil
from .errors import StartupError

log = logging.getLogger(__name__)


def outbox_sender(data_dir):
    folder = Path(data_dir) / "outbox"

    def send(message):
        folder.mkdir(parents=True, exist_ok=True)
        # Named after the message, so a resend after a crash does not make a copy.
        name = f"{message['id']:08d}-{message['kind']}.json"
        partial = folder / f".{name}.tmp"
        content = {key: value for key, value in message.items() if key != "id"}
        partial.write_text(json.dumps(content, indent=2), encoding="utf-8")
        os.replace(partial, folder / name)

    return send


def load_sender(setting, data_dir):
    if setting in ("", "outbox"):
        return outbox_sender(data_dir)
    module, _, name = setting.partition(":")
    try:
        return getattr(importlib.import_module(module), name)(data_dir)
    except Exception as error:
        raise StartupError(f"MAIL_SENDER={setting!r} cannot be used: {error}")


# ---- queuing ---------------------------------------------------------------

def club_contact(ctx):
    """Where replies go when a trip has no contacts."""
    if ctx.config.club_contact:
        return ctx.config.club_contact
    row = ctx.one(
        "SELECT email FROM members WHERE active AND organiser ORDER BY"
        " id != (SELECT CAST(value AS INTEGER) FROM meta WHERE key = 'first_organiser'), id")
    return row["email"] if row else ""


def trip_contacts(ctx, trip_id):
    return ctx.all("SELECT m.* FROM trip_contacts c JOIN members m ON m.id = c.member_id"
                   " WHERE c.trip_id = ? AND m.active AND m.organiser ORDER BY m.id", trip_id)


def trip_fields(ctx, trip):
    description = trip["description"]
    return {
        "trip": trip["title"],
        "when": ctx.when(trip["starts_at"]),
        "description": description,
        "details": f"\n{description}\n" if description else "",
    }


def queue(ctx, kind, member=None, address=None, trip=None, booking_id=None,
          token_hash=None, **fields):
    """Queue one email to a member, or to a bare address such as the club's."""
    if trip is not None:
        fields = {**trip_fields(ctx, trip), **fields}
    fields.setdefault("name", member["name"] if member else "organisers")
    subject, body = ctx.templates.render(kind, fields)
    ctx.run("INSERT INTO mail (member_id, address, kind, subject, body, trip_id,"
            " booking_id, token_hash, starts_at, created) VALUES (?,?,?,?,?,?,?,?,?,?)",
            member["id"] if member else None,
            member["email"] if member else address,
            kind, " ".join(subject.split()), body,
            trip["id"] if trip else None, booking_id, token_hash,
            trip["starts_at"] if trip else None, timeutil.stamp(ctx.now))


def queue_to_contacts(ctx, kind, trip, **fields):
    contacts = trip_contacts(ctx, trip["id"])
    for contact in contacts:
        queue(ctx, kind, member=contact, trip=trip, **fields)
    if not contacts:
        queue(ctx, kind, address=club_contact(ctx), trip=trip, **fields)


# ---- delivery --------------------------------------------------------------

def _still_wanted(ctx, row):
    """False once sending this mail would be pointless or wrong."""
    if row["member_id"] is not None:
        member = ctx.one("SELECT active FROM members WHERE id = ?", row["member_id"])
        if not member or not member["active"]:
            return False
    kind = row["kind"]
    if kind == "login":
        return bool(ctx.one("SELECT 1 FROM login_tokens WHERE hash = ? AND expires > ?",
                            row["token_hash"], timeutil.stamp(ctx.now)))
    if kind not in ("reminder", "offer_held", "offer_late",
                    "contacts_place_free", "contacts_place_taken"):
        return True
    trip = ctx.one("SELECT * FROM trips WHERE id = ?", row["trip_id"])
    if trip["cancelled"] or ctx.started(trip):
        return False
    if kind.startswith("contacts_"):
        return True
    booking = ctx.one("SELECT * FROM bookings WHERE id = ?", row["booking_id"])
    if not booking:
        return False
    if kind == "reminder":
        return booking["status"] == "going" and row["starts_at"] == trip["starts_at"]
    if booking["status"] != "waiting":
        return False
    if kind == "offer_held":
        return booking["hold_until"] is not None
    taken = ctx.one("SELECT COALESCE(SUM(1 + (guest_name IS NOT NULL)), 0) FROM bookings"
                    " WHERE trip_id = ? AND status = 'going'", trip["id"])[0]
    return ctx.in_late_window(trip) and taken < trip["places"]


def _drop_if_stale(ctx, row):
    """Give up on mail that is no longer wanted. True if it was."""
    if _still_wanted(ctx, row):
        return False
    if row["attempts"]:  # organisers can see it never arrived
        ctx.run("UPDATE mail SET status = 'not_sent' WHERE id = ?", row["id"])
    else:
        ctx.run("DELETE FROM mail WHERE id = ?", row["id"])
    return True


def drop_stale(ctx):
    for row in ctx.all("SELECT * FROM mail WHERE status = 'pending'"):
        _drop_if_stale(ctx, row)


class Mailer:
    def __init__(self, app, sender):
        self._app = app
        self._send = sender
        self._lock = threading.Lock()

    def flush(self, retries=True):
        """Send everything that is due. A failure never undoes the action behind it.

        Requests pass ``retries=False`` so that they are not held up by old mail.
        """
        with self._lock:
            with self._app.context() as ctx:
                drop_stale(ctx)
                due = [row["id"] for row in ctx.all(
                    "SELECT id FROM mail WHERE status = 'pending'"
                    " AND (next_try IS NULL OR (? AND next_try <= ?)) ORDER BY id",
                    retries, timeutil.stamp(ctx.now))]
            for mail_id in due:
                self._deliver(mail_id)

    def _deliver(self, mail_id):
        with self._app.context() as ctx:
            row = ctx.one("SELECT * FROM mail WHERE id = ? AND status = 'pending'", mail_id)
            if row is None or _drop_if_stale(ctx, row):
                return
            limit = timedelta(hours=ctx.config.mail_retry_hours)
            if row["first_failed"] and ctx.now > timeutil.parse(row["first_failed"]) + limit:
                ctx.run("UPDATE mail SET status = 'failed' WHERE id = ?", mail_id)
                return
            message = self._message(ctx, row)
        try:
            self._send(message)
        except Exception as error:
            log.error("Could not send %s mail %s: %s", row["kind"], mail_id, error)
            self._failed(mail_id)
        else:
            with self._app.context() as ctx:
                ctx.run("DELETE FROM mail WHERE id = ?", mail_id)

    def _message(self, ctx, row):
        address = row["address"]
        if row["member_id"] is not None:  # follow a corrected email address
            address = ctx.one("SELECT email FROM members WHERE id = ?",
                              row["member_id"])["email"]
        reply_to = []
        if row["trip_id"] is not None:
            reply_to = [c["email"] for c in trip_contacts(ctx, row["trip_id"])]
        return {"id": row["id"], "to": address, "subject": row["subject"],
                "body": row["body"], "kind": row["kind"],
                "reply_to": reply_to or [club_contact(ctx)]}

    def _failed(self, mail_id):
        with self._app.context() as ctx:
            first = ctx.one("SELECT first_failed FROM mail WHERE id = ?", mail_id)
            if first is None:
                return
            since = timeutil.parse(first[0]) if first[0] else ctx.now
            next_try = ctx.now + timedelta(minutes=ctx.config.mail_retry_minutes)
            gave_up = next_try > since + timedelta(hours=ctx.config.mail_retry_hours)
            ctx.run("UPDATE mail SET attempts = attempts + 1, first_failed = ?,"
                    " next_try = ?, status = CASE WHEN status = 'pending' AND ?"
                    " THEN 'failed' ELSE status END WHERE id = ?",
                    timeutil.stamp(since), timeutil.stamp(next_try), gave_up, mail_id)


def failures(ctx):
    drop_stale(ctx)
    labels = {"pending": "retrying", "failed": "failed", "not_sent": "not sent"}
    result = []
    for row in ctx.all("SELECT mail.*, members.email AS current FROM mail"
                       " LEFT JOIN members ON members.id = mail.member_id"
                       " WHERE attempts > 0 ORDER BY mail.id"):
        result.append({
            "to": row["current"] or row["address"], "subject": row["subject"],
            "kind": row["kind"], "trip_id": row["trip_id"],
            "time": row["first_failed"], "time_local": ctx.when(row["first_failed"]),
            "attempts": row["attempts"], "status": labels[row["status"]],
        })
    return result
