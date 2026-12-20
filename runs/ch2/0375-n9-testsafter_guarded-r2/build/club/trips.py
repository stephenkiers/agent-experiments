"""Trips: creating, changing, cancelling and showing them."""

from . import booking, clock, notify
from .db import all_rows, one
from .errors import Refused, bad
from .members import clean_text


def clean_start(value, now):
    try:
        start = clock.parse(value)
    except ValueError:
        raise bad("starts_at must be a time such as 2027-05-01T08:00:00Z.") from None
    if start <= now:
        raise bad("The start time must be in the future.")
    return clock.stamp(start)


def clean_places(value):
    if type(value) is not int or not 1 <= value <= 10000:
        raise bad("places must be a whole number, at least 1.")
    return value


def clean_reserve_limit(value):
    if value is None:
        return None
    if type(value) is not int or value < 0:
        raise bad("reserve_limit must be a whole number, 0 or more, or null for no limit.")
    return min(value, 2**63 - 1)  # the largest number the database holds


def clean_fields(body, now):
    fields = {}
    if "title" in body:
        fields["title"] = clean_text(body["title"], "title", required=True)
    if "starts_at" in body:
        fields["starts_at"] = clean_start(body["starts_at"], now)
    if "places" in body:
        fields["places"] = clean_places(body["places"])
    if "reserve_limit" in body:
        fields["reserve_limit"] = clean_reserve_limit(body["reserve_limit"])
    if "meeting_point" in body:
        fields["meeting_point"] = clean_text(body["meeting_point"], "meeting point", limit=200)
    if "description" in body:
        description = body["description"]
        if not isinstance(description, str) or len(description) > 5000:
            raise bad("description must be text of at most 5000 characters.")
        fields["description"] = description.strip()
    return fields


def clean_contacts(conn, value):
    if not isinstance(value, list) or not all(type(i) is int and 0 < i < 2**63 for i in value):
        raise bad("contacts must be a list of organiser member ids.")
    for member_id in value:
        if one(conn, "SELECT 1 FROM members WHERE id = ? AND organiser = 1 AND active = 1",
               member_id) is None:
            raise bad(f"Member {member_id} is not an organiser.")
    return sorted(set(value))


def set_contacts(conn, trip_id, member_ids):
    conn.execute("DELETE FROM contacts WHERE trip_id = ?", (trip_id,))
    conn.executemany("INSERT INTO contacts VALUES (?, ?)", [(trip_id, i) for i in member_ids])


def create(app, conn, body, actor_id, now):
    for needed in ("title", "starts_at", "places"):
        if needed not in body:
            raise bad(f"A trip needs a {needed}.")
    fields = clean_fields(body, now)
    columns = ", ".join(fields)  # names come from clean_fields
    marks = ", ".join("?" for _ in fields)
    trip_id = conn.execute(f"INSERT INTO trips ({columns}) VALUES ({marks})",
                           tuple(fields.values())).lastrowid
    contacts = (clean_contacts(conn, body["contacts"]) if "contacts" in body else [actor_id])
    set_contacts(conn, trip_id, contacts)
    booking.record(conn, now, actor_id, "trip_created", trip_id=trip_id)
    return trip_id


def copy(conn, trip_id, body, actor_id, now):
    """A new trip like an old one, at a new time, with nobody booked on it."""
    old = booking.get_trip(conn, trip_id)
    if "starts_at" not in body:
        raise bad("A trip needs a starts_at.")
    new_id = conn.execute(
        "INSERT INTO trips (title, starts_at, places, meeting_point, description, reserve_limit)"
        " VALUES (?,?,?,?,?,?)",
        (old["title"], clean_start(body["starts_at"], now), old["places"],
         old["meeting_point"], old["description"], old["reserve_limit"])).lastrowid
    set_contacts(conn, new_id, [row["id"] for row in notify.contact_rows(conn, trip_id)])
    booking.record(conn, now, actor_id, "trip_created", trip_id=new_id)
    return new_id


