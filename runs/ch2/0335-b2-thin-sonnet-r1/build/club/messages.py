"""Every email the service sends. Each function queues one message."""
from . import clock

SIGN_OFF = "\n\nThe walking club"


class Mailer:
    def __init__(self, db, config):
        self.db = db
        self.config = config

    def when(self, starts_at):
        local = clock.parse(starts_at).astimezone(self.config.zone)
        return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"

    def _queue(self, to, kind, subject, text):
        self.db.execute(
            "INSERT INTO mail (recipient, subject, body, kind) VALUES (?, ?, ?, ?)",
            (to, subject, text + SIGN_OFF, kind))

    def _about(self, member, trip, kind, subject, text):
        self._queue(member["email"], kind, f"{subject}: {trip['title']}",
                    f"Hello {member['name']},\n\n{text}\n\n"
                    f"Trip: {trip['title']}\nStarts: {self.when(trip['starts_at'])}")

    def login_link(self, member, token):
        self._queue(member["email"], "login", "Your login link",
                    f"Hello {member['name']},\n\nUse this link to log in. It works "
                    f"for seven days.\n\nhttps://club.example/login?token={token}")

    def booking(self, member, trip, booking, by_organiser, note=""):
        """Tell a member where their booking now stands."""
        who = "An organiser has updated your booking. " if by_organiser else ""
        guest = booking["guest_name"]
        party = f"You and your guest {guest} are" if guest else "You are"
        if booking["status"] == "going":
            subject, state = "You have a place", "going on this trip"
        else:
            subject, state = "You are on the waiting list", "on the waiting list"
        self._about(member, trip, "booking", subject,
                    f"{who}{party} {state}.{note}")

    def dropped(self, member, trip, by_organiser):
        actor = "An organiser has taken you" if by_organiser else "You have dropped"
        tail = " off this trip" if by_organiser else " out of this trip"
        self._about(member, trip, "dropout", "You are off the trip",
                    f"{actor}{tail}. Any guest you had is off it too.")

    def promoted(self, member, trip, booking):
        party = (f"you and your guest {booking['guest_name']}"
                 if booking["guest_name"] else "you")
        self._about(member, trip, "promoted", "A place has come up",
                    f"A place came free, so {party} have moved off the waiting "
                    "list and are now going. If you can't make it, please drop out.")

    def offer(self, member, trip):
        self._about(member, trip, "offer", "A place is free",
                    "A place has come free close to the trip. Everyone waiting who "
                    "can use it has been told, and the first to accept gets it. "
                    "Log in and accept if you want it.")

    def reminder(self, member, trip, booking):
        guest = (f" Your guest {booking['guest_name']} is booked too."
                 if booking["guest_name"] else "")
        self._about(member, trip, "reminder", "Reminder",
                    f"You have a place on this trip.{guest} If you can't make it, "
                    "please drop out so someone else can go.")

    def cancelled(self, member, trip):
        self._about(member, trip, "cancelled", "Cancelled",
                    "This trip has been cancelled.")

    def moved(self, member, trip, old_starts_at):
        self._about(member, trip, "changed", "New time",
                    f"The start of this trip has changed. It was "
                    f"{self.when(old_starts_at)}.")

    def empty_places(self, address, trip, free, waiting):
        self._queue(address, "empty", f"Places still empty: {trip['title']}",
                    f"{trip['title']}, starting {self.when(trip['starts_at'])}, has "
                    f"{free} empty place(s) and {waiting} booking(s) on the waiting "
                    "list.")
