"""The wording of every email. Times are shown in the club's time zone."""

from walking.config import Config
from walking.domain import Booking, BookingStatus, MailKind, Member, Trip
from walking.store import Mail

_LOGIN_LINK = "https://club.example/login?token="


def _when(trip: Trip, config: Config) -> str:
    return trip.starts_at.astimezone(config.timezone).strftime("%A %d %B %Y at %H:%M")


def _with_guest(booking: Booking) -> str:
    return "" if booking.guest_name is None else f" with your guest {booking.guest_name}"


def login(member: Member, token: str) -> Mail:
    """The login link. Cannot fail."""
    body = f"Use this link to log in. It works for 7 days.\n\n{_LOGIN_LINK}{token}\n"
    return Mail(member.email, "Your login link", body, MailKind.LOGIN)


def booked(member: Member, trip: Trip, booking: Booking, config: Config) -> Mail:
    """Confirms where a booking now stands. Cannot fail."""
    if booking.status is BookingStatus.GOING:
        subject, state = f"You have a place: {trip.title}", "You have a place"
    else:
        subject, state = f"You are on the waiting list: {trip.title}", "You are on the waiting list"
    body = f"{state}{_with_guest(booking)} for {trip.title}, {_when(trip, config)}.\n"
    return Mail(member.email, subject, body, MailKind.BOOKING)


def dropped_out(member: Member, trip: Trip, config: Config) -> Mail:
    """Confirms a drop-out. Cannot fail."""
    body = f"You are no longer booked on {trip.title}, {_when(trip, config)}.\n"
    return Mail(member.email, f"You have dropped out: {trip.title}", body, MailKind.BOOKING)


def offer(member: Member, trip: Trip, booking: Booking, config: Config) -> Mail:
    """Tells a waiting member that a place can be accepted. Cannot fail."""
    body = (
        f"A place has come up on {trip.title}, {_when(trip, config)}.\n"
        f"The first on the waiting list to accept gets it. Open the trip and accept to take "
        f"your place{_with_guest(booking)}.\n"
    )
    return Mail(member.email, f"A place is free: {trip.title}", body, MailKind.OFFER)


def reminder(member: Member, trip: Trip, booking: Booking, config: Config) -> Mail:
    """The reminder before a trip. Cannot fail."""
    body = f"Reminder: you are going{_with_guest(booking)} on {trip.title}, "
    body += f"{_when(trip, config)}.\n"
    return Mail(member.email, f"Reminder: {trip.title}", body, MailKind.REMINDER)


def trip_changed(member: Member, before: Trip, after: Trip, config: Config) -> Mail:
    """Tells a booked member about a new title or start time. Cannot fail."""
    body = (
        f"A trip you are booked on has changed.\n\n"
        f"Was: {before.title}, {_when(before, config)}\n"
        f"Now: {after.title}, {_when(after, config)}\n"
    )
    return Mail(member.email, f"Trip changed: {after.title}", body, MailKind.TRIP_CHANGE)


def cancelled(member: Member, trip: Trip, config: Config) -> Mail:
    """Tells a booked member the trip is off. Cannot fail."""
    body = f"{trip.title}, {_when(trip, config)}, has been cancelled.\n"
    return Mail(member.email, f"Cancelled: {trip.title}", body, MailKind.CANCELLATION)


def empty_place(recipient: str, trip: Trip, taken: int, config: Config) -> Mail:
    """Tells a contact that a trip close to its start is not full. Cannot fail."""
    body = (
        f"{trip.title}, {_when(trip, config)}, has {trip.places - taken} empty "
        f"of {trip.places} places.\n"
    )
    return Mail(recipient, f"Empty place: {trip.title}", body, MailKind.EMPTY_PLACE)
