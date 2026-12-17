"""The booking engine: sign-ups, drop-outs, guests, the waiting list and offers.

Every function here runs inside the caller's transaction, so a change, its
emails and its log entry are saved together or not at all, and two people
racing for the last place are served one after the other: exactly one gets
it and the other waits, in the order they came.

**Places.**  A booking takes one place, or two with a guest.  Nobody is ever
put over the limit, not even by an organiser: a booking that does not fit
waits.  A guest never waits alone; member and guest go or wait together.

**The waiting list** is strictly first come, first served.  ``settle()`` runs
after every change and hands out free places:

* Outside the late window, places go automatically, in order, to everyone
  waiting whose booking fits.  A member with a guest who needs two places
  when only one is free is passed over for the next person who needs one,
  but keeps their spot and moves up once two are free.
* Inside the late window (the last ``late_window_hours`` before the start),
  nothing is handed out.  Everyone waiting whose booking fits in the free
  places is *offered* them and emailed once; the first to ``accept`` gets
  the place and anyone later is told it has gone (``place_gone``).

A newcomer may only take a free place that nobody waiting could use; if
someone waiting could, the newcomer joins the end of the list (and, in the
late window, can then accept like the others).

**Mail.**  The member always hears about changes to their own booking,
whoever made them.  In the late window the trip's contacts also get a
``contact_notice`` whenever a place is freed or taken, so they can phone
people.  A member who is switched off gets no email.

**Log.**  Every sign-up, drop-out, acceptance and guest change is logged with
who did it and for whom.  Automatic promotions are not actions by anyone and
are not logged.

**Hooks.**  Features that care when someone gets a place (reminders, say)
add ``fn(state, trip, member_id, now)`` to ``app.booking_hooks.placed``.  It
runs inside the transaction, after the booking has moved to ``going``.
"""

from . import actionlog, members, trips
from .clock import format_utc
from .errors import (GUEST_LIMIT, PLACE_GONE, TRIP_CANCELLED, TRIP_FULL, TRIP_STARTED,
                     ApiError)
from .trips import GOING, NONE, WAITING, seats


class Hooks:
    """Functions other features run when a member gets a place on a trip."""

    def __init__(self):
        self.placed = []

    def run_placed(self, state, trip, member_id, now):
        for hook in self.placed:
            hook(state, trip, member_id, now)


# --- Reading a booking --------------------------------------------------------

def reply(trip, member_id):
    """The agreed reply: ``{"status": "going" | "none"}`` or waiting with ``position``."""
    status, _, position = trips.booking_of(trip, member_id)
    if status == WAITING:
        return {"status": WAITING, "position": position}
    return {"status": status}


def check_open(trip, now):
    """Refuse booking changes on a cancelled or started trip."""
    if trip["cancelled"]:
        raise ApiError(TRIP_CANCELLED, "That trip has been cancelled.")
    if trips.has_started(trip, now):
        raise ApiError(TRIP_STARTED, "That trip has already started, so bookings can no longer "
                                     "be changed. Please contact the organisers.")


def _late(app, trip, now):
    return trips.in_late_window(trip, now, app.config.late_window_hours)


def _someone_waiting_fits(trip, free):
    return any(seats(b) <= free for b in trip["waiting"])


def _room_for(trip, extra_seats):
    """True if ``extra_seats`` more places can be taken without passing over anyone waiting."""
    free = trips.free_places(trip)
    return extra_seats <= free and not _someone_waiting_fits(trip, free)


# --- Mail ---------------------------------------------------------------------------

def _guest_sentence(trip, member_id):
    status, booking, position = trips.booking_of(trip, member_id)
    guest = booking.get("guest_name") if booking else None
    if status == GOING:
        return (f"You and your guest {guest} have places." if guest
                else "You have a place, without a guest.")
    if status == WAITING:
        return (f"You and your guest {guest} are on the waiting list, at position {position}."
                if guest else f"You are on the waiting list without a guest, at position {position}.")
    return "You do not have a place."


