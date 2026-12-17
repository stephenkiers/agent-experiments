"""Trip records, their rules, and how they are shown.

A trip record in ``state["trips"]["<id>"]``:

    id          whole number, never reused
    title       text
    starts_at   UTC time string, e.g. "2027-05-01T08:00:00Z"
    places      whole number of at least 1
    cancelled   true once cancelled; a cancelled trip is never reopened
    contacts    [member ids] of the organisers replies go to, in order
    going       [booking] the people with a place, in the order they got it
    waiting     [booking] the waiting list, first in line first
    created_at  UTC time string
    created_by  member id
    reminded    {"<member id>": starts_at the reminder was for}, kept by
                reminders.py (absent until the first reminder goes)

A booking is ``{"member_id": 7, "guest_name": None or "Ann", "since": "<UTC>"}``,
plus ``offer_sent`` (true while its holder has been emailed about a free place
they can accept; kept up to date by bookings.py so nobody is emailed twice for
the same offer).  A booking with a guest takes two places, so ``places_taken``
counts guests.

**The late window.**  In the last ``late_window_hours`` before the start, free
places are not handed out automatically: anyone waiting whose booking fits in
the free places is *offered* them (``is_offered``) and the first to accept
wins.  The booking rules themselves are in bookings.py.
The trip can hold more people than ``places``: lowering places never throws
anyone off, and an over-full trip simply takes no more sign-ups.

Trips are never deleted; cancelled ones stay listed with ``cancelled: true``.
A trip has *started* once the clock reaches ``starts_at``; from then on it
cannot be edited or cancelled.

**Contacts.**  A new trip's contact is whoever created it.  Only active
organisers can be contacts: an organiser who is switched off or demoted is
taken off every trip's contacts (``drop_contact``, run from the member hooks).
Trip mail has ``reply_to`` set to the contacts' addresses; with none left the
mailer falls back to the club contact (see ``Mailer.club_contact``).

**Hooks.**  Features built on trips react to trip changes without this
module knowing about them.  From a module's ``setup(app)``:

    app.trip_hooks.time_changed.append(fn)    # start time moved
    app.trip_hooks.places_changed.append(fn)  # number of places changed
    app.trip_hooks.cancelled.append(fn)       # trip cancelled

Each is called as ``fn(state, trip, now)`` inside the action's transaction,
after the trip record has been changed and the standard emails queued.
"""

from datetime import timedelta

from . import members
from .clock import format_utc, parse_utc
from .errors import INVALID_INPUT, NOT_FOUND, TRIP_CANCELLED, TRIP_STARTED, ApiError
from .store import next_id

GOING = "going"
WAITING = "waiting"
NONE = "none"
OFFERED = "offered"  # shown in ``me`` only; the booking itself is waiting


class Hooks:
    """Functions other features run when a trip changes."""

    def __init__(self):
        self.time_changed = []
        self.places_changed = []
        self.cancelled = []

    def run(self, kind, state, trip, now):
        for hook in getattr(self, kind):
            hook(state, trip, now)


# --- Looking things up ------------------------------------------------------

def get(state, trip_id):
    """The trip with this id, or None."""
    return state["trips"].get(str(trip_id))


def find(state, trip_id):
    """The trip with this id, or refuse with 404."""
    trip = get(state, trip_id)
    if trip is None:
        raise ApiError(NOT_FOUND, "There is no such trip.")
    return trip


def starts_at(trip):
    return parse_utc(trip["starts_at"])


def has_started(trip, now):
    return now >= starts_at(trip)


def seats(booking):
    """Places a booking takes: one, or two with a guest."""
    return 2 if booking.get("guest_name") else 1


def places_taken(trip):
    return sum(seats(b) for b in trip["going"])


def free_places(trip):
    """Places left; negative when the trip is over-full."""
    return trip["places"] - places_taken(trip)


def is_open(trip, now):
    """True while people can still sign up, drop out or accept."""
    return not trip["cancelled"] and not has_started(trip, now)


def in_late_window(trip, now, late_window_hours):
    """True in the last ``late_window_hours`` before the start (and after it)."""
    return now >= starts_at(trip) - timedelta(hours=late_window_hours)


def is_offered(trip, booking, now, late_window_hours):
    """True if this waiting booking can accept a free place right now."""
    return (is_open(trip, now) and in_late_window(trip, now, late_window_hours)
            and seats(booking) <= free_places(trip))


def waiting_count(trip):
    """People waiting, guests included."""
    return sum(seats(b) for b in trip["waiting"])


def booking_of(trip, member_id):
    """(status, booking, position) for a member: position counts from 1 when waiting."""
    for booking in trip["going"]:
        if booking["member_id"] == member_id:
            return GOING, booking, None
    for position, booking in enumerate(trip["waiting"], start=1):
        if booking["member_id"] == member_id:
            return WAITING, booking, position
    return NONE, None, None


# --- Changing trips ---------------------------------------------------------

def check_changeable(trip, now):
    """Refuse changes to a cancelled or started trip."""
    if trip["cancelled"]:
        raise ApiError(TRIP_CANCELLED, "That trip has been cancelled, so it cannot be changed. "
                                       "Create a new trip instead.")
    if has_started(trip, now):
        raise ApiError(TRIP_STARTED, "That trip has already started, so it cannot be changed.")


