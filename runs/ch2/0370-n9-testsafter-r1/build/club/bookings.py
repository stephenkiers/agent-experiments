"""Places and the waiting list.

The rules, as the club decided them:

* First come, first served. A member with a guest needs two places, and they
  always wait together.
* Until the late window (the last `late_window_hours`), a free place goes
  automatically to the first person waiting who fits.
* If one place is free and only member-plus-guest bookings are waiting, it is
  offered to them one at a time, for `claim_hours` each, without the guest.
  Nobody else can take it while an offer is held.
* In the late window nothing moves by itself: everyone who could use a free
  place is told, and the first to accept gets it.
* Sign-ups (and new guests) can close `signup_closes_hours` before the start.
  Dropping out, accepting and the waiting list carry on as usual.
* A trip may limit how many bookings wait (`reserve_limit`). A sign-up that
  would go over it is refused; people already waiting stay.
* Nothing moves once a trip has started or been cancelled.

`settle()` applies these rules after any change, and as time passes.
"""
from datetime import timedelta

from . import history, mail, times
from .errors import Refused


# --- reading -----------------------------------------------------------------

def get_trip(ctx, trip_id):
    trip = ctx.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if trip is None:
        raise Refused(404, "We couldn't find that trip.")
    return trip


def get_booking(ctx, trip_id, member_id):
    return ctx.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                   trip_id, member_id)


def size(booking):
    return 2 if booking["guest_name"] is not None else 1


def places_taken(ctx, trip_id):
    return ctx.one(
        """SELECT COALESCE(SUM(1 + (guest_name IS NOT NULL)), 0) FROM bookings
           WHERE trip_id = ? AND state = 'going'""", trip_id)[0]


def free_places(ctx, trip):
    """Negative if an organiser has cut the places below the number going."""
    return trip["places"] - places_taken(ctx, trip["id"])


def waiting(ctx, trip_id):
    return ctx.all("SELECT * FROM bookings WHERE trip_id = ? AND state = 'waiting' ORDER BY seq",
                   trip_id)


def position(ctx, booking):
    return ctx.one(
        "SELECT COUNT(*) FROM bookings WHERE trip_id = ? AND state = 'waiting' AND seq <= ?",
        booking["trip_id"], booking["seq"])[0]


def has_started(ctx, trip):
    return ctx.now >= times.parse(trip["starts_at"])


def late_from(ctx, trip):
    return times.parse(trip["starts_at"]) - timedelta(hours=ctx.settings["late_window_hours"])


def is_late(ctx, trip):
    return ctx.now >= late_from(ctx, trip)


def _check_signups_open(ctx, trip):
    """Refuse once it is less than `signup_closes_hours` to the start. 0 never closes."""
    left = times.parse(trip["starts_at"]) - ctx.now
    # Compared in seconds: a huge setting would overflow a timedelta.
    if left.total_seconds() < ctx.settings["signup_closes_hours"] * 3600:
        raise Refused(409, "Sorry, sign-ups for this trip have closed.")


def is_offered(ctx, trip, booking):
    """Whether this waiting booking may accept a place right now."""
    if booking["state"] != "waiting" or trip["cancelled"] or has_started(ctx, trip):
        return False
    if free_places(ctx, trip) <= 0:
        return False
    if is_late(ctx, trip):
        return bool(booking["told_free"])
    return bool(booking["offer_expires_at"]
                and booking["offer_expires_at"] > times.store(ctx.now))


def standing(ctx, trip_id, member_id):
    """The reply to a sign-up: {"status": ..., "position": ...}."""
    booking = get_booking(ctx, trip_id, member_id)
    if booking is None:
        return {"status": "none"}
    if booking["state"] == "going":
        return {"status": "going"}
    return {"status": "waiting", "position": position(ctx, booking)}


# --- email -------------------------------------------------------------------

def notify(ctx, kind, trip, member_id, guest_name=None, **extra):
    """Email a member about a trip."""
    member = ctx.one("SELECT * FROM members WHERE id = ?", member_id)
    if member is None or not member["active"]:
        return
    booking = get_booking(ctx, trip["id"], member_id)
    if booking is not None:
        guest_name = booking["guest_name"]
    values = trip_values(ctx, trip, member["name"], guest_name)
    values.update(extra)
    mail.queue(ctx, kind, member["email"], values, trip=trip, member_id=member_id)


