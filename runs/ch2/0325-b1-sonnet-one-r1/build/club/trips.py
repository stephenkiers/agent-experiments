"""Setting trips up, changing them, showing them, and reminding people."""
from datetime import datetime, time, timedelta, timezone

from . import bookings, mail, validate
from .clock import parse, stamp
from .db import every, one
from .errors import conflict, invalid, not_found
from .members import short_name


def get_trip(ctx, trip_id):
    trip = one(ctx.db, "SELECT * FROM trips WHERE id = ?", trip_id)
    if not trip:
        raise not_found("trip")
    return trip


def create(ctx, actor, body):
    validate.only(body, "title", "starts_at", "places")
    trip_id = ctx.db.execute(
        "INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)",
        (validate.text(body.get("title"), "title"), validate.future_time(body.get("starts_at"), ctx.now),
         validate.places(body.get("places")))).lastrowid
    ctx.db.execute("INSERT INTO contacts VALUES (?, ?)", (trip_id, actor["id"]))
    ctx.record(actor, "trip_created", trip_id=trip_id)
    return trip_id


def change(ctx, actor, trip_id, body):
    trip = get_trip(ctx, trip_id)
    validate.only(body, "title", "starts_at", "places", "contacts")
    bookings.require_open(ctx, trip)
    new = dict(trip)
    if "title" in body:
        new["title"] = validate.text(body["title"], "title")
    if "places" in body:
        new["places"] = validate.places(body["places"])
    if "starts_at" in body:
        # Sending the current time back unchanged is fine.
        new["starts_at"] = validate.future_time(body["starts_at"], ctx.now)
    changed = any(new[field] != trip[field] for field in ("title", "places", "starts_at"))
    if "contacts" in body:
        changed = _set_contacts(ctx, trip_id, body["contacts"]) or changed
    if not changed:
        return
    ctx.db.execute("UPDATE trips SET title = ?, starts_at = ?, places = ? WHERE id = ?",
                   (new["title"], new["starts_at"], new["places"], trip_id))
    ctx.record(actor, "trip_changed", trip_id=trip_id)
    moved = new["starts_at"] != trip["starts_at"]
    if moved:
        ctx.db.execute("DELETE FROM reminders WHERE trip_id = ?", (trip_id,))
    bookings.settle(ctx, trip_id)
    if moved:
        for row in every(ctx.db, "SELECT member_id FROM bookings WHERE trip_id = ? ORDER BY seq", trip_id):
            mail.about_trip(ctx, "time_changed", new, row["member_id"])


def _set_contacts(ctx, trip_id, wanted):
    if not isinstance(wanted, list) or not all(type(i) is int and 0 < i < 2 ** 62 for i in wanted):
        raise invalid("contacts must be a list of organisers' member ids.")
    wanted = set(wanted)
    for member_id in wanted:
        if not one(ctx.db, "SELECT 1 FROM members WHERE id = ? AND active AND organiser", member_id):
            raise invalid("Only current organisers can be a trip's contacts.")
    before = {r["member_id"] for r in every(ctx.db, "SELECT member_id FROM contacts WHERE trip_id = ?", trip_id)}
    ctx.db.execute("DELETE FROM contacts WHERE trip_id = ?", (trip_id,))
    ctx.db.executemany("INSERT INTO contacts VALUES (?, ?)", [(trip_id, i) for i in sorted(wanted)])
    return wanted != before


def cancel(ctx, actor, trip_id):
    trip = get_trip(ctx, trip_id)
    if trip["cancelled"]:
        return
    if bookings.has_started(ctx, trip):
        raise conflict("trip_started", "This trip has already started.")
    ctx.db.execute("UPDATE trips SET cancelled = 1 WHERE id = ?", (trip_id,))
    ctx.record(actor, "trip_cancelled", trip_id=trip_id)
    for row in every(ctx.db, "SELECT member_id FROM bookings WHERE trip_id = ? ORDER BY seq", trip_id):
        mail.about_trip(ctx, "cancelled", trip, row["member_id"])


def view(ctx, viewer, trip, detail=False):
    """A trip as this viewer may see it. Phones and full names are for organisers only."""
    organiser = bool(viewer["organiser"])
    mine = bookings.get_booking(ctx, trip["id"], viewer["id"])
    if not mine:
        me = {"status": "none"}
    else:
        me = bookings.status_of(ctx, trip["id"], viewer["id"])
        if bookings.offered(ctx, trip, mine):
            me["status"] = "offered"
    contacts = every(ctx.db, "SELECT m.id, m.name FROM contacts c JOIN members m ON m.id = c.member_id "
                             "WHERE c.trip_id = ? ORDER BY m.id", trip["id"])
    shown = {
        "id": trip["id"], "title": trip["title"], "starts_at": trip["starts_at"], "places": trip["places"],
        "places_taken": bookings.places_taken(ctx, trip["id"]), "cancelled": bool(trip["cancelled"]),
        "contacts": [{"member_id": c["id"], "name": c["name"] if organiser else short_name(c["name"])}
                     for c in contacts],
        "me": me,
    }
    if organiser:
        shown["waiting_count"] = sum(bookings.size(b) for b in bookings.listed(ctx, trip["id"], "waiting"))
    if detail and organiser:
        for status in ("going", "waiting"):
            shown[status] = [{"member_id": b["member_id"], "name": b["name"], "phone": b["phone"],
                              "guest_name": b["guest_name"]}
                             for b in bookings.listed(ctx, trip["id"], status)]
    elif detail and mine and mine["status"] == "going":
        shown["going"] = [{"name": short_name(b["name"]) + (" + guest" if b["guest_name"] else "")}
                          for b in bookings.listed(ctx, trip["id"], "going") if b["member_id"] != viewer["id"]]
    return shown


def listing(ctx, viewer, past):
    rows = every(ctx.db, "SELECT * FROM trips WHERE ? OR starts_at > ? ORDER BY starts_at, id",
                 past, stamp(ctx.now))
    return [view(ctx, viewer, trip) for trip in rows]


def reminder_time(ctx, starts_at):
    """reminder_days before the trip, at reminder_hour in the club's own time."""
    zone = ctx.config.zone
    day = parse(starts_at).astimezone(zone).date() - timedelta(days=ctx.config.reminder_days)
    return datetime.combine(day, time(ctx.config.reminder_hour), zone).astimezone(timezone.utc)


def send_due_reminders(ctx):
    """Once per person per start time; includes anyone who got a place after the usual time."""
    due = every(ctx.db,
                "SELECT t.*, b.member_id FROM trips t JOIN bookings b ON b.trip_id = t.id "
                "LEFT JOIN reminders r ON r.trip_id = t.id AND r.member_id = b.member_id "
                "WHERE b.status = 'going' AND r.member_id IS NULL AND NOT t.cancelled AND t.starts_at > ? "
                "ORDER BY t.id, b.seq", stamp(ctx.now))
    for row in due:
        if reminder_time(ctx, row["starts_at"]) <= ctx.now:
            ctx.db.execute("INSERT INTO reminders VALUES (?, ?)", (row["id"], row["member_id"]))
            mail.about_trip(ctx, "reminder", row, row["member_id"])
