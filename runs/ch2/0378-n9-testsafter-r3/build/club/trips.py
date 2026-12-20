"""Setting up, changing, cancelling and showing trips. Writers hold a transaction."""
from . import bookings, members, notices, validate
from .clock import stamp
from .errors import Refused, bad_request, not_found


def get(club, trip_id):
    trip = club.db.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if trip is None:
        raise not_found("trip")
    return trip


def _future_start(club, data):
    starts_at = validate.time(data, "starts_at")
    if starts_at <= club.clock.now():
        raise bad_request("A trip cannot start in the past.")
    return stamp(starts_at)


def _meeting_point(data):
    """One line, "" for none. Left out is allowed; null is not text."""
    if "meeting_point" in data and not isinstance(data["meeting_point"], str):
        raise bad_request("meeting_point must be text.")
    return validate.text(data, "meeting_point", required=False)


def _reserve_limit(data):
    """None, or left out, is no limit."""
    if data.get("reserve_limit") is None:
        return None
    return validate.whole_number(data, "reserve_limit", low=0)


def create(club, actor, data):
    trip_id = club.db.run(
        "INSERT INTO trips (title, starts_at, places, meeting_point, reserve_limit) "
        "VALUES (?, ?, ?, ?, ?)",
        validate.text(data, "title"), _future_start(club, data),
        validate.whole_number(data, "places"), _meeting_point(data),
        _reserve_limit(data)).lastrowid
    club.db.run("INSERT INTO contacts VALUES (?, ?)", trip_id, actor["id"])
    club.record("trip_created", actor, trip_id=trip_id)
    return trip_id


def copy(club, actor, trip_id, data):
    """A new trip like this one at another time, with nobody booked and not cancelled."""
    trip = get(club, trip_id)
    new_id = club.db.run(
        "INSERT INTO trips (title, starts_at, places, meeting_point, reserve_limit) "
        "VALUES (?, ?, ?, ?, ?)",
        trip["title"], _future_start(club, data), trip["places"], trip["meeting_point"],
        trip["reserve_limit"]).lastrowid
    club.db.run("INSERT INTO contacts SELECT ?, member_id FROM contacts WHERE trip_id = ?",
                new_id, trip_id)
    club.record("trip_created", actor, trip_id=new_id)
    return new_id


def _check_contacts(club, ids):
    if not isinstance(ids, list) or not all(type(i) is int and 0 < i < 2**62 for i in ids):
        raise bad_request("contacts must be a list of organiser ids.")
    for member_id in ids:
        if not club.db.one("SELECT 1 FROM members WHERE id = ? AND active AND organiser",
                           member_id):
            raise bad_request(f"Member {member_id} is not an organiser.")
    return set(ids)


def change(club, actor, trip_id, data):
    trip = get(club, trip_id)
    bookings.check_open(club, trip)
    title, starts_at, places = trip["title"], trip["starts_at"], trip["places"]
    if "title" in data:
        title = validate.text(data, "title")
    if "starts_at" in data:
        # Sending the current time back unchanged is not a move.
        if stamp(validate.time(data, "starts_at")) != starts_at:
            starts_at = _future_start(club, data)
    if "places" in data:
        places = validate.whole_number(data, "places")
    meeting_point = trip["meeting_point"]
    if "meeting_point" in data:
        meeting_point = _meeting_point(data)
    reserve_limit = trip["reserve_limit"]
    if "reserve_limit" in data:
        reserve_limit = _reserve_limit(data)
    changed = (title, starts_at, places, meeting_point, reserve_limit) != (
        trip["title"], trip["starts_at"], trip["places"], trip["meeting_point"],
        trip["reserve_limit"])

    if "contacts" in data:
        wanted = _check_contacts(club, data["contacts"])
        if wanted != {c["id"] for c in notices.contacts(club, trip_id)}:
            changed = True
            club.db.run("DELETE FROM contacts WHERE trip_id = ?", trip_id)
            for member_id in wanted:
                club.db.run("INSERT INTO contacts VALUES (?, ?)", trip_id, member_id)
    if not changed:
        return

    club.db.run("UPDATE trips SET title = ?, starts_at = ?, places = ?, meeting_point = ?, "
                "reserve_limit = ? WHERE id = ?",
                title, starts_at, places, meeting_point, reserve_limit, trip_id)
    club.record("trip_changed", actor, trip_id=trip_id)
    updated = get(club, trip_id)
    if starts_at != trip["starts_at"]:
        for booking in _everyone(club, trip_id):
            notices.tell(club, "time_changed", updated, booking,
                         old_time=notices.when(club, trip["starts_at"]))
        # Any offer was for the old time.
        club.db.run("UPDATE bookings SET offered = 0 WHERE trip_id = ?", trip_id)
    bookings.settle(club, updated, freed=places > trip["places"])


def _everyone(club, trip_id):
    return bookings.bookings(club, trip_id, "going") + bookings.bookings(club, trip_id, "waiting")


def cancel(club, actor, trip_id):
    trip = get(club, trip_id)
    if trip["cancelled"]:
        return
    bookings.check_open(club, trip)
    club.db.run("UPDATE trips SET cancelled = 1 WHERE id = ?", trip_id)
    club.record("trip_cancelled", actor, trip_id=trip_id)
    for booking in _everyone(club, trip_id):
        notices.tell(club, "cancelled", trip, booking)