def trip_values(ctx, trip, member_name, guest_name):
    return {
        "member_name": member_name,
        "trip_title": trip["title"],
        "trip_time": times.in_words(times.parse(trip["starts_at"]), ctx.zone),
        "description": trip["description"],
        "guest_name": guest_name or "",
    }


def _warn_contacts(ctx, trip, member_id, guest_name):
    """Someone gave up a place late on: tell the contacts, who may need to phone people."""
    member = ctx.one("SELECT * FROM members WHERE id = ?", member_id)
    addresses = [row["email"] for row in mail.contacts(ctx, trip["id"])]
    if not addresses and ctx.settings["club_contact"]:
        addresses = [ctx.settings["club_contact"]]
    values = trip_values(ctx, trip, member["name"], guest_name)
    for address in addresses:
        mail.queue(ctx, "late_dropout", address, values, trip=trip, about_id=member_id)


def withdraw_unsent(ctx, trip_id, member_id=None):
    """Remove queued mail that a change has made untrue."""
    who, values = ("", (trip_id,)) if member_id is None else (
        " AND member_id = ?", (trip_id, member_id))
    stale = ctx.all(
        f"""SELECT id, kind, member_id FROM mail WHERE trip_id = ?{who}
            AND kind IN ('reminder', 'offer', 'place_free', 'promoted')""", *values)
    for row in stale:
        ctx.run("DELETE FROM mail WHERE id = ?", row["id"])
        if row["kind"] == "reminder":  # it never arrived, so it may be sent again
            ctx.run("DELETE FROM reminders WHERE trip_id = ? AND member_id = ?",
                    trip_id, row["member_id"])


# --- the waiting list --------------------------------------------------------

def _set(ctx, booking, **changes):
    columns = ", ".join(f"{name} = ?" for name in changes)
    ctx.run(f"UPDATE bookings SET {columns} WHERE trip_id = ? AND member_id = ?",
            *changes.values(), booking["trip_id"], booking["member_id"])


def _take_place(ctx, booking, keep_guest=True):
    changes = {"state": "going", "offer_expires_at": None, "offer_lapsed": 0, "told_free": 0}
    if not keep_guest:
        changes["guest_name"] = None
    _set(ctx, booking, **changes)


def _clear_offers(ctx, trip_id):
    """The trip is full: the next place to come free starts afresh."""
    ctx.run("""UPDATE bookings SET offer_expires_at = NULL, offer_lapsed = 0, told_free = 0
               WHERE trip_id = ?""", trip_id)


def settle(ctx, trip_id, quiet=None):
    """Apply the waiting-list rules. `quiet` is a member who is told separately."""
    trip = get_trip(ctx, trip_id)
    if trip["cancelled"] or has_started(ctx, trip):
        return
    if free_places(ctx, trip) <= 0:
        _clear_offers(ctx, trip_id)
    elif is_late(ctx, trip):
        _tell_everyone(ctx, trip)
    else:
        _fill_in_order(ctx, trip, quiet)


def _fill_in_order(ctx, trip, quiet):
    trip_id = trip["id"]
    stamp = times.store(ctx.now)
    ctx.run("UPDATE bookings SET told_free = 0 WHERE trip_id = ?", trip_id)
    ctx.run("""UPDATE bookings SET offer_expires_at = NULL, offer_lapsed = 1
               WHERE trip_id = ? AND offer_expires_at <= ?""", trip_id, stamp)
    free = free_places(ctx, trip)
    queue = waiting(ctx, trip_id)

    def promote(booking):
        nonlocal free
        _take_place(ctx, booking)
        free -= size(booking)
        queue.remove(booking)
        if booking["member_id"] != quiet:
            notify(ctx, "promoted", trip, booking["member_id"])

    holder = next((b for b in queue if b["offer_expires_at"]), None)
    if holder is not None:
        if size(holder) == 1:  # they've dropped their guest, so now they fit
            promote(holder)
            holder = None
        elif free == 1:
            return  # the place is held for them
        else:  # two or more places: the normal order applies again
            _set(ctx, holder, offer_expires_at=None)

    for booking in list(queue):
        if size(booking) <= free:
            promote(booking)

    if free <= 0:
        _clear_offers(ctx, trip_id)
    elif free == 1 and queue:  # only member-plus-guest bookings are left
        if holder is not None and holder in queue:
            _set(ctx, holder, offer_expires_at=holder["offer_expires_at"])
            return
        booking = next((b for b in queue if not b["offer_lapsed"]), None)
        if booking is not None:
            expires = min(ctx.now + timedelta(hours=ctx.settings["claim_hours"]),
                          late_from(ctx, trip))
            _set(ctx, booking, offer_expires_at=times.store(expires))
            notify(ctx, "offer", trip, booking["member_id"],
                   deadline=times.in_words(expires, ctx.zone))


