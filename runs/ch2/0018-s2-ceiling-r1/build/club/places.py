"""The rules about places: the waiting list, offers, reminders and alerts.

A trip holds a list of bookings in the order people joined. A booking is one
member and perhaps one guest; it is "going" or "waiting". A *place* is one seat.

`settle` brings a trip up to date for the current time. It is safe to run at any
moment and any number of times: everything already done is marked on the trip or
booking, so restarts and clock jumps never repeat a mail. It runs before and
after every request and a few times a second in between, so the operations in
trips.py only change the facts (who is booked, how many places) and leave the
consequences to it.

Flags on a waiting booking, all cleared once the trip has no free place:
  claim_until  holds one free place for this booking until then
  lapsed       let a held place run out, so is not offered it again
  told_open    was told a place is free for whoever accepts first
  offered      was sent either kind of offer, so must be told when it has gone
"""

from datetime import timedelta

from . import clock

GOING = "going"
WAITING = "waiting"


def new_booking(member_id, guest_name=None, status=WAITING):
    return {"member_id": member_id, "guest_name": guest_name, "status": status,
            "reminded": False, "claim_until": None, "lapsed": False,
            "told_open": False, "offered": False}


def size(booking):
    return 2 if booking["guest_name"] else 1


def going(trip):
    return [b for b in trip["bookings"] if b["status"] == GOING]


def waiting(trip):
    return [b for b in trip["bookings"] if b["status"] == WAITING]


def booking_for(trip, member_id):
    return next((b for b in trip["bookings"] if b["member_id"] == member_id), None)


def places_taken(trip):
    return sum(size(b) for b in going(trip))


def free_places(trip):
    """Seats nobody is sitting in. Negative when an organiser has cut the places."""
    return trip["places"] - places_taken(trip)


def unheld_places(trip):
    """Free seats that are not being held for someone to claim."""
    return free_places(trip) - sum(1 for b in waiting(trip) if b["claim_until"])


def starts_at(trip):
    return clock.parse(trip["starts_at"])


def has_started(trip, now):
    return now >= starts_at(trip)


def is_late(config, trip, now):
    """Inside the last hours before the start, places go to whoever accepts first."""
    return now >= config.late_from(starts_at(trip))


def is_offered(config, trip, booking, now):
    """Can this waiting booking take a place by accepting right now?"""
    if booking["status"] != WAITING or trip["cancelled"] or has_started(trip, now):
        return False
    if is_late(config, trip, now):
        return free_places(trip) > 0
    return bool(booking["claim_until"]) and clock.parse(booking["claim_until"]) > now


def give_place(booking):
    booking.update(status=GOING, claim_until=None, lapsed=False,
                   told_open=False, offered=False)


def settle(state, trip, now, postbox):
    if trip["cancelled"] or has_started(trip, now):
        return
    config = postbox.config
    if is_late(config, trip, now):
        _offer_to_everyone(state, trip, postbox)
    else:
        _fill_in_order(state, trip, now, postbox)
    _close_offers_if_full(state, trip, postbox)
    _send_reminders(state, trip, now, postbox)
    _alert_empty_place(state, trip, now, postbox)


def _member(state, booking):
    return state["members"][str(booking["member_id"])]


def _fill_in_order(state, trip, now, postbox):
    """Before the late window: move people up, else offer a single seat to a pair."""
    for booking in waiting(trip):
        booking["told_open"] = False  # only matters if the trip has been moved later
        if booking["claim_until"] and clock.parse(booking["claim_until"]) <= now:
            booking.update(claim_until=None, lapsed=True)

    for booking in waiting(trip):
        # A booking's own held seat counts towards the seats it needs.
        available = unheld_places(trip) + (1 if booking["claim_until"] else 0)
        if size(booking) <= available:
            give_place(booking)
            postbox.send(state, "moved_up", _member(state, booking), trip)

    # Anyone who fits has now moved up, so a seat still free suits only pairs.
    for booking in waiting(trip):
        if unheld_places(trip) <= 0:
            break
        if booking["claim_until"] or booking["lapsed"]:
            continue
        deadline = min(now + timedelta(hours=postbox.config.claim_hours),
                       postbox.config.late_from(starts_at(trip)))
        booking.update(claim_until=clock.stamp(deadline), offered=True)
        postbox.send(state, "offer", _member(state, booking), trip,
                     claim_by=postbox.config.words(deadline))


def _offer_to_everyone(state, trip, postbox):
    for booking in waiting(trip):
        booking["claim_until"] = None  # first to accept now wins
        if free_places(trip) > 0 and not booking["told_open"]:
            booking.update(told_open=True, offered=True)
            postbox.send(state, "open_offer", _member(state, booking), trip)


def _close_offers_if_full(state, trip, postbox):
    if free_places(trip) > 0:
        return
    trip["was_full"] = True
    for booking in waiting(trip):
        if booking["offered"]:
            postbox.send(state, "offer_gone", _member(state, booking), trip)
        booking.update(claim_until=None, lapsed=False, told_open=False, offered=False)


def _send_reminders(state, trip, now, postbox):
    if now < postbox.config.reminder_at(starts_at(trip)):
        return
    for booking in going(trip):
        if not booking["reminded"]:
            booking["reminded"] = True
            postbox.send(state, "reminder", _member(state, booking), trip)


def _alert_empty_place(state, trip, now, postbox):
    """Once, a set time before the start: warn that a place is going to waste.

    A trip that never filled up and has nobody waiting is not news.
    """
    if trip["alert_checked"] or now < postbox.config.alert_at(starts_at(trip)):
        return
    trip["alert_checked"] = True
    empty = free_places(trip)
    if empty <= 0 or not (trip["was_full"] or waiting(trip)):
        return
    addresses, _ = postbox.contacts(state, trip)
    for address in addresses:
        postbox.send_to_address(state, "empty_place", address, "organiser", trip,
                                empty_places=empty, waiting_count=len(waiting(trip)))
