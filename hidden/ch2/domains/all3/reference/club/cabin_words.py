"""Built-in wording for the two cabin mails; `templates/room.txt` and `templates/roomchanged.txt`
replace it (S5)."""

from . import notices as tell

CABIN_WORDING = {
    tell.ROOM_TOLD: ("Your room for $trip_title",
                     "Hello $name,\n\nFor $trip_title, $trip_time, you are in $room. "
                     "Sharing with: $mates.\n\n$signed\n"),
    tell.ROOM_MOVED: ("Your room for $trip_title has changed",
                      "Hello $name,\n\nFor $trip_title you have been moved to $room. "
                      "Sharing with: $mates.\n\n$signed\n"),
}
