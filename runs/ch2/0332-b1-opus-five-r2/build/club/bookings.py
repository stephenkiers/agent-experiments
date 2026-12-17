"""The waiting-list rules, as plain functions on one trip record.

These only move bookings between ``trip["going"]`` and ``trip["waiting"]``;
mail, the organiser log and the HTTP side are in club/features/bookings.py.
The store runs one change at a time, so when people rush for the last place
exactly one gets it and the rest queue in the order they came (client answer
Q63).

The rules agreed with the client:

* **First come, first served** (Q1). The waiting list is in the order people
  joined; nothing else reorders it.
* **Automatic promotion** outside the late window (Q1, Q3): whenever places
  are free, waiting people move up in order.
* **Guests are passed over, not dropped** (Q42): a member waiting with a
  guest needs two places. If only one is free, the next person who needs one
  takes it; the member with the guest keeps their spot and moves up once two
  are free together.
* **The late window** (Q3, plan items 3-6): close to the trip, freed places
  are offered to everyone waiting who fits, and the first to accept gets
  them. A newcomer can only take a free place straight away if nobody waiting
  could use it; otherwise they join the end of the list.
* **Never over the limit** (plan item 2): nobody, organisers included, is put
  on a trip beyond its places. Lowering places never removes anyone (Q5).
"""

from . import trips


def someone_waiting_fits(trip):
    """True if a waiting party could use the places free now."""
    free = trips.free_places(trip)
    return any(trips.people(b) <= free for b in trip["waiting"])


def can_take_now(trip, needed):
    """True if ``needed`` more places can be given out now without queue-jumping.

    Outside the late window nobody waiting fits the free places (they would
    have been moved up already), so this is just "are there enough places".
    In the late window it also keeps a newcomer from taking a place someone
    waiting has been offered (plan items 3 and 4).
    """
    return needed <= trips.free_places(trip) and not someone_waiting_fits(trip)


def move_to_going(trip, booking):
    """Give a waiting booking its place(s)."""
    trip["waiting"].remove(booking)
    booking.pop("offer_sent", None)
    trip["going"].append(booking)


def promote_in_order(trip):
    """Move waiting people up, in order, into the free places; return those moved.

    A party that does not fit is passed over but keeps its spot (Q42).
    """
    moved = []
    for booking in list(trip["waiting"]):
        if trips.people(booking) <= trips.free_places(trip):
            move_to_going(trip, booking)
            moved.append(booking)
    return moved
