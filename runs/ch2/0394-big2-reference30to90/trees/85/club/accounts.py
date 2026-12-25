"""The year's accounts for the treasurer, and what one member still has to pay or be paid.

Nothing is kept: every figure is worked out from the costs and the settled payments as they stand.
"""

from __future__ import annotations

from fractions import Fraction

from .budget_watch import over_pence
from .budget import UNCATEGORISED, TripBudget
from .money import round_pence
from .parts import left
from .records import Member, Trip
from .trip_days import first_day


def _sorted(trips) -> list[Trip]:
    return sorted(trips, key=lambda trip: (trip.starts_at, trip.id))


def _unpaid(budget: TripBudget, trip: Trip) -> list[dict] | None:
    """The payments of the settled accounts not marked paid; None when not settled."""
    settled = budget._ledger(trip).settled
    if settled is None:
        return None
    return [p for p in settled["payments"] if not p.get("paid")]  # what is left of each: see parts.left


def year_accounts(budget: TripBudget, year: str) -> dict:
    zone = budget.settings.zone
    listed: list[dict] = []
    totals: dict[str, int] = {}
    owe: dict[int, int] = {}
    get: dict[int, int] = {}
    unpaid_all = 0
    for trip in _sorted(budget.record.trips.values()):
        ledger = budget._ledger(trip)
        if not ledger.costs or f"{first_day(trip, zone).year:04d}" != year:
            continue
        by_category: dict[str, int] = {}
        for cost in ledger.costs:
            name = cost.category or UNCATEGORISED
            by_category[name] = by_category.get(name, 0) + cost.amount_pence
            totals[name] = totals.get(name, 0) + cost.amount_pence
        total = sum(cost.amount_pence for cost in ledger.costs)
        fund = sum(cost.amount_pence for cost in ledger.costs if cost.fund_percent is not None)
        people = trip.people_going()
        payments = _unpaid(budget, trip)
        unpaid = None if payments is None else sum(left(p) for p in payments)
        for p in payments or []:
            owe[p["from"]] = owe.get(p["from"], 0) + left(p)
            get[p["to"]] = get.get(p["to"], 0) + left(p)
        unpaid_all += unpaid or 0
        listed.append({
            "id": trip.id, "title": trip.title, "date": first_day(trip, zone).isoformat(),
            "cancelled": trip.cancelled, "total_pence": total, "fund_pence": fund,
            "category_totals_pence": by_category,
            "people": people,
            "over_pence": over_pence(trip, ledger),
            "per_person_pence": round_pence(Fraction(total, people)) if people else None,
            "settled": payments is not None, "unpaid_pence": unpaid})
    members = [{"member_id": member_id, "name": budget._name(member_id),
                "to_pay_pence": owe.get(member_id, 0), "to_get_pence": get.get(member_id, 0)}
               for member_id in sorted(set(owe) | set(get))
               if owe.get(member_id, 0) or get.get(member_id, 0)]
    return {"year": int(year), "trips": listed, "total_pence": sum(t["total_pence"] for t in listed),
            "fund_pence": sum(t["fund_pence"] for t in listed),
            "category_totals_pence": totals, "unpaid_pence": unpaid_all, "members": members}


def my_accounts(budget: TripBudget, me: Member) -> dict:
    pays: list[dict] = []
    gets: list[dict] = []
    for trip in _sorted(budget.record.trips.values()):
        for p in _unpaid(budget, trip) or []:
            if p["from"] == me.id:
                pays.append(_line(budget, trip, p, me, "to_name", p["to"]))
            if p["to"] == me.id:
                gets.append(_line(budget, trip, p, me, "from_name", p["from"]))
    return {"pays": pays, "gets": gets}


def _line(budget: TripBudget, trip: Trip, payment: dict, me: Member, key: str, other: int) -> dict:
    return {"trip_id": trip.id, "title": trip.title, "amount_pence": left(payment),
            "pay_by": budget._ledger(trip).settled.get("pay_by"),
            key: budget._name_seen_by(other, me)}
