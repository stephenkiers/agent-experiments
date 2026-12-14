"""Sign-ups, guests, drop-outs and the waiting list.

The rules, in one place:
* A member and their guests take one place each and are never split.
* Waiting is first come, first served. Someone whose party does not fit is
  passed over but keeps their turn.
* Until the last late_window_hours, free places go to waiting people at once.
  After that everyone waiting is told and the first to accept gets the place.
* Lowering the number of places never removes anyone.
"""
import json

from . import clock, history, notices
from .db import insert
from .errors import Refused


def has_started(app, trip):
    return trip["starts_at"] <= app.clock.now()


def is_late(app, trip):
    opens = clock.plus(trip["starts_at"], hours=-app.settings.late_window_hours)
    return app.clock.now() >= opens


def require_open(app, trip):
    if trip["cancelled"]:
        raise Refused("This trip has been cancelled.")
    if has_started(app, trip):
        raise Refused("This trip has already started.")


def _rows(conn, where, values):
    rows = conn.execute(
        "SELECT b.*, members.name, members.phone, members.email, members.id AS id "
        "FROM bookings b JOIN members ON members.id = b.member_id "
        f"WHERE {where} ORDER BY b.seq", values)
    return [dict(row, guests=json.loads(row["guests"])) for row in rows]


def for_trip(conn, trip_id, status):
    return _rows(conn, "b.trip_id = ? AND b.status = ?", (trip_id, status))


def find(conn, trip_id, member_id):
    rows = _rows(conn, "b.trip_id = ? AND b.member_id = ?", (trip_id, member_id))
    return rows[0] if rows else None


def size(booking):
    return 1 + len(booking["guests"])


def places_taken(conn, trip_id):
    return sum(size(booking) for booking in for_trip(conn, trip_id, "going"))


def free_places(conn, trip):
    """Negative when an organiser has cut the places below the number going."""
    return trip["places"] - places_taken(conn, trip["id"])


def status_of(conn, trip_id, member_id):
    booking = find(conn, trip_id, member_id)
    if booking is None:
        return {"status": None}
    if booking["status"] == "going":
        return {"status": "going"}
    queue = [row["member_id"] for row in for_trip(conn, trip_id, "waiting")]
    return {"status": "waiting", "position": queue.index(member_id) + 1}


def _wanted_by_waiting(conn, trip_id, free):
    return any(size(row) <= free for row in for_trip(conn, trip_id, "waiting"))


def _set(conn, booking, **changes):
    if "guests" in changes:
        changes["guests"] = json.dumps(changes["guests"])
    sets = ", ".join(f"{column} = ?" for column in changes)
    conn.execute(f"UPDATE bookings SET {sets} WHERE trip_id = ? AND member_id = ?",
                 [*changes.values(), booking["trip_id"], booking["member_id"]])


def _offer(app, conn, trip, booking, free):
    note = ""
    if size(booking) > free:
        note = (f"\nYou are booked with a guest, so you need {size(booking)} places. To take "
                "a place on your own, remove your guest first and then accept.")
    notices.tell_member(app, conn, "place_free", trip, booking, booking["guests"],
                        free=free, guest_note=note)


def settle(app, conn, trip, free_before):
    """Pass on free places after anything that may have changed them."""
    if trip["cancelled"] or has_started(app, trip):
        return
    free = free_places(conn, trip)
    if is_late(app, trip):
        if free > max(free_before, 0):
            for booking in for_trip(conn, trip["id"], "waiting"):
                _offer(app, conn, trip, booking, free)
        return
    for booking in for_trip(conn, trip["id"], "waiting"):
        if size(booking) <= free:
            free -= size(booking)
            _set(conn, booking, status="going")
            history.record(app, conn, "promoted", member_id=booking["member_id"],
                           trip_id=trip["id"])
            notices.tell_member(app, conn, "promoted", trip, booking, booking["guests"])


