"""Trips: setting them up, changing and cancelling them, and showing them."""

from . import bookings, clock, members, notices
from .errors import Refused


def get(ctx, trip_id):
    trip = ctx.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if trip is None:
        raise Refused(404, "No such trip")
    return trip


def _clean_start(ctx, value):
    try:
        moment = clock.parse(value)
    except (ValueError, OverflowError):
        raise Refused(400, "'starts_at' must be a time such as 2027-05-01T08:00:00Z") from None
    if moment <= ctx.now:
        raise Refused(400, "'starts_at' must be in the future")
    return clock.format(moment)


def _clean_places(value):
    if type(value) is not int or not 1 <= value <= 10000:
        raise Refused(400, "'places' must be a whole number, 1 or more")
    return value


def create(ctx, organiser, data):
    trip_id = ctx.run(
        "INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)",
        members.clean_text(data.get("title"), "title"),
        _clean_start(ctx, data.get("starts_at")),
        _clean_places(data.get("places"))).lastrowid
    ctx.run("INSERT INTO contacts VALUES (?, ?)", trip_id, organiser["id"])
    return trip_id


def _set_contacts(ctx, trip_id, ids):
    if not isinstance(ids, list):
        raise Refused(400, "'contacts' must be a list of organiser ids")
    for member_id in ids:
        if not members.get_active(ctx, member_id)["organiser"]:
            raise Refused(400, "Only organisers can be trip contacts")
    ctx.run("DELETE FROM contacts WHERE trip_id = ?", trip_id)
    for member_id in set(ids):
        ctx.run("INSERT INTO contacts VALUES (?, ?)", trip_id, member_id)


def change(ctx, trip_id, data):
    old = get(ctx, trip_id)
    if old["cancelled"]:
        raise Refused(409, "This trip has been cancelled")
    title, starts_at, places = old["title"], old["starts_at"], old["places"]
    if "title" in data:
        title = members.clean_text(data["title"], "title")
    if "places" in data:
        places = _clean_places(data["places"])
    if "starts_at" in data:
        # Sending back the current time is not a change, even for a past trip.
        try:
            same = clock.format(clock.parse(data["starts_at"])) == old["starts_at"]
        except (ValueError, OverflowError):
            same = False
        if not same:
            starts_at = _clean_start(ctx, data["starts_at"])
    moved = starts_at != old["starts_at"]
    if (moved or places != old["places"]) and ctx.now >= bookings.starts(old):
        raise Refused(409, "This trip has already started")

    ctx.run("UPDATE trips SET title = ?, starts_at = ?, places = ? WHERE id = ?",
            title, starts_at, places, trip_id)
    if "contacts" in data:
        _set_contacts(ctx, trip_id, data["contacts"])

    trip = get(ctx, trip_id)
    if moved:
        # Everyone going is reminded again, for the new time.
        ctx.run("DELETE FROM reminders_sent WHERE trip_id = ?", trip_id)
        for status in ("going", "waiting"):
            for booking in bookings.in_status(ctx, trip_id, status):
                notices.time_changed(ctx, booking, trip, old)
    bookings.fill_places(ctx, trip, newly_freed=places > old["places"])


def cancel(ctx, trip_id):
    trip = get(ctx, trip_id)
    if trip["cancelled"]:
        return
    if ctx.now >= bookings.starts(trip):
        raise Refused(409, "This trip has already started")
    ctx.run("UPDATE trips SET cancelled = 1 WHERE id = ?", trip_id)
    for status in ("going", "waiting"):
        for booking in bookings.in_status(ctx, trip_id, status):
            notices.cancelled(ctx, booking, trip)


def _summary(ctx, trip, viewer):
    result = {"id": trip["id"], "title": trip["title"], "starts_at": trip["starts_at"],
              "places": trip["places"], "places_taken": bookings.places_taken(ctx, trip["id"]),
              "cancelled": bool(trip["cancelled"])}
    mine = bookings.find(ctx, trip["id"], viewer["id"])
    if mine:
        result["my_booking"] = bookings.status_of(ctx, mine)
        if mine["guest_name"]:
            result["my_booking"]["guest_name"] = mine["guest_name"]
    return result


def short_name(name):
    """'Mary Jane Osborne' -> 'Mary O.'"""
    words = name.split()
    return f"{words[0]} {words[-1][0].upper()}." if len(words) > 1 else name


def _full_entry(booking):
    entry = {"member_id": booking["member_id"], "name": booking["name"], "phone": booking["phone"]}
    if booking["guest_name"]:
        entry["guest_name"] = booking["guest_name"]
    return entry


def _short_entries(going, viewer):
    """What a fellow walker may see: short names only, no ids or phone numbers."""
    entries = []
    for booking in going:
        if booking["member_id"] == viewer["id"]:
            continue
        entry = {"name": short_name(booking["name"])}
        if booking["guest_name"]:
            entry["guest_name"] = short_name(booking["guest_name"])
        entries.append(entry)
    return entries


def view(ctx, trip_id, viewer):
    trip = get(ctx, trip_id)
    result = _summary(ctx, trip, viewer)
    going = bookings.in_status(ctx, trip_id, "going")
    if viewer["organiser"]:
        result["going"] = [_full_entry(b) for b in going]
        result["waiting"] = [_full_entry(b) for b in bookings.in_status(ctx, trip_id, "waiting")]
        result["contacts"] = [row["member_id"] for row in ctx.all(
            "SELECT member_id FROM contacts WHERE trip_id = ? ORDER BY member_id", trip_id)]
    elif result.get("my_booking", {}).get("status") == "going":
        result["going"] = _short_entries(going, viewer)
    return result


def listing(ctx, viewer, include_past):
    since = "" if include_past else clock.format(ctx.now)
    trips = ctx.all("SELECT * FROM trips WHERE starts_at > ? ORDER BY starts_at, id", since)
    return [_summary(ctx, trip, viewer) for trip in trips]
