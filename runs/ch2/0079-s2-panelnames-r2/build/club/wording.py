"""The standard wording of every email.

The secretary's copies are in templates/. These are used if one of those is
missing or broken.
"""

_SIGN = "\n\nThe walking club\n"


def _trip(subject, opening, closing=""):
    body = (f"Hello $name,\n\n{opening}\n\n"
            "Trip: $trip_title\nWhen: $starts_at\nMeeting point: $meeting_point\n")
    if closing:
        body += f"\n{closing}\n"
    return f"Subject: {subject}\n\n{body}{_SIGN}"


_DROP = ("If you can no longer come, please drop out so that someone else can go: "
         "log in at $link, open the trip and choose to drop out. "
         "You can also reply to this email.")

STANDARD = {
    "login": "Subject: Your login link\n\nHello $name,\n\nUse this link to log in:\n\n$link\n\n"
             "If you did not ask for it, you can ignore this email." + _SIGN,
    "welcome": "Subject: Welcome to the walking club\n\nHello $name,\n\n"
               "You have been added to the club's trip sign-up service. To log in, ask for a "
               "login link at $link using this email address." + _SIGN,
    "reminder": _trip("Reminder: $trip_title", "This is a reminder that you have a place.", _DROP),
    "going": _trip("You have a place: $trip_title", "You have a place on this trip. $news", _DROP),
    "waiting": _trip("You are on the waiting list: $trip_title",
                     "You are on the waiting list, number $position. $news"),
    "guest_added": _trip("Guest added: $trip_title", "Your guest has been added. $news"),
    "guest_removed": _trip("Guest removed: $trip_title", "Your guest has been removed. $news"),
    "dropped_out": _trip("You have dropped out: $trip_title",
                         "You are no longer signed up for this trip. $news"),
    "promoted": _trip("A place for you: $trip_title",
                      "A place has come free and it is now yours.", _DROP),
    "place_offered": _trip(
        "A place is free: $trip_title",
        "A place has come free at short notice. It is not yours yet: the first person on the "
        "waiting list to accept gets it.",
        "To accept, log in at $link, open the trip and choose to accept."),
    "place_taken": _trip(
        "The free place has gone: $trip_title",
        "The place we told you about has gone, so please do not turn up for it. "
        "You are still on the waiting list."),
    "time_changed": _trip(
        "New time: $trip_title",
        "The time of this trip has changed. It was $old_starts_at. The new time is below. "
        "You keep your place or your spot on the waiting list.",
        "If the new time does not suit you, log in at $link and drop out."),
    "cancelled": _trip("Cancelled: $trip_title",
                       "This trip has been cancelled.", "$reason"),
    "contact_news": _trip("Late change: $trip_title",
                          "$news\n\nThey may not see email, so you might like to phone."),
    "empty_place": _trip("Still an empty place: $trip_title",
                         "There is still an empty place on a trip you look after. $news"),
}
