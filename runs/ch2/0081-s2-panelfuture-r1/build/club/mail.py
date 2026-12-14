"""Writing emails (from templates/) and delivering them.

An email is saved in the same transaction as the change it is about, then delivered afterwards.
So a mail service that is down never loses a sign-up, and a killed server never loses an email.
"""
import json
import secrets
import sys
from datetime import timedelta
from pathlib import Path
from string import Template

from . import clock
from .db import insert, update

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"
# Placeholders that are often empty. Their lines disappear when they are.
OPTIONAL = ("guest_name", "position", "accept_alone", "left_out", "old_when")


def render(name, values):
    """Fill in templates/<name>.txt. A line whose placeholder has no value is left out."""
    try:
        source = (TEMPLATES / f"{name}.txt").read_text(encoding="utf-8-sig", errors="replace")
    except OSError as error:
        # A missing file must not stop a sign-up.
        print(f"error: cannot read template {name}: {error}", file=sys.stderr, flush=True)
        source = "Subject: A message from your walking club\n\n$title\n$when\n$link\n"
    values = {**dict.fromkeys(OPTIONAL), **values}
    lines = []
    for line in source.splitlines():
        used = [m.group("named") or m.group("braced") for m in Template.pattern.finditer(line)]
        if any(key in values and values[key] in (None, "") for key in used):
            continue
        lines.append(Template(line).safe_substitute(
            {k: v for k, v in values.items() if v is not None}))
    subject = ""
    if lines and lines[0].lower().startswith("subject:"):
        subject = lines.pop(0)[len("subject:"):].strip()
    return subject, "\n".join(lines).strip() + "\n"


def club_reply_to(config):
    return [config.club_contact] if config.club_contact else []


def reply_to_for(tx, trip_id):
    rows = tx.all("SELECT m.email FROM contacts c JOIN members m ON m.id = c.member_id "
                  "WHERE c.trip_id = ? AND m.active ORDER BY m.id", trip_id)
    return [row["email"] for row in rows] or club_reply_to(tx.config)


def queue(tx, kind, template, member, values, reply_to, expires_at=None, guard=None):
    values = {"name": member["name"], **values}
    subject, body = render(template, values)
    if values.get("link") and values["link"] not in body:
        body += f"\n{values['link']}\n"  # a login mail without its link is useless
    return insert(tx.conn, "mail", uid=secrets.token_hex(6), kind=kind, member_id=member["id"],
                  recipient=member["email"], subject=subject, body=body,
                  reply_to=json.dumps(reply_to), guard=json.dumps(guard or {}),
                  created_at=tx.now_text, expires_at=expires_at)


def about_trip(tx, kind, trip, member_id, template=None, booking=None, **values):
    """Email one member about a trip (`member_id` None means the club's own address).

    `booking` is what must still be true of their place when the mail is finally sent:
    "going", "waiting", "booked" (either), "none", or None for no condition.
    """
    if member_id is None:
        member = {"id": None, "email": tx.config.club_contact, "name": "organisers"}
    else:
        member = tx.one("SELECT * FROM members WHERE id = ? AND active", member_id)
    if member is None or not member["email"]:
        return
    values = {"title": trip["title"], "when": clock.local(trip["starts_at"], tx.config.zone),
              **values}
    guard = {"trip_id": trip["id"], "booking": booking, "time_version": trip["time_version"],
             "cancelled": trip["cancelled"]}
    queue(tx, kind, template or kind, member, values, reply_to_for(tx, trip["id"]),
          expires_at=trip["starts_at"], guard=guard)


def _out_of_date(tx, row):
    if row["expires_at"] and row["expires_at"] <= tx.now_text:
        return True
    if row["member_id"] is not None and not tx.one(
            "SELECT 1 FROM members WHERE id = ? AND active", row["member_id"]):
        return True
    guard = json.loads(row["guard"])
    if "trip_id" not in guard:
        return False
    trip = tx.one("SELECT * FROM trips WHERE id = ?", guard["trip_id"])
    if (trip["time_version"], trip["cancelled"]) != (guard["time_version"], guard["cancelled"]):
        return True
    if row["kind"] == "free_place":
        going = tx.all("SELECT guests FROM bookings WHERE trip_id = ? AND state = 'going'",
                       trip["id"])
        if trip["places"] <= sum(1 + len(json.loads(b["guests"])) for b in going):
            return True  # someone else has it now
    wanted = guard["booking"]
    if wanted is None:
        return False
    found = tx.one("SELECT state FROM bookings WHERE trip_id = ? AND member_id = ?",
                   trip["id"], row["member_id"])
    state = found["state"] if found else "none"
    if wanted == "booked":
        return state == "none"
    return state != wanted


def _next_to_send(app, after_id):
    """The next message that is due, discarding any that no longer make sense."""
    with app.transaction() as tx:
        while True:
            row = tx.one("SELECT * FROM mail WHERE status = 'pending' AND id > ? AND "
                         "(next_attempt_at IS NULL OR next_attempt_at <= ?) ORDER BY id LIMIT 1",
                         after_id, tx.now_text)
            if row is None:
                return None
            if not _out_of_date(tx, row):
                return dict(row)
            after_id = row["id"]
            status = "failed" if row["attempts"] else "discarded"
            update(tx.conn, "mail", row["id"], status=status,
                   error=row["error"] and f"{row['error']} (not retried: no longer current)")
            if row["kind"] == "reminder":
                # Never went out, so it can be written afresh if they take a place again.
                guard = json.loads(row["guard"])
                tx.run("DELETE FROM reminders WHERE trip_id = ? AND member_id = ? AND "
                       "time_version = ?", guard["trip_id"], row["member_id"],
                       guard["time_version"])


def deliver_pending(app, sender):
    last_id = 0
    while row := _next_to_send(app, last_id):
        last_id = row["id"]
        try:
            sender.send({"id": f"{row['id']:08d}-{row['uid']}", "to": row["recipient"],
                         "subject": row["subject"], "body": row["body"], "kind": row["kind"],
                         "reply_to": json.loads(row["reply_to"])})
        except Exception as error:  # whatever the mail service throws, keep the message
            print(f"error: mail {row['id']} not sent: {error}", file=sys.stderr, flush=True)
            _record_failure(app, row, str(error))
        else:
            with app.transaction() as tx:
                body = "" if row["kind"] == "login" else row["body"]  # don't keep login links
                update(tx.conn, "mail", row["id"], status="sent", body=body, error=None)


def _record_failure(app, row, error):
    with app.transaction() as tx:
        first = row["first_failed_at"] or tx.now_text
        give_up = tx.now - clock.parse(first) >= timedelta(hours=tx.config.mail_retry_hours)
        wait = timedelta(minutes=min(2 ** row["attempts"], 60))
        update(tx.conn, "mail", row["id"], attempts=row["attempts"] + 1, first_failed_at=first,
               next_attempt_at=clock.text(tx.now + wait), error=error,
               status="failed" if give_up else "pending")


def failures(tx):
    rows = tx.all("SELECT * FROM mail WHERE status = 'failed' OR "
                  "(status = 'pending' AND attempts > 0) ORDER BY id")
    return [{"id": r["id"], "to": r["recipient"], "kind": r["kind"], "subject": r["subject"],
             # An organiser must not be able to use someone else's login link.
             "body": "" if r["kind"] == "login" else r["body"],
             "created_at": r["created_at"],
             "created_at_local": clock.local(r["created_at"], tx.config.zone),
             "attempts": r["attempts"], "error": r["error"],
             "retrying": r["status"] == "pending"} for r in rows]