def reopen(club, actor, trip_id):
    """Put a cancelled trip back on. Its bookings were kept, so they stand as they were."""
    trip = get(club, trip_id)
    if not trip["cancelled"]:
        return
    if bookings.has_started(club, trip):
        raise Refused("trip_started", "This trip's start time has passed, "
                      "so it cannot be reopened.")
    club.db.run("UPDATE trips SET cancelled = 0 WHERE id = ?", trip_id)
    club.record("trip_reopened", actor, trip_id=trip_id)
    trip = get(club, trip_id)

    # Anyone removed from the club since the cancellation loses their booking now.
    gone = []
    for booking in _everyone(club, trip_id):
        member = members.get(club, booking["member_id"])
        if not member["active"]:
            club.db.run("DELETE FROM bookings WHERE id = ?", booking["id"])
            club.record("dropped_out", actor, member, trip_id)
            gone.append((booking, member))
    freed = False
    for booking, member in gone:
        if booking["status"] == "going":
            freed = True
            if bookings.in_late_window(club, trip):
                notices.late_dropout(club, trip, member,
                                     bookings.bookings(club, trip_id, "waiting"))

    for booking in _everyone(club, trip_id):
        notices.tell(club, "reopened", trip, booking, booking["guest_name"])
    # An offer made before the cancellation is made again if there is still a place.
    club.db.run("UPDATE bookings SET offered = 0 WHERE trip_id = ?", trip_id)
    bookings.settle(club, trip, freed=freed)


def _short_name(name):
    parts = name.split()
    return f"{parts[0]} {parts[-1][0].upper()}." if len(parts) > 1 else name


def _is_offered(club, trip):
    """Whether those waiting for this trip may accept a place now."""
    return not trip["cancelled"] and not bookings.has_started(club, trip) \
        and bookings.in_late_window(club, trip) and bookings.free_places(club, trip) > 0


def view(club, trip, viewer):
    """A trip as this viewer may see it, without the lists of people."""
    me = bookings.standing(club, trip, viewer["id"])
    if me["status"] == "waiting" and _is_offered(club, trip):
        me = {"status": "offered"}
    booking = bookings.find(club, trip["id"], viewer["id"])
    return {
        "id": trip["id"], "title": trip["title"], "starts_at": trip["starts_at"],
        "places": trip["places"], "places_taken": bookings.places_taken(club, trip["id"]),
        "cancelled": bool(trip["cancelled"]),
        "meeting_point": trip["meeting_point"],
        "reserve_limit": trip["reserve_limit"],
        "contacts": [c["id"] for c in notices.contacts(club, trip["id"])],
        "me": me, "my_guest_name": booking["guest_name"] if booking else None,
    }


def listing(club, viewer, include_past):
    rows = club.db.all("SELECT * FROM trips WHERE starts_at > ? ORDER BY starts_at, id",
                       "" if include_past else stamp(club.clock.now()))
    return [view(club, trip, viewer) for trip in rows]


def stats(club):
    """The committee's monthly numbers. Upcoming means not started and not cancelled."""
    upcoming = "FROM trips t WHERE NOT t.cancelled AND t.starts_at > ?"
    now = stamp(club.clock.now())
    trips, places = club.db.one(
        f"SELECT COUNT(*), COALESCE(SUM(t.places), 0) {upcoming}", now)
    taken, waiting = club.db.one(
        "SELECT COALESCE(SUM((b.status = 'going') * (1 + (b.guest_name IS NOT NULL))), 0), "
        "COALESCE(SUM(b.status = 'waiting'), 0) "
        f"FROM bookings b WHERE b.trip_id IN (SELECT t.id {upcoming})", now)
    return {"members": club.db.one("SELECT COUNT(*) FROM members WHERE active")[0],
            "upcoming_trips": trips, "places": places, "places_taken": taken,
            "waiting": waiting}


def export(club):
    """Every trip's own details, past and cancelled ones included. Nothing about bookings."""
    return [{**dict(trip), "cancelled": bool(trip["cancelled"]),
             "contacts": [c["id"] for c in notices.contacts(club, trip["id"])]}
            for trip in club.db.all("SELECT * FROM trips ORDER BY starts_at, id")]


def mine(club, member):
    """The trips still to come that this member is booked on or waiting for, soonest first."""
    rows = club.db.all(
        "SELECT t.* FROM trips t JOIN bookings b ON b.trip_id = t.id "
        "WHERE b.member_id = ? AND NOT t.cancelled AND t.starts_at > ? "
        "ORDER BY t.starts_at, t.id", member["id"], stamp(club.clock.now()))
    result = []
    for trip in rows:
        # An offered member is still on the waiting list, so keeps a position here.
        where = bookings.standing(club, trip, member["id"])
        if where["status"] == "waiting" and _is_offered(club, trip):
            where["status"] = "offered"
        result.append({"id": trip["id"], "title": trip["title"], "starts_at": trip["starts_at"],
                       "meeting_point": trip["meeting_point"], **where})
    return result


def detail(club, trip_id, viewer):
    """Organisers see everyone in full. A member with a place sees short names of those going."""
    trip = get(club, trip_id)
    result = view(club, trip, viewer)
    going = bookings.bookings(club, trip_id, "going")
    if viewer["organiser"]:
        for key, rows in (("going", going),
                          ("waiting", bookings.bookings(club, trip_id, "waiting"))):
            result[key] = [{"member_id": b["member_id"], "name": b["name"], "phone": b["phone"],
                            "guest_name": b["guest_name"]} for b in rows]
    elif result["me"]["status"] == "going":
        result["going"] = []
        for booking in going:
            name = _short_name(booking["name"])
            result["going"].append({"name": name})
            if booking["guest_name"]:
                result["going"].append({"name": f"{name} + guest"})
    return result
