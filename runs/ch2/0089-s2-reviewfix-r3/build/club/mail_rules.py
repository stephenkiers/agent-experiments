"""What becomes of queued mail: whether it is still worth sending, and for how long."""
from datetime import datetime, timedelta
from enum import Enum
from typing import Optional

from .bookings import free_places
from .limits import MAIL_RETRY_MINUTES
from .models import BookingStatus, Mail, MailKind, Trip
from .unit import Unit


class Obsolete(Enum):
    SUPERSEDED = "superseded"  # no longer true or wanted
    TOO_LATE = "too late"      # should have arrived, and now cannot usefully


def why_obsolete(unit: Unit, mail: Mail) -> Optional[Obsolete]:
    """Checked just before sending, as mail being retried can go out of date."""
    if mail.member_id is not None and unit.repo.active_member(mail.member_id) is None:
        return Obsolete.SUPERSEDED
    if mail.kind is MailKind.LOGIN:
        expires = mail.created_at + timedelta(days=unit.settings.login_link_days)
        return Obsolete.TOO_LATE if unit.now >= expires else None
    trip = None if mail.trip_id is None else unit.repo.trip(mail.trip_id)
    if trip is None:
        return None
    if unit.now >= trip.starts_at or (trip.cancelled and mail.kind is not MailKind.CANCELLED):
        return Obsolete.TOO_LATE
    return _overtaken(unit, mail, trip)


def _overtaken(unit: Unit, mail: Mail, trip: Trip) -> Optional[Obsolete]:
    needs_going = (MailKind.REMINDER, MailKind.PROMOTED)
    needs_waiting = (MailKind.PLACE_FREE, MailKind.PLACE_FREE_WITH_GUEST)
    if mail.kind not in needs_going + needs_waiting or mail.member_id is None:
        return None
    booking = unit.repo.booking(trip.id, mail.member_id)
    if mail.kind in needs_going:
        true = booking is not None and booking.status is BookingStatus.GOING
    else:
        true = (booking is not None and booking.status is BookingStatus.WAITING
                and free_places(unit, trip) > 0)
    return None if true else Obsolete.SUPERSEDED


def next_attempt(unit: Unit, mail: Mail) -> Optional[datetime]:
    """When to retry mail that has just failed, or None to give up.

    Trip news is retried at least until the trip starts.
    """
    wait = MAIL_RETRY_MINUTES[min(mail.attempts, len(MAIL_RETRY_MINUTES) - 1)]
    when = unit.now + timedelta(minutes=wait)
    deadline = mail.created_at + timedelta(days=unit.settings.mail_retry_days)
    trip = None if mail.trip_id is None else unit.repo.trip(mail.trip_id)
    if trip is not None:
        deadline = max(deadline, trip.starts_at)
    return None if when > deadline else when