def sign_up(app, conn, trip, member, actor, guest_name=None):
    """Book a place, or add a guest to an existing booking."""
    require_open(app, trip)
    booking = find(conn, trip["id"], member["id"])
    if booking:
        if guest_name:
            _add_guest(app, conn, trip, member, actor, booking, guest_name)
        return status_of(conn, trip["id"], member["id"])

    guests = [guest_name] if guest_name else []
    if len(guests) > app.settings.guests_per_member:
        raise Refused("Guests are not allowed on trips.")
    free = free_places(conn, trip)
    going = 1 + len(guests) <= free and not _wanted_by_waiting(conn, trip["id"], free)
    seq = conn.execute("SELECT COALESCE(MAX(seq), 0) + 1 FROM bookings WHERE trip_id = ?",
                       (trip["id"],)).fetchone()[0]
    insert(conn, "bookings", trip_id=trip["id"], member_id=member["id"],
           status="going" if going else "waiting", seq=seq, guests=json.dumps(guests))
    status = status_of(conn, trip["id"], member["id"])
    history.record(app, conn, "signed_up" if going else "joined_waiting_list", actor,
                   member_id=member["id"], trip_id=trip["id"], guests=guests)
    notices.tell_member(app, conn, "signed_up" if going else "waiting", trip, member,
                        guests, actor, **({} if going else {"position": status["position"]}))
    if not going and 1 + len(guests) <= free and is_late(app, trip):
        # Joined the queue while a place is up for grabs: they may accept it too.
        _offer(app, conn, trip, find(conn, trip["id"], member["id"]), free)
    return status


def _add_guest(app, conn, trip, member, actor, booking, guest_name):
    guests = booking["guests"]
    if guest_name.casefold() in (name.casefold() for name in guests):
        return
    limit = app.settings.guests_per_member
    if len(guests) >= limit:
        raise Refused(f"You can bring {limit} guest(s) on a trip. Your booking is unchanged.")
    if booking["status"] == "going":
        free = free_places(conn, trip)
        if free < 1 or _wanted_by_waiting(conn, trip["id"], free):
            raise Refused("There is no free place for a guest. Your booking is unchanged.")
    guests = guests + [guest_name]
    _set(conn, booking, guests=guests)
    history.record(app, conn, "guest_added", actor, member_id=member["id"],
                   trip_id=trip["id"], guest=guest_name)
    notices.tell_member(app, conn, "guest_added", trip, member, guests, actor)


def remove_guest(app, conn, trip, member, actor, guest_name=None):
    require_open(app, trip)
    booking = find(conn, trip["id"], member["id"])
    if booking is None or not booking["guests"]:
        raise Refused("There is no guest on that booking.")
    guests = list(booking["guests"])
    if guest_name is None:
        removed = guests.pop()
    else:
        matches = [g for g in guests if g.casefold() == guest_name.casefold()]
        if not matches:
            raise Refused("There is no guest of that name on the booking.")
        removed = matches[0]
        guests.remove(removed)
    free_before = free_places(conn, trip)
    _set(conn, booking, guests=guests)
    history.record(app, conn, "guest_removed", actor, member_id=member["id"],
                   trip_id=trip["id"], guest=removed)
    notices.tell_member(app, conn, "guest_removed", trip, member, guests, actor)
    settle(app, conn, trip, free_before)
    if is_late(app, trip):
        free = free_places(conn, trip)
        if booking["status"] == "going":
            _tell_contacts_freed(app, conn, trip, f"A guest of {member['name']}")
        elif size(booking) > free >= 1 + len(guests):
            _offer(app, conn, trip, find(conn, trip["id"], member["id"]), free)
    return status_of(conn, trip["id"], member["id"])


