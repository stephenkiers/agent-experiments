"""Setting trips up, changing them and showing them."""
from . import bookings, clock, history, members, notices
from .db import insert
from .errors import Refused


def get(conn, trip_id):
    trip = None
    if trip_id < 2**62:
        trip = conn.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    if trip is None:
        raise Refused("There is no such trip.", 404)
    return trip


def _clean_start(app, value):
    try:
        starts_at = clock.stamp(clock.parse(value))
    except (ValueError, OverflowError):
        raise Refused("starts_at must be a time like 2027-05-01T08:00:00Z.", 400)
    if starts_at <= app.clock.now():
        raise Refused("A trip cannot start in the past.", 400)
    return starts_at


def _clean_places(value):
    if type(value) is not int or not 1 <= value <= 10000:
        raise Refused("places must be a whole number, at least 1.", 400)
    return value


def _clean_contacts(conn, value):
    if not isinstance(value, list):
        raise Refused("contacts must be a list of organisers' member ids.", 400)
    ids = []
    for member_id in value:
        if not members.get_active(conn, member_id)["organiser"]:
            raise Refused("Only organisers can be contacts for a trip.", 400)
        if member_id not in ids:
            ids.append(member_id)
    return ids


def _set_contacts(conn, trip_id, ids):
    conn.execute("DELETE FROM trip_contacts WHERE trip_id = ?", (trip_id,))
    for member_id in ids:
        insert(conn, "trip_contacts", trip_id=trip_id, member_id=member_id)


def create(app, conn, actor, body):
    title = members.clean_line(body.get("title"), "Title")
    starts_at = _clean_start(app, body.get("starts_at"))
    places = _clean_places(body.get("places"))
    contacts = _clean_contacts(conn, body.get("contacts", [actor["id"]]))
    trip_id = insert(conn, "trips", title=title, starts_at=starts_at, places=places,
                     cancelled=0, cancel_reason="")
    _set_contacts(conn, trip_id, contacts)
    history.record(app, conn, "trip_created", actor, trip_id=trip_id, title=title,
                   starts_at=starts_at, places=places)
    return trip_id


def update(app, conn, actor, trip_id, body):
    trip = get(conn, trip_id)
    bookings.require_open(app, trip)
    changes = {}
    if "title" in body:
        changes["title"] = members.clean_line(body["title"], "Title")
    if "starts_at" in body:
        changes["starts_at"] = _clean_start(app, body["starts_at"])
    if "places" in body:
        changes["places"] = _clean_places(body["places"])
    changes = {key: value for key, value in changes.items() if trip[key] != value}
    logged = {key: {"from": trip[key], "to": value} for key, value in changes.items()}

    if "contacts" in body:
        new = _clean_contacts(conn, body["contacts"])
        old = [row["id"] for row in notices.contacts(conn, trip_id)]
        if sorted(new) != old:
            _set_contacts(conn, trip_id, new)
            logged["contacts"] = {"from": old, "to": new}

    free_before = bookings.free_places(conn, trip)
    if changes:
        sets = ", ".join(f"{column} = ?" for column in changes)
        conn.execute(f"UPDATE trips SET {sets} WHERE id = ?", [*changes.values(), trip_id])
    if logged:
        history.record(app, conn, "trip_updated", actor, trip_id=trip_id, changes=logged)
    new_trip = get(conn, trip_id)
    if "starts_at" in changes:
        for status in ("going", "waiting"):
            for booking in bookings.for_trip(conn, trip_id, status):
                notices.tell_member(app, conn, "time_changed", new_trip, booking,
                                    booking["guests"],
                                    old_when=app.settings.friendly(trip["starts_at"]))
    if changes:
        bookings.settle(app, conn, new_trip, free_before)


def cancel(app, conn, actor, trip_id, body):
    trip = get(conn, trip_id)
    bookings.require_open(app, trip)
    reason = body.get("reason") or ""
    if not isinstance(reason, str) or len(reason) > 2000:
        raise Refused("reason must be text of at most 2000 characters.", 400)
    reason = reason.strip()
    conn.execute("UPDATE trips SET cancelled = 1, cancel_reason = ? WHERE id = ?",
                 (reason, trip_id))
    history.record(app, conn, "trip_cancelled", actor, trip_id=trip_id, reason=reason)
    for status in ("going", "waiting"):
        for booking in bookings.for_trip(conn, trip_id, status):
            notices.tell_member(app, conn, "cancelled", trip, booking, booking["guests"],
                                reason=f"Reason: {reason}" if reason else "")


def _short_name(name):
    """Mary O'Brien is shown to other members as Mary O."""
    words = name.split()
    return words[0] if len(words) == 1 else f"{words[0]} {words[-1][0].upper()}."


def _summary(app, conn, trip, viewer):
    view = {"id": trip["id"], "title": trip["title"], "starts_at": trip["starts_at"],
            "starts_at_local": app.settings.short(trip["starts_at"]),
            "places": trip["places"], "places_taken": bookings.places_taken(conn, trip["id"]),
            "cancelled": bool(trip["cancelled"])}
    if trip["cancelled"]:
        view["cancel_reason"] = trip["cancel_reason"]
    mine = bookings.status_of(conn, trip["id"], viewer["id"])
    view["my_status"] = mine["status"]
    if mine["status"]:
        view["my_guests"] = bookings.find(conn, trip["id"], viewer["id"])["guests"]
    if "position" in mine:
        view["position"] = mine["position"]
    return view


def listing(app, conn, viewer, include_past=False):
    """Soonest first. Cancelled trips stay in the list, marked as such."""
    since = "" if include_past else app.clock.now()
    trips = conn.execute("SELECT * FROM trips WHERE starts_at > ? ORDER BY starts_at, id",
                         (since,)).fetchall()
    return [_summary(app, conn, trip, viewer) for trip in trips]


def detail(app, conn, viewer, trip_id):
    """What a person sees of a trip. Phone numbers are for organisers only."""
    trip = get(conn, trip_id)
    view = _summary(app, conn, trip, viewer)
    if viewer["organiser"]:
        for status in ("going", "waiting"):
            view[status] = [
                {"member_id": row["member_id"], "name": row["name"], "phone": row["phone"],
                 "guests": row["guests"],
                 "guest_name": ", ".join(row["guests"]) or None}
                for row in bookings.for_trip(conn, trip_id, status)]
        view["contacts"] = [row["id"] for row in notices.contacts(conn, trip_id)]
    elif view["my_status"] == "going":
        view["going"] = [
            _short_name(row["name"]) + (" + guest" if len(row["guests"]) == 1 else
                                        f" + {len(row['guests'])} guests" if row["guests"] else "")
            for row in bookings.for_trip(conn, trip_id, "going")
            if row["member_id"] != viewer["id"]]
    return view
