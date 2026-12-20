"""Notices: what the club's rules want someone to be told. The post turns them into mail.

The rules never send mail themselves; they only say who should hear what.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# One kind per template file in `templates/`.
LOGIN = "login"
REMINDER = "reminder"
MOVED_UP = "moved"           # you have a place now
BOOKED = "booked"            # an organiser signed you up and you have a place
PUT_ON_WAITING = "waiting"   # an organiser signed you up and you are waiting
DROPPED = "dropped"          # an organiser dropped you out
HELD_OFFER = "claim"         # a place is held for you to claim
OPEN_OFFER = "offer"         # a place is free, first to accept gets it
PLACE_TAKEN = "taken"        # the place you were offered has gone
PLACE_FREE = "free"          # a place is free
CANCELLED = "cancelled"
CHANGED = "changed"          # an organiser changed the trip's title or time
EMPTY_PLACE = "alert"        # to the trip's contacts
ROOM_PLACED = "room_placed"  # you have a bed, in the room named
ROOM_MOVED = "room_moved"    # your room has changed (or you have lost your bed)
MEAL_ALLERGY = "meal_allergy"        # to the cook and the trip's contacts: a dish conflicts with an allergy
MEAL_COOK_GONE = "meal_cook_gone"    # to the trip's contacts: the cook or shopper is no longer going
MEAL_TOPUP = "meal_topup"            # to the shopper: more to buy
OWE = "owe"                          # to someone who owes money on a settled trip

KINDS = (LOGIN, REMINDER, MOVED_UP, BOOKED, PUT_ON_WAITING, DROPPED, HELD_OFFER, OPEN_OFFER,
         PLACE_TAKEN, PLACE_FREE, CANCELLED, CHANGED, EMPTY_PLACE, ROOM_PLACED, ROOM_MOVED,
         MEAL_ALLERGY, MEAL_COOK_GONE, MEAL_TOPUP, OWE)


@dataclass
class Notice:
    """Who should be told what. Either `member_id` (the member's own address) or `address`
    (a plain address, such as the trip's contacts or a login link) is set, never both."""

    kind: str
    member_id: int | None = None
    trip_id: int | None = None
    details: dict = field(default_factory=dict)
    address: str | None = None
