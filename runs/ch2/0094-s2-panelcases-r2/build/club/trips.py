"""Setting trips up, changing and cancelling them, and showing them."""
from . import mail, places
from .bookings import state
from .clock import iso, local_text, parse_iso
from .errors import Refused

MAX_PLACES = 10000


def _title(value):
    if not isinstance(value, str) or not value.strip():
        raise Refused(400, "A trip needs a title.")
    return " ".join(value.split())


def _details(value):
    if value is None:
        return ""
    if not isinstance(value, str):
        raise Refused(400, "details must be text.")
    return value.strip()


def _starts_at(op, value):
    try:
        seconds = float(int(parse_iso(value)))
    except ValueError:
        raise Refused(400, "starts_at must be a time such as 2027-05-01T08:00:00Z.") from None
    if seconds <= op.now:
        raise Refused(400, "A trip cannot start in the past.")
    return seconds


def _places(value):
    if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= MAX_PLACES:
        raise Refused(400, "places must be a whole number, at least 1.")
    return value


def _set_contacts(op, trip_id, value):
    if not isinstance(value, list) or not all(type(item) is int for item in value):
        raise Refused(400, "contacts must be a list of organisers' member ids.")
    for member_id in value:
        if not op.one("SELECT 1 FROM members WHERE id=? AND active=1 AND organiser=1",
                      member_id):
            raise Refused(400, f"Member {member_id} is not an organiser.")
    op.run("DELETE FROM contacts WHERE trip_id=?", trip_id)
    for member_id in set(value):
        op.run("INSERT INTO contacts (trip_id, member_id) VALUES (?,?)", trip_id, member_id)


def find(op, trip_id):
    trip = op.one("SELECT * FROM trips WHERE id=?", trip_id)
    if trip is None:
        raise Refused(404, "There is no such trip.")
    return trip


def create(op, actor, body):
    title = _title(body.get("title"))
    starts_at = _starts_at(op, body.get("starts_at"))
    count = _places(body.get("places"))
    trip_id = op.run("INSERT INTO trips (title, details, starts_at, places) VALUES (?,?,?,?)",
                     title, _details(body.get("details")), starts_at, count).lastrowid
    _set_contacts(op, trip_id, body.get("contacts", [actor["id"]]))
    op.log(actor["id"], "trip_created", trip_id,
           detail=f"{title}, {iso(starts_at)}, {count} places")
    return {"id": trip_id}


def _editable(op, trip_id):
    trip = find(op, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "This trip has been cancelled. Create a new one instead.")
    if places.started(op, trip):
        raise Refused(409, "This trip has already started.")
    return trip


def update(op, actor, trip_id, body):
    trip = _editable(op, trip_id)
    new = {}
    if "title" in body:
        new["title"] = _title(body["title"])
    if "details" in body:
        new["details"] = _details(body["details"])
    if "places" in body:
        new["places"] = _places(body["places"])
    if "starts_at" in body:
        new["starts_at"] = _starts_at(op, body["starts_at"])
    changes = [f"{name}: {trip[name]!r} to {value!r}" if name != "starts_at"
               else f"starts_at: {iso(trip[name])} to {iso(value)}"
               for name, value in new.items() if value != trip[name]]
    moved = "starts_at" in new and new["starts_at"] != trip["starts_at"]
    for name, value in new.items():     # names come from the fixed list above
        op.run(f"UPDATE trips SET {name}=? WHERE id=?", value, trip_id)
    if "contacts" in body:
        _set_contacts(op, trip_id, body["contacts"])
        changes.append(f"contacts: {body['contacts']}")
    if changes:
        op.log(actor["id"], "trip_changed", trip_id, detail="; ".join(changes))
    if moved:
        op.run("UPDATE trips SET version=version+1 WHERE id=?", trip_id)
        current = find(op, trip_id)
        old_when = local_text(trip["starts_at"], op.config.zone)
        for row in op.all("SELECT member_id FROM bookings WHERE trip_id=? ORDER BY seq", trip_id):
            mail.queue(op, "time_changed", row["member_id"], current, old_when=old_when)
    places.refresh(op, trip_id)
    return {"id": trip_id}


def cancel(op, actor, trip_id):
    trip = find(op, trip_id)
    if trip["cancelled"]:
        return {"id": trip_id}
    _editable(op, trip_id)
    op.run("UPDATE trips SET cancelled=1 WHERE id=?", trip_id)
    op.log(actor["id"], "trip_cancelled", trip_id)
    places.refresh(op, trip_id)
    for row in op.all("SELECT member_id FROM bookings WHERE trip_id=? ORDER BY seq", trip_id):
        mail.queue(op, "cancelled", row["member_id"], trip)
    return {"id": trip_id}


def short_name(name):
    """'Mary Anne van Dyke' is shown to other members as 'Mary D.'."""
    words = name.split()
    return words[0] if len(words) == 1 else f"{words[0]} {words[-1][0].upper()}."


def _person(booking):
    result = {"member_id": booking["member_id"], "name": booking["name"],
              "phone": booking["phone"]}
    if booking["guest_name"]:
        result["guest_name"] = booking["guest_name"]
    return result


def view(op, viewer, trip, full=False):
    """A trip as this viewer may see it.  `full` adds the people, for a single trip."""
    result = {
        "id": trip["id"], "title": trip["title"], "details": trip["details"],
        "starts_at": iso(trip["starts_at"]),
        "starts_at_local": local_text(trip["starts_at"], op.config.zone),
        "places": trip["places"], "places_taken": places.taken(op, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
        "you": state(op, trip, viewer["id"]),
    }
    if viewer["organiser"]:
        result["contacts"] = [row["member_id"] for row in op.all(
            "SELECT member_id FROM contacts WHERE trip_id=? ORDER BY member_id", trip["id"])]
    if not full:
        return result
    going = places.bookings(op, trip["id"], "going")
    if viewer["organiser"]:
        result["going"] = [_person(b) for b in going]
        result["waiting"] = [_person(b) for b in places.bookings(op, trip["id"], "waiting")]
    elif result["you"]["status"] == "going":
        result["going"] = [short_name(b["name"]) + (" + guest" if b["guest_name"] else "")
                           for b in going]
    return result


def listing(op, viewer, include_past):
    rows = op.all("SELECT * FROM trips WHERE ? OR starts_at>? ORDER BY starts_at, id",
                  include_past, op.now)
    return {"trips": [view(op, viewer, trip) for trip in rows]}