def check_in_future(moment, now):
    if moment <= now:
        raise ApiError(INVALID_INPUT, "'starts_at' must be in the future.")


def check_contacts(state, member_ids):
    """Refuse contact ids that are not active organisers."""
    for member_id in member_ids:
        member = members.get(state, member_id)
        if member is None or not member["active"] or not member["organiser"]:
            raise ApiError(INVALID_INPUT, f"Member {member_id} is not a current organiser, "
                                          "so cannot be a trip contact.")


def add(state, title, start, places, creator_id, now):
    """Create a trip with its creator as the contact, and return it."""
    trip_id = next_id(state, "trip")
    trip = {
        "id": trip_id,
        "title": title,
        "starts_at": format_utc(start),
        "places": places,
        "cancelled": False,
        "contacts": [creator_id],
        "going": [],
        "waiting": [],
        "created_at": format_utc(now),
        "created_by": creator_id,
    }
    state["trips"][str(trip_id)] = trip
    return trip


def drop_contact(state, member, now):
    """Member hook: a switched-off or demoted organiser is no longer anyone's contact."""
    for trip in state["trips"].values():
        if member["id"] in trip["contacts"]:
            trip["contacts"].remove(member["id"])


# --- Mail -------------------------------------------------------------------

def reply_to(state, trip):
    """The contacts' addresses; empty means the mailer uses the club contact."""
    addresses = []
    for member_id in trip["contacts"]:
        member = members.get(state, member_id)
        if member and member["active"] and member["organiser"] and member["email"]:
            addresses.append(member["email"])
    return addresses


def mail_values(app, trip, member, **extra):
    """Template values about a trip for one recipient."""
    values = {"name": members.display_name(member), "title": trip["title"],
              "starts_at": app.clock.show(starts_at(trip))}
    values.update(extra)
    return values


def booked_people(state, trip):
    """(member, status, position) for everyone going, then everyone waiting in order.

    Members who can no longer be emailed (switched off or erased) are left out.
    """
    found = [(b, GOING, None) for b in trip["going"]]
    found += [(b, WAITING, n) for n, b in enumerate(trip["waiting"], start=1)]
    for booking, status, position in found:
        member = members.get(state, booking["member_id"])
        if member is not None and member["active"] and member["email"]:
            yield member, status, position


DROPOUT_INSTRUCTIONS = ("If you can no longer come, please drop out as soon as you can, so that "
                        "someone on the waiting list can have your place: use Drop out on the "
                        "trip in the club's trip pages, or reply to this email and an organiser "
                        "will drop you out.")


def status_sentence(status, position):
    """A recipient's booking in words, for the ``{status}`` placeholder."""
    if status == GOING:
        return "You still have a place."
    if status == WAITING:
        return f"You are still on the waiting list, at position {position}."
    return "You do not have a place."


# --- Showing trips ----------------------------------------------------------

def contacts_view(state, trip):
    shown = []
    for member_id in trip["contacts"]:
        member = members.get(state, member_id)
        if member is not None:
            shown.append({"member_id": member_id, "name": members.display_name(member)})
    return shown


def me_view(trip, member_id, now, late_window_hours):
    """The caller's own standing: ``{"status"}``, plus ``position`` when waiting.

    A waiting member who can accept a free place now shows as ``offered``.
    """
    status, booking, position = booking_of(trip, member_id)
    if status == WAITING:
        if is_offered(trip, booking, now, late_window_hours):
            return {"status": OFFERED}
        return {"status": WAITING, "position": position}
    return {"status": status}


def summary(state, trip, viewer, now, late_window_hours):
    """A trip as it appears in any reply, for ``viewer`` (a member record).

    Only organisers see how long the waiting list is.
    """
    shown = {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": trip["starts_at"],
        "places": trip["places"],
        "places_taken": places_taken(trip),
        "cancelled": trip["cancelled"],
        "contacts": contacts_view(state, trip),
        "me": me_view(trip, viewer["id"], now, late_window_hours),
    }
    if viewer["organiser"]:
        shown["waiting_count"] = waiting_count(trip)
    return shown


def _person(state, booking):
    member = members.get(state, booking["member_id"])
    return {"member_id": booking["member_id"],
            "name": members.display_name(member),
            "phone": "" if member.get("erased") else member["phone"],
            "guest_name": booking.get("guest_name")}


def _short_entry(state, booking):
    member = members.get(state, booking["member_id"])
    name = members.short_name(member)
    if booking.get("guest_name"):
        name += " + guest"
    return {"name": name}


def detail(state, trip, viewer, now, late_window_hours):
    """A trip as ``GET /trips/{id}`` shows it to ``viewer``.

    Organisers see everyone going and waiting with names and phone numbers.
    A member with a place sees who else is going as short names ("Mary O.");
    anyone else sees only the counts in the summary.
    """
    shown = summary(state, trip, viewer, now, late_window_hours)
    if viewer["organiser"]:
        shown["going"] = [_person(state, b) for b in trip["going"]]
        shown["waiting"] = [_person(state, b) for b in trip["waiting"]]
    elif shown["me"]["status"] == GOING:
        shown["going"] = [_short_entry(state, b) for b in trip["going"]]
    return shown
