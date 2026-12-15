"""The rules for trips: who has a place, who waits, who is offered a place, and when mail is due.

Everything here works on plain dicts that are saved as JSON. Functions that change a trip
add a *notice* to a list the caller passes in. A notice says what to tell whom
(`kind`, `member_id`, `trip_id`, plus extras); the service turns notices into mail.

Vocabulary used below:
- A *booking* is one member on one trip, with no guest or one guest. A member has at most one.
- A *seat* is one place on the trip. A booking with a guest needs two seats.
- A booking is *going* (holds its seats) or *waiting* (in the queue, ordered by `seq`).
- A waiting booking can be *offered* a seat: either a held offer with a deadline (`offer_until`)
  when the trip is not in its last hours, or, once the trip is inside its late window, an open
  race (`race_open`) where the first to accept gets the seat.
"""

from datetime import datetime, time, timedelta, timezone

from .errors import ClubError
from .timeutil import format_utc, parse_utc


def notice(kind, member_id=None, trip_id=None, **extra):
    return {"kind": kind, "member_id": member_id, "trip_id": trip_id, **extra}


# --- reading a trip -------------------------------------------------------------------

def seats(booking):
    return 2 if booking["guest_name"] else 1


def starts(trip):
    return parse_utc(trip["starts_at"])


def is_started(trip, now):
    return now >= starts(trip)


def is_late(trip, now, config):
    return now >= starts(trip) - timedelta(hours=config.late_window_hours)


def reminder_time(trip, config):
    """Reminder day at the reminder hour, in the club's time zone, as a UTC moment."""
    local_start = starts(trip).astimezone(config.zone)
    day = local_start.date() - timedelta(days=config.reminder_days)
    local = datetime.combine(day, time(config.reminder_hour), tzinfo=config.zone)
    return local.astimezone(timezone.utc)


def find(trip, member_id):
    return next((b for b in trip["bookings"] if b["member_id"] == member_id), None)


def going(trip):
    return sorted((b for b in trip["bookings"] if b["status"] == "going"), key=lambda b: b["seq"])


def waiting(trip):
    return sorted((b for b in trip["bookings"] if b["status"] == "waiting"), key=lambda b: b["seq"])


def places_taken(trip):
    return sum(seats(b) for b in going(trip))


def held(trip):
    """Seats held for waiting bookings that have an offer with a deadline."""
    return sum(1 for b in waiting(trip) if b["offer_until"] is not None)


def free_places(trip):
    return max(0, trip["places"] - places_taken(trip) - held(trip))


def position(trip, booking):
    return waiting(trip).index(booking) + 1


def is_offered(trip, booking):
    if booking["status"] != "waiting":
        return False
    return booking["offer_until"] is not None or trip["race_open"]


# --- changing a trip ------------------------------------------------------------------

def _place(trip, booking, reason, notices):
    booking["status"] = "going"
    notices.append(notice("going", booking["member_id"], trip["id"], reason=reason))


def _next_in_turn(candidates, last_offered_seq):
    """The next candidate after the one last offered, wrapping round to the first."""
    later = [b for b in candidates if b["seq"] > last_offered_seq]
    return (later or candidates)[0]


def allocate(trip, now, config, notices, winner=None):
    """Give free places to waiting bookings by the club's rules. Safe to run at any time.

    - Before the late window, a free place goes at once to the first waiting booking that
      fits (so a single goes ahead of a pair). If none fits, the one seat is held for the
      next pair in turn, with a deadline; it passes on if the deadline passes.
    - Inside the late window nothing is moved. Everyone waiting is told, and the first to
      accept gets the seat (see `accept`).
    """
    if trip["cancelled"] or is_started(trip, now):
        return
    if is_late(trip, now, config):
        for booking in trip["bookings"]:
            booking["offer_until"] = None
        if not trip["race_open"] and free_places(trip) > 0 and waiting(trip):
            trip["race_open"] = True
            for booking in waiting(trip):
                notices.append(notice("open_place", booking["member_id"], trip["id"]))
        _close_race_if_full(trip, notices, winner)
        return

    trip["race_open"] = False
    while True:
        free = free_places(trip)
        if free <= 0:
            return
        queue = waiting(trip)
        fitting = [b for b in queue if b["offer_until"] is None and seats(b) <= free]
        if fitting:
            _place(trip, fitting[0], "moved_up", notices)
            continue
        plain = [b for b in queue if b["offer_until"] is None]
        if plain:
            chosen = _next_in_turn(plain, trip["last_offer_seq"])
            chosen["offer_until"] = format_utc(now + timedelta(hours=config.claim_hours))
            trip["last_offer_seq"] = chosen["seq"]
            notices.append(notice("offer", chosen["member_id"], trip["id"], until=chosen["offer_until"]))
        return


def _close_race_if_full(trip, notices, winner=None):
    if trip["race_open"] and free_places(trip) == 0:
        trip["race_open"] = False
        for booking in waiting(trip):
            if booking["member_id"] != winner:
                notices.append(notice("place_gone", booking["member_id"], trip["id"]))


