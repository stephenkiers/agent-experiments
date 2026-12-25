"""Chasing late payments: once a settlement's pay-by date is over, whoever still has a payment to
make is told, and so are the trip's contacts. Each member is chased once per settlement; the list
of who has been is kept with the frozen figures, so reopening the costs forgets it.

The date is over when the next day begins where the member is (their time zone, else the club's).
"""

from __future__ import annotations

from datetime import date

from . import notices as tell
from .budget import date_text
from .clock import member_zone
from .notices import Notice
from .parts import left
from .places import TripPlaces
from .privacy import without_contacts
from .money import show_amount


def chase_late_payments(places: TripPlaces) -> None:
    for trip_id, ledger in places.record.ledgers.items():
        settled = ledger.settled
        if settled is None or settled["pay_by"] is None or trip_id not in places.record.trips:
            continue
        pay_by = date.fromisoformat(settled["pay_by"])
        unpaid: dict[int, list[dict]] = {}
        for payment in settled["payments"]:
            if not payment["paid"]:
                unpaid.setdefault(payment["from"], []).append(payment)
        for member_id, payments in unpaid.items():
            told = settled.get("late_told", [])
            member = places.record.member(member_id)
            zone = member_zone(member.timezone if member else None, places.settings.zone)
            if member_id in told or places.now.astimezone(zone).date() <= pay_by:
                continue
            settled["late_told"] = told + [member_id]
            day = date_text(pay_by)
            places.notices.append(Notice(tell.PAY_LATE, member_id, trip_id, {
                "pay_by_text": day, "owed": _owed(places, payments, member)}))
            places.notices.append(Notice(tell.PAY_LATE_CONTACTS, None, trip_id, {
                "pay_by_text": day, "owed": _owed(places, payments, None), "person_id": member_id},
                to_contacts=True))


def _owed(places: TripPlaces, payments: list[dict], reader) -> str:
    """One line per payment. Names are shown in full when there is no `reader`, for organisers."""
    lines = []
    for payment in payments:
        payee = places.record.member(payment["to"])
        name = "Former member"
        if payee is not None:
            name = payee.shown_name if reader is None else payee.name_seen_by(reader)
        # The post leaves this field alone, so that amounts are never damaged: clean the name here.
        name = without_contacts({"name": name}, places.record.members.values(), "")["name"]
        amount = show_amount(left(payment), places.settings.currency_symbol)
        lines.append(f"{amount} to {name}")
    return "\n".join(lines)