def change(app, conn, trip_id, body, actor_id, now):
    old = booking.get_trip(conn, trip_id)
    booking.check_open(old, now)
    fields = clean_fields(body, now)
    if "contacts" in body:
        set_contacts(conn, trip_id, clean_contacts(conn, body["contacts"]))
    changed = {name: value for name, value in fields.items() if value != old[name]}
    if not changed and "contacts" not in body:
        return
    if changed:
        columns = ", ".join(f"{column} = ?" for column in changed)
        conn.execute(f"UPDATE trips SET {columns} WHERE id = ?", (*changed.values(), trip_id))
    booking.record(conn, now, actor_id, "trip_changed", trip_id=trip_id)

    if "starts_at" in changed:
        trip = booking.get_trip(conn, trip_id)
        was = notify.trip_values(app, old)["starts_at"]
        for signup in all_rows(conn, "SELECT * FROM signups WHERE trip_id = ? ORDER BY seq",
                               trip_id):
            notify.member(app, conn, "time_changed", signup["member_id"], trip, old_starts_at=was)
        # The new date gets its own reminder and empty-place alert.
        conn.execute("UPDATE signups SET reminded = 0 WHERE trip_id = ?", (trip_id,))
        conn.execute("UPDATE trips SET empty_alert_sent = 0 WHERE id = ?", (trip_id,))
    booking.settle(app, conn, trip_id, now, actor_id)


def cancel(app, conn, trip_id, reason, actor_id, now):
    trip = booking.get_trip(conn, trip_id)
    if trip["cancelled"]:
        return
    booking.check_open(trip, now)
    if reason is not None:
        reason = clean_text(reason, "reason", limit=1000) or None
    conn.execute("UPDATE trips SET cancelled = 1, cancel_reason = ?, offer_open = 0"
                 " WHERE id = ?", (reason, trip_id))
    booking.record(conn, now, actor_id, "trip_cancelled", trip_id=trip_id)
    app.mailer.withdraw(conn, "reopened", trip_id)
    # A reminder that never got through is owed again if the trip is reopened.
    for member_id in app.mailer.withdraw(conn, "reminder", trip_id):
        conn.execute("UPDATE signups SET reminded = 0 WHERE trip_id = ? AND member_id = ?",
                     (trip_id, member_id))
    for signup in all_rows(conn, "SELECT * FROM signups WHERE trip_id = ? ORDER BY seq", trip_id):
        notify.member(app, conn, "cancelled", signup["member_id"], trip,
                      reason=f"Reason: {reason}" if reason else "")


def reopen(app, conn, trip_id, actor_id, now):
    """Put a cancelled trip back on, with the bookings it had."""
    trip = booking.get_trip(conn, trip_id)
    if not trip["cancelled"]:
        return
    if booking.has_started(trip, now):
        raise Refused("trip_started", "This trip's start time has passed, so it cannot be reopened.")
    conn.execute("UPDATE trips SET cancelled = 0, cancel_reason = NULL, offer_open = 0"
                 " WHERE id = ?", (trip_id,))
    # Older versions left removed members booked on cancelled trips.
    conn.execute("DELETE FROM signups WHERE trip_id = ? AND member_id IN"
                 " (SELECT id FROM members WHERE active = 0)", (trip_id,))
    # A free late place is offered afresh by settle() below.
    conn.execute("UPDATE signups SET offered = 0 WHERE trip_id = ?", (trip_id,))
    # Unsent news from before must not arrive after this.
    for kind in ("cancelled", "place_offered"):
        app.mailer.withdraw(conn, kind, trip_id)
    booking.record(conn, now, actor_id, "trip_reopened", trip_id=trip_id)
    for signup in all_rows(conn, "SELECT * FROM signups WHERE trip_id = ? ORDER BY seq", trip_id):
        notify.member(app, conn, "reopened", signup["member_id"], trip)
    booking.settle(app, conn, trip_id, now, actor_id)