def add_booking(trip, member_id, guest_name, now, config, notices, reason):
    """Put a member on the trip: going if there is room and nobody ahead, else waiting."""
    booking = {
        "member_id": member_id,
        "guest_name": guest_name,
        "status": "waiting",
        "seq": trip["next_seq"],
        "offer_until": None,
    }
    trip["next_seq"] += 1
    ahead = waiting(trip)
    trip["bookings"].append(booking)

    if not ahead and seats(booking) <= free_places(trip):
        _place(trip, booking, reason, notices)
        return booking

    race_was_open = trip["race_open"]
    allocate(trip, now, config, notices)
    if booking["status"] == "going":
        for pending in notices:
            if pending["kind"] == "going" and pending["member_id"] == member_id:
                pending["reason"] = reason
    elif race_was_open:
        notices.append(notice("open_place", member_id, trip["id"]))
    elif not is_offered(trip, booking):
        notices.append(notice("waiting", member_id, trip["id"], position=position(trip, booking)))
    return booking


def accept(trip, member_id, now, config, notices):
    """Take a place that is offered to this member. Refuses if it has gone."""
    booking = find(trip, member_id)
    if booking is None:
        raise ClubError(409, "Sorry, that place has already gone.")
    if booking["status"] == "going":
        return booking
    can_take = booking["offer_until"] is not None or (trip["race_open"] and free_places(trip) >= 1)
    if not can_take:
        raise ClubError(409, "Sorry, that place has already gone.")
    booking["guest_name"] = None
    booking["offer_until"] = None
    _place(trip, booking, "accepted", notices)
    allocate(trip, now, config, notices, winner=member_id)
    return booking


def drop(trip, member_id, now, config, notices):
    """Remove a member's booking (and their guest) and pass on the place. Returns False if none."""
    booking = find(trip, member_id)
    if booking is None:
        return False
    trip["bookings"].remove(booking)
    allocate(trip, now, config, notices)
    return True


def expire_offers(trip, now):
    """Drop held offers whose deadline has passed. Returns True if any did."""
    expired = False
    for booking in trip["bookings"]:
        if booking["offer_until"] and parse_utc(booking["offer_until"]) <= now:
            booking["offer_until"] = None
            expired = True
    return expired


def cancel(trip, notices):
    trip["cancelled"] = True
    trip["race_open"] = False
    for booking in trip["bookings"]:
        booking["offer_until"] = None
        notices.append(notice("trip_cancelled", booking["member_id"], trip["id"]))


def tell_of_change(trip, notices):
    for booking in trip["bookings"]:
        notices.append(notice("trip_changed", booking["member_id"], trip["id"]))


def due_reminders(trip, now, config, notices):
    """One reminder to each member with a place, once per trip, when the reminder time comes."""
    if trip["cancelled"] or is_started(trip, now) or now < reminder_time(trip, config):
        return
    for booking in going(trip):
        if booking["member_id"] not in trip["reminded"]:
            trip["reminded"].append(booking["member_id"])
            notices.append(notice("reminder", booking["member_id"], trip["id"]))


def due_empty_place_alert(trip, now, config, notices):
    """Once, a set number of hours before the start, if places are still free."""
    if trip["cancelled"] or trip["empty_alert_sent"] or is_started(trip, now):
        return
    if now < starts(trip) - timedelta(hours=config.empty_place_alert_hours):
        return
    trip["empty_alert_sent"] = True
    if places_taken(trip) < trip["places"]:
        notices.append(notice("empty_place", None, trip["id"]))


# --- what the screens see -------------------------------------------------------------

def short_name(name):
    """'Mary Ann O'Neil' becomes "Mary O'.", as members see each other."""
    parts = name.split()
    if not parts:
        return "Member"
    if len(parts) == 1:
        return parts[0]
    return f"{parts[0]} {parts[-1][0]}."


def summary(trip):
    return {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": trip["starts_at"],
        "places": trip["places"],
        "places_taken": places_taken(trip),
        "cancelled": trip["cancelled"],
    }


def organiser_view(trip, members_by_id):
    def person(booking):
        member = members_by_id[booking["member_id"]]
        return {
            "member_id": booking["member_id"],
            "name": member["name"],
            "phone": member["phone"],
            "guest_name": booking["guest_name"],
        }

    view = summary(trip)
    view["contacts"] = list(trip["contacts"])
    view["going"] = [person(b) for b in going(trip)]
    view["waiting"] = [
        {**person(b), "position": position(trip, b), "offered": is_offered(trip, b)}
        for b in waiting(trip)
    ]
    return view


def member_view(trip, viewer_id, members_by_id):
    view = summary(trip)
    mine = find(trip, viewer_id)
    if mine is None:
        view["me"] = {"status": "none"}
    elif mine["status"] == "going":
        view["me"] = {"status": "going", "guest_name": mine["guest_name"]}
    else:
        status = "offered" if is_offered(trip, mine) else "waiting"
        view["me"] = {
            "status": status,
            "position": position(trip, mine),
            "offer_until": mine["offer_until"],
        }
    if mine is not None and mine["status"] == "going":
        others = []
        for booking in going(trip):
            if booking["member_id"] == viewer_id:
                continue
            others.append({"name": short_name(members_by_id[booking["member_id"]]["name"])})
            if booking["guest_name"]:
                others.append({"name": short_name(booking["guest_name"])})
        view["going"] = others
    else:
        view["going_count"] = view["places_taken"]
    return view
