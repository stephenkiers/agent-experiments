"""Creating, changing, cancelling and showing trips."""
import json

from . import bookings, members
from .clock import parse, stored
from .errors import Refusal


def _set_contacts(conn, trip_id, contact_ids):
    for member_id in contact_ids:
        member = members.get(conn, member_id)
        if member is None or not member["active"] or not member["organiser"]:
            raise Refusal("Only organisers can be the contact for a trip.")
    conn.execute("DELETE FROM contacts WHERE trip_id = ?", (trip_id,))
    conn.executemany("INSERT INTO contacts VALUES (?, ?)",
                     [(trip_id, m) for m in set(contact_ids)])


def create(club, conn, by, title, starts_at, places):
    trip_id = conn.execute(
        "INSERT INTO trips (title, starts_at, places, cancelled) VALUES (?, ?, ?, 0)",
        (title, stored(starts_at), places)).lastrowid
    _set_contacts(conn, trip_id, [by["id"]])
    members.record(club, conn, by, "created trip", trip_id=trip_id)
    bookings.bring_up_to_date(club, conn, trip_id)
    return trip_id


def change(club, conn, by, trip_id, changes):
    """`changes` may hold title, starts_at (a datetime), places and contacts."""
    before = bookings.get_trip(conn, trip_id)
    if before["cancelled"]:
        raise Refusal("This trip has been cancelled, so it cannot be changed.", 409)
    if "contacts" in changes:
        _set_contacts(conn, trip_id, changes["contacts"])
    values = {k: changes[k] for k in ("title", "starts_at", "places") if k in changes}
    if "starts_at" in values:
        values["starts_at"] = stored(values["starts_at"])
    for column, value in values.items():  # column names come from the tuple above
        conn.execute(f"UPDATE trips SET {column} = ? WHERE id = ?", (value, trip_id))
    members.record(club, conn, by, "changed trip", trip_id=trip_id)

    trip = bookings.get_trip(conn, trip_id)
    moved = (trip["title"], trip["starts_at"]) != (before["title"], before["starts_at"])
    if moved and not bookings.started(club, trip):
        for status in ("going", "waiting"):
            for b in bookings.listed(conn, trip_id, status):
                bookings.notify(club, conn, trip, "trip_changed", b["email"], b["name"])
    bookings.bring_up_to_date(club, conn, trip_id)


def cancel(club, conn, by, trip_id):
    trip = bookings.get_trip(conn, trip_id)
    if trip["cancelled"]:
        return
    if bookings.started(club, trip):
        raise Refusal("This trip has already started, so it cannot be cancelled.", 409)
    conn.execute("UPDATE trips SET cancelled = 1 WHERE id = ?", (trip_id,))
    for status in ("going", "waiting"):
        for b in bookings.listed(conn, trip_id, status):
            bookings.notify(club, conn, trip, "trip_cancelled", b["email"], b["name"])
    members.record(club, conn, by, "cancelled trip", trip_id=trip_id)


def summary(club, conn, trip):
    contacts = conn.execute("SELECT member_id FROM contacts WHERE trip_id = ? ORDER BY member_id",
                            (trip["id"],))
    return {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": club.clock.local(trip["starts_at"]),
        "places": trip["places"],
        "places_taken": bookings.places_taken(conn, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
        "contacts": [r["member_id"] for r in contacts],
    }


def list_all(club, conn, include_past):
    now = club.clock.now()
    rows = conn.execute("SELECT * FROM trips ORDER BY starts_at, id").fetchall()
    return [summary(club, conn, t) for t in rows
            if include_past or parse(t["starts_at"]) > now]


def short_name(name):
    """"Mary O'Brien" is shown to other members as "Mary O."."""
    words = name.split()
    return f"{words[0]} {words[-1][0]}." if len(words) > 1 else name


def _organiser_entry(booking):
    entry = {"member_id": booking["member_id"], "name": booking["name"],
             "phone": booking["phone"]}
    guests = json.loads(booking["guests"])
    if guests:
        entry["guest_name"] = ", ".join(guests)
    return entry


def detail(club, conn, trip_id, viewer):
    """One trip. What is shown of other people depends on who is asking."""
    trip = bookings.get_trip(conn, trip_id)
    result = summary(club, conn, trip)
    own = bookings.find(conn, trip_id, viewer["id"])
    me = bookings.state(club, conn, trip, viewer["id"])
    if own and bookings.has_offer(club, trip, own):
        me = {"status": "offered"}
    result["me"] = me
    if viewer["organiser"]:
        for status in ("going", "waiting"):
            result[status] = [_organiser_entry(b)
                              for b in bookings.listed(conn, trip_id, status)]
    elif me["status"] == "going":
        result["going"] = [{"name": short_name(b["name"])}
                           for b in bookings.listed(conn, trip_id, "going")]
    return result
