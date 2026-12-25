"""The wording of every mail: one text file per kind of mail in `templates/`, read at start.

A template file starts with a `Subject:` line, then a blank line, then the body. Placeholders are
`string.Template` ones such as `$name` and `$trip_title`. A file with no `Subject:` line is all
body. A missing file uses the built-in wording below.
"""

from __future__ import annotations

from pathlib import Path
from string import Template

from . import notices as tell
from .cabin_words import CABIN_WORDING
from .meal_words import BUILT_IN as MEAL_WORDING

BUILT_IN = {
    tell.LOGIN: ("Your link to log in to $club_name",
                 "Hello $name,\n\nHere is your link to log in:\n\n$link\n\n"
                 "It works for 7 days, as often as you like.\n\n$signed\n"),
    tell.REMINDER: ("Reminder: $trip_title on $trip_time",
                    "Hello $name,\n\nThis is a reminder that you have a place on $trip_title, "
                    "$trip_time.\n\n${walk_line}If you can no longer come, please drop out so someone waiting "
                    "can have your place.\n\n$signed\n"),
    tell.MOVED_UP: ("You have a place on $trip_title",
                    "Hello $name,\n\nA place came free and it is yours: you are going on $trip_title, "
                    "$trip_time.\n\nIf you can no longer come, please drop out.\n\n$signed\n"),
    tell.BOOKED: ("You are signed up for $trip_title",
                  "Hello $name,\n\nAn organiser has signed you up for $trip_title, $trip_time. "
                  "You have a place.\n\n$signed\n"),
    tell.PUT_ON_WAITING: ("You are on the waiting list for $trip_title",
                          "Hello $name,\n\nAn organiser has put you on the waiting list for $trip_title, "
                          "$trip_time. You are number $position.\n\n$signed\n"),
    tell.DROPPED: ("You are no longer signed up for $trip_title",
                   "Hello $name,\n\nAn organiser has taken you off $trip_title, $trip_time.\n\n$signed\n"),
    tell.GUEST_OFF: ("$guest_name is no longer coming on $trip_title",
                     "Hello $name,\n\n$doer taken your guest $guest_name off your booking for "
                     "$trip_title, $trip_time. Your own place is unchanged.\n\n$signed\n"),
    tell.TRANSFERRED: ("You have changed from $trip_title to $other_title",
                       "Hello $name,\n\n$doer changed $yourself from $trip_title, $trip_time, to "
                       "$other_title, $other_time. $standing\n\n$signed\n"),
    tell.HELD_OFFER: ("A place on $trip_title is held for you",
                      "Hello $name,\n\nOne place has come free on $trip_title, $trip_time. It is held for "
                      "you until $until. There is room for you but not your guest.\n\n$signed\n"),
    tell.OPEN_OFFER: ("A place has come free on $trip_title",
                      "Hello $name,\n\nA place has come free on $trip_title, $trip_time. Everyone waiting "
                      "has been told; the first to accept it gets it.\n\n$signed\n"),
    tell.PLACE_TAKEN: ("The place on $trip_title has gone",
                       "Hello $name,\n\nThe place that came free on $trip_title has been taken. "
                       "You are still on the waiting list.\n\n$signed\n"),
    tell.PLACE_FREE: ("A place has come free on $trip_title",
                      "Hello $name,\n\nA place has come free on $trip_title, $trip_time.\n\n$signed\n"),
    tell.CANCELLED: ("$trip_title is cancelled",
                     "Hello $name,\n\n$trip_title, $trip_time, has been cancelled.\n\n${lost_line}$signed\n"),
    tell.REOPENED: ("$trip_title is back on",
                    "Hello $name,\n\n$trip_title, $trip_time, is back on. Your booking is as it was "
                    "when the trip was cancelled.\n\n${again_line}$signed\n"),
    tell.CHANGED: ("$trip_title has changed",
                   "Hello $name,\n\nThe details of $trip_title have changed. It is now on $trip_time."
                   "\n\n$signed\n"),
    tell.EMPTY_PLACE: ("A place on $trip_title is still empty",
                       "Hello $name,\n\n$trip_title, $trip_time, still has $free_places empty place(s) "
                       "and $waiting_count people waiting. Nobody has taken it yet.\n\n$club_name\n"),
    tell.NO_BED: ("No bed for $person on $trip_title",
                  "Hello $name,\n\n$person is going on $trip_title, $trip_time, but has no bed in any "
                  "of the rooms.\n\n$club_name\n"),
    **CABIN_WORDING,
    tell.OWE: ("You owe $amount for $trip_title",
               "Hello $name,\n\nThe costs of $trip_title, $trip_time, are settled. Please pay $payee "
               "$amount$by_then.\n\n$signed\n"),
    tell.PART_PAID: ("$payer has paid you part of the costs of $trip_title",
                     "Hello $name,\n\n$payer has paid you part of the costs of $trip_title, $trip_time.\n\n"
                     "Paid: $paid\nStill to come: $still\n\n$signed\n"),
    tell.PAY_LATE: ('Payment overdue for $trip_title',
        'Hello $name,\n\nThe date to pay the costs of $trip_title was $pay_by_text. These payments are not marked as paid:\n\n$owed\n\nPlease pay, or if you have, mark it as paid.\n\n$signed\n'),
    tell.PAY_LATE_CONTACTS: ('$person has not paid for $trip_title',
        'Hello $name,\n\nThe date to pay the costs of $trip_title was $pay_by_text. $person has not marked these payments as paid:\n\n$owed\n\n$club_name\n'),
    tell.DEPOSIT_LATE: ('Deposit overdue for $trip_title',
        'Hello $name,\n\nThe last day to pay the deposit for $trip_title was $deposit_by_text. Still missing from your deposit: $amount.\n\nPlease pay it as soon as you can.\n\n$signed\n'),
    tell.DEPOSIT_LATE_CONTACTS: ('$person has not paid the deposit for $trip_title',
        'Hello $name,\n\nThe last day to pay the deposit for $trip_title was $deposit_by_text. Still missing from the deposit of $person: $amount.\n\n$club_name\n'),
    tell.TOO_FEW: ('Too few going on $trip_title',
        'Hello $name,\n\n$trip_title, $trip_time, does not have enough people.\n\nGoing: $going\nNeeded: $needed\n\n${cancelled_line}$club_name\n'),
    tell.OVER_BUDGET: ('Over budget: $trip_title',
        'Hello $name,\n\nThe costs of $trip_title, $trip_time, are over its budget.\n\nSpent: $spent\nPlanned: $planned\n\n$club_name\n'),
    tell.TRIP_SHEET: ('Trip sheet: $trip_title',
        '$trip_title\n$trip_time\nMeeting point: $meeting_point\n\n$people\nDiets: $diets\nAllergies: $allergies\n'),
    tell.LEADER_NAMED: ('You are leading $trip_title',
        'Hello $name,\n\nYou are now the leader of $trip_title, $trip_time.\n\n$signed\n'),
    tell.LEADER_GONE: ('$person no longer leads $trip_title',
        'Hello $name,\n\n$person is no longer going on $trip_title, $trip_time, so the trip has no leader now.\n\n$club_name\n'),
    tell.LOW_STARS: ('Low stars for $trip_title',
        'Hello $name,\n\nSomeone gave $trip_title, $trip_time, a low rating.\n\nStars: $stars\nComment: $comment\n\n$club_name\n'),
    tell.MESSAGE: ('Message about $trip_title',
        'Hello $name,\n\nA message about $trip_title, $trip_time, from $sender:\n\n$text\n\n$signed\n'),
    tell.BOARD: ('Notice on the board for $trip_title',
        'Hello $name,\n\nA notice on the board for $trip_title, $trip_time, from $writer:\n\n$text\n\n$signed\n'),
    tell.CAR_RIDER: ('Your car for $trip_title',
        'Hello $name,\n\n$rider $rider_action your car for $trip_title, $trip_time.\n\n$signed\n'),
    tell.JOINING_NOTE: ('Joining note: $trip_title',
        'Hello $name,\n\nHere is what you need for $trip_title.\n\nWhen: $when\nMeet: $meet\nLeader: $leader\n'
        'Room: $room\n${sharing_line}${lift_line}Meals: $meals\n\n$signed\n'),
    tell.DUTY: ('Your duties on $trip_title',
        'Hello $name,\n\n$doer $duty_action the duty $duty on $trip_title, $trip_time.\n\n$signed\n'),
    tell.DROPOUT_ALERT: ('$person has dropped out of $trip_title',
        'Hello $name,\n\n$who has stopped going on $trip_title, $trip_time.\n\nGoing: $going_line\nWaiting: $waiting_line\nWas: $was_line\n\n$club_name\n'),
    tell.SIGNUPS_OPEN: ('Sign-ups are open for $trip_title',
        'Hello $name,\n\nYou asked to be told: $trip_title, $trip_time, is now open for sign-ups.\n\n$signed\n'),
    tell.CAR_GONE: ('Your lift for $trip_title is cancelled',
        'Hello $name,\n\nThe car for $trip_title, $trip_time, that was to leave from $car_from at $car_time has been '
        'taken away, so you no longer have a seat in it.\n\n$signed\n'),
}

