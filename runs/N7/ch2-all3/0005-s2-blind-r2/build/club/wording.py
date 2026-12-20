"""The wording of every mail: one text file per kind of mail in `templates/`, read at start.

A template file starts with a `Subject:` line, then a blank line, then the body. Placeholders are
`string.Template` ones such as `$name` and `$trip_title`. A file with no `Subject:` line is all
body. A missing file uses the built-in wording below.
"""

from __future__ import annotations

from pathlib import Path
from string import Template

from . import notices as tell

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
    tell.ROOM_PLACED: ("You have a bed on $trip_title",
                       "Hello $name,\n\nYou have a bed on $trip_title, $trip_time, in $room.\n\n"
                       "You share with: $mates.\n\n$signed\n"),
    tell.ROOM_MOVED: ("Your room on $trip_title has changed",
                      "Hello $name,\n\nYour room on $trip_title, $trip_time, has changed. It is now: $room.\n\n"
                      "You share with: $mates.\n\n$signed\n"),
    tell.ROOM_UNPLACED: ("Some people on $trip_title have no bed",
                         "Hello,\n\nThese people on $trip_title, $trip_time, were given beds, and their group no "
                         "longer fits in any room, so they have none for now:\n\n$people\n\n$signed\n"),
    tell.MEAL_ALLERGY: ("An allergy conflict on $meal_name, $trip_title",
                        "Hello,\n\nAn allergy conflict has come up on $meal_name for $trip_title, $trip_time: "
                        "$allergen. Please check the food before it is served.\n\n$club_name\n"),
    tell.MEAL_COOK_GONE: ("$meal_name on $trip_title needs a new $role",
                          "Hello,\n\nThe $role for $meal_name on $trip_title, $trip_time, has left the trip. "
                          "Please name someone new in the meal plan.\n\n$club_name\n"),
    tell.MEAL_TOPUP: ("More shopping for $trip_title",
                      "Hello $name,\n\nMore needs buying for $trip_title, $trip_time, so please buy:\n\n"
                      "$items\n\n$signed\n"),
    tell.OWES: ("You owe money for $trip_title",
                "Hello $name,\n\nPlease pay $payee: $amount, for $trip_title, $trip_time.\n\n$signed\n"),
}

# Text that is not a mail: the shopping sheet. Read from `templates/sheet.txt` if it is there.
BUILT_IN_PLAIN = {
    "sheet": "$trip_title\nGoing: $going\n\n$lines\n",
}


class Wording:
    def __init__(self, texts: dict[str, tuple[str, str]], plain: dict[str, str]):
        self._texts = texts
        self._plain = plain

    @classmethod
    def read(cls, folder: Path) -> Wording:
        texts = dict(BUILT_IN)
        for kind in tell.KINDS:
            path = folder / f"{kind}.txt"
            if path.is_file():
                texts[kind] = _split_template(path.read_text(encoding="utf-8"), BUILT_IN[kind][0])
        plain = dict(BUILT_IN_PLAIN)
        for name in BUILT_IN_PLAIN:
            path = folder / f"{name}.txt"
            if path.is_file():
                plain[name] = path.read_text(encoding="utf-8")
        return cls(texts, plain)

    def write(self, kind: str, fields: dict) -> tuple[str, str]:
        subject, body = self._texts[kind]
        return Template(subject).safe_substitute(fields), Template(body).safe_substitute(fields)

    def plain(self, name: str, fields: dict) -> str:
        return Template(self._plain[name]).safe_substitute(fields)


def _split_template(text: str, built_in_subject: str) -> tuple[str, str]:
    first_line, _, rest = text.partition("\n")
    if not first_line.lower().startswith("subject:"):
        return built_in_subject, text
    return first_line.split(":", 1)[1].strip(), rest.lstrip("\n")
