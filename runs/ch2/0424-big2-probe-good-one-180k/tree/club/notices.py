"""Notices: what the club's rules want someone to be told. The post turns them into mail.

The rules never send mail themselves; they only say who should hear what.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .meal_words import MEAL_KINDS, MENU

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
PAY_LATE = "pay_late"          # you have not paid by the pay-by date
PAY_LATE_CONTACTS = "pay_late_contacts"   # to the contacts: somebody has not paid
REOPENED = "reopened"        # a cancelled trip is back on
CHANGED = "changed"          # an organiser changed the trip's title or time
EMPTY_PLACE = "alert"        # to the trip's contacts
PART_PAID = "part_paid"    # someone has paid you part of what they owe
KIT_LATE = "kit_late"      # kit you borrowed is still out after the trip
LEADER_THANKS = "leader_thanks"   # thanks to the leader, with the trip's figures
OWE = "owe"                  # you owe someone for the trip's shared costs

ROOM_TOLD = "room"            # cabins: the room you are in
ROOM_MOVED = "roomchanged"    # cabins: you have been moved
TRIP_SHEET = "trip_sheet"     # to the contacts: the sheet for the day before
LEADER_NAMED = "leader_named"   # you now lead the trip
LEADER_GONE = "leader_gone"     # to the contacts: the leader left the trip
NO_BED = "no_bed"             # to the contacts: somebody going has no bed
BOARD = "board"               # a new notice on a trip
MESSAGE = "message"           # a message to the people on a trip
CAR_RIDER = "car_rider"       # to a driver: a rider took or gave up a seat
CAR_GONE = "car_gone"         # to a rider: the car is gone
JOINING_NOTE = "joining_note"   # one note with the details of the trip
TRANSFERRED = "transferred"     # an organiser moved your booking to another trip
TOO_FEW = "too_few"             # to the contacts: the trip is short of people
DUTY = "duty"                   # an organiser put you down for a duty or took you off it
DROPOUT_ALERT = "dropout_alert"
OVER_BUDGET = "over_budget"         # to the contacts: the costs are more than the budget allows
GUEST_OFF = "guest_off"             # an organiser took your guest off your booking
SIGNUPS_OPEN = "signups_open"       # the trip you asked about is open for sign-ups   # to the contacts: somebody stopped going close to the trip
LOW_STARS = "low_stars"           # to the contacts: somebody gave one or two stars
DEPOSIT_LATE = "deposit_late"   # your deposit is short after the last day
PLACE_GIVEN = "place_given"          # a member offers you their place
PLACE_TAKEN_OVER = "place_taken_over"   # to the giver: somebody took the place
MISSING = "missing"   # what the club still needs from you
DEPOSIT_LATE_CONTACTS = "deposit_late_contacts"   # to the contacts: somebody is short

KINDS = (LOGIN, REMINDER, MOVED_UP, BOOKED, PUT_ON_WAITING, DROPPED, HELD_OFFER, OPEN_OFFER,
         PLACE_TAKEN, PLACE_FREE, CANCELLED, CHANGED, EMPTY_PLACE, ROOM_TOLD, ROOM_MOVED, OWE, NO_BED,
         REOPENED, PAY_LATE, PAY_LATE_CONTACTS, TRIP_SHEET, LEADER_NAMED, LEADER_GONE, MESSAGE, CAR_RIDER, CAR_GONE,
         DEPOSIT_LATE, DEPOSIT_LATE_CONTACTS, JOINING_NOTE, TRANSFERRED, TOO_FEW, LOW_STARS, DUTY, DROPOUT_ALERT, SIGNUPS_OPEN, GUEST_OFF, OVER_BUDGET,
         PLACE_GIVEN, PLACE_TAKEN_OVER, MISSING, BOARD, PART_PAID, KIT_LATE, LEADER_THANKS)


# The meal planner's kinds (see meal_words) join the club's, so each can have its own template file.
KINDS = KINDS + MEAL_KINDS


# Kinds that a call causes (from ticket 38 on). Those meant for contacts never go to the contact who did it.
NOT_TO_THE_DOER = (MESSAGE, CAR_RIDER, CAR_GONE, TRANSFERRED, LOW_STARS, DUTY, DROPOUT_ALERT, GUEST_OFF, OVER_BUDGET,
                   DEPOSIT_LATE_CONTACTS, TOO_FEW, PLACE_GIVEN, PLACE_TAKEN_OVER, BOARD, PART_PAID)


# Kinds that go to the trip's contacts, one mail each.
TO_CONTACTS = (EMPTY_PLACE, NO_BED, PAY_LATE_CONTACTS, TRIP_SHEET, LEADER_GONE, DEPOSIT_LATE_CONTACTS, TOO_FEW, LOW_STARS, DROPOUT_ALERT, OVER_BUDGET)


# Mail to members about what they did themselves: they get it unless they asked for no copies.
OWN_COPY_KINDS = tuple(k for k in NOT_TO_THE_DOER if k not in TO_CONTACTS) + (MISSING, MENU)


@dataclass
class Notice:
    kind: str
    member_id: int | None = None        # who hears it; None with EMPTY_PLACE means the contacts
    trip_id: int | None = None
    details: dict = field(default_factory=dict)
    address: str | None = None          # for a login link, the address asked for
    timed: bool = False                 # found by the due work before a call, so not caused by that call