def _mail_member(app, state, trip, member_id, kind, expires=False):
    """Email a member about their own booking, if they can still be emailed."""
    member = members.get(state, member_id)
    if member is None or not member["active"] or not member["email"]:
        return
    status, booking, position = trips.booking_of(trip, member_id)
    values = trips.mail_values(
        app, trip, member,
        status=(_guest_sentence(trip, member_id) if kind == "guest"
                else trips.status_sentence(status, position)),
        position=position,
        guest_name=booking.get("guest_name") if booking else None,
        dropout_instructions=trips.DROPOUT_INSTRUCTIONS)
    app.mailer.queue(state, kind, member["email"], values,
                     reply_to=trips.reply_to(state, trip),
                     expires_at=trips.starts_at(trip) if expires else None,
                     trip_id=trip["id"])


def _notify_contacts(app, state, trip, member_id, what, now):
    """In the late window, tell the trip's contacts that a place was freed or taken."""
    if not _late(app, trip, now):
        return
    member = members.get(state, member_id)
    free = trips.free_places(trip)
    waiting = trips.waiting_count(trip)
    status = (f"{what}. {trip['title']} now has {max(free, 0)} free "
              f"{'place' if free == 1 else 'places'} and {waiting} "
              f"{'person' if waiting == 1 else 'people'} waiting.")
    addresses = trips.reply_to(state, trip)
    if not addresses:
        contact = app.mailer.club_contact(state)
        addresses = [contact] if contact else []
    for address in addresses:
        recipient = members.find_by_email(state, address)
        values = trips.mail_values(app, trip, recipient or {"name": "organiser"},
                                   status=status,
                                   member_name=members.display_name(member) if member else "")
        app.mailer.queue(state, "contact_notice", address, values)


# --- Handing out free places ----------------------------------------------------

def settle(app, state, trip, now):
    """Hand out free places by the waiting-list rules.  Run after every change.

    Outside the late window, promote everyone who fits, in order.  Inside it,
    email an offer to each waiting person who has newly become able to accept.
    """
    if not trips.is_open(trip, now):
        return
    if _late(app, trip, now):
        free = trips.free_places(trip)
        for booking in trip["waiting"]:
            fits = seats(booking) <= free
            if fits and not booking.get("offer_sent"):
                _mail_member(app, state, trip, booking["member_id"], "offer", expires=True)
            booking["offer_sent"] = fits
        return
    free = trips.free_places(trip)
    for booking in list(trip["waiting"]):
        if free <= 0:
            break
        if seats(booking) <= free:
            trip["waiting"].remove(booking)
            _place(trip, booking, now)
            free -= seats(booking)
            _mail_member(app, state, trip, booking["member_id"], "promoted")
            app.booking_hooks.run_placed(state, trip, booking["member_id"], now)
    for booking in trip["waiting"]:
        booking["offer_sent"] = False  # no offers outside the late window


def _place(trip, booking, now):
    booking.pop("offer_sent", None)
    booking["since"] = format_utc(now)
    trip["going"].append(booking)


# --- Actions ----------------------------------------------------------------------

def sign_up(app, state, trip, member, guest_name, by, now):
    """Sign ``member`` up, or add a guest to their booking.  Returns the reply.

    Signing up again without a new guest just shows where they stand.
    """
    check_open(trip, now)
    member_id = member["id"]
    status, booking, _ = trips.booking_of(trip, member_id)
    if guest_name is not None and app.config.guest_limit < 1:
        raise ApiError(GUEST_LIMIT, "Guests cannot be brought on trips.")

    if status == NONE:
        booking = {"member_id": member_id, "guest_name": guest_name, "since": format_utc(now)}
        if _room_for(trip, seats(booking)):
            trip["going"].append(booking)
            _mail_member(app, state, trip, member_id, "signup")
            _notify_contacts(app, state, trip, member_id, "took a free place", now)
            app.booking_hooks.run_placed(state, trip, member_id, now)
        else:
            trip["waiting"].append(booking)
            _mail_member(app, state, trip, member_id, "waiting")
        actionlog.record(state, now, actionlog.SIGNUP, by=by, member=member_id, trip=trip["id"])
        if guest_name is not None:
            actionlog.record(state, now, actionlog.GUEST_ADDED, by=by, member=member_id,
                             trip=trip["id"])
        settle(app, state, trip, now)
        return reply(trip, member_id)

    current = booking.get("guest_name")
    if guest_name is None or (current and current.casefold() == guest_name.casefold()):
        return reply(trip, member_id)
    if current:
        raise ApiError(GUEST_LIMIT, f"Only one guest can come per member, and {current} is "
                                    "already booked. Remove that guest first to bring someone else.")
    if status == GOING and not _room_for(trip, 1):
        raise ApiError(TRIP_FULL, "There is no free place for a guest, so your booking "
                                  "has not changed.")
    booking["guest_name"] = guest_name
    actionlog.record(state, now, actionlog.GUEST_ADDED, by=by, member=member_id, trip=trip["id"])
    _mail_member(app, state, trip, member_id, "guest")
    if status == GOING:
        _notify_contacts(app, state, trip, member_id, f"added a guest, {guest_name}", now)
    settle(app, state, trip, now)
    return reply(trip, member_id)


