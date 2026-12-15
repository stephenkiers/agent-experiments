"""Built-in wording, used when a file in templates/ is missing or broken.

The files in templates/ must say the same as this (tests/test_templates.py checks).
A template is: 'Subject: ...', a blank line, then the body. {fields} are filled in.
"""

DEFAULT_TEMPLATES = {
    "login": (
        "Your login link for the walking club",
        "Hello {name},\n\nUse this link to log in. It works for {valid_days} days:\n\n{link}\n\n"
        "If you didn't ask for it, you can ignore this email.\n",
    ),
    "signup": (
        "You're going on {title}",
        "Hello {name},\n\nYou have a place on {title} on {starts_at}.\n\n"
        "If you can't make it, please drop out so someone else can have your place.\n"
        "Questions? Contact {contacts}.\n",
    ),
    "waiting": (
        "You're on the waiting list for {title}",
        "Hello {name},\n\n{title} on {starts_at} is full. You are number {position} on the waiting list.\n"
        "We'll email you if a place comes free.\n",
    ),
    "dropout": (
        "You've dropped out of {title}",
        "Hello {name},\n\nYou are no longer down for {title} on {starts_at}.\n",
    ),
    "guest_changed": (
        "Your booking for {title} has changed",
        "Hello {name},\n\nYour booking for {title} on {starts_at} is now: {status}.\nGuests: {guests}.\n",
    ),
    "promoted": (
        "You now have a place on {title}",
        "Hello {name},\n\nA place came free and it's yours: you're going on {title} on {starts_at}.\n\n"
        "If you can't make it, please drop out so someone else can have your place.\n"
        "Questions? Contact {contacts}.\n",
    ),
    "reminder": (
        "Reminder: {title} on {starts_at}",
        "Hello {name},\n\nA reminder that you're going on {title} on {starts_at}.\n\n"
        "If you can no longer come, please drop out as soon as you can so that someone "
        "on the waiting list can have your place. Or contact {contacts}.\n",
    ),
    "late_place_free": (
        "A place has come free on {title}",
        "Hello {name},\n\nA place has come free on {title} on {starts_at}.\n"
        "It is not given out automatically this close to the trip: if you are on the waiting list "
        "and want it, accept it in the club app. The first to accept gets it.\n",
    ),
    "late_place_taken": (
        "A free place on {title} has been taken",
        "Hello {name},\n\nA place on {title} on {starts_at} that had come free has been taken.\n",
    ),
    "cancelled": (
        "{title} is cancelled",
        "Hello {name},\n\n{title} on {starts_at} has been cancelled.\n{reason}\n"
        "Questions? Contact {contacts}.\n",
    ),
    "trip_changed": (
        "{title} has changed",
        "Hello {name},\n\n{old_title} (was {old_starts_at}) is now {title} on {starts_at}.\n"
        "Your place is unchanged. If the new details don't suit you, please drop out.\n"
        "Questions? Contact {contacts}.\n",
    ),
    "organiser_action": (
        "{organiser} has updated your booking for {title}",
        "Hello {name},\n\n{organiser} has {action} {title} on {starts_at}, on your behalf.\n"
        "Questions? Contact {contacts}.\n",
    ),
}
