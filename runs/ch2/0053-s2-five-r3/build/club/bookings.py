"""Who gets a place: the club's rules.

* Strictly first come, first served. A booking with a guest needs two places; if
  only one is free the next single person gets it and the pair keeps its turn.
* A freed place goes straight to the waiting list, except in the last
  `late_window_hours`, when everyone waiting is told and the first to accept
  takes it. Until the trip starts it is kept for them.
* Nothing moves once a trip has started or been cancelled.
"""

from datetime import timedelta

from . import clock, emails, members, trips, validate
from .errors import Refused


def size(booking):
    return 2 if booking["guest_name"] else 1


def on_trip(tx, trip_id):
    """Every booking on a trip, in queue order, with the member's details."""
    return tx.all(
        "SELECT b.*, m.name, m.phone, m.email FROM bookings b "
        "JOIN members m ON m.id = b.member_id WHERE b.trip_id = ? ORDER BY b.id",
        trip_id,
    )


def places_taken(people):
    return sum(size(p) for p in people if p["status"] == "going")


def _state(tx, trip_id):
    """The trip, free places (negative if over-full) and the waiting list."""
    trip = trips.get(tx, trip_id)
    people = on_trip(tx, trip_id)
    queue = [p for p in people if p["status"] == "waiting"]
    return trip, trip["places"] - places_taken(people), queue


def _find(tx, trip_id, member_id):
    return tx.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?", trip_id, member_id)


def describe(people, booking):
    result = {"status": booking["status"]}
    if booking["status"] == "waiting":
        queue = [p["id"] for p in people if p["status"] == "waiting"]
        result["position"] = queue.index(booking["id"]) + 1
    if booking["guest_name"]:
        result["guest_name"] = booking["guest_name"]
    return result


def _describe_current(tx, trip_id, member_id):
    return describe(on_trip(tx, trip_id), _find(tx, trip_id, member_id))


def _date(tx, trip):
    return emails.when(tx.config, clock.parse(trip["starts_at"]))


def fill_places(tx, trip_id, new_vacancy):
    """Deal with any free places. Call after anything that could affect them.

    `new_vacancy` says a place has just come free, as opposed to the waiting
    list changing; late in the day only the former is announced again.
    """
    trip, free, queue = _state(tx, trip_id)
    if trip["cancelled"] or trips.has_started(tx, trip):
        return
    fitting = [p for p in queue if size(p) <= free]
    if not fitting:
        return
    late_from = clock.parse(trip["starts_at"]) - timedelta(hours=tx.config.late_window_hours)

    if tx.now < late_from:
        for person in queue:
            if size(person) <= free:
                free -= size(person)
                tx.execute("UPDATE bookings SET status = 'going' WHERE id = ?", person["id"])
                tx.send(
                    person["email"],
                    emails.promoted(trip["title"], _date(tx, trip), person["guest_name"]),
                )
    elif new_vacancy or not any(p["offered"] for p in fitting):
        # Everyone waiting now may claim it, including a pair that would have
        # to leave its guest behind. People who join afterwards may not.
        tx.execute(
            "UPDATE bookings SET offered = 1 WHERE trip_id = ? AND status = 'waiting'", trip_id
        )
        for person in fitting:
            tx.send(person["email"], emails.place_free(trip["title"], _date(tx, trip)))


