"""Standard wording of every email, used if a file in templates/ is broken.

The secretary edits templates/<kind>.txt, not this file.
"""

_TRIP = "$trip_title\n$starts_at\nMeeting point: $meeting_point"


def _text(subject, body):
    return f"Subject: {subject}\n\nHello $name,\n\n{body}\n\nThe walking club\n"


STANDARD = {
    "login": _text(
        "Your login link",
        "Use this link to log in:\n\n$link\n\nIf you did not ask for it, you can ignore this email.",
    ),
    "welcome": _text(
        "Welcome to the walking club",
        "You have been added to the club's trip sign-up service. To log in, ask for a login "
        "link with this email address.",
    ),
    "going": _text("You have a place: $trip_title", f"You have a place on this trip.\n\n{_TRIP}\n\n$news"),
    "waiting": _text(
        "You are on the waiting list: $trip_title",
        f"You are number $position on the waiting list.\n\n{_TRIP}\n\n$news",
    ),
    "guest_added": _text("Guest added: $trip_title", f"$news\n\n{_TRIP}"),
    "guest_removed": _text(
        "Guest removed: $trip_title",
        f"Your guest has been taken off this trip. Your own booking has not changed.\n\n{_TRIP}",
    ),
    "dropped_out": _text("You have dropped out: $trip_title", f"You are no longer signed up.\n\n{_TRIP}"),
    "promoted": _text(
        "A place for you: $trip_title",
        f"A place has come free and it is yours. You do not need to reply.\n\n{_TRIP}\n\n"
        "If you cannot come, please log in and drop out.",
    ),
    "place_offered": _text(
        "A place is free: $trip_title",
        f"A place has come free at short notice. The first person to accept gets it.\n\n{_TRIP}\n\n"
        "To accept, log in and choose this trip.",
    ),
    "place_taken": _text(
        "The free place has gone: $trip_title",
        f"The place we offered you is no longer available, so please do not turn up for it. "
        f"You are still on the waiting list.\n\n{_TRIP}",
    ),
    "reminder": _text(
        "Reminder: $trip_title",
        f"You have a place on this trip.\n\n{_TRIP}\n\n"
        "If you cannot come, please drop out so that someone else can go: log in (ask for a "
        "login link if you need one), choose this trip and drop out. You can also reply to "
        "this email.",
    ),
    "time_changed": _text(
        "New time: $trip_title",
        f"This trip has moved.\n\nWas: $old_starts_at\nNow: $starts_at\n\n{_TRIP}\n\n"
        "Your place or spot on the waiting list is unchanged.",
    ),
    "cancelled": _text("Cancelled: $trip_title", f"This trip has been cancelled.\n\n{_TRIP}\n\n$reason"),
    "reopened": _text(
        "Back on: $trip_title",
        f"This trip was cancelled and is now back on.\n\n{_TRIP}\n\n"
        "Your place or spot on the waiting list is as it was. If you can no longer come, "
        "please log in and drop out.",
    ),
    "contact_news": _text("Trip news: $trip_title", f"$news\n\n{_TRIP}"),
    "empty_place": _text(
        "Still an empty place: $trip_title",
        f"There is still an empty place and people on the waiting list. You may want to phone "
        f"them.\n\n{_TRIP}",
    ),
}
