"""Chasing late deposits: once a trip's `deposit_by` day is over for a member who is going and whose
recorded deposit is short, they are told, and so are the trip's contacts. Each member is written
about once per `deposit_by` (`Trip.deposit_told`); setting another date starts afresh.

The day is over when the next day begins where the member is (their time zone, else the club's).
Only trips still open (not cancelled, not started) are watched, so a trip restored after the day
sends what it has not yet sent at that point.
"""

from __future__ import annotations

from datetime import date

from . import notices as tell
from .budget import date_text
from .clock import member_zone
from .money import show_amount
from .notices import Notice
from .places import TripPlaces
from .records import Member, Trip


def deposit_missing(places_record, trip: Trip, member_id: int) -> int:
    """Pence still missing from this member's deposit: 0 unless they are going on a trip with a deposit."""
    booking = next((b for b in trip.going if b.member_id == member_id), None)
    if booking is None or trip.deposit_pence is None:
        return 0
    ledger = places_record.ledgers.get(trip.id)
    deposit = ledger.deposits.get(member_id) if ledger is not None else None
    paid = deposit["amount_pence"] if deposit else 0
    return max(0, trip.deposit_pence * booking.seats - paid)


def deposit_day_over(trip: Trip, member: Member | None, places: TripPlaces) -> bool:
    if trip.deposit_by is None:
        return False
    zone = member_zone(member.timezone if member else None, places.settings.zone)
    return places.now.astimezone(zone).date() > date.fromisoformat(trip.deposit_by)


def is_late(places: TripPlaces, trip: Trip, member_id: int) -> bool:
    member = places.record.member(member_id)
    return deposit_day_over(trip, member, places) and deposit_missing(places.record, trip, member_id) > 0


def watch_deposits(trip: Trip, places: TripPlaces) -> None:
    if trip.deposit_by is None or trip.deposit_pence is None:
        return
    symbol = places.settings.currency_symbol
    for booking in list(trip.going):
        member_id = booking.member_id
        if member_id in trip.deposit_told or not is_late(places, trip, member_id):
            continue
        trip.deposit_told.append(member_id)
        details = {"deposit_by_text": _day_text(trip.deposit_by),
                   "amount": show_amount(deposit_missing(places.record, trip, member_id), symbol)}
        places.notices.append(Notice(tell.DEPOSIT_LATE, member_id, trip.id, dict(details)))
        places.notices.append(Notice(tell.DEPOSIT_LATE_CONTACTS, None, trip.id,
                                     {**details, "person_id": member_id}, to_contacts=True))


def _day_text(text: str) -> str:
    return date_text(date.fromisoformat(text))
