"""The wording of every email the club sends."""

from datetime import datetime
from zoneinfo import ZoneInfo

from club.models import Booking, BookingStatus, Email, MailKind, Member, Trip

LOGIN_LINK = "https://club.example/login?token="


def when(moment: datetime, zone: ZoneInfo) -> str:
    """A time in the club's zone, 24-hour: "Saturday 1 May 2027 at 09:00"."""
    local = moment.astimezone(zone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


class Writer:
    """Writes the emails, with times in the club's time zone."""

    def __init__(self, zone: ZoneInfo) -> None:
        self._zone = zone

    def login(self, member: Member, token: str) -> Email:
        body = f"Use this link to log in. It works for 7 days.\n\n{LOGIN_LINK}{token}\n"
        return Email(member.email, "Your login link", body, MailKind.LOGIN)

    def booking(self, trip: Trip, booking: Booking, by_organiser: bool) -> Email:
        guest = f" with your guest {booking.guest_name}" if booking.guest_name else ""
        if booking.status is BookingStatus.GOING:
            state = f"You have a place{guest}."
        else:
            state = f"You are on the waiting list{guest}."
        actor = "An organiser has updated your booking. " if by_organiser else ""
        return self._about(trip, booking.member, MailKind.BOOKING, "Your booking", actor + state)

    def dropout(self, trip: Trip, member: Member, by_organiser: bool) -> Email:
        actor = "An organiser has taken you" if by_organiser else "You have dropped out and are"
        line = f"{actor} off this trip."
        return self._about(trip, member, MailKind.DROPOUT, "You are off the trip", line)

    def promoted(self, trip: Trip, booking: Booking) -> Email:
        guest = f" and your guest {booking.guest_name}" if booking.guest_name else ""
        line = f"A place came free, so you{guest} are now going."
        return self._about(trip, booking.member, MailKind.PROMOTED, "You are going", line)

    def offer(self, trip: Trip, booking: Booking) -> Email:
        line = (
            "A place is free close to the trip. The first person on the waiting list to "
            "accept gets it. Log in and accept if you can come."
        )
        return self._about(trip, booking.member, MailKind.OFFER, "A place is free", line)

    def rescheduled(self, trip: Trip, member: Member, old_start: datetime) -> Email:
        line = f"The start has moved. It was {when(old_start, self._zone)}."
        return self._about(trip, member, MailKind.RESCHEDULED, "New start time", line)

    def cancelled(self, trip: Trip, member: Member) -> Email:
        line = "This trip has been cancelled."
        return self._about(trip, member, MailKind.CANCELLED, "Trip cancelled", line)

    def reminder(self, trip: Trip, booking: Booking) -> Email:
        guest = f" and your guest {booking.guest_name}" if booking.guest_name else ""
        line = f"A reminder that you{guest} are going. If you cannot come, please drop out."
        return self._about(trip, booking.member, MailKind.REMINDER, "Reminder", line)

    def empty_place(self, trip: Trip, to: str, free: int, waiting: int) -> Email:
        line = f"Places still empty: {free}. Bookings on the waiting list: {waiting}."
        return self._email(trip, to, MailKind.EMPTY_PLACE, "Empty place", line)

    def _about(self, trip: Trip, member: Member, kind: MailKind, heading: str, line: str) -> Email:
        return self._email(trip, member.email, kind, heading, f"Hello {member.name},\n\n{line}")

    def _email(self, trip: Trip, to: str, kind: MailKind, heading: str, text: str) -> Email:
        body = f"{text}\n\nTrip: {trip.title}\nStarts: {when(trip.starts_at, self._zone)}\n"
        return Email(to, f"{heading}: {trip.title}", body, kind)
