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
MEAL_ALLERGY = "meal_allergy"      # to the cook and the trip's contacts
MEAL_COOK_GONE = "meal_cook_gone"  # to the trip's contacts
MEAL_TOPUP = "meal_topup"          # to the shopper, else the trip's contacts

KINDS = (LOGIN, REMINDER, MOVED_UP, BOOKED, PUT_ON_WAITING, DROPPED, HELD_OFFER, OPEN_OFFER,
         PLACE_TAKEN, PLACE_FREE, CANCELLED, CHANGED, EMPTY_PLACE,
         MEAL_ALLERGY, MEAL_COOK_GONE, MEAL_TOPUP)


@dataclass
class Notice:
    kind: str
    member_id: int | None = None        # who hears it; None means the trip's contacts
    trip_id: int | None = None
    details: dict = field(default_factory=dict)
    address: str | None = None          # for a login link, the address asked for
    also_to: tuple[int, ...] = ()       # members to tell as well as the contacts
    not_to: tuple[int, ...] = ()        # contacts to leave out
