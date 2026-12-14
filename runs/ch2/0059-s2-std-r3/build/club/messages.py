"""The wording of every email."""

from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from club.models import Booking, BookingStatus, Mail, MailKind, Member, Trip

_LOGIN_URL = "https://club.example/login"


def when(trip: Trip, zone: ZoneInfo) -> str:
    """The start in club time, e.g. ``Saturday 1 May 2027 at 09:00``."""
    local = trip.starts_at.astimezone(zone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


def _mail(member: Member, subject: str, text: str, kind: MailKind) -> Mail:
    return Mail(member.email, subject, f"Hello {member.name},\n\n{text}\n", kind)


def login_link(member: Member, token: str) -> Mail:
    link = f"{_LOGIN_URL}?{urlencode({'token': token})}"
    text = f"Use this link to log in. It works for seven days.\n\n{link}"
    return _mail(member, "Your login link", text, MailKind.LOGIN)


def booking_state(member: Member, booking: Booking, trip: Trip, zone: ZoneInfo) -> Mail:
    """Tells a member where they stand after signing up or changing their guest."""
    guest = f" with your guest {booking.guest_name}" if booking.guest_name else ""
    if booking.status is BookingStatus.GOING:
        subject = f"You're going: {trip.title}"
        text = f"You have a place{guest} on {trip.title}, {when(trip, zone)}."
    else:
        subject = f"Waiting list: {trip.title}"
        text = f"You are on the waiting list{guest} for {trip.title}, {when(trip, zone)}."
    return _mail(member, subject, text, MailKind.BOOKING)


def moved_up(member: Member, booking: Booking, trip: Trip, zone: ZoneInfo) -> Mail:
    guest = f" and your guest {booking.guest_name}" if booking.guest_name else ""
    text = (
        f"A place has come free, so you{guest} are now going on {trip.title}, "
        f"{when(trip, zone)}. If you can't come, please drop out."
    )
    return _mail(member, f"You're in: {trip.title}", text, MailKind.BOOKING)


def dropped_out(member: Member, trip: Trip, zone: ZoneInfo) -> Mail:
    text = f"You are no longer signed up for {trip.title}, {when(trip, zone)}."
    return _mail(member, f"You've dropped out: {trip.title}", text, MailKind.BOOKING)


def place_offered(member: Member, trip: Trip, zone: ZoneInfo) -> Mail:
    text = (
        f"A place is free on {trip.title}, {when(trip, zone)}. It goes to the first person "
        "waiting who accepts it. Log in and accept if you can come."
    )
    return _mail(member, f"Place free: {trip.title}", text, MailKind.OFFER)


def reminder(member: Member, trip: Trip, zone: ZoneInfo) -> Mail:
    text = f"A reminder that you are going on {trip.title}, {when(trip, zone)}."
    return _mail(member, f"Reminder: {trip.title}", text, MailKind.REMINDER)


def trip_changed(member: Member, before: Trip, after: Trip, zone: ZoneInfo) -> Mail:
    text = (
        f"A trip you are signed up for has changed.\n\n"
        f"Was: {before.title}, {when(before, zone)}\n"
        f"Now: {after.title}, {when(after, zone)}"
    )
    return _mail(member, f"Changed: {after.title}", text, MailKind.TRIP_CHANGE)


def trip_cancelled(member: Member, trip: Trip, zone: ZoneInfo) -> Mail:
    text = f"{trip.title}, {when(trip, zone)}, has been cancelled."
    return _mail(member, f"Cancelled: {trip.title}", text, MailKind.TRIP_CHANGE)


def empty_place(to: str, trip: Trip, empty: int, waiting: int, zone: ZoneInfo) -> Mail:
    body = (
        f"{trip.title}, {when(trip, zone)}, still has empty places: {empty}.\n"
        f"Bookings on the waiting list: {waiting}.\n"
    )
    return Mail(to, f"Empty places: {trip.title}", body, MailKind.EMPTY_PLACE)


def membership_ended(member: Member) -> Mail:
    text = (
        "Your club membership has been switched off and any places you held on "
        "future trips have been freed."
    )
    return _mail(member, "Your club membership", text, MailKind.MEMBERSHIP)
