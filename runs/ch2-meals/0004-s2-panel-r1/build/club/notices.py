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
MEAL_ALLERGY = "meal_allergy"      # a meal holds something an eater is allergic to
MEAL_TOPUP = "meal_topup"          # more food is needed than was bought
MEAL_COOK_GONE = "meal_cook_gone"  # a cook or shopper is no longer going

FOOD_KINDS = (MEAL_ALLERGY, MEAL_TOPUP, MEAL_COOK_GONE)

KINDS = (LOGIN, REMINDER, MOVED_UP, BOOKED, PUT_ON_WAITING, DROPPED, HELD_OFFER, OPEN_OFFER,
         PLACE_TAKEN, PLACE_FREE, CANCELLED, CHANGED, EMPTY_PLACE, *FOOD_KINDS)


@dataclass
class Notice:
    kind: str
    member_id: int | None = None        # who hears it; None with EMPTY_PLACE means the contacts
    trip_id: int | None = None
    details: dict = field(default_factory=dict)
    address: str | None = None          # for a login link, the address asked for
    # Food mails may go to several people:
    to_members: list[int] = field(default_factory=list)
    to_contacts: bool = False           # also the trip's contacts
    not_to: list[int] = field(default_factory=list)  # members who must not get it
