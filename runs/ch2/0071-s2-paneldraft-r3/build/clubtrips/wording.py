"""Built-in wording, used when a file in templates/ is missing or broken.

The secretary edits the files in templates/, not this.
"""

_SIGN = "\n\nThe walking club"

BUILT_IN = {
    "login": "Subject: Your walking club login link\n\nHello $name,\n\nUse this link to log in. It works for $days days.\n\n$link\n\nIf you didn't ask for it, you can ignore this email.",
    "going": "Subject: You're going: $title\n\nHello $name,\n\n$by_line you have a place on $title, $when.$guest_line\n\nTo drop out, log in at https://club.example and drop out of the trip.",
    "waiting": "Subject: You're on the waiting list: $title\n\nHello $name,\n\n$by_line you are number $position on the waiting list for $title, $when.$guest_line\n$offer_line",
    "moved_up": "Subject: A place for you: $title\n\nHello $name,\n\nA place has come free and it's yours. You are now going on $title, $when.$guest_line\n\nIf you can't come, please log in at https://club.example and drop out so someone else can.",
    "offer": "Subject: A place is free: $title\n\nHello $name,\n\nA place has come free on $title, $when. It goes to the first person on the waiting list to accept it.$guest_line\n\nTo accept, log in at https://club.example and accept the place:\nhttps://club.example/trips/$trip_id",
    "booking_changed": "Subject: Your booking has changed: $title\n\nHello $name,\n\n$by_line your booking for $title, $when, has changed. You are $status.$guest_line",
    "dropped_out": "Subject: You've dropped out: $title\n\nHello $name,\n\n$by_line you are no longer on $title, $when. Any guest of yours has been taken off too.",
    "reminder": "Subject: Reminder: $title, $when\n\nHello $name,\n\nThis is a reminder that you are going on $title, $when.$guest_line\n$details\nIf you can't come, please log in at https://club.example and drop out of the trip, so someone else can have your place. You can also reply to this email.",
    "trip_changed": "Subject: Changed: $title\n\nHello $name,\n\nA trip you are signed up for has changed.\n\n$changes\n\nYou keep your place (or your spot on the waiting list). If you can no longer come, please log in at https://club.example and drop out.",
    "cancelled": "Subject: Cancelled: $title\n\nHello $name,\n\nWe're sorry: $title, $when, has been cancelled.$reason_line",
    "organiser_alert": "Subject: $title: $headline\n\nHello $name,\n\n$news\n\nTrip: $title, $when.\n\nYou are a contact for this trip. Someone may need a phone call if they don't read email.",
}
BUILT_IN = {kind: text.rstrip() + _SIGN for kind, text in BUILT_IN.items()}

# Placeholders a reworded template may not leave out, because the email is useless without them.
REQUIRED = {"login": ("link",), "organiser_alert": ("news",), "trip_changed": ("changes",)}
