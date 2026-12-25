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
    tell.TRANSFERRED: ("You have been moved to $new_trip_title",
                       "Hello $name,\n\nAn organiser has moved your booking from $trip_title, $trip_time, to "
                       "$new_trip_title, $new_trip_time. $standing_text\n\n$signed\n"),
    tell.TOO_FEW: ("Too few people for $trip_title",
                   "Hello $name,\n\n$trip_title, $trip_time, has too few people.\n\nGoing: $going\n"
                   "Needed: $needed$cancelled_line\n\n$signed\n"),
    tell.LOW_STARS: ("Low rating for $trip_title",
                     "Hello $name,\n\nSomebody gave $trip_title, $trip_time, a low rating.\n\nStars: $stars$comment_line"
                     "\n\n$signed\n"),
    tell.SIGNUPS_OPEN: ("Sign-ups are open for $trip_title",
                        "Hello $name,\n\nYou asked to be told: sign-ups are now open for $trip_title, "
                        "$trip_time.\n\n$signed\n"),
    tell.GUEST_OFF: ("Your guest is off $trip_title",
                     "Hello $name,\n\nAn organiser has taken your guest $guest_name off your booking for "
                     "$trip_title, $trip_time. Your own place is as it was.\n\n$signed\n"),
    tell.OVER_BUDGET: ("$trip_title is over its budget",
                       "Hello $name,\n\nThe costs of $trip_title, $trip_time, are more than its budget "
                       "allows.\n\nSpent: $spent\nPlanned: $planned\n\n$signed\n"),
    tell.DROPOUT_ALERT: ("$member_name has dropped out of $trip_title",
                         "Hello $name,\n\n$who has dropped out of $trip_title, $trip_time.\n\nGoing: $going\n"
                         "Waiting: $waiting\nWas: $was\n\n$signed\n"),
    tell.DUTY: ("Your duty on $trip_title",
                "Hello $name,\n\nAn organiser has $action the duty \"$duty\" on $trip_title, $trip_time.\n\n$signed\n"),
    tell.DROPPED: ("You are no longer signed up for $trip_title",
                   "Hello $name,\n\nAn organiser has taken you off $trip_title, $trip_time.\n\n$signed\n"),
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
                     "Hello $name,\n\n$trip_title, $trip_time, has been cancelled.$lost_line\n\n$signed\n"),
    tell.PLACE_GIVEN: ("$giver has offered you a place on $trip_title",
                       "Hello $name,\n\n$giver cannot come on $trip_title, $trip_time, and has offered you "
                       "their place. It is yours if you take it.\n\n$signed\n"),
    tell.PLACE_TAKEN_OVER: ("$taker has taken your place on $trip_title",
                            "Hello $name,\n\n$taker has taken the place you gave up on $trip_title, "
                            "$trip_time.\n\n$signed\n"),
    tell.REOPENED: ("$trip_title is back on",
                    "Hello $name,\n\nGood news: $trip_title, $trip_time, is back on after all. Your booking "
                    "is as it was.$again_line\n\n$signed\n"),
    tell.PAY_LATE: ("You still owe for $trip_title",
                    "Hello $name,\n\nThe date to pay for $trip_title, $trip_time, has passed and these "
                    "payments are not marked as paid, $amount in all: $payments.\n\n$signed\n"),
    tell.PAY_LATE_CONTACTS: ("Late payment for $trip_title",
                             "Hello $name,\n\n$member_name has not paid for $trip_title, $trip_time, "
                             "by the pay-by date: $amount in all, owed as $payments.\n\n$signed\n"),
    tell.PART_PAID: ("$payer has paid part of what they owe for $trip_title",
                     "Hello $name,\n\n$payer has paid you part of what they owe for $trip_title, "
                     "$trip_time.\n\nPaid: $paid\nStill to come: $still\n\n$signed\n"),
    tell.KIT_LATE: ("Kit from $trip_title is still out",
                    "Hello $name,\n\nYou still have kit from $trip_title, $trip_time. Please bring it back:"
                    "\n\n$kit_lines\n\n$signed\n"),
    tell.LEADER_THANKS: ("Thank you for leading $trip_title",
                        "Hello $name,\n\nThank you for leading $trip_title, $trip_time.\n\n$thanks_lines\n\n$signed\n"),
    tell.MISSING: ("What we still need for $trip_title",
                   "Hello $name,\n\nFor $trip_title, $trip_time, we still need:\n\n$missing_lines\n\n$signed\n"),
    tell.JOINING_NOTE: ("Joining note for $trip_title", "$note"),
    tell.DEPOSIT_LATE: ("Your deposit for $trip_title",
                        "Hello $name,\n\nThe last day to pay the deposit for $trip_title, $trip_time, was "
                        "$deposit_by and $amount of it is still missing.\n\n$signed\n"),
    tell.DEPOSIT_LATE_CONTACTS: ("Late deposit for $trip_title",
                                 "Hello $name,\n\n$member_name has not paid the whole deposit for "
                                 "$trip_title, $trip_time, by $deposit_by: $amount is still missing."
                                 "\n\n$signed\n"),
    tell.CHANGED: ("$trip_title has changed",
                   "Hello $name,\n\nThe details of $trip_title have changed. It is now on $trip_time."
                   "\n\n$signed\n"),
    tell.EMPTY_PLACE: ("A place on $trip_title is still empty",
                       "Hello $name,\n\n$trip_title, $trip_time, still has $free_places empty place(s) "
                       "and $waiting_count people waiting. Nobody has taken it yet.\n\n$club_name\n"),
    tell.LEADER_NAMED: ("You are leading $trip_title",
                        "Hello $name,\n\nYou have been named as the leader of $trip_title, $trip_time.\n\n$signed\n"),
    tell.LEADER_GONE: ("$leader_name no longer leads $trip_title",
                       "Hello $name,\n\n$leader_name is no longer going on $trip_title, $trip_time, so the trip "
                       "has no leader now.\n\n$club_name\n"),
    tell.TRIP_SHEET: ("Trip sheet for $trip_title", "$sheet"),
    tell.CAR_RIDER: ("A rider for your lift to $trip_title",
                     "Hello $name,\n\n$rider $change for your lift to $trip_title, $trip_time.\n\n$club_name\n"),
    tell.CAR_GONE: ("Your lift to $trip_title is off",
                    "Hello $name,\n\nThe lift from $car_from, leaving $leaves_at, for $trip_title, $trip_time, "
                    "has been taken away.\n\n$club_name\n"),
    tell.BOARD: ("Notice board of $trip_title",
                 "Hello $name,\n\n$sender put up a notice on the board of $trip_title, $trip_time:\n\n$text\n\n$club_name\n"),
    tell.MESSAGE: ("Message about $trip_title",
                   "Hello $name,\n\n$sender wrote to everyone on $trip_title, $trip_time:\n\n$text\n\n$club_name\n"),
    **CABIN_WORDING,
    tell.OWE: ("You owe $amount for $trip_title",
               "Hello $name,\n\nThe costs of $trip_title, $trip_time, are settled. Please pay $payee "
               "$amount.\n\n$signed\n"),
}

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