def short_name(name):
    """'Mary Owen' becomes 'Mary O.'"""
    words = name.split()
    return words[0] if len(words) == 1 else f"{words[0]} {words[-1][0].upper()}."


def my_state(app, conn, trip, signup, now):
    """The caller's own standing on a trip, given their booking or None."""
    if signup is None:
        return {"status": "none"}
    state = {"status": signup["status"]}
    if signup["status"] == "waiting":
        state["position"] = booking.position(conn, signup)
        if booking.can_accept(app, conn, trip, signup, now):
            state["status"] = "offered"
    return state


def show(app, conn, trip, viewer, now, detail=False):
    """A trip as `viewer` may see it. `detail` adds the lists of people."""
    signups = all_rows(
        conn,
        "SELECT s.*, m.name, m.phone, m.hidden FROM signups s"
        " JOIN members m ON m.id = s.member_id WHERE s.trip_id = ? ORDER BY s.seq", trip["id"])
    going = [s for s in signups if s["status"] == "going"]
    mine = next((s for s in signups if s["member_id"] == viewer["id"]), None)
    me = my_state(app, conn, trip, mine, now)
    view = {
        "id": trip["id"], "title": trip["title"], "starts_at": trip["starts_at"],
        "places": trip["places"], "places_taken": sum(booking.size(s) for s in going),
        "meeting_point": trip["meeting_point"], "description": trip["description"],
        "reserve_limit": trip["reserve_limit"],
        "cancelled": bool(trip["cancelled"]), "cancel_reason": trip["cancel_reason"],
        "contacts": [row["id"] for row in notify.contact_rows(conn, trip["id"])],
        "me": me,
    }
    if not detail:
        return view
    if viewer["organiser"]:
        def person(s):
            return {"member_id": s["member_id"], "name": s["name"], "phone": s["phone"],
                    "guest_name": s["guest_name"]}
        view["going"] = [person(s) for s in going]
        view["waiting"] = [person(s) for s in signups if s["status"] == "waiting"]
    elif mine is not None and mine["status"] == "going":
        view["going"] = [
            {"name": short_name(s["name"]) + (" + guest" if s["guest_name"] else "")}
            for s in going
            if s["member_id"] != viewer["id"] and not s["hidden"]
        ]
    return view


def listing(app, conn, viewer, include_past, now):
    since = "" if include_past else clock.stamp(now)
    rows = all_rows(conn, "SELECT * FROM trips WHERE starts_at > ? ORDER BY starts_at, id", since)
    return [show(app, conn, trip, viewer, now) for trip in rows]


def stats(conn, now):
    """The committee's numbers: current members, and upcoming uncancelled trips."""
    rows = all_rows(conn, "SELECT * FROM trips WHERE cancelled = 0 AND starts_at > ?",
                    clock.stamp(now))
    return {
        "members": one(conn, "SELECT COUNT(*) FROM members WHERE active = 1")[0],
        "upcoming_trips": len(rows),
        "places": sum(trip["places"] for trip in rows),
        "places_taken": sum(booking.places_taken(conn, trip["id"]) for trip in rows),
        "waiting": sum(len(booking.waiting_list(conn, trip["id"])) for trip in rows),
    }


def booked(app, conn, member_id, now):
    """Upcoming, uncancelled trips the member has a booking on, soonest first."""
    rows = all_rows(
        conn,
        "SELECT t.* FROM trips t JOIN signups s ON s.trip_id = t.id"
        " WHERE s.member_id = ? AND t.cancelled = 0 AND t.starts_at > ?"
        " ORDER BY t.starts_at, t.id", member_id, clock.stamp(now))
    return [
        {"id": trip["id"], "title": trip["title"], "starts_at": trip["starts_at"],
         "meeting_point": trip["meeting_point"],
         **my_state(app, conn, trip, booking.get_signup(conn, trip["id"], member_id), now)}
        for trip in rows
    ]
