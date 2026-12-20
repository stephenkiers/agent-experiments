"""Chasing late payments: once a member's date to pay by is over, on the calendar where they are,
with a payment not marked as made, the member and the trip's contacts are each told, once per
settlement.
"""

from __future__ import annotations

from datetime import date

from . import notices as tell
from .money import show_amount
from .notices import Notice
from .places import TripPlaces
from .records import Trip
from .zones import member_zone


def watch_payments(trip: Trip, places: TripPlaces) -> None:
    ledger = places.record.ledgers.get(trip.id)
    settled = ledger.settled if ledger else None
    if settled is None or settled["pay_by"] is None:
        return
    pay_by = date.fromisoformat(settled["pay_by"])
    unpaid: dict[int, list[dict]] = {}
    for payment in settled["payments"]:
        if not payment["paid"]:
            unpaid.setdefault(payment["from"], []).append(payment)
    for member_id, payments in unpaid.items():
        if member_id in settled["late_told"]:
            continue
        member = places.record.member(member_id)
        if places.now.astimezone(member_zone(member, places.settings)).date() <= pay_by:
            continue
        settled["late_told"].append(member_id)
        symbol = places.settings.currency_symbol
        details = {
            "pay_by": f"{pay_by.day} {pay_by:%B %Y}",
            "debts": "\n".join(f"{show_amount(p['amount_pence'], symbol)} to {p['to_name']}" for p in payments),
        }
        places.notices.append(Notice(tell.PAY_LATE, member_id, trip.id, dict(details)))
        places.notices.append(Notice(tell.PAY_LATE_CONTACTS, None, trip.id,
                                     {**details, "person": payments[0]["from_name"]}))