def _tell_everyone(ctx, trip):
    """Late window: tell whoever could use a free place. First to accept gets it."""
    free = free_places(ctx, trip)
    queue = waiting(ctx, trip["id"])
    solo_waiting = any(size(booking) == 1 for booking in queue)
    deadline = times.in_words(times.parse(trip["starts_at"]), ctx.zone)
    for booking in queue:
        held_offer = booking["offer_expires_at"] is not None
        fits = size(booking) <= free or not solo_waiting
        if booking["told_free"] or not (fits or held_offer):
            continue
        _set(ctx, booking, offer_expires_at=None, told_free=1)
        notify(ctx, "place_free", trip, booking["member_id"], deadline=deadline)


# --- what members (or organisers for them) do --------------------------------

def _open_trip(ctx, trip_id):
    trip = get_trip(ctx, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "This trip has been cancelled.")
    if has_started(ctx, trip):
        raise Refused(409, "This trip has already started.")
    return trip


def sign_up(ctx, actor_id, trip_id, member_id, guest_name=None):
    trip = _open_trip(ctx, trip_id)
    booking = get_booking(ctx, trip_id, member_id)
    if booking is not None:
        if guest_name is not None and guest_name != booking["guest_name"]:
            if booking["guest_name"] is None:  # one more person; a new name isn't
                _check_signups_open(ctx, trip)
            _add_guest(ctx, actor_id, trip, booking, guest_name)
        return standing(ctx, trip_id, member_id)

    _check_signups_open(ctx, trip)
    others_waiting = bool(waiting(ctx, trip_id))
    seq = ctx.one("SELECT COALESCE(MAX(seq), 0) + 1 FROM bookings")[0]
    ctx.run("""INSERT INTO bookings (trip_id, member_id, state, guest_name, seq)
               VALUES (?, ?, 'waiting', ?, ?)""", trip_id, member_id, guest_name, seq)
    booking = get_booking(ctx, trip_id, member_id)
    # Before the late window settle() places them. Within it nothing moves by
    # itself, so a place is only theirs if nobody else was waiting for it.
    if is_late(ctx, trip) and not others_waiting and size(booking) <= free_places(ctx, trip):
        _take_place(ctx, booking)
    history.record(ctx, actor_id, "signup", trip_id, member_id)
    settle(ctx, trip_id, quiet=member_id)

    result = standing(ctx, trip_id, member_id)
    limit = trip["reserve_limit"]
    if result["status"] == "waiting" and limit is not None and len(waiting(ctx, trip_id)) > limit:
        # Refusing undoes the whole request: the booking, its history and any email.
        raise Refused(409, "Sorry, this trip is full and it has no waiting list." if limit == 0
                      else "Sorry, this trip is full and so is its waiting list.")
    if result["status"] == "going":
        notify(ctx, "signed_up", trip, member_id)
    else:
        notify(ctx, "waitlisted", trip, member_id, position=result["position"])
    return result


def _add_guest(ctx, actor_id, trip, booking, guest_name):
    """Add a guest to an existing booking, or change the guest's name."""
    trip_id, member_id = trip["id"], booking["member_id"]
    if booking["guest_name"] is None:
        free = free_places(ctx, trip)
        queue = waiting(ctx, trip_id)
        if booking["state"] == "going":
            reserved = any(b["offer_expires_at"] for b in queue) or (is_late(ctx, trip) and queue)
            room = free >= 1 and not reserved
        else:
            room = free >= 2
        if not room:
            raise Refused(409, "Sorry, there isn't room to add a guest to this trip. "
                               "Your booking has not changed.")
    _set(ctx, booking, guest_name=guest_name)
    history.record(ctx, actor_id, "guest_add", trip_id, member_id)
    settle(ctx, trip_id)
    notify(ctx, "guest_changed", trip, member_id, **_position_value(ctx, trip_id, member_id))


def _position_value(ctx, trip_id, member_id):
    return {"position": standing(ctx, trip_id, member_id).get("position", "")}


