"""Setting trips up, changing and cancelling them, and showing them."""

from . import bookings, clock, wording
from .context import display_name, short_name
from .errors import Refused
from .fields import line, text


def _starts_at(ctx, value):
    try:
        seconds = clock.parse(value)
    except ValueError:
        raise Refused("Give the start as a time such as 2027-05-01T08:00:00Z.", 400) from None
    if seconds <= ctx.now:
        raise Refused("The start must be in the future.", 400)
    if seconds > ctx.now + 20 * 365 * 86400:  # a mistyped year
        raise Refused("That start is too far in the future.", 400)
    return seconds


def _places(value):
    if type(value) is not int or not 1 <= value <= 10000:
        raise Refused("A trip needs a whole number of places, at least 1.", 400)
    return value


def _checked(ctx, body):
    """The trip fields present in a request, validated."""
    values = {}
    if "title" in body:
        values["title"] = line(body["title"], "The title", required=True)
    if "starts_at" in body:
        values["starts_at"] = _starts_at(ctx, body["starts_at"])
    if "places" in body:
        values["places"] = _places(body["places"])
    if "description" in body:
        values["description"] = text(body["description"], "The description")
    return values


def create(ctx, body):
    for required, what in (("title", "a title"), ("starts_at", "a start time"),
                           ("places", "a number of places")):
        if required not in body:
            raise Refused(f"A trip needs {what}.", 400)
    values = {"description": "", **_checked(ctx, body)}
    trip_id = ctx.db.run(
        "INSERT INTO trips (title, description, starts_at, places) VALUES (?, ?, ?, ?)",
        values["title"], values["description"], values["starts_at"], values["places"]).lastrowid
    ctx.db.run("INSERT INTO trip_contacts VALUES (?, ?)", trip_id, ctx.actor["id"])
    ctx.record("trip_created", trip_id=trip_id, title=values["title"])
    return trip_id


def _editable(ctx, trip_id):
    trip = ctx.trip(trip_id)
    if trip["starts_at"] <= ctx.now:
        raise Refused("This trip has started, so it can't be changed.")
    if trip["cancelled"]:
        raise Refused("This trip has been cancelled.")
    return trip


def _contact_ids(ctx, value):
    if not isinstance(value, list) or any(type(item) is not int for item in value):
        raise Refused("Contacts must be a list of organisers' ids.", 400)
    for member_id in value:
        member = ctx.member(member_id)
        if not (member["active"] and member["organiser"]):
            raise Refused("Only an organiser can be a contact for a trip.", 400)
    return sorted(set(value))


def update(ctx, trip_id, body):
    old = _editable(ctx, trip_id)
    values = _checked(ctx, body)
    contacts = _contact_ids(ctx, body["contacts"]) if "contacts" in body else None
    values = {name: value for name, value in values.items() if value != old[name]}

    recorded = {name: [old[name], value] for name, value in values.items()}
    old_contacts = [m["id"] for m in ctx.contacts(trip_id)]
    if contacts is not None and contacts != old_contacts:
        ctx.db.run("DELETE FROM trip_contacts WHERE trip_id = ?", trip_id)
        for member_id in contacts:
            ctx.db.run("INSERT INTO trip_contacts VALUES (?, ?)", trip_id, member_id)
        recorded["contacts"] = [old_contacts, contacts]
    if not recorded:
        return
    if "starts_at" in recorded:
        recorded["starts_at"] = [clock.iso(t) for t in recorded["starts_at"]]
    ctx.record("trip_changed", trip_id=trip_id, **recorded)
    if not values:
        return

    for name, value in values.items():
        ctx.db.run(f"UPDATE trips SET {name} = ? WHERE id = ?", value, trip_id)
    trip = ctx.trip(trip_id)
    freed = trip["places"] > old["places"]
    events = bookings.settle(ctx, trip, freed)

    changes = []
    if "title" in values:
        changes.append(wording.phrase("new_title", new=trip["title"], old=old["title"]))
    if "starts_at" in values:
        changes.append(wording.phrase("new_time", new=ctx.spoken(trip["starts_at"]),
                                      old=ctx.spoken(old["starts_at"])))
    if changes:  # one email each, saying both what changed and what it means for them
        for booking in bookings.bookings(ctx, trip_id):
            member_id = booking["member_id"]
            event = events.pop(member_id, None)
            phrases = bookings.phrases_for(ctx, trip, member_id, event) if event else []
            kind = "promoted" if event == bookings.MOVED_UP else "trip_changed"
            ctx.mail_member(kind, member_id, trip, phrases, changes)
    bookings.announce(ctx, trip, events)
    if freed and ctx.in_late_window(trip) and bookings.free_places(ctx, trip) > 0:
        bookings.tell_contacts(ctx, trip, wording.phrase("places_changed"))


def cancel(ctx, trip_id):
    trip = ctx.trip(trip_id)
    if trip["cancelled"]:
        return
    trip = _editable(ctx, trip_id)
    ctx.db.run("UPDATE trips SET cancelled = 1 WHERE id = ?", trip_id)
    ctx.db.run("UPDATE bookings SET hold_until = NULL, told = 0, late_told = 0 "
               "WHERE trip_id = ?", trip_id)
    ctx.record("trip_cancelled", trip_id=trip_id)
    for booking in bookings.bookings(ctx, trip_id):
        ctx.mail_member("trip_cancelled", booking["member_id"], trip)


def view(ctx, trip, detail=False):
    """A trip as the person asking may see it. `detail` adds the lists of people."""
    result = {
        "id": trip["id"], "title": trip["title"], "description": trip["description"],
        "starts_at": clock.iso(trip["starts_at"]), "places": trip["places"],
        "places_taken": bookings.taken(ctx, trip["id"]), "cancelled": bool(trip["cancelled"]),
        "contacts": [m["id"] for m in ctx.contacts(trip["id"])],
    }
    mine = bookings.booking_of(ctx, trip["id"], ctx.actor["id"])
    status = bookings.status_of(ctx, trip["id"], ctx.actor["id"])
    result["my_status"] = status["status"]
    if mine:
        result["my_guest_name"] = mine["guest_name"]
        if "position" in status:
            result["my_position"] = status["position"]
        if mine["hold_until"] is not None:
            result["my_offer_until"] = clock.iso(mine["hold_until"])
    if not detail:
        return result

    if ctx.actor["organiser"]:
        for status_name in ("going", "waiting"):
            people = []
            for booking in bookings.bookings(ctx, trip["id"], status_name):
                member = ctx.member(booking["member_id"])
                people.append({"member_id": member["id"], "name": display_name(member),
                               "phone": member["phone"], "guest_name": booking["guest_name"]})
            result[status_name] = people
    elif mine and mine["status"] == "going":
        names = []
        for booking in bookings.bookings(ctx, trip["id"], "going"):
            if booking["member_id"] != ctx.actor["id"]:
                name = short_name(ctx.member(booking["member_id"]))
                names.append(name)
                if booking["guest_name"]:
                    names.append(f"guest of {name}")
        result["going"] = names
    return result


def listing(ctx, include_past):
    rows = ctx.db.all("SELECT * FROM trips ORDER BY starts_at, id")
    return [view(ctx, trip) for trip in rows if include_past or trip["starts_at"] > ctx.now]
