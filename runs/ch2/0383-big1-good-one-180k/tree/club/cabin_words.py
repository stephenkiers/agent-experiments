"""Built-in wording for the two cabin mails; `templates/room.txt` and `templates/roomchanged.txt`
replace it."""

from . import notices as tell

CABIN_WORDING = {
    tell.ROOM_TOLD: ("Your room for $trip_title",
                     "Hello $name,\n\nFor $trip_title, $trip_time, you are in $room. "
                     "Sharing with: $mates.\n\n$signed\n"),
    tell.NO_BED: ("No bed for $person on $trip_title",
                  "Hello $name,\n\n$person is going on $trip_title, $trip_time, but there is no bed "
                  "left for them in the rooms.\n\n$club_name\n"),
    tell.ROOM_MOVED: ("Your room for $trip_title has changed",
                      "Hello $name,\n\nFor $trip_title you have been moved to $room. "
                      "Sharing with: $mates.\n\n$signed\n"),
}
