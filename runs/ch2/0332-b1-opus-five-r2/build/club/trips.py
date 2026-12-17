"""Trip records and how they are shown, shared by every trip feature.

A trip is stored in ``state["trips"][str(id)]`` as::

    {"id": 4, "title": "Kinder Scout", "starts_at": "2027-05-01T08:00:00Z",
     "places": 12, "cancelled": false, "contacts": [1, 7],
     "created_by": 1, "created_at": "2027-03-01T10:00:00Z",
     "going":   [{"member_id": 9, "guest_name": null}, ...],
     "waiting": [{"member_id": 3, "guest_name": "Sam"}, ...]}

* ``going`` and ``waiting`` are bookings, one per member. A member with a
  guest takes (or waits for) two places. ``waiting`` is in queue order, first
  come first served (client answer Q1). The rules for changing them live in
  club/bookings.py and club/features/bookings.py; a booking may carry more
  keys than the two shown (``offer_sent``, see the booking feature).
* ``places`` may be lower than the places taken: lowering it never removes
  anyone, the trip is simply over-full (client answer Q5).
* ``contacts`` are member ids of organisers. Trip mail is sent with
  ``reply_to`` set to their addresses, or to the club contact if there are
  none (client answer Q17/Q48).
* Trips are never deleted. A cancelled trip keeps ``cancelled: true`` and
  stays listed (client answer Q15/Q33); it cannot be reopened (plan item 13).

``describe`` builds the agreed reply shape for one viewer.
"""

from . import clock, members
from .store import register_section

register_section("trips", {})


# -- reading records -------------------------------------------------------


def get_trip(state, trip_id):
    return state["trips"].get(str(trip_id))


def all_trips(state):
    return list(state["trips"].values())


def starts_at(trip):
    return clock.parse_utc(trip["starts_at"])


def has_started(trip, now):
    return now >= starts_at(trip)


def people(booking):
    """How many places a booking takes: the member, plus a guest if named."""
    return 2 if booking.get("guest_name") else 1


def places_taken(trip):
    return sum(people(b) for b in trip["going"])


def waiting_count(trip):
    return sum(people(b) for b in trip["waiting"])


def free_places(trip):
    """Places nobody holds; never negative, even on an over-full trip."""
    return max(0, trip["places"] - places_taken(trip))


def in_late_window(trip, now, late_window):
    """True in the ``late_window`` (a timedelta) before the start (client answer Q3).

    In the late window freed places are offered to everyone waiting rather
    than handed out in order.
    """
    start = starts_at(trip)
    return start - late_window <= now < start


def is_offered(trip, booking, now, late_window):
    """True if this waiting booking may accept a free place right now.

    In the late window, anyone waiting whose party fits the free places can
    take them (a member with a guest needs two, plan item 5). Outside it,
    places are handed out automatically, so nothing is ever on offer.
    """
    return (
        not trip["cancelled"]
        and in_late_window(trip, now, late_window)
        and people(booking) <= free_places(trip)
    )


def find_booking(trip, member_id):
    """("going" | "waiting", index, booking) for a member, or (None, None, None)."""
    for status in ("going", "waiting"):
        for index, booking in enumerate(trip[status]):
            if booking["member_id"] == member_id:
                return status, index, booking
    return None, None, None


def everyone_booked(trip):
    """Member ids going, then waiting in order (each member once)."""
    return [b["member_id"] for b in trip["going"]] + [b["member_id"] for b in trip["waiting"]]


def booking_status(trip, member_id):
    """The agreed reply to a booking call: going, waiting with position, or none."""
    status, index, _ = find_booking(trip, member_id)
    if status == "going":
        return {"status": "going"}
    if status == "waiting":
        return {"status": "waiting", "position": index + 1}
    return {"status": "none"}


DROPOUT_INSTRUCTIONS = (
    "If you can no longer come, please log in and drop out of this trip as soon as you can, "
    "so your place can go to someone on the waiting list."
)


# -- contacts and replies --------------------------------------------------


def contact_members(state, trip):
    found = (members.get_member(state, mid) for mid in trip["contacts"])
    return [m for m in found if m is not None]


def reply_to(state, trip, club_contact):
    """Addresses replies to this trip's mail go to (client answer Q17).

    ``club_contact`` is the fallback address used when the trip has no
    contacts left (see App.club_contact).
    """
    addresses = [m["email"] for m in contact_members(state, trip) if m["active"] and m["email"]]
    return addresses or [club_contact]


def remove_contact(state, member_id):
    """Take a member off every trip's contacts (switched off or demoted, plan item 27)."""
    for trip in state["trips"].values():
        if member_id in trip["contacts"]:
            trip["contacts"] = [c for c in trip["contacts"] if c != member_id]


# -- the reply shape -------------------------------------------------------


def _me(trip, member_id, now, late_window):
    """The viewer's own status; ``offered`` when they can accept a place now."""
    me = booking_status(trip, member_id)
    if me["status"] == "waiting":
        _, _, booking = find_booking(trip, member_id)
        if is_offered(trip, booking, now, late_window):
            me["status"] = "offered"
    return me


def _organiser_entry(state, booking):
    member = members.get_member(state, booking["member_id"])
    return {
        "member_id": booking["member_id"],
        "name": members.display_name(member),
        "phone": member["phone"],
        "guest_name": booking.get("guest_name"),
    }


def _member_entry(state, booking):
    """How someone going is shown to another member: "Mary O." or "Mary O. + guest"."""
    name = members.short_name(members.get_member(state, booking["member_id"]))
    if booking.get("guest_name"):
        name += " + guest"
    return {"name": name}


def describe(state, trip, viewer, now, late_window, full=False):
    """The agreed trip shape as ``viewer`` (a member record) may see it.

    Every reply has ``id``, ``title``, ``starts_at``, ``places``,
    ``places_taken``, ``cancelled``, ``contacts`` and ``me`` (the viewer's own
    status: ``going``, ``waiting`` with ``position``, ``offered`` with
    ``position`` when they can accept a place now, or ``none``; ``now`` and
    ``late_window`` decide ``offered``). Organisers also get ``waiting_count``; members never learn how
    long the waiting list is (names item 22).

    With ``full`` (``GET /trips/{id}``), organisers also get ``going`` and
    ``waiting`` with names, phones and guests; a member with a place gets
    ``going`` as short names only (client answer Q6); other members get
    neither.
    """
    me = _me(trip, viewer["id"], now, late_window)
    shown = {
        "id": trip["id"],
        "title": trip["title"],
        "starts_at": trip["starts_at"],
        "places": trip["places"],
        "places_taken": places_taken(trip),
        "cancelled": trip["cancelled"],
        "contacts": [
            {"member_id": m["id"], "name": members.display_name(m)} for m in contact_members(state, trip)
        ],
        "me": me,
    }
    if viewer["organiser"]:
        shown["waiting_count"] = waiting_count(trip)
    if full:
        if viewer["organiser"]:
            shown["going"] = [_organiser_entry(state, b) for b in trip["going"]]
            shown["waiting"] = [_organiser_entry(state, b) for b in trip["waiting"]]
        elif me["status"] == "going":
            shown["going"] = [_member_entry(state, b) for b in trip["going"]]
    return shown
