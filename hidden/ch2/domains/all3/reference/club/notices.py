"""Notices: what the club's rules want someone to be told. The post turns them into mail.

The rules never send mail themselves; they only say who should hear what.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .meal_words import MEAL_KINDS

# One kind per template file in `templates/` (S5).
LOGIN = "login"
REMINDER = "reminder"
MOVED_UP = "moved"           # F4/C9/A7: you have a place now
BOOKED = "booked"            # A6: an organiser signed you up and you have a place
PUT_ON_WAITING = "waiting"   # A6: an organiser signed you up and you are waiting
DROPPED = "dropped"          # A6: an organiser dropped you out
HELD_OFFER = "claim"         # C3: a place is held for you to claim
OPEN_OFFER = "offer"         # F5: a place is free, first to accept gets it
PLACE_TAKEN = "taken"        # C13: the place you were offered has gone
PLACE_FREE = "free"          # F4 reversal: a place is free, nobody moved
CANCELLED = "cancelled"      # F6
CHANGED = "changed"          # an organiser changed the trip's title or time
EMPTY_PLACE = "alert"        # C2: to the trip's contacts
OWE = "owe"                  # B11: you owe someone for the trip's shared costs

ROOM_TOLD = "room"            # cabins: the room you are in
ROOM_MOVED = "roomchanged"    # cabins: you have been moved

KINDS = (LOGIN, REMINDER, MOVED_UP, BOOKED, PUT_ON_WAITING, DROPPED, HELD_OFFER, OPEN_OFFER,
         PLACE_TAKEN, PLACE_FREE, CANCELLED, CHANGED, EMPTY_PLACE, ROOM_TOLD, ROOM_MOVED, OWE)


# The meal planner's kinds (see meal_words) join the club's, so each can have its own template file.
KINDS = KINDS + MEAL_KINDS


@dataclass
class Notice:
    kind: str
    member_id: int | None = None        # who hears it; None with EMPTY_PLACE means the contacts
    trip_id: int | None = None
    details: dict = field(default_factory=dict)
    address: str | None = None          # for a login link, the address asked for
