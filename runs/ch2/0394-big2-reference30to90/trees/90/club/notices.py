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
TRANSFERRED = "transferred"  # an organiser changed you to another trip
DROPPED = "dropped"          # an organiser dropped you out
GUEST_OFF = "guest_off"      # an organiser took your guest off your booking
HELD_OFFER = "claim"         # a place is held for you to claim
OPEN_OFFER = "offer"         # a place is free, first to accept gets it
PLACE_TAKEN = "taken"        # the place you were offered has gone
PLACE_FREE = "free"          # a place is free
CANCELLED = "cancelled"
REOPENED = "reopened"       # a cancelled trip is back on
CHANGED = "changed"          # an organiser changed the trip's title or time
EMPTY_PLACE = "alert"        # to the trip's contacts
PART_PAID = "part_paid"      # you were paid a part of what you are owed
OWE = "owe"                  # you owe someone for the trip's shared costs
NO_BED = "no_bed"            # to the trip's contacts: someone going has no bed
PAY_LATE = "pay_late"        # your date to pay by is over
PAY_LATE_CONTACTS = "pay_late_contacts"  # to the trip's contacts: someone has not paid in time
DEPOSIT_LATE = "deposit_late"  # your deposit is short and the last day is over
DEPOSIT_LATE_CONTACTS = "deposit_late_contacts"  # to the trip's contacts: someone's deposit is short
TRIP_SHEET = "trip_sheet"     # to the trip's contacts, the day before
LEADER_NAMED = "leader_named"  # you now lead the trip
LEADER_GONE = "leader_gone"    # to the trip's contacts: the leader is no longer going
TOO_FEW = "too_few"            # to the trip's contacts: too few going when the day to decide is over
LOW_STARS = "low_stars"        # to the trip's contacts: someone gave 1 or 2 stars
MESSAGE = "message"            # a message from an organiser or the leader to those on a trip

CAR_RIDER = "car_rider"        # to a driver: someone took or gave up a seat, or stopped going
JOINING_NOTE = "joining_note"  # everything a person going needs to know, some days before
DUTY = "duty"                  # an organiser put you down for a duty or took you off it
DROPOUT_ALERT = "dropout_alert"  # to the trip's contacts: someone stopped going, near the trip
CAR_GONE = "car_gone"          # to a rider: their car has been taken away
OVER_BUDGET = "over_budget"    # to the trip's contacts: the costs are more than the budget allows
PLACE_GIVEN = "place_given"    # someone going offers you their place
PLACE_TAKEN_OVER = "place_taken_over"  # to the giver: the place they offered has been taken
LEADER_THANKS = "leader_thanks"  # to whoever led a trip: thanks, some days after it
KIT_LATE = "kit_late"          # kit still out some days after the trip
MISSING = "missing"            # what you still need to give the club for a trip
BOARD = "board"                # a notice put up on a trip's board
SIGNUPS_OPEN = "signups_open"  # you asked to be told: the trip is open for sign-ups

# Kinds that are never mailed to the person whose call caused them (see `Notice.by`).
NOT_TO_CAUSER = (MESSAGE, DROPOUT_ALERT, DEPOSIT_LATE_CONTACTS, TOO_FEW, LOW_STARS, OVER_BUDGET)

# Of those, the kinds that go to the club in place of a trip's only contact when that contact caused them,
# and say so. (`low_stars` never says who gave the stars, so it does not.)
SENT_ON_WITH_LINE = (DROPOUT_ALERT, DEPOSIT_LATE_CONTACTS, TOO_FEW, OVER_BUDGET)
SENT_ON_LINE = "Sent to you because the trip's only contact did this."

# Kinds for members that are mailed to the person whose own call caused them too (Change 87), unless that
# member has turned `own_copies` off. The notice says who made the call in `by`.
SELF_COPY_KINDS = (MESSAGE, MENU, MISSING, TRANSFERRED, GUEST_OFF, DUTY, CAR_RIDER, CAR_GONE, BOARD,
                   PART_PAID)
# Of those, the ones whose `by` is taken to be the caller when the code that makes them does not say.
CALLER_BY_DEFAULT = (MENU, MISSING, CAR_RIDER, CAR_GONE, PART_PAID)

ROOM_TOLD = "room"            # cabins: the room you are in
ROOM_MOVED = "roomchanged"    # cabins: you have been moved

KINDS = (LOGIN, REMINDER, MOVED_UP, BOOKED, PUT_ON_WAITING, TRANSFERRED, DROPPED, GUEST_OFF, HELD_OFFER, OPEN_OFFER,
         PLACE_TAKEN, PLACE_FREE, CANCELLED, REOPENED, CHANGED, EMPTY_PLACE, ROOM_TOLD, ROOM_MOVED, OWE, PART_PAID, NO_BED,
         PAY_LATE, PAY_LATE_CONTACTS, DEPOSIT_LATE, DEPOSIT_LATE_CONTACTS, TRIP_SHEET, LEADER_NAMED, LEADER_GONE, MESSAGE, TOO_FEW, LOW_STARS,
         CAR_RIDER, CAR_GONE, JOINING_NOTE, DUTY, DROPOUT_ALERT, SIGNUPS_OPEN, OVER_BUDGET, PLACE_GIVEN, PLACE_TAKEN_OVER, MISSING, BOARD, KIT_LATE, LEADER_THANKS)


# The meal planner's kinds (see meal_words) join the club's, so each can have its own template file.
KINDS = KINDS + MEAL_KINDS


@dataclass
class Notice:
    kind: str
    member_id: int | None = None        # who hears it; with `to_contacts`, who hears it besides them
    trip_id: int | None = None
    details: dict = field(default_factory=dict)
    address: str | None = None          # for a login link, the address asked for
    by: int | None = None               # who made the call that caused it, for NOT_TO_CAUSER kinds
    to_contacts: bool = False           # one mail to each of the trip's contacts (see Post.reply_to)
