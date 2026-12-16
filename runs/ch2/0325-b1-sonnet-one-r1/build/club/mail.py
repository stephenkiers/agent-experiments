"""Outgoing mail: queued with the change that caused it, sent afterwards.

Queuing in the same transaction means mail is never lost or invented by a crash, and a
mail service that is down never stops a booking. deliver() does the sending.
"""
import importlib
import json
import logging
import os
from datetime import timedelta
from pathlib import Path

from .clock import parse, stamp
from .db import every, one
from .errors import StartupError

log = logging.getLogger("club")

DROPOUT_INSTRUCTIONS = ("To drop out, open the trip in the club's booking pages and choose "
                        "Drop out, or reply to this email to ask an organiser.")


def club_time(ctx, starts_at):
    local = parse(starts_at).astimezone(ctx.config.zone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


def queue(ctx, kind, to, values, reply_to=None, member_id=None, trip=None):
    subject, body = ctx.templates.render(kind, values)
    ctx.db.execute(
        "INSERT INTO mail (to_addr, subject, body, kind, reply_to, created_at, member_id, trip_id, starts_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (to, subject, body, kind, json.dumps(reply_to) if reply_to else None, stamp(ctx.now),
         member_id, trip["id"] if trip else None, trip["starts_at"] if trip else None))


def reply_addresses(ctx, trip_id):
    """A trip's contacts, or the club contact if it has none."""
    rows = every(ctx.db,
                 "SELECT m.email FROM contacts c JOIN members m ON m.id = c.member_id "
                 "WHERE c.trip_id = ? AND m.active AND m.email IS NOT NULL ORDER BY m.id", trip_id)
    fallback = ctx.club_contact()
    return [row["email"] for row in rows] or ([fallback] if fallback else [])


