"""Writing emails from the templates, queueing them and delivering them.

A message is queued in the same transaction as the change it reports, and sent
afterwards, so a mail failure never loses a sign-up.
"""
import json
import logging
import secrets
import threading
from pathlib import Path
from string import Template

from . import clock

log = logging.getLogger("club")

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"

KINDS = (
    "login", "reminder", "signed_up", "signed_up_by_organiser", "waitlisted",
    "waitlisted_by_organiser", "dropped_out", "dropped_out_by_organiser", "guest_added",
    "guest_added_by_organiser", "guest_removed", "guest_removed_by_organiser", "promoted",
    "place_free", "cancelled", "time_changed", "title_changed", "meeting_point_changed",
    "contact_dropout", "contact_place_free", "contact_accepted",
)


def render(kind, values):
    """Return (subject, body) from templates/<kind>.txt, whose first line is the subject."""
    try:
        text = (TEMPLATES / f"{kind}.txt").read_text(encoding="utf-8-sig", errors="replace")
    except OSError as error:
        log.error("cannot read the %s template: %s", kind, error)
        text = f"Subject: Walking club: {kind.replace('_', ' ')}\n\n$title $when"
    first, _, rest = text.partition("\n")
    subject = Template(first.removeprefix("Subject:").strip()).safe_substitute(values)
    body = Template(rest.lstrip("\n")).safe_substitute(values)
    # Whatever the wording, a login email is useless without its link.
    if kind == "login" and values["link"] not in body:
        body += f"\n{values['link']}\n"
    return " ".join(subject.split()), body


def club_contact(ctx):
    if ctx.settings["club_contact"].strip():
        return ctx.settings["club_contact"].strip()
    row = ctx.one(
        "SELECT email FROM members WHERE active AND organiser ORDER BY "
        "id = (SELECT value FROM meta WHERE key = 'first_organiser') DESC, id LIMIT 1")
    return row["email"]


def trip_contacts(ctx, trip_id):
    return ctx.all(
        "SELECT m.* FROM trip_contacts c JOIN members m ON m.id = c.member_id "
        "WHERE c.trip_id = ? AND m.active AND m.organiser ORDER BY m.id", trip_id)


def queue(ctx, kind, to, member_id=None, trip=None, about_member_id=None, **values):
    reply_to = None
    if trip is not None:
        reply_to = [m["email"] for m in trip_contacts(ctx, trip["id"])] or [club_contact(ctx)]
        details = [f"Trip: {trip['title']}", f"When: {ctx.long_time(trip['starts_at'])}"]
        if trip["meeting_point"]:
            details.append(f"Meeting point: {trip['meeting_point']}")
        if trip["description"]:
            details.append(f"\n{trip['description']}")
        values = {"title": trip["title"], "when": ctx.long_time(trip["starts_at"]),
                  "details": "\n".join(details), **values}
    subject, body = render(kind, values)
    ctx.run(
        "INSERT INTO mail (key, member_id, about_member_id, trip_id, time_version, recipient, "
        "subject, body, kind, reply_to, created_at, next_attempt_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        secrets.token_hex(6), member_id, about_member_id,
        trip["id"] if trip is not None else None,
        trip["time_version"] if trip is not None else None,
        to, subject, body, kind, json.dumps(reply_to) if reply_to else None, ctx.now, ctx.now)


def failures(ctx):
    """Mail that has failed at least once and not yet got through. No bodies: they hold login links."""
    return [{
        "id": row["id"], "to": row["recipient"], "subject": row["subject"], "kind": row["kind"],
        "created_at": clock.iso(row["created_at"]),
        "created_at_local": ctx.short_time(row["created_at"]),
        "attempts": row["attempts"], "last_error": row["last_error"],
        "gave_up": bool(row["gave_up"]),
    } for row in ctx.all("SELECT * FROM mail WHERE attempts > 0 ORDER BY id")]


class Mailer:
    def __init__(self, store, sender):
        self.store = store
        self.sender = sender
        self.wake = threading.Event()
        self._sending = threading.Lock()

    def after_change(self):
        """Call once a transaction that may have queued mail has committed."""
        if getattr(self.sender, "immediate", False):
            self.deliver()
        else:
            self.wake.set()

    def deliver(self):
        with self._sending:
            with self.store.begin() as ctx:
                due = [row["id"] for row in ctx.all(
                    "SELECT id FROM mail WHERE NOT gave_up AND next_attempt_at <= ? ORDER BY id",
                    ctx.now)]
            for mail_id in due:
                self._deliver_one(mail_id)

    def _deliver_one(self, mail_id):
        with self.store.begin() as ctx:
            row = ctx.one("SELECT * FROM mail WHERE id = ?", mail_id)
            if row is None or self._drop_if_stale(ctx, row):
                return
        message = {"id": row["key"], "created_at": row["created_at"], "to": row["recipient"],
                   "subject": row["subject"], "body": row["body"], "kind": row["kind"]}
        if row["reply_to"]:
            message["reply_to"] = json.loads(row["reply_to"])
        try:
            self.sender.send(message)
        except Exception as error:
            log.error("could not send %s mail %s: %s", row["kind"], mail_id, error)
            self._note_failure(row, str(error))
            return
        with self.store.begin() as ctx:
            ctx.run("DELETE FROM mail WHERE id = ?", mail_id)

    def _note_failure(self, row, error):
        with self.store.begin() as ctx:
            attempts = row["attempts"] + 1
            deadline = row["created_at"] + ctx.settings["mail_retry_hours"] * 3600
            # Wait 1, 2, 4 ... up to 60 minutes, with a last try at the deadline.
            next_try = min(ctx.now + 60 * min(60, 2 ** min(attempts - 1, 6)), deadline)
            ctx.run(
                "UPDATE mail SET attempts = ?, last_error = ?, next_attempt_at = ?, gave_up = ? "
                "WHERE id = ?",
                attempts, error[:500], next_try, ctx.now >= deadline, row["id"])

    def _drop_if_stale(self, ctx, row):
        """A delayed reminder must not go out once it is no longer true."""
        if row["kind"] != "reminder":
            return False
        trip = ctx.one("SELECT * FROM trips WHERE id = ?", row["trip_id"])
        booking = ctx.one(
            "SELECT 1 FROM bookings WHERE trip_id = ? AND member_id = ? AND status = 'going'",
            row["trip_id"], row["member_id"])
        if (booking and not trip["cancelled"] and trip["starts_at"] > ctx.now
                and trip["time_version"] == row["time_version"]):
            return False
        ctx.run("DELETE FROM mail WHERE id = ?", row["id"])
        # They never got it, so they are still owed one if they come back.
        ctx.run("DELETE FROM reminders WHERE trip_id = ? AND member_id = ? AND time_version = ?",
                row["trip_id"], row["member_id"], row["time_version"])
        return True
