"""The wording of every email, and the placeholders each kind may use.

Each kind's wording lives in templates/<kind>.txt, which the club's secretary
can edit. The text here is the original wording: it is written to templates/
when the service first starts, and it is sent instead if a hand-edited template
is broken.

A template is a first line 'Subject: ...', a blank line, then the body.
Placeholders are written {name}. Only the names listed for a kind can be used
in its template; using any other name makes the template broken.
"""

KINDS = {
    "login": (
        ("member_name", "link"),
        """Subject: Your login link for the club's trips
Hello {member_name},

Here is your link to log in to the club's trips service. It works for seven days,
and you can use it on more than one device.

{link}

If you didn't ask for this link, you can ignore this email.
""",
    ),
    "reminder": (
        ("member_name", "trip_title", "trip_time", "description", "link"),
        """Subject: Reminder: {trip_title} on {trip_time}
Hello {member_name},

You have a place on {trip_title}, which starts {trip_time}.

{description}

If you can no longer come, please drop out as soon as you can, so that the place
can go to someone on the waiting list. Log in at {link} to drop out.
""",
    ),
    "welcome": (
        ("member_name", "link"),
        """Subject: Welcome to the club's trips
Hello {member_name},

You have been added to the club's trips service, where you can sign up for trips
and see who is going.

To log in, go to {link} and enter the email address this message was sent to.
We will email you a login link.
""",
    ),
    "signed_up": (
        ("member_name", "trip_title", "trip_time", "link"),
        """Subject: You're going on {trip_title}
Hello {member_name},

You have a place on {trip_title}, which starts {trip_time}.

To see the trip, or to drop out, log in at {link}.
""",
    ),
    "waitlisted": (
        ("member_name", "trip_title", "trip_time", "position", "link"),
        """Subject: You're on the waiting list for {trip_title}
Hello {member_name},

{trip_title}, which starts {trip_time}, is full. You are number {position} on the
waiting list. We will email you if a place comes up for you.

To see your place, or to leave the list, log in at {link}.
""",
    ),
    "dropped_out": (
        ("member_name", "trip_title", "trip_time", "link"),
        """Subject: You've dropped out of {trip_title}
Hello {member_name},

You are no longer booked on {trip_title}, which starts {trip_time}.
If this wasn't you, please contact the club.

Trip details: {link}
""",
    ),
    "guest_changed": (
        ("member_name", "trip_title", "trip_time", "guest_name", "link"),
        """Subject: Your guest for {trip_title} has changed
Hello {member_name},

Your booking for {trip_title}, which starts {trip_time}, has changed.
Guest: {guest_name}.

Trip details: {link}
""",
    ),
    "promoted": (
        ("member_name", "trip_title", "trip_time", "link"),
        """Subject: A place has come up for you on {trip_title}
Hello {member_name},

You now have a place on {trip_title}, which starts {trip_time}.

Trip details: {link}
""",
    ),
    "offer": (
        ("member_name", "trip_title", "trip_time", "deadline", "link"),
        """Subject: A place is being offered to you on {trip_title}
Hello {member_name},

A place has come up on {trip_title}, which starts {trip_time}, and it is being
offered to you first.

To take it, log in at {link} and accept by {deadline}. The place is for you alone:
if you accept, your guest will not be booked. If you don't accept by then, the
place passes to the next person on the waiting list.
""",
    ),
    "place_free": (
        ("member_name", "trip_title", "trip_time", "link"),
        """Subject: A place has come free on {trip_title}
Hello {member_name},

A place has come free on {trip_title}, which starts {trip_time}. It is close to the
start, so places are no longer handed out automatically: the first person to
accept gets it.

To accept, log in at {link}.
""",
    ),
    "trip_changed": (
        ("member_name", "trip_title", "trip_time", "description", "link"),
        """Subject: {trip_title} has changed
Hello {member_name},

{trip_title} now starts {trip_time}. Your place on the trip, or your position on the
waiting list, has not changed.

{description}

Trip details: {link}
""",
    ),
    "trip_cancelled": (
        ("member_name", "trip_title", "trip_time", "reason", "link"),
        """Subject: {trip_title} has been cancelled
Hello {member_name},

{trip_title}, which was due to start {trip_time}, has been cancelled.

{reason}

Trip details: {link}
""",
    ),
    "late_dropout": (
        ("member_name", "trip_title", "trip_time", "link"),
        """Subject: A place has been given up on {trip_title}
{member_name} has given up a place on {trip_title}, which starts {trip_time}.
It is close to the start, so the place may need a phone call to fill it.

Trip details: {link}
""",
    ),
}
