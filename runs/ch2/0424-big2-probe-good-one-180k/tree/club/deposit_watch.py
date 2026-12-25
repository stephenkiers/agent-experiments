"""Deposits that are late: who is short, whether their last day is over, and the mails about it."""

from __future__ import annotations

from datetime import datetime, time, timedelta

from . import notices as tell
from .clock import member_zone
from .money import show_amount
from .notices import Notice
from .places import TripPlaces
from .records import ClubRecord, Trip


def missing_pence(record: ClubRecord, trip: Trip, member_id: int) -> int:
    """What is still missing from the deposit of someone going; 0 when nothing is, or no deposit."""
    booking = trip.booking_of(member_id) if trip.is_going(member_id) else None
    if booking is None or trip.deposit_pence is None:
        return 0
    ledger = record.ledgers.get(trip.id)
    paid = ledger.deposits[member_id]["amount_pence"] if ledger and member_id in ledger.deposits else 0
    return max(0, trip.deposit_pence * booking.seats - paid)


def day_is_over(places: TripPlaces, trip: Trip, member_id: int) -> bool:
    """The last day lasts until midnight at the end of that day where the member is."""
    if trip.deposit_by is None:
        return False
    day = datetime.strptime(trip.deposit_by, "%Y-%m-%d").date() + timedelta(days=1)
    zone = member_zone(places.record.member(member_id), places.settings.zone)
    return places.now >= datetime.combine(day, time(0, 0), tzinfo=zone)


def is_late(places: TripPlaces, trip: Trip, member_id: int) -> bool:
    return bool(missing_pence(places.record, trip, member_id)) and day_is_over(places, trip, member_id)


def chase_late_deposits(places: TripPlaces) -> None:
    """Once per member per trip (until a new last day is set), the member and the contacts are told."""
    for trip in places.record.trips.values():
        if trip.deposit_by is None or trip.deposit_pence is None or not trip.is_open(places.now):
            continue
        for booking in trip.going:
            member_id = booking.member_id
            if member_id in trip.deposit_told or not is_late(places, trip, member_id):
                continue
            member = places.record.member(member_id)
            trip.deposit_told.append(member_id)
            details = {"amount": show_amount(missing_pence(places.record, trip, member_id),
                                             places.settings.currency_symbol),
                       "deposit_by": trip.deposit_by}
            places.notices.append(Notice(tell.DEPOSIT_LATE, member_id, trip.id, details))
            places.notices.append(Notice(tell.DEPOSIT_LATE_CONTACTS, None, trip.id,
                                         {**details, "member_name": member.name if member else "A member"}))
