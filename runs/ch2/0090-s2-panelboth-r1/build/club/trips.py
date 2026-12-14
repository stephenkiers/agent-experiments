"""Creating, changing, cancelling and showing trips."""
from . import bookings, clock, mail, notices, validate
from .errors import conflict, invalid, not_found


def require(tx, trip_id):
    trip = bookings.get_trip(tx, trip_id)
    if trip is None:
        raise not_found("There is no such trip.")
    return trip


def _future_time(tx, value):
    try:
        moment = clock.parse(value)
    except ValueError:
        raise invalid("starts_at must be a time like 2027-05-01T08:00:00Z.")
    if moment <= tx.time:
        raise invalid("starts_at must be in the future.")
    return clock.stamp(moment)


def create(tx, actor, body):
    title = validate.text(body.get("title"), "title")
    starts_at = _future_time(tx, body.get("starts_at"))
    places = validate.integer(body.get("places"), "places", maximum=100000)
    trip_id = tx.run("INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)",
                     title, starts_at, places).lastrowid
    tx.run("INSERT INTO contacts (trip_id, member_id) VALUES (?, ?)", trip_id, actor["id"])
    tx.log(actor, "trip_created", trip_id=trip_id)
    return trip_id


def change(tx, actor, trip_id, body):
    trip = require(tx, trip_id)
    bookings.check_open(tx, trip)
    unknown = set(body) - {"title", "starts_at", "places", "contacts"}
    if unknown:
        raise invalid("A trip has no %s that can be changed." % sorted(unknown)[0])

    title = validate.text(body["title"], "title") if "title" in body else trip["title"]
    places = (validate.integer(body["places"], "places", maximum=100000)
              if "places" in body else trip["places"])
    starts_at = trip["starts_at"]
    if "starts_at" in body:
        # Sending back the unchanged time is not a change, whatever the clock says.
        try:
            same = clock.stamp(clock.parse(body["starts_at"])) == starts_at
        except ValueError:
            same = False
        if not same:
            starts_at = _future_time(tx, body["starts_at"])
    moved = starts_at != trip["starts_at"]

    tx.run("UPDATE trips SET title = ?, places = ?, starts_at = ? WHERE id = ?",
           title, places, starts_at, trip_id)
    if "contacts" in body:
        _set_contacts(tx, trip_id, body["contacts"])
    tx.log(actor, "trip_changed", trip_id=trip_id)

    if moved:
        # Everyone keeps their spot; reminders and offers start again for the new time.
        tx.run("DELETE FROM reminders WHERE trip_id = ?", trip_id)
        tx.run("UPDATE bookings SET offer_sent = 0 WHERE trip_id = ?", trip_id)
        mail.withdraw(tx, ["reminder", "offer"], trip_id)
        _tell_everyone(tx, "time_changed", bookings.get_trip(tx, trip_id))
    bookings.settle(tx, trip_id)


def _set_contacts(tx, trip_id, ids):
    if not isinstance(ids, list):
        raise invalid("contacts must be a list of organisers' ids.")
    ids = {validate.integer(i, "Each contact") for i in ids}
    for member_id in ids:
        if not tx.one("SELECT 1 FROM members WHERE id = ? AND organiser = 1 AND active = 1",
                      member_id):
            raise invalid("Contacts must be current organisers.")
    tx.run("DELETE FROM contacts WHERE trip_id = ?", trip_id)
    for member_id in ids:
        tx.run("INSERT INTO contacts (trip_id, member_id) VALUES (?, ?)", trip_id, member_id)


def _tell_everyone(tx, kind, trip):
    for status, words in (("going", "going"), ("waiting", "on the waiting list")):
        for booking in bookings.listed(tx, trip["id"], status):
            notices.tell_member(tx, kind, trip, booking["member_id"], status=words)


def cancel(tx, actor, trip_id):
    trip = require(tx, trip_id)
    if trip["cancelled"]:
        return  # a second click
    if bookings.has_started(tx, trip):
        raise conflict("trip_started", "This trip has already started.")
    tx.run("UPDATE trips SET cancelled = 1 WHERE id = ?", trip_id)
    mail.withdraw(tx, ["reminder", "offer"], trip_id)
    tx.log(actor, "trip_cancelled", trip_id=trip_id)
    _tell_everyone(tx, "cancelled", trip)


def listing(tx, viewer, include_past):
    rows = tx.all("SELECT * FROM trips ORDER BY starts_at, id")
    return [summary(tx, viewer, trip) for trip in rows
            if include_past or not bookings.has_started(tx, trip)]


def summary(tx, viewer, trip):
    """A trip as anyone may see it, plus the waiting count for organisers."""
    contacts = tx.all("SELECT m.id, m.name FROM contacts c JOIN members m ON m.id = c.member_id"
                      " WHERE c.trip_id = ? ORDER BY m.id", trip["id"])
    me = bookings.status_of(tx, trip["id"], viewer["id"])
    booking = bookings.find(tx, trip["id"], viewer["id"])
    if (me["status"] == "waiting" and not trip["cancelled"] and not bookings.has_started(tx, trip)
            and bookings.is_late(tx, trip)
            and bookings.size(booking) <= bookings.free_places(tx, trip)):
        me = {"status": "offered"}
    shown = {"id": trip["id"], "title": trip["title"], "starts_at": trip["starts_at"],
             "places": trip["places"], "places_taken": bookings.places_taken(tx, trip["id"]),
             "cancelled": bool(trip["cancelled"]),
             "contacts": [{"member_id": c["id"], "name": c["name"]} for c in contacts],
             "me": me}
    if viewer["organiser"]:
        shown["waiting_count"] = sum(bookings.size(b)
                                     for b in bookings.listed(tx, trip["id"], "waiting"))
    return shown


def short_name(name):
    """"Mary Olsen" is shown to other members as "Mary O."."""
    parts = name.split()
    return name if len(parts) < 2 else "%s %s." % (parts[0], parts[-1][0].upper())


def detail(tx, viewer, trip_id):
    trip = require(tx, trip_id)
    shown = summary(tx, viewer, trip)
    if viewer["organiser"]:
        for status in ("going", "waiting"):
            shown[status] = [{"member_id": b["member_id"], "name": b["name"], "phone": b["phone"],
                              "guest_name": b["guest_name"]}
                             for b in bookings.listed(tx, trip_id, status)]
    elif shown["me"]["status"] == "going":
        shown["going"] = [{"name": short_name(b["name"]) + (" + guest" if b["guest_name"] else "")}
                          for b in bookings.listed(tx, trip_id, "going")
                          if b["member_id"] != viewer["id"]]
    return shown
