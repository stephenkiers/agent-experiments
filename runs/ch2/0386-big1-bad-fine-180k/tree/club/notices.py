"""Notices: what the club's rules want someone to be told. The post turns them into mail.

The rules never send mail themselves; they only say who should hear what.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .meal_words import MEAL_KINDS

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
REOPENED = "reopened"        # a cancelled trip is back on
CHANGED = "changed"          # an organiser changed the trip's title or time
EMPTY_PLACE = "alert"        # to the trip's contacts
NO_BED = "no_bed"            # to the trip's contacts: someone going has no bed
TRIP_SHEET = "trip_sheet"      # to the trip's contacts: everything for the meeting point
OWE = "owe"                  # you owe someone for the trip's shared costs

PAY_LATE = "pay_late"                    # you have not paid by the pay-by date
PAY_LATE_CONTACTS = "pay_late_contacts"  # to the trip's contacts: someone has not paid by the date

ROOM_TOLD = "room"            # cabins: the room you are in
ROOM_MOVED = "roomchanged"    # cabins: you have been moved

KINDS = (LOGIN, REMINDER, MOVED_UP, BOOKED, PUT_ON_WAITING, DROPPED, HELD_OFFER, OPEN_OFFER,
         PLACE_TAKEN, PLACE_FREE, CANCELLED, REOPENED, CHANGED, EMPTY_PLACE, ROOM_TOLD, ROOM_MOVED, OWE, NO_BED, PAY_LATE, PAY_LATE_CONTACTS, TRIP_SHEET)


# The meal planner's kinds (see meal_words) join the club's, so each can have its own template file.
KINDS = KINDS + MEAL_KINDS


@dataclass
class Notice:
    kind: str
    member_id: int | None = None        # who hears it; None with EMPTY_PLACE means the contacts
    trip_id: int | None = None
    details: dict = field(default_factory=dict)
    address: str | None = None          # for a login link, the address asked for
    to_contacts: bool = False           # to the trip's contacts (see Post.contacts_for), not one member