def remove_guest(ctx, actor_id, trip_id, member_id):
    trip = _open_trip(ctx, trip_id)
    booking = get_booking(ctx, trip_id, member_id)
    if booking is None:
        raise Refused(409, "There is no booking on this trip to remove a guest from.")
    if booking["guest_name"] is not None:
        _set(ctx, booking, guest_name=None)
        history.record(ctx, actor_id, "guest_remove", trip_id, member_id)
        if booking["state"] == "going" and is_late(ctx, trip):
            _warn_contacts(ctx, trip, member_id, booking["guest_name"])
        notify(ctx, "guest_changed", trip, member_id, **_position_value(ctx, trip_id, member_id))
        settle(ctx, trip_id)
    return {"status": standing(ctx, trip_id, member_id)["status"]}


def drop_out(ctx, actor_id, trip_id, member_id):
    trip = _open_trip(ctx, trip_id)
    booking = get_booking(ctx, trip_id, member_id)
    if booking is not None:
        _remove_booking(ctx, actor_id, booking)
        notify(ctx, "dropped_out", trip, member_id, guest_name=booking["guest_name"])
        if booking["state"] == "going" and is_late(ctx, trip):
            _warn_contacts(ctx, trip, member_id, booking["guest_name"])
        settle(ctx, trip_id)
    return {"status": "none"}


def _remove_booking(ctx, actor_id, booking):
    trip_id, member_id = booking["trip_id"], booking["member_id"]
    ctx.run("DELETE FROM bookings WHERE trip_id = ? AND member_id = ?", trip_id, member_id)
    withdraw_unsent(ctx, trip_id, member_id)
    history.record(ctx, actor_id, "dropout", trip_id, member_id)


def release_all(ctx, actor_id, member_id):
    """A member is leaving the club: free their places on future trips, without emailing them.

    Cancelled trips too, as they can be reopened."""
    rows = ctx.all(
        """SELECT b.* FROM bookings b JOIN trips t ON t.id = b.trip_id
           WHERE b.member_id = ? AND t.starts_at > ?""",
        member_id, times.store(ctx.now))
    for booking in rows:
        _remove_booking(ctx, actor_id, booking)
        settle(ctx, booking["trip_id"])


def release_inactive(ctx, actor_id, trip_id):
    """Free places still held by people who left while the trip was cancelled."""
    rows = ctx.all(
        """SELECT b.* FROM bookings b JOIN members m ON m.id = b.member_id
           WHERE b.trip_id = ? AND m.active = 0""", trip_id)
    for booking in rows:
        _remove_booking(ctx, actor_id, booking)


def accept(ctx, actor_id, trip_id, member_id):
    trip = _open_trip(ctx, trip_id)
    booking = get_booking(ctx, trip_id, member_id)
    if booking is not None and booking["state"] == "going":
        return {"status": "going"}  # a second click
    if booking is None or not is_offered(ctx, trip, booking):
        raise Refused(409, "Sorry, there is no place for you to accept on this trip at the moment.")
    # With one place for two people, the member goes without the guest.
    _take_place(ctx, booking, keep_guest=size(booking) <= free_places(ctx, trip))
    history.record(ctx, actor_id, "accept", trip_id, member_id)
    notify(ctx, "promoted", trip, member_id)
    settle(ctx, trip_id)
    return {"status": "going"}


# --- as time passes ----------------------------------------------------------

def run_due(ctx):
    """Everything that happens by the clock: offers running out, the late window, reminders."""
    upcoming = ctx.all("SELECT id FROM trips WHERE cancelled = 0 AND starts_at > ?",
                       times.store(ctx.now))
    for row in upcoming:
        settle(ctx, row["id"])
        _remind(ctx, get_trip(ctx, row["id"]))


def _remind(ctx, trip):
    """Once per person per date, to those with a place. Late arrivals get it at once."""
    due = times.reminder_due(times.parse(trip["starts_at"]), ctx.zone,
                             ctx.settings["reminder_days"], ctx.settings["reminder_hour"])
    if ctx.now < due:
        return
    unreminded = ctx.all(
        """SELECT b.member_id FROM bookings b
           WHERE b.trip_id = ? AND b.state = 'going' AND NOT EXISTS (
               SELECT 1 FROM reminders r WHERE r.trip_id = b.trip_id
               AND r.member_id = b.member_id AND r.schedule = ?)
           ORDER BY b.seq""", trip["id"], trip["schedule"])
    for row in unreminded:
        ctx.run("INSERT INTO reminders (trip_id, member_id, schedule) VALUES (?, ?, ?)",
                trip["id"], row["member_id"], trip["schedule"])
        notify(ctx, "reminder", trip, row["member_id"])