def sign_up(tx, trip_id, member_id, body, by_organiser):
    """Book a place, or change the guest on an existing booking."""
    trip = trips.get(tx, trip_id)
    trips.require_open(tx, trip)
    member = members.get(tx, member_id)
    guest = body.get("guest_name")
    if guest is not None:
        guest = validate.text(guest, "guest_name", 100, required=False) or None

    booking = _find(tx, trip_id, member_id)
    if booking:
        if "guest_name" in body:
            _change_guest(tx, trip_id, member, booking, guest, by_organiser)
        return _describe_current(tx, trip_id, member_id)

    _, free, queue = _state(tx, trip_id)
    needed = 2 if guest else 1
    if needed > trip["places"]:
        raise Refused(409, "This trip is too small for a guest. You can sign up on your own.")
    # A free place that someone waiting could use is theirs, not a newcomer's.
    has_place = needed <= free and not any(size(p) <= free for p in queue)
    tx.execute(
        "INSERT INTO bookings (trip_id, member_id, status, guest_name) VALUES (?, ?, ?, ?)",
        trip_id, member_id, "going" if has_place else "waiting", guest,
    )
    result = _describe_current(tx, trip_id, member_id)
    if has_place:
        message = emails.going(trip["title"], _date(tx, trip), guest, by_organiser)
    else:
        message = emails.waiting(
            trip["title"], _date(tx, trip), result["position"], guest, by_organiser
        )
    tx.send(member["email"], message)
    return result


def _change_guest(tx, trip_id, member, booking, guest, by_organiser):
    if guest == booking["guest_name"]:
        return
    trip, free, queue = _state(tx, trip_id)
    if guest and not booking["guest_name"]:
        if booking["status"] == "going":
            room = free >= 1 and not any(size(p) <= free for p in queue)
        else:
            room = free >= 2
        if not room:
            raise Refused(
                409, "There's no room for a guest on this trip. Your booking is unchanged."
            )
    tx.execute("UPDATE bookings SET guest_name = ? WHERE id = ?", guest, booking["id"])
    tx.send(
        member["email"],
        emails.guest_changed(trip["title"], _date(tx, trip), guest, by_organiser),
    )
    if not guest:
        fill_places(tx, trip_id, new_vacancy=booking["status"] == "going")


def drop_out(tx, trip_id, member_id, by_organiser):
    trip = trips.get(tx, trip_id)
    trips.require_open(tx, trip)
    member = members.get(tx, member_id)
    booking = _find(tx, trip_id, member_id)
    if not booking:
        raise Refused(409, "Not signed up for this trip")
    tx.execute("DELETE FROM bookings WHERE id = ?", booking["id"])
    tx.send(member["email"], emails.dropped_out(trip["title"], _date(tx, trip), by_organiser))
    fill_places(tx, trip_id, new_vacancy=booking["status"] == "going")


def accept(tx, trip_id, member_id, by_organiser):
    """Claim a place that came free close to the trip."""
    trip = trips.get(tx, trip_id)
    trips.require_open(tx, trip)
    member = members.get(tx, member_id)
    booking = _find(tx, trip_id, member_id)
    if not booking:
        raise Refused(409, "Not on the waiting list for this trip")
    if booking["status"] == "going":
        return _describe_current(tx, trip_id, member_id)  # clicked twice
    _, free, _ = _state(tx, trip_id)
    if not booking["offered"] or size(booking) > free:
        if booking["offered"] and free == 1:
            raise Refused(
                409,
                "Only one place is free. To take it without your guest, remove the guest first.",
            )
        raise Refused(409, "Sorry, there's no place for you to accept at the moment")
    tx.execute("UPDATE bookings SET status = 'going' WHERE id = ?", booking["id"])
    tx.send(
        member["email"],
        emails.going(trip["title"], _date(tx, trip), booking["guest_name"], by_organiser),
    )
    return _describe_current(tx, trip_id, member_id)


def release_all(tx, member_id):
    """Take a removed member off every trip that hasn't started, without email."""
    rows = tx.all(
        "SELECT b.id, b.trip_id, b.status FROM bookings b JOIN trips t ON t.id = b.trip_id "
        "WHERE b.member_id = ? AND t.starts_at > ?",
        member_id, clock.stamp(tx.now),
    )
    for row in rows:
        tx.execute("DELETE FROM bookings WHERE id = ?", row["id"])
        fill_places(tx, row["trip_id"], new_vacancy=row["status"] == "going")