BUILT_IN[tell.PLACE_GIVEN] = (
    "$person is offering you a place on $trip_title",
    "Hello $name,\n\n$person cannot come on $trip_title, $trip_time, and is offering you their place.\n\n"
    "If you would like it, take it. Until you do, nothing changes.\n\n$signed\n")
BUILT_IN[tell.PLACE_TAKEN_OVER] = (
    "$person has taken your place on $trip_title",
    "Hello $name,\n\n$person has taken the place you offered on $trip_title, $trip_time. "
    "You are no longer going.\n\n$signed\n")

BUILT_IN[tell.MISSING] = (
    "What we still need for $trip_title",
    "Hello $name,\n\nFor $trip_title, $trip_time, we still need:\n\n$missing_lines\n\n$signed\n")

BUILT_IN[tell.KIT_LATE] = (
    "Kit still out from $trip_title",
    "Hello $name,\n\nFor $trip_title, $trip_time, you still have this kit out:\n\n$kit_lines\n\n"
    "Please bring it back, or tell us if it will not come back.\n\n$signed\n")

BUILT_IN[tell.LEADER_THANKS] = (
    "Thank you for leading $trip_title",
    "Hello $name,\n\nThank you for leading $trip_title, $trip_time.\n\nPeople: $people\n${stars_line}\n$signed\n")

BUILT_IN.update(MEAL_WORDING)


class Wording:
    def __init__(self, texts: dict[str, tuple[str, str]]):
        self._texts = texts

    @classmethod
    def read(cls, folder: Path) -> Wording:
        texts = dict(BUILT_IN)
        for kind in tell.KINDS:
            path = folder / f"{kind}.txt"
            if path.is_file():
                texts[kind] = _split_template(path.read_text(encoding="utf-8"), BUILT_IN[kind][0])
        return cls(texts)

    def write(self, kind: str, fields: dict) -> tuple[str, str]:
        subject, body = self._texts[kind]
        return Template(subject).safe_substitute(fields), Template(body).safe_substitute(fields)


def _split_template(text: str, built_in_subject: str) -> tuple[str, str]:
    first_line, _, rest = text.partition("\n")
    if not first_line.lower().startswith("subject:"):
        return built_in_subject, text
    return first_line.split(":", 1)[1].strip(), rest.lstrip("\n")
