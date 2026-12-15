"""Places, queues and offers: who has a place, who waits, and who is offered one.

Nothing here reads the clock or sends mail. Functions change trip records in place and return
notices; the service turns each notice into mail.

A booking is one member, with or without a guest. A booking with a guest needs two places.
Waiting bookings move up in the order they joined, taking the first that fits the free places.
When exactly one place is free and only pairs are waiting, that place is offered to the first
pair alone; the offer holds the place for the claim period and then passes on.
In the last hours before the trip, nothing moves by itself: every waiting person is told a place
is open and the first to accept gets it.
"""

from collections import namedtuple
from datetime import datetime, timedelta
from datetime import time as clock_time

from .clock import format_time, parse_time

# member_id is None when the notice goes to the trip's contacts instead of a member.
Notice = namedtuple("Notice", "member_id kind extra")

HOLDING = ("waiting", "offered")


def seats(booking):
    """A booking takes two places with a guest, otherwise one."""
    return 2 if booking["guest_name"] else 1


def find_booking(trip, member_id):
    for booking in trip["bookings"]:
        if booking["member_id"] == member_id:
            return booking
    return None


def remove_booking(trip, member_id):
    """Take a member's booking off a trip, releasing any offer that was held for them."""
    booking = find_booking(trip, member_id)
    trip["bookings"].remove(booking)
    if trip["offer"] and trip["offer"]["member_id"] == member_id:
        trip["offer"] = None
    return booking


def taken(trip):
    """Places that people with a place are using, guests included."""
    return sum(seats(b) for b in trip["bookings"] if b["state"] == "going")


def held(trip):
    """One place is held while an offer is open."""
    return 1 if trip["offer"] else 0


def free_seats(trip):
    """Places that nobody holds. Negative when places were cut below the number signed up."""
    return trip["places"] - taken(trip) - held(trip)


def queue(trip):
    """Everyone waiting or offered a place, in the order they joined."""
    return sorted((b for b in trip["bookings"] if b["state"] in HOLDING), key=lambda b: b["seq"])


def position(trip, member_id):
    for index, booking in enumerate(queue(trip), start=1):
        if booking["member_id"] == member_id:
            return index
    return None


def starts(trip):
    return parse_time(trip["starts_at"])


def is_started(trip, now):
    return now >= starts(trip)


def is_late(trip, now, config):
    """True in the last hours before the start, when freed places are announced, not moved up."""
    return not is_started(trip, now) and now >= starts(trip) - timedelta(hours=config.late_window_hours)


def join(trip, member_id, guest_name, seq):
    """Add a booking. It has a place at once only if nobody is waiting and the places fit it."""
    waiting_exists = any(b["state"] in HOLDING for b in trip["bookings"])
    need = 2 if guest_name else 1
    state = "going" if not waiting_exists and need <= free_seats(trip) else "waiting"
    booking = {"member_id": member_id, "guest_name": guest_name, "state": state,
               "seq": seq, "reminded": False}
    trip["bookings"].append(booking)
    return booking


def settle(trip, now, config, new_seq):
    """Bring one trip up to date with the clock and the rules. Returns the notices this causes.

    new_seq is a callable that hands out the next queue sequence number.
    """
    if trip["cancelled"]:
        return []
    start = starts(trip)
    if now >= start:
        _release_offer(trip)
        return []

    notices = []
    late = is_late(trip, now, config)
    if trip["offer"]:
        if late:
            _release_offer(trip)
        elif now >= parse_time(trip["offer"]["expires_at"]):
            _lapse_offer(trip, new_seq)
    if late:
        _announce_open_places(trip, notices)
    else:
        _promote(trip, now, config, notices)
    _remind(trip, now, config, start, notices)
    _alert_contacts(trip, now, config, start, notices)
    return notices


def _release_offer(trip):
    offer = trip["offer"]
    if offer is None:
        return
    booking = find_booking(trip, offer["member_id"])
    if booking is not None and booking["state"] == "offered":
        booking["state"] = "waiting"
    trip["offer"] = None


def _lapse_offer(trip, new_seq):
    """An unclaimed offer passes on. The member who let it lapse goes to the back of the queue."""
    booking = find_booking(trip, trip["offer"]["member_id"])
    _release_offer(trip)
    if booking is not None:
        booking["seq"] = new_seq()


def _promote(trip, now, config, notices):
    """Give free places to the waiting bookings, in order, taking the first that fits."""
    while free_seats(trip) > 0:
        free = free_seats(trip)
        waiting = [b for b in queue(trip) if b["state"] == "waiting"]
        fitting = next((b for b in waiting if seats(b) <= free), None)
        if fitting is not None:
            fitting["state"] = "going"
            notices.append(Notice(fitting["member_id"], "promoted", {}))
            continue
        if free == 1 and waiting and trip["offer"] is None:
            _offer_single_place(trip, waiting[0], now, config, notices)
        return


def _offer_single_place(trip, booking, now, config, notices):
    claim_until = format_time(now + timedelta(hours=config.claim_hours))
    booking["state"] = "offered"
    trip["offer"] = {"member_id": booking["member_id"], "expires_at": claim_until}
    notices.append(Notice(booking["member_id"], "offer", {"claim_until": claim_until}))


def _announce_open_places(trip, notices):
    """In the late window, tell each waiting person once that a place is open. Nobody is moved."""
    if trip["places"] - taken(trip) <= 0:
        trip["late_recipients"] = []
        return
    told = trip["late_recipients"]
    for booking in queue(trip):
        if booking["member_id"] not in told:
            told.append(booking["member_id"])
            notices.append(Notice(booking["member_id"], "open_place", {}))


def _remind(trip, now, config, start, notices):
    """One reminder to each person with a place, once the reminder time has come."""
    zone = config.zone
    day = start.astimezone(zone).date() - timedelta(days=config.reminder_days)
    due = datetime.combine(day, clock_time(config.reminder_hour), tzinfo=zone)
    if now < due:
        return
    for booking in trip["bookings"]:
        if booking["state"] == "going" and not booking["reminded"]:
            booking["reminded"] = True
            notices.append(Notice(booking["member_id"], "reminder", {}))


def _alert_contacts(trip, now, config, start, notices):
    """Once the alert time has come, tell the organisers if places are still empty. Only once."""
    if trip["alert_sent"] or now < start - timedelta(hours=config.empty_place_alert_hours):
        return
    free = trip["places"] - taken(trip)
    if free > 0:
        trip["alert_sent"] = True
        notices.append(Notice(None, "organiser_alert", {"places_free": free}))