def _waiting_text(conn, trip):
    """For organisers only: who to ring about a place that is still free."""
    free = free_places(conn, trip)
    waiting = for_trip(conn, trip["id"], "waiting")
    if free <= 0:
        return "There is no free place now."
    if not waiting:
        return f"{free} place(s) free, and nobody is waiting."
    lines = [f"{n}. {row['name']}, {row['phone'] or 'no phone number'}"
             + (f" (with guest {', '.join(row['guests'])})" if row["guests"] else "")
             for n, row in enumerate(waiting, 1)]
    return f"{free} place(s) still free. Waiting, in order:\n" + "\n".join(lines)


def _tell_contacts_freed(app, conn, trip, who):
    notices.tell_contacts(app, conn, "organiser_dropout", trip, member=who,
                          waiting_list=_waiting_text(conn, trip))


def _release(app, conn, trip, booking):
    """Take a booking off a trip and pass on whatever it held."""
    free_before = free_places(conn, trip)
    conn.execute("DELETE FROM bookings WHERE trip_id = ? AND member_id = ?",
                 (trip["id"], booking["member_id"]))
    settle(app, conn, trip, free_before)
    if booking["status"] == "going" and is_late(app, trip):
        _tell_contacts_freed(app, conn, trip, booking["name"])


def drop_out(app, conn, trip, member, actor):
    require_open(app, trip)
    booking = find(conn, trip["id"], member["id"])
    if booking is None:
        raise Refused("There is no booking on this trip to drop.")
    history.record(app, conn, "dropped_out", actor, member_id=member["id"],
                   trip_id=trip["id"], was=booking["status"])
    notices.tell_member(app, conn, "dropped_out", trip, member, booking["guests"], actor)
    _release(app, conn, trip, booking)


def release_all(app, conn, actor, member):
    """A member has left the club: free their future places, without mailing them."""
    trips = conn.execute(
        "SELECT trips.* FROM trips JOIN bookings b ON b.trip_id = trips.id "
        "WHERE b.member_id = ? AND NOT cancelled AND starts_at > ? ORDER BY starts_at",
        (member["id"], app.clock.now())).fetchall()
    for trip in trips:
        booking = find(conn, trip["id"], member["id"])
        history.record(app, conn, "dropped_out", actor, member_id=member["id"],
                       trip_id=trip["id"], was=booking["status"], reason="removed from club")
        _release(app, conn, trip, booking)


def accept(app, conn, trip, member, actor):
    """Take a free place from the waiting list."""
    require_open(app, trip)
    booking = find(conn, trip["id"], member["id"])
    if booking is None:
        raise Refused("Only people on the waiting list can accept a place.")
    if booking["status"] == "going":
        return {"status": "going"}
    if size(booking) > free_places(conn, trip):
        raise Refused("Sorry, there is no free place for you: it has gone. "
                      "You keep your position on the waiting list.")
    _set(conn, booking, status="going")
    history.record(app, conn, "accepted", actor, member_id=member["id"], trip_id=trip["id"])
    notices.tell_member(app, conn, "accepted", trip, member, booking["guests"], actor)
    if is_late(app, trip):
        notices.tell_contacts(app, conn, "organiser_accepted", trip, member=member["name"],
                              waiting_list=_waiting_text(conn, trip))
    return {"status": "going"}


def queue_reminders(app, conn):
    """Remind everyone with a place whose reminder is due and not yet issued."""
    now = app.clock.now()
    trips = conn.execute("SELECT * FROM trips WHERE NOT cancelled AND starts_at > ?",
                         (now,)).fetchall()
    for trip in trips:
        if app.settings.reminder_due(trip["starts_at"]) > now:
            continue
        done = {row["member_id"] for row in conn.execute(
            "SELECT member_id FROM reminders WHERE trip_id = ? AND starts_at = ?",
            (trip["id"], trip["starts_at"]))}
        for booking in for_trip(conn, trip["id"], "going"):
            if booking["member_id"] in done:
                continue
            insert(conn, "reminders", trip_id=trip["id"], member_id=booking["member_id"],
                   starts_at=trip["starts_at"])
            notices.tell_member(app, conn, "reminder", trip, booking, booking["guests"])
