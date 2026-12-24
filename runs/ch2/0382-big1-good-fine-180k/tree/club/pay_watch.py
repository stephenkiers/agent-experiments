"""Payments not made by the date to pay by: the person who owes and the trip's contacts are told,
once each per settlement. Reopening the costs throws the settlement, and these marks, away.
"""

from __future__ import annotations

from datetime import date

from . import notices as tell
from .membership import member_zone
from .money import show_amount
from .notices import Notice
from .places import TripPlaces
from .records import Trip


def watch_payments(trip: Trip, places: TripPlaces) -> None:
    ledger = places.record.ledgers.get(trip.id)
    if ledger is None or ledger.settled is None or not ledger.settled.get("pay_by"):
        return
    settled = ledger.settled
    pay_by = date.fromisoformat(settled["pay_by"])
    unpaid: dict[int, list[dict]] = {}
    for payment in settled["payments"]:
        if not payment.get("paid"):
            unpaid.setdefault(payment["from"], []).append(payment)
    for member_id, payments in unpaid.items():
        if member_id in settled.get("late_told", []):
            continue
        # the date is over when it has ended on the member's own calendar (else the club's)
        zone = member_zone(places.record.member(member_id), places.settings.zone)
        if places.now.astimezone(zone).date() <= pay_by:
            continue
        settled["late_told"] = settled.get("late_told", []) + [member_id]
        symbol = places.settings.currency_symbol
        details = {"person": payments[0]["from_name"], "pay_by": f"{pay_by.day} {pay_by:%B %Y}",
                   "debts": "\n".join(f"{show_amount(p['amount_pence'], symbol)} to {p['to_name']}"
                                      for p in payments)}
        places.notices.append(Notice(tell.PAY_LATE, member_id, trip.id, details))
        places.notices.append(Notice(tell.PAY_LATE_CONTACTS, None, trip.id, dict(details)))
