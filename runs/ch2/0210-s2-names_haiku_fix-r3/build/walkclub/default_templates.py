"""The built-in wording of every email.

templates/<kind>.txt in the repository is what the club edits. If one of those files is
missing or broken, the wording here is sent instead and the problem is logged.

Each text starts with a "Subject:" line, then a blank line, then the body. Placeholders
are written {name}; each kind is only given the placeholders that apply to it.
"""

DEFAULTS = {
    "login": """\
Subject: Your login link for the walking club

Hello {name},

Use this link to log in to the walking club:

{link}

Keep the link to yourself, because anyone who has it can log in as you.
If you did not ask for it, you can ignore this email.
""",
    "reminder": """\
Subject: Reminder: {trip_title}, {trip_time}

Hello {name},

This is a reminder that you have a place on {trip_title}, starting {trip_time}.

Guest: {guest_name}

If you can no longer come, please drop out as soon as you can, so that someone on
the waiting list can have your place. You can drop out on the club website. Reply to
this email if you need help doing it.

See you there!
""",
    "welcome": """\
Subject: Welcome to the walking club

Hello {name},

Welcome to the walking club. You have been added to our trip sign-up system, so you
can now sign up for trips and join waiting lists.

To log in, go to the club website, choose Log in and enter this email address. We will
email you a link to click. There is no password.
""",
    "signed_up": """\
Subject: You're going on {trip_title}

Hello {name},

You have a place on {trip_title}, starting {trip_time}.

Guest: {guest_name}

If your plans change, please drop out on the club website as soon as you can, so that
someone on the waiting list can have your place.
""",
    "waiting": """\
Subject: You're on the waiting list for {trip_title}

Hello {name},

{trip_title}, starting {trip_time}, is full. You are number {position} on the waiting list.

Guest: {guest_name}

We will email you as soon as a place becomes free for you.
""",
    "dropped_out": """\
Subject: You have dropped out of {trip_title}

Hello {name},

You are no longer booked on {trip_title}, starting {trip_time}.

If you did not mean to drop out, please reply to this email straight away.
""",
    "promoted": """\
Subject: You have a place on {trip_title}

Hello {name},

A place has come free and you are now going on {trip_title}, starting {trip_time}.

Guest: {guest_name}

If you can no longer come, please drop out on the club website as soon as you can.
""",
    "offer": """\
Subject: A place may be free on {trip_title}

Hello {name},

A place may be free on {trip_title}, starting {trip_time}. It goes to the first person
who accepts it, so if you want it, please accept on the club website as soon as you can.

If you no longer want to be on the waiting list, you can drop out on the club website.
""",
    "guest_changed": """\
Subject: Your guest for {trip_title}

Hello {name},

The guest on your booking for {trip_title}, starting {trip_time}, has been changed.

Guest: {guest_name}

Your own place or waiting list position is unchanged.
""",
    "time_changed": """\
Subject: {trip_title} has moved to {trip_time}

Hello {name},

The start time of {trip_title} has changed.

Was: {old_time}
Now: {trip_time}

You keep your place, or your place on the waiting list. If you can no longer make the
new time, please drop out on the club website or reply to this email.
""",
    "cancelled": """\
Subject: {trip_title} has been cancelled

Hello {name},

Sorry, {trip_title}, due to start {trip_time}, has been cancelled.

Reply to this email if you have any questions.
""",
    "late_dropout": """\
Subject: Place to fill on {trip_title}, {trip_time}

{dropped_name} has dropped out of {trip_title}, starting {trip_time}, shortly before the
trip. A place may need filling by phone.

Waiting list:
{waiting_list}
""",
}
