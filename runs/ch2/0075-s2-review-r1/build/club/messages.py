"""What the emails say.

Each email has a subject and an opening, which the club can reword in
config.json. The facts (link, trip details, organiser's note and so on) are
added after the opening by the code, so rewording cannot lose them.
"""

from . import clock, mail

PLACEHOLDERS = {"club", "name", "title"}

# name: (subject, opening)
DEFAULTS = {
    "login": ("Your login link", "Use this link to log in."),
    "welcome": ("Welcome to {club}", "Hello {name}, you have been added as a member of {club}."),
    "membership-removed": ("Your club membership",
                           "You have been removed from the club's membership list."),
    "booked": ("You're going: {title}", "You have a place on this trip."),
    "waiting": ("You're on the waiting list: {title}", "This trip is full."),
    "promoted": ("You have a place: {title}",
                 "A place is now yours. If you can't come, please drop out so that someone "
                 "else can."),
    "demoted": ("Moved to the waiting list: {title}",
                "The number of places has been reduced. We're sorry."),
    "place-available": ("A place is free: {title}",
                        "A place has come free on a trip that starts soon. It is not booked "
                        "for you: the first person on the waiting list to accept gets it."),
    "dropout": ("You've dropped out: {title}", "You are no longer signed up for this trip."),
    "trip-changed": ("Trip changed: {title}", "A trip you are signed up for has changed."),
    "trip-cancelled": ("Trip cancelled: {title}", "This trip has been cancelled."),
    "trip-reinstated": ("Trip back on: {title}", "This trip was cancelled but is now going ahead."),
    "reminder": ("Reminder: {title}",
                 "This is your reminder that you have a place on this trip. If you can't "
                 "come, please drop out so that someone else can."),
    "organiser-notice": ("Who's coming has changed: {title}", "For the organisers:"),
}

DETAILS = (  # trip field, label used in emails
    ("meeting_point", "Meet at"),
    ("leader", "Leader"),
    ("distance", "Distance"),
    ("difficulty", "Difficulty"),
    ("back_by", "Back by"),
    ("what_to_bring", "What to bring"),
    ("description", "About the walk"),
)


class Messages:
    def __init__(self, config):
        self.config = config

    def when(self, stamp):
        """A time as members see it: in the club's own timezone."""
        local = clock.parse(stamp).astimezone(self.config.zone)
        return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M %Z}"

    def trip_block(self, trip):
        lines = [f"Trip: {trip['title']}", f"Starts: {self.when(trip['starts_at'])}"]
        lines += [f"{label}: {trip[key]}" for key, label in DETAILS if trip[key]]
        return "\n".join(lines)

    def _wording(self, key, part, values):
        default = DEFAULTS[key][0 if part == "subject" else 1]
        return self.config.emails.get(key, {}).get(part, default).format_map(values)

    def send(self, db, key, member, *, trip=None, extra=(), reminder=False):
        """Queue the email `key` to a member (a row with email and name).

        With reminder=True it also serves as that member's reminder for the trip.
        """
        config = self.config
        values = {
            "club": config.club_name,
            "name": member["name"],
            "title": trip["title"] if trip else "",
        }
        parts = [self._wording(key, "body", values), *filter(None, extra)]
        if reminder and key != "reminder":
            parts.append(self._wording("reminder", "body", values))
        if trip:
            parts.append(self.trip_block(trip))
        sign_off = config.club_name
        if config.contact_email:
            sign_off += f"\nQuestions? Contact {config.contact_email}"
        parts.append(sign_off)
        mail.queue(
            db,
            to=member["email"],
            kind="reminder" if reminder else key,
            subject=self._wording(key, "subject", values),
            body="\n\n".join(parts),
            reply_to=config.contact_email,
        )
