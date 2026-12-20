"""The wording of every mail: one text file per kind of mail in `templates/`, read at start.

A template file starts with a `Subject:` line, then a blank line, then the body. Placeholders are
`string.Template` ones such as `$name` and `$trip_title`. A file with no `Subject:` line is all
body. A missing file uses the built-in wording below. `sheet.txt` is the printed shopping sheet:
it has no subject and is read the same way.
"""

from __future__ import annotations

from pathlib import Path
from string import Template

from . import notices as tell

SHEET = "$trip_title\nGoing: $going\n\n$lines\n"

BUILT_IN = {
    tell.LOGIN: ("Your link to log in to $club_name",
                 "Hello $name,\n\nHere is your link to log in:\n\n$link\n\n"
                 "It works for 7 days, as often as you like.\n\n$signed\n"),
    tell.REMINDER: ("Reminder: $trip_title on $trip_time",
                    "Hello $name,\n\nThis is a reminder that you have a place on $trip_title, "
                    "$trip_time.\n\nIf you can no longer come, please drop out so someone waiting "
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
                     "Hello $name,\n\n$trip_title, $trip_time, has been cancelled.\n\n$signed\n"),
    tell.CHANGED: ("$trip_title has changed",
                   "Hello $name,\n\nThe details of $trip_title have changed. It is now on $trip_time."
                   "\n\n$signed\n"),
    tell.EMPTY_PLACE: ("A place on $trip_title is still empty",
                       "Hello $name,\n\n$trip_title, $trip_time, still has $free_places empty place(s) "
                       "and $waiting_count people waiting. Nobody has taken it yet.\n\n$club_name\n"),
    tell.ROOM: ("Your room on $trip_title",
                "Hello $name,\n\nYou have a bed on $trip_title, $trip_time, in $room.\n\n"
                "In the room with you: $mates.\n\n$signed\n"),
    tell.ROOM_GONE: ("Your bed on $trip_title has changed",
                     "Hello $name,\n\nYou no longer have a bed in $room on $trip_title, $trip_time. "
                     "An organiser will be in touch.\n\n$signed\n"),
    tell.MEAL_ALLERGY: ("An allergy to check for $trip_title",
                        "Hello,\n\nSomeone going on $trip_title, $trip_time, is allergic to $allergen, "
                        "and $meal_name contains it. Please check the meal.\n\n$signed\n"),
    tell.MEAL_COOK_GONE: ("$meal_name on $trip_title needs a new $role",
                          "Hello,\n\n$meal_name on $trip_title, $trip_time, has lost its $role, because "
                          "they are no longer going. Please name someone new.\n\n$signed\n"),
    tell.MEAL_TOPUP: ("More to buy for $trip_title",
                      "Hello $name,\n\nThe numbers for $trip_title have gone up. Please buy more:\n\n"
                      "$items\n\n$signed\n"),
    tell.OWE: ("Please pay $payee for $trip_title",
               "Hello $name,\n\nThe costs of $trip_title, $trip_time, are settled. You owe $amount. "
               "Please pay $payee.\n\n$signed\n"),
}


class Wording:
    def __init__(self, texts: dict[str, tuple[str, str]], sheet: str = SHEET):
        self._texts = texts
        self._sheet = sheet

    @classmethod
    def read(cls, folder: Path) -> Wording:
        texts = dict(BUILT_IN)
        for kind in tell.KINDS:
            path = folder / f"{kind}.txt"
            if path.is_file():
                texts[kind] = _split_template(path.read_text(encoding="utf-8"), BUILT_IN[kind][0])
        sheet_path = folder / "sheet.txt"
        sheet = sheet_path.read_text(encoding="utf-8") if sheet_path.is_file() else SHEET
        return cls(texts, sheet)

    def write(self, kind: str, fields: dict) -> tuple[str, str]:
        subject, body = self._texts[kind]
        return Template(subject).safe_substitute(fields), Template(body).safe_substitute(fields)

    def write_sheet(self, fields: dict) -> str:
        return Template(self._sheet).safe_substitute(fields)


def _split_template(text: str, built_in_subject: str) -> tuple[str, str]:
    first_line, _, rest = text.partition("\n")
    if not first_line.lower().startswith("subject:"):
        return built_in_subject, text
    return first_line.split(":", 1)[1].strip(), rest.lstrip("\n")
