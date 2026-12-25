"""Entries for the organiser log: what was done, about whom and on which trip.

Whoever does something adds an entry; the office writes the entries to the log when the work is saved.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .meal_words import MEAL_KINDS, MENU

# The kinds of entry.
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
REOPENED = "reopened"
CHANGED = "changed"          # an organiser changed the trip's title or time
EMPTY_PLACE = "alert"        # to the trip's contacts
NO_BED = "no_bed"            # to the trip's contacts: somebody going has no bed
PAY_LATE = "pay_late"            # you have not paid by the date
DEPOSIT_LATE = "deposit_late"      # your deposit is short and the last day is over
DEPOSIT_LATE_CONTACTS = "deposit_late_contacts"   # to the contacts: a deposit is short
TRANSFERRED = "transferred"      # an organiser moved you to another trip
TOO_FEW = "too_few"              # the contacts: too few people are going
LOW_STARS = "low_stars"          # the contacts: someone gave a trip one or two stars
DUTY = "duty"                    # a member: an organiser put them down for a duty, or took them off
PLACE_GIVEN = "place_given"          # a member: another member offers them their place
BOARD = "board"                  # a new notice on a trip's board, for someone who asked or was replied to
PART_PAID = "part_paid"          # part of a payment has been paid to you
LEADER_THANKS = "leader_thanks"   # the leader is thanked some days after the trip
KIT_LATE = "kit_late"            # kit is still out some days after the trip
MISSING = "missing"                # a member going: what the club still needs from them
PLACE_TAKEN_OVER = "place_taken_over"  # a member: somebody has taken the place they gave
OVER_BUDGET = "over_budget"        # the contacts: the costs are over the trip's budget
GUEST_OFF = "guest_off"            # a member: an organiser took their guest off the booking
SIGNUPS_OPEN = "signups_open"      # a member who asked: sign-ups have opened
DROPOUT_ALERT = "dropout_alert"    # the contacts: somebody going has dropped out in the last days
JOINING_NOTE = "joining_note"      # everything about the trip, a few days before
PAY_LATE_CONTACTS = "pay_late_contacts"   # to the contacts: someone has not paid
TRIP_SHEET = "trip_sheet"        # to the contacts: everything for the meeting point
LEADER_NAMED = "leader_named"    # you lead the trip now
LEADER_GONE = "leader_gone"      # to the contacts: the leader is no longer going
MESSAGE = "message"          # someone on the trip wrote to the people on it
CAR_RIDER = "car_rider"      # a rider took or gave up a seat in your car
CAR_GONE = "car_gone"        # the car you had a seat in is gone
OWE = "owe"                  # you owe someone for the trip's shared costs

ROOM_TOLD = "room"            # cabins: the room you are in
ROOM_MOVED = "roomchanged"    # cabins: you have been moved

KINDS = (LOGIN, REMINDER, MOVED_UP, BOOKED, PUT_ON_WAITING, DROPPED, HELD_OFFER, OPEN_OFFER,
         PLACE_TAKEN, PLACE_FREE, CANCELLED, REOPENED, CHANGED, EMPTY_PLACE, ROOM_TOLD, ROOM_MOVED, OWE, NO_BED, PAY_LATE, PAY_LATE_CONTACTS, TRIP_SHEET, LEADER_NAMED, LEADER_GONE, MESSAGE, CAR_RIDER, CAR_GONE, DEPOSIT_LATE, DEPOSIT_LATE_CONTACTS, JOINING_NOTE, TRANSFERRED, TOO_FEW, LOW_STARS, DUTY, DROPOUT_ALERT, SIGNUPS_OPEN, GUEST_OFF, OVER_BUDGET, PLACE_GIVEN, PLACE_TAKEN_OVER, MISSING, BOARD, PART_PAID, KIT_LATE, LEADER_THANKS)


# The meal planner's kinds (see meal_words) join the club's.
KINDS = KINDS + MEAL_KINDS

# Mail about a trip's rooms or meals: somebody who is only waiting is never sent it, unless they are
# one of the trip's contacts. A new kind about rooms or meals is added here.
# Mail whose member_id is None goes to the trip's contacts, one each (see Counter._board).
CONTACT_KINDS = {EMPTY_PLACE, NO_BED, PAY_LATE_CONTACTS, TRIP_SHEET, LEADER_GONE, DEPOSIT_LATE_CONTACTS, TOO_FEW, LOW_STARS, DROPOUT_ALERT, OVER_BUDGET}
# Kinds that never go to the person whose call caused them (from message on).
NO_SELF_MAIL = {MESSAGE, CAR_RIDER, CAR_GONE, DEPOSIT_LATE, DEPOSIT_LATE_CONTACTS, JOINING_NOTE, TRANSFERRED, TOO_FEW, LOW_STARS, DUTY, DROPOUT_ALERT, SIGNUPS_OPEN, GUEST_OFF, OVER_BUDGET, MENU, PLACE_GIVEN, PLACE_TAKEN_OVER, MISSING, BOARD, PART_PAID, KIT_LATE}
ROOM_OR_MEAL_KINDS = {ROOM_TOLD, ROOM_MOVED, NO_BED, *MEAL_KINDS}


@dataclass
class Entry:
    kind: str
    member_id: int | None = None        # who hears it; None with EMPTY_PLACE means the contacts
    trip_id: int | None = None
    details: dict = field(default_factory=dict)
    skip: int | None = None             # a contact the mail is not to go to (the person who caused it)
    address: str | None = None          # for a login link, the address asked for