def drop_out(app, state, trip, member_id, by, now):
    """Take a member (and any guest) off the trip.  Not being on it is not an error."""
    check_open(trip, now)
    status, booking, _ = trips.booking_of(trip, member_id)
    if status == NONE:
        return reply(trip, member_id)
    trip[status].remove(booking)
    actionlog.record(state, now, actionlog.DROPOUT, by=by, member=member_id, trip=trip["id"])
    _mail_member(app, state, trip, member_id, "dropout")
    if status == GOING:
        _notify_contacts(app, state, trip, member_id, "dropped out", now)
    settle(app, state, trip, now)
    return reply(trip, member_id)


def accept(app, state, trip, member_id, by, now):
    """Take an offered place in the late window.  Accepting again shows the place."""
    check_open(trip, now)
    status, booking, _ = trips.booking_of(trip, member_id)
    if status == GOING:
        return reply(trip, member_id)
    if status == NONE:
        raise ApiError(PLACE_GONE, "You are not on the waiting list for this trip, so there is "
                                   "no place to accept. Sign up instead.")
    if not trips.is_offered(trip, booking, now, app.config.late_window_hours):
        needed = "places" if seats(booking) > 1 else "place"
        raise ApiError(PLACE_GONE, f"Sorry, there is no free {needed} for you to accept now. "
                                   "You are still on the waiting list.")
    trip["waiting"].remove(booking)
    _place(trip, booking, now)
    actionlog.record(state, now, actionlog.ACCEPT, by=by, member=member_id, trip=trip["id"])
    _mail_member(app, state, trip, member_id, "promoted")
    _notify_contacts(app, state, trip, member_id, "accepted a free place", now)
    app.booking_hooks.run_placed(state, trip, member_id, now)
    settle(app, state, trip, now)
    return reply(trip, member_id)


def remove_guest(app, state, trip, member_id, by, now):
    """Remove a member's guest; the member keeps their place or spot in the queue."""
    check_open(trip, now)
    status, booking, _ = trips.booking_of(trip, member_id)
    if status == NONE or not booking.get("guest_name"):
        return reply(trip, member_id)
    guest = booking["guest_name"]
    booking["guest_name"] = None
    actionlog.record(state, now, actionlog.GUEST_REMOVED, by=by, member=member_id,
                     trip=trip["id"])
    _mail_member(app, state, trip, member_id, "guest")
    if status == GOING:
        _notify_contacts(app, state, trip, member_id, f"removed their guest, {guest}", now)
    settle(app, state, trip, now)
    return reply(trip, member_id)


# --- Reacting to other changes ------------------------------------------------------

def free_switched_off(app, state, member, now):
    """Member hook: a switched-off member's places on open trips are passed on.

    Started and cancelled trips keep them, as history.  They get no email.
    """
    for trip in state["trips"].values():
        if not trips.is_open(trip, now):
            continue
        status, booking, _ = trips.booking_of(trip, member["id"])
        if status == NONE:
            continue
        trip[status].remove(booking)
        if status == GOING:
            _notify_contacts(app, state, trip, member["id"],
                             "was switched off and no longer has a place", now)
        settle(app, state, trip, now)
