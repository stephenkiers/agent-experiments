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
ROOM_PLACED = "room_placed"  # you have a bed in a room
ROOM_MOVED = "room_moved"    # your room has changed
ROOM_UNPLACED = "room_unplaced"  # a group has lost its beds, to the trip's contacts
MEAL_ALLERGY = "meal_allergy"        # an allergy conflict on a meal, to the cook and contacts
MEAL_COOK_GONE = "meal_cook_gone"    # the cook or shopper has left, to the contacts
MEAL_TOPUP = "meal_topup"            # more to buy, to the shopper
OWES = "owes"                # you owe money for a trip

KINDS = (LOGIN, REMINDER, MOVED_UP, BOOKED, PUT_ON_WAITING, DROPPED, HELD_OFFER, OPEN_OFFER,
         PLACE_TAKEN, PLACE_FREE, CANCELLED, CHANGED, EMPTY_PLACE, ROOM_PLACED, ROOM_MOVED,
         ROOM_UNPLACED, MEAL_ALLERGY, MEAL_COOK_GONE, MEAL_TOPUP, OWES)


@dataclass
class Notice:
    kind: str
    member_id: int | None = None        # who hears it; None with EMPTY_PLACE means the contacts
    trip_id: int | None = None
    details: dict = field(default_factory=dict)
    address: str | None = None          # for a login link, the address asked for
