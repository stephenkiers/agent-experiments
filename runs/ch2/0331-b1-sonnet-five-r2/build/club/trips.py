"""Reading trips: how they appear in replies, who is booked, where replies go.

A trip has "started" once the clock reaches starts_at. See store.py for the
tables. places_taken can exceed places: lowering the number throws nobody off.
"""
from datetime import timedelta

from . import actionlog
from .clock import parse_iso, to_iso
from .errors import Refusal


def find(db, trip_id):
    trip = db.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    if trip is None:
        raise Refusal("not_found", "There is no such trip.")
    return trip


def has_started(trip, now):
    return trip["starts_at"] <= to_iso(now)


def open_trip(db, trip_id, now):
    """The trip, refused unless it can still be booked, edited or cancelled."""
    trip = find(db, trip_id)
    if trip["cancelled"]:
        raise Refusal("trip_cancelled", "That trip has been cancelled.")
    if has_started(trip, now):
        raise Refusal("trip_started", "That trip has already started.")
    return trip


def in_late_window(trip, now, config):
    """Whether freed places are now offered rather than handed out."""
    return parse_iso(trip["starts_at"]) - now <= timedelta(hours=config.late_window_hours)


def bookings(db, trip_id):
    """Everyone going or waiting, oldest first, with their member details."""
    return db.execute(
        "SELECT bookings.member_id, bookings.status, bookings.guest_name, "
        "members.name, members.email, members.phone, members.active "
        "FROM bookings JOIN members ON members.id = bookings.member_id "
        "WHERE trip_id = ? ORDER BY bookings.id", (trip_id,)).fetchall()


def contacts(db, trip_id):
    return db.execute(
        "SELECT members.id, members.name, members.email FROM trip_contacts "
        "JOIN members ON members.id = trip_contacts.member_id "
        "WHERE trip_id = ? ORDER BY members.id", (trip_id,)).fetchall()


def reply_to(db, config, trip_id):
    """Addresses for replies to a trip's mail: its contacts, else the club's."""
    addresses = [row["email"] for row in contacts(db, trip_id)]
    if addresses:
        return addresses
    if config.club_contact:
        return [config.club_contact]
    first = db.execute("SELECT email FROM members WHERE organiser = 1 AND active = 1 ORDER BY id").fetchone()
    return [first["email"]]  # there is always one


def short_name(name):
    """What other members see: "Mary Oak" is "Mary O."."""
    parts = name.split()
    return name if len(parts) < 2 else f"{parts[0]} {parts[-1][0].upper()}."


def people(booking):
    """How many places a booking needs."""
    return 2 if booking["guest_name"] else 1


def places_free(trip, booked):
    """Negative if the number of places was lowered below the number going."""
    return trip["places"] - sum(people(b) for b in booked if b["status"] == "going")


def someone_waiting_fits(booked, free):
    return any(b["status"] == "waiting" and people(b) <= free for b in booked)


def booking_of(booked, member_id):
    return next((b for b in booked if b["member_id"] == member_id), None)


def status_of(booked, member_id):
    """Where a member stands, with their position if waiting."""
    mine = booking_of(booked, member_id)
    if mine is None:
        return {"status": "none"}
    if mine["status"] == "going":
        return {"status": "going"}
    queue = [b["member_id"] for b in booked if b["status"] == "waiting"]
    return {"status": "waiting", "position": queue.index(member_id) + 1}


def _me(trip, booked, member_id, now, config):
    """status_of, except that someone who can accept a place now is "offered"."""
    result = status_of(booked, member_id)
    if (result["status"] == "waiting" and not trip["cancelled"] and not has_started(trip, now)
            and in_late_window(trip, now, config)
            and people(booking_of(booked, member_id)) <= places_free(trip, booked)):
        return {"status": "offered"}
    return result


def _full_entry(booking):
    return {"member_id": booking["member_id"], "name": booking["name"],
            "phone": booking["phone"], "guest_name": booking["guest_name"]}


def _short_entry(booking):
    erased = booking["email"] is None
    name = actionlog.ERASED if erased else short_name(booking["name"])
    return {"name": name + (" + guest" if booking["guest_name"] else "")}


def view(db, trip, member, now, config, detail=False):
    """The trip as `member` may see it. detail adds the lists of people."""
    booked = bookings(db, trip["id"])
    going = [b for b in booked if b["status"] == "going"]
    waiting = [b for b in booked if b["status"] == "waiting"]
    result = {
        "id": trip["id"], "title": trip["title"], "starts_at": trip["starts_at"],
        "places": trip["places"], "places_taken": sum(map(people, going)),
        "cancelled": bool(trip["cancelled"]),
        "contacts": [{"member_id": c["id"], "name": c["name"]} for c in contacts(db, trip["id"])],
        "me": _me(trip, booked, member["id"], now, config),
    }
    if member["organiser"]:
        result["waiting_count"] = sum(map(people, waiting))
        if detail:
            result["going"] = [_full_entry(b) for b in going]
            result["waiting"] = [_full_entry(b) for b in waiting]
    elif detail and result["me"]["status"] == "going":
        result["going"] = [_short_entry(b) for b in going]
    return result
