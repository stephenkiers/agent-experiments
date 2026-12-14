"""Setting trips up, changing and cancelling them, and showing them."""
from . import places
from .bookings import open_trip
from .clock import parse, stamp
from .operation import BOOKING_MAIL, Refused

TITLE_LENGTH = 200


def _title(value):
    if not isinstance(value, str) or not value.strip() or len(value) > TITLE_LENGTH:
        raise Refused("A trip needs a title", 400)
    return " ".join(value.split())


def _starts_at(op, value):
    try:
        moment = parse(value)
    except (AttributeError, ValueError, OverflowError):
        raise Refused("starts_at must be a time such as 2027-06-12T08:00:00Z", 400)
    if moment <= op.now:
        raise Refused("A trip can't start in the past", 400)
    return stamp(moment)


def _places(value):
    if type(value) is not int or not 1 <= value <= 10000:
        raise Refused("places must be a whole number, at least 1", 400)
    return value


def _contacts(op, value):
    if not isinstance(value, list) or any(type(v) is not int for v in value):
        raise Refused("contacts must be a list of organiser ids", 400)
    for member_id in value:
        member = op.member(member_id)
        if member is None or not member["active"] or not member["organiser"]:
            raise Refused("Every contact must be an organiser", 400)
    return set(value)


def create(op, actor, body):
    trip_id = op.db.run("INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)",
                        _title(body.get("title")), _starts_at(op, body.get("starts_at")),
                        _places(body.get("places")))
    op.db.run("INSERT INTO trip_contacts VALUES (?, ?)", trip_id, actor["id"])
    op.record(actor, "trip_created", trip_id)
    return trip_id


def edit(op, actor, trip_id, body):
    trip = open_trip(op, trip_id)
    changes = {}
    if "title" in body:
        changes["title"] = _title(body["title"])
    if "starts_at" in body:
        # Sending the current time back unchanged is not a move.
        same = body["starts_at"] == trip["starts_at"]
        changes["starts_at"] = trip["starts_at"] if same else _starts_at(op, body["starts_at"])
    if "places" in body:
        changes["places"] = _places(body["places"])
    contacts = _contacts(op, body["contacts"]) if "contacts" in body else None
    changes = {k: v for k, v in changes.items() if v != trip[k]}

    for column, value in changes.items():  # column names are the fixed ones above
        op.db.run(f"UPDATE trips SET {column} = ? WHERE id = ?", value, trip_id)
    if contacts is not None:
        op.db.run("DELETE FROM trip_contacts WHERE trip_id = ?", trip_id)
        for member_id in contacts:
            op.db.run("INSERT INTO trip_contacts VALUES (?, ?)", trip_id, member_id)
    detail = [f"{k}: {trip[k]} -> {v}" for k, v in changes.items()]
    if contacts is not None:
        detail.append(f"contacts: {sorted(contacts)}")
    op.record(actor, "trip_changed", trip_id, detail="; ".join(detail))

    if "starts_at" in changes:
        # A reminder still unsent is out of date, and so has not been given.
        op.db.run("UPDATE bookings SET reminded_for = NULL WHERE trip_id = ? AND member_id IN "
                  "(SELECT member_id FROM mail WHERE trip_id = ? AND kind = 'reminder' "
                  "AND gave_up = 0)", trip_id, trip_id)
        op.withdraw(trip_id=trip_id, kinds=["reminder"])
        moved = places.trip_by_id(op.db, trip_id)
        for booking in places.going(op.db, trip_id) + places.waiting(op.db, trip_id):
            op.send("moved", op.member(booking["member_id"]), moved,
                    old_when=op.when(trip["starts_at"]))
    places.update(op, trip_id)


def cancel(op, actor, trip_id, reason):
    trip = open_trip(op, trip_id)
    if reason is not None and not isinstance(reason, str):
        raise Refused("reason must be text", 400)
    reason = (reason or "").strip()
    places.end_offer(op, trip)
    op.db.run("UPDATE trips SET cancelled = 1, cancel_reason = ? WHERE id = ?",
              reason or None, trip_id)
    op.withdraw(trip_id=trip_id,
                kinds=[k for k in BOOKING_MAIL if k != "dropout"] + ["contact_notice"])
    for booking in places.going(op.db, trip_id) + places.waiting(op.db, trip_id):
        op.send("cancelled", op.member(booking["member_id"]), trip,
                reason_line=f"\nReason: {reason}\n" if reason else "")
    op.record(actor, "trip_cancelled", trip_id, detail=reason)


def short_name(name):
    """`Mary O'Brien` -> `Mary O.`"""
    words = name.split()
    return f"{words[0]} {words[-1][0].upper()}." if len(words) > 1 else words[0]


def summary(op, viewer, trip):
    result = {"id": trip["id"], "title": trip["title"], "starts_at": trip["starts_at"],
              "places": trip["places"], "places_taken": places.taken(op.db, trip["id"]),
              "cancelled": bool(trip["cancelled"]), "my_status": None}
    if trip["cancel_reason"]:
        result["cancel_reason"] = trip["cancel_reason"]
    booking = places.booking_for(op.db, trip["id"], viewer["id"])
    if booking:
        result["my_status"] = "going" if booking["going"] else "waiting"
        result["my_guest"] = booking["guest_name"]
        if not booking["going"]:
            result["position"] = places.position(op.db, booking)
            result["can_accept"] = bool(
                not trip["cancelled"] and not op.started(trip)
                and places.free_places(op.db, trip) > 0
                and (op.is_late(trip) or trip["offer_booking_id"] == booking["id"]))
    return result


def listing(op, viewer, include_past):
    rows = op.db.all("SELECT * FROM trips ORDER BY starts_at, id")
    return [summary(op, viewer, t) for t in rows if include_past or not op.started(t)]


def detail(op, viewer, trip_id):
    trip = places.trip_by_id(op.db, trip_id)
    if trip is None:
        raise Refused("There is no such trip", 404)
    result = summary(op, viewer, trip)
    going = places.going(op.db, trip_id)
    if viewer["organiser"]:
        def person(booking):
            member = op.member(booking["member_id"])
            return {"member_id": member["id"], "name": member["name"], "phone": member["phone"],
                    "guest_name": booking["guest_name"]}

        result["going"] = [person(b) for b in going]
        result["waiting"] = [person(b) for b in places.waiting(op.db, trip_id)]
        result["contacts"] = [{"member_id": c["id"], "name": c["name"], "email": c["email"]}
                              for c in op.contacts(trip_id)]
    elif result["my_status"] == "going":
        result["going"] = [
            short_name(op.member(b["member_id"])["name"]) + (" + guest" if b["guest_name"] else "")
            for b in going if b["member_id"] != viewer["id"]]
    return result