def about_trip(ctx, kind, trip, member_id, **extra):
    """Email one member about one trip."""
    member = one(ctx.db, "SELECT * FROM members WHERE id = ?", member_id)
    if not member or not member["active"] or not member["email"]:
        return
    booking = one(ctx.db, "SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                  trip["id"], member_id)
    status, position, guest = "You are not booked on this trip.", "", ""
    if booking:
        if booking["guest_name"]:
            guest = f"Your guest: {booking['guest_name']}."
        if booking["status"] == "going":
            status = "You have a place."
        else:
            position = one(ctx.db, "SELECT COUNT(*) AS n FROM bookings WHERE trip_id = ? AND "
                                   "status = 'waiting' AND seq <= ?", trip["id"], booking["seq"])["n"]
            status = f"You are number {position} on the waiting list."
    values = {"name": member["name"], "title": trip["title"],
              "starts_at": club_time(ctx, trip["starts_at"]), "status": status,
              "position": position, "guest_name": guest,
              "dropout_instructions": DROPOUT_INSTRUCTIONS, **extra}
    queue(ctx, kind, member["email"], values, reply_addresses(ctx, trip["id"]), member_id, trip)


def notify_contacts(ctx, trip, member_id, happened):
    """Tell the trip's contacts about a late change, so they can phone people."""
    member = one(ctx.db, "SELECT name FROM members WHERE id = ?", member_id)
    addresses = reply_addresses(ctx, trip["id"])
    for address in addresses:
        contact = one(ctx.db, "SELECT name FROM members WHERE email = ? AND active", address)
        values = {"name": contact["name"] if contact else "organiser", "member_name": member["name"],
                  "status": happened, "title": trip["title"],
                  "starts_at": club_time(ctx, trip["starts_at"])}
        queue(ctx, "contact_notice", address, values, addresses, member_id, trip)


class OutboxSender:
    """The default: one JSON file per email in DATA_DIR/outbox/."""

    def __init__(self, data_dir):
        self._folder = Path(data_dir) / "outbox"
        self._folder.mkdir(parents=True, exist_ok=True)

    def send(self, message, mail_id):
        # Named after the queue entry, so a resend after a crash overwrites rather than duplicates.
        target = self._folder / f"{mail_id:08d}.json"
        partial = target.with_suffix(".tmp")
        partial.write_text(json.dumps(message, indent=2), encoding="utf-8")
        os.replace(partial, target)


class ModuleSender:
    """MAIL_SENDER names a Python module with send(message)."""

    def __init__(self, name):
        try:
            self._send = importlib.import_module(name).send
            if not callable(self._send):
                raise TypeError("send is not a function")
        except Exception as error:
            raise StartupError(f"setting MAIL_SENDER: cannot use module {name!r}: {error}")

    def send(self, message, mail_id):
        self._send(message)


def _is_stale(ctx, mail):
    """Reminders and offers that no longer mean anything are not sent."""
    now = stamp(ctx.now)
    if mail["kind"] == "login":
        return parse(mail["created_at"]) + timedelta(days=ctx.config.login_link_days) <= ctx.now
    if mail["kind"] not in ("reminder", "offer"):
        return False
    if mail["starts_at"] <= now:
        return True
    if not mail["attempts"]:
        return False
    # A retry: check that things have not moved on since it was written.
    current = one(ctx.db,
                  "SELECT b.status FROM bookings b JOIN trips t ON t.id = b.trip_id WHERE b.trip_id = ? "
                  "AND b.member_id = ? AND t.starts_at = ? AND NOT t.cancelled",
                  mail["trip_id"], mail["member_id"], mail["starts_at"])
    return not current or current["status"] != ("going" if mail["kind"] == "reminder" else "waiting")


def deliver(app):
    """Try every email that is due. The database is not locked while sending."""
    with app.context() as ctx:
        due = []
        for mail in every(ctx.db, "SELECT * FROM mail WHERE NOT gave_up AND "
                                  "(next_try IS NULL OR next_try <= ?) ORDER BY id", stamp(ctx.now)):
            if not _is_stale(ctx, mail):
                due.append(dict(mail))
            elif mail["attempts"]:
                ctx.db.execute("UPDATE mail SET gave_up = 1 WHERE id = ?", (mail["id"],))
            else:
                ctx.db.execute("DELETE FROM mail WHERE id = ?", (mail["id"],))
    for mail in due:
        message = {"to": mail["to_addr"], "subject": mail["subject"], "body": mail["body"],
                   "kind": mail["kind"]}
        if mail["reply_to"]:
            message["reply_to"] = json.loads(mail["reply_to"])
        try:
            app.sender.send(message, mail["id"])
        except Exception as error:
            log.warning("mail %s (%s) failed: %s", mail["id"], mail["kind"], error)
            _failed(app, mail, f"{type(error).__name__}: {error}")
        else:
            with app.context() as ctx:
                ctx.db.execute("DELETE FROM mail WHERE id = ?", (mail["id"],))


def _failed(app, mail, error):
    with app.context() as ctx:
        attempts = mail["attempts"] + 1
        deadline = parse(mail["created_at"]) + timedelta(hours=ctx.config.mail_retry_hours)
        # Wait 1, 2, 4 ... up to 60 minutes, with a last try at the deadline.
        next_try = min(ctx.now + timedelta(minutes=min(2 ** min(attempts - 1, 6), 60)), deadline)
        ctx.db.execute("UPDATE mail SET attempts = ?, last_error = ?, next_try = ?, gave_up = ? WHERE id = ?",
                       (attempts, error[:500], stamp(next_try), ctx.now >= deadline, mail["id"]))


def failures(ctx):
    """For organisers. Bodies are left out so that login links are not exposed."""
    return [{"to": m["to_addr"], "subject": m["subject"], "kind": m["kind"],
             "created_at": m["created_at"], "attempts": m["attempts"],
             "last_error": m["last_error"], "gave_up": bool(m["gave_up"])}
            for m in every(ctx.db, "SELECT * FROM mail WHERE attempts > 0 OR gave_up ORDER BY id")]
