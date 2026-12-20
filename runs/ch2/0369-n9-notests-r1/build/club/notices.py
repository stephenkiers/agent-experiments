"""Queues emails. Nothing is sent here: see mail.py for delivery.

Queuing happens in the same transaction as the change being reported, so a
change and its email are saved together or not at all.
"""
import uuid

from . import wording
from .clock import parse_time


def when(ctx, time_text):
    """A time as members read it: club time, 24-hour clock."""
    local = parse_time(time_text).astimezone(ctx.zone)
    return "%s %d %s at %s" % (
        local.strftime("%A"), local.day, local.strftime("%B %Y"), local.strftime("%H:%M"))


def queue(ctx, kind, to_address, values, member_id=None, about_id=None, trip_id=None):
    subject, body = wording.render(kind, values)
    ctx.run("INSERT INTO mail (uid, member_id, about_id, trip_id, to_address, subject, body,"
            " kind, next_try_at) VALUES (?,?,?,?,?,?,?,?,?)",
            uuid.uuid4().hex, member_id, about_id, trip_id, to_address, subject, body,
            kind, ctx.now)


def _trip_values(ctx, trip, name, guest_name):
    return {
        "member_name": name,
        "trip_title": trip["title"],
        "trip_time": when(ctx, trip["starts_at"]),
        "description": trip["description"],
        "guest_name": guest_name or "none",
    }


def about_trip(ctx, kind, trip, member_id, guest_name=None, **extra):
    """Tell one member something about a trip."""
    member = ctx.one("SELECT * FROM members WHERE id=? AND active=1", member_id)
    if member:
        values = {**_trip_values(ctx, trip, member["name"], guest_name), **extra}
        queue(ctx, kind, member["email"], values, member_id=member_id, trip_id=trip["id"])


def late_dropout(ctx, trip, leaver_id, guest_name=None):
    """Warn the trip's contacts that a place was given up at short notice."""
    leaver = ctx.one("SELECT name FROM members WHERE id=?", leaver_id)
    values = _trip_values(ctx, trip, leaver["name"], guest_name)
    contacts = ctx.all(
        "SELECT m.id, m.email FROM trip_contacts c JOIN members m ON m.id=c.member_id"
        " WHERE c.trip_id=? AND m.active=1", trip["id"])
    recipients = [(row["id"], row["email"]) for row in contacts]
    if not recipients and ctx.settings["club_contact"]:
        recipients = [(None, ctx.settings["club_contact"])]
    for member_id, address in recipients:
        if member_id != leaver_id:
            queue(ctx, "late_dropout", address, values,
                  member_id=member_id, about_id=leaver_id, trip_id=trip["id"])


def discard(ctx, trip_id, member_id=None, kinds=("reminder", "offer", "place_free")):
    """Drop unsent mail that is no longer true.

    A reminder that never left is forgotten too, so it can be queued again.
    """
    marks = ",".join("?" * len(kinds))
    sql = "FROM mail WHERE trip_id=? AND kind IN (%s)" % marks
    args = [trip_id, *kinds]
    if member_id is not None:
        sql += " AND member_id=?"
        args.append(member_id)
    for row in ctx.all("SELECT member_id " + sql + " AND kind='reminder'", *args):
        ctx.run("DELETE FROM reminders WHERE trip_id=? AND member_id=? AND schedule_version="
                "(SELECT schedule_version FROM trips WHERE id=?)",
                trip_id, row["member_id"], trip_id)
    ctx.run("DELETE " + sql, *args)
