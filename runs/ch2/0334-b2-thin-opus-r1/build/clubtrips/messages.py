"""Wording of every email the service sends. Each function returns (kind, subject, body).

`kind` values: login, reminder, signed_up, waiting_list, dropped_out, booking_changed,
moved_up, place_offer, place_confirmed, trip_changed, trip_cancelled, empty_place_alert.
"""

from .timeutil import describe_local


class Messages:
    def __init__(self, config):
        self.config = config

    def when(self, trip_start):
        return describe_local(trip_start, self.config.tz)

    @staticmethod
    def _hello(name):
        return f"Hello {name.split()[0] if name.strip() else 'there'},\n\n"

    @staticmethod
    def _by(by_organiser):
        return "An organiser has" if by_organiser else "You have"

    @staticmethod
    def _guest(booking):
        guest = booking.get("guest_name")
        return f" Your guest {guest} is booked with you." if guest else ""

    def _trip_line(self, trip, start):
        line = f"{trip['title']}, {self.when(start)}"
        if trip.get("meeting_point"):
            line += f", meeting at {trip['meeting_point']}"
        return line

    # --- logging in -------------------------------------------------------------------------

    def login(self, member, token):
        link = f"{self.config.login_url}?token={token}"
        days = self.config.login_link_days
        body = (self._hello(member["name"])
                + f"Use this link to log in to {self.config.club_name}:\n\n{link}\n\n"
                + f"The link works for {days:g} days. If you didn't ask for it, ignore this email.\n")
        return "login", "Your login link", body

    # --- a member's own booking -----------------------------------------------------------

    def signed_up(self, member, trip, start, booking, by_organiser):
        body = (self._hello(member["name"])
                + f"{self._by(by_organiser)} booked you a place on {self._trip_line(trip, start)}."
                + self._guest(booking) + "\n")
        return "signed_up", f"You have a place: {trip['title']}", body

    def waiting_list(self, member, trip, start, booking, position, by_organiser):
        body = (self._hello(member["name"])
                + f"{trip['title']} ({self.when(start)}) is full. "
                + f"{self._by(by_organiser)} put you on the waiting list, at number {position}."
                + self._guest(booking)
                + "\nWe'll email you if a place comes up.\n")
        return "waiting_list", f"On the waiting list: {trip['title']}", body

    def dropped_out(self, member, trip, start, by_organiser):
        who = "An organiser has taken you off" if by_organiser else "You have dropped out of"
        body = self._hello(member["name"]) + f"{who} {trip['title']} ({self.when(start)}).\n"
        return "dropped_out", f"Dropped out: {trip['title']}", body

    def booking_changed(self, member, trip, start, booking, by_organiser):
        guest = booking.get("guest_name")
        change = f"your guest is now {guest}" if guest else "your guest has been removed"
        who = "An organiser has updated your booking" if by_organiser else "Your booking is updated"
        body = (self._hello(member["name"])
                + f"{who} for {trip['title']} ({self.when(start)}): {change}.\n")
        return "booking_changed", f"Booking updated: {trip['title']}", body

    # --- places freeing up ----------------------------------------------------------------

    def moved_up(self, member, trip, start, booking):
        body = (self._hello(member["name"])
                + f"Good news: a place came up and you now have a place on "
                + f"{self._trip_line(trip, start)}." + self._guest(booking)
                + "\nIf you can no longer come, please drop out so someone else can go.\n")
        return "moved_up", f"You have a place: {trip['title']}", body

    def place_offer(self, member, trip, start, free):
        places = "A place has" if free == 1 else f"{free} places have"
        body = (self._hello(member["name"])
                + f"{places} come free on {self._trip_line(trip, start)}.\n\n"
                + "Because the trip is close, places now go to whoever on the waiting list "
                + "accepts first. If you'd like it, accept now.\n")
        return "place_offer", f"Place free - first to accept: {trip['title']}", body

    def place_confirmed(self, member, trip, start, booking, by_organiser):
        who = "An organiser has accepted" if by_organiser else "You accepted"
        body = (self._hello(member["name"])
                + f"{who} the free place. You now have a place on "
                + f"{self._trip_line(trip, start)}." + self._guest(booking) + "\n")
        return "place_confirmed", f"You have a place: {trip['title']}", body

    # --- timed mail --------------------------------------------------------------------------

    def reminder(self, member, trip, start, booking):
        body = (self._hello(member["name"])
                + f"A reminder that you have a place on {self._trip_line(trip, start)}."
                + self._guest(booking)
                + (f"\n\n{trip['description']}" if trip.get("description") else "")
                + "\n\nIf you can no longer come, please drop out so someone waiting can go.\n")
        return "reminder", f"Reminder: {trip['title']} on {self.when(start)}", body

    def empty_place_alert(self, trip, start, free, waiting_count):
        places = "1 place is" if free == 1 else f"{free} places are"
        waiting = (f"{waiting_count} people are on the waiting list but nobody has accepted yet."
                   if waiting_count else "Nobody is on the waiting list.")
        body = (f"{places} still empty on {self._trip_line(trip, start)}.\n\n{waiting}\n")
        return "empty_place_alert", f"Empty place: {trip['title']}", body

    # --- organiser changes -------------------------------------------------------------------

    def trip_changed(self, member, trip, start, changes):
        body = (self._hello(member["name"])
                + "There has been a change to a trip you're on:\n\n"
                + "".join(f"- {change}\n" for change in changes)
                + f"\nThe trip is now: {self._trip_line(trip, start)}.\n")
        return "trip_changed", f"Trip changed: {trip['title']}", body

    def trip_cancelled(self, member, trip, start):
        body = (self._hello(member["name"])
                + f"Sorry, {trip['title']} ({self.when(start)}) has been cancelled.\n")
        return "trip_cancelled", f"Cancelled: {trip['title']}", body
