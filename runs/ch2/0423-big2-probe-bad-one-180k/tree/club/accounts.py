"""The year's accounts for the treasurer, and what a member still has to pay or be paid."""

from __future__ import annotations

from . import budget, parts
from .clock import trip_date
from .history import _year


def routes(office):
    return [
        ("GET", r"/accounts", lambda caller, body, query: year_of(office, caller, query)),
        ("GET", r"/me/accounts", lambda caller, body, query: mine(office, caller)),
    ]


def _open_payments(sheet) -> list[dict]:
    """The payments of settled accounts not yet marked paid (none when the accounts are not settled)."""
    if sheet is None or sheet.settled is None:
        return []
    return [line for line in sheet.settled["payments"] if not line.get("paid", False)]


def year_of(office, caller, query) -> dict:
    with office._work() as book:
        office._organiser(book, caller)
        zone = office.settings.zone
        wanted = _year(query) or str(book.now.astimezone(zone).year)
        rows, total, by_category, unpaid, fund_total = [], 0, {}, 0, 0
        owing: dict[int, list[int]] = {}
        trips = sorted(office.record.trips.values(), key=lambda one: (one.starts_at, one.id))
        for trip in trips:
            sheet = office.record.ledgers.get(trip.id)
            day = trip_date(trip, None, zone).isoformat()
            if sheet is None or not sheet.costs or not day.startswith(wanted):
                continue
            here, categories, fund = 0, {}, 0
            for cost in sheet.costs:
                if cost.fund_percent is not None:
                    fund += cost.amount_pence
                key = cost.category or "uncategorised"
                categories[key] = categories.get(key, 0) + cost.amount_pence
                here += cost.amount_pence
            people = trip.people_going()
            settled = sheet.settled is not None
            open_lines = _open_payments(sheet)
            left = sum(parts.left_of(line) for line in open_lines) if settled else None
            rows.append({"id": trip.id, "title": trip.title, "date": day, "cancelled": trip.cancelled,
                         "total_pence": here, "fund_pence": fund, "category_totals_pence": categories, "people": people,
                         "per_person_pence": (here * 2 + people) // (2 * people) if people else None,
                         "settled": settled, "unpaid_pence": left,
                         "over_pence": budget.over_by(trip, sheet)})
            total += here
            fund_total += fund
            unpaid += left or 0
            for key, amount in categories.items():
                by_category[key] = by_category.get(key, 0) + amount
            for line in open_lines:
                owing.setdefault(line["from"], [0, 0])[0] += parts.left_of(line)
                owing.setdefault(line["to"], [0, 0])[1] += parts.left_of(line)
        members = []
        for member_id in sorted(owing):
            pay, get = owing[member_id]
            person = office.record.member(member_id)
            members.append({"member_id": member_id, "name": person.name if person else "Former member",
                            "to_pay_pence": pay, "to_get_pence": get})
        return {"year": int(wanted), "trips": rows, "total_pence": total, "fund_pence": fund_total,
                "category_totals_pence": by_category,
                "unpaid_pence": unpaid, "members": members}


def mine(office, caller) -> dict:
    with office._work() as book:
        viewer = office._who(book, caller)
        pays, gets = [], []
        for trip in sorted(office.record.trips.values(), key=lambda one: (one.starts_at, one.id)):
            sheet = office.record.ledgers.get(trip.id)
            for line in _open_payments(sheet):
                if viewer.id not in (line["from"], line["to"]):
                    continue
                other = line["to"] if line["from"] == viewer.id else line["from"]
                person = office.record.member(other)
                name = person.shown_to(viewer) if person else "Former member"
                row = {"trip_id": trip.id, "title": trip.title, "amount_pence": parts.left_of(line),
                       "pay_by": sheet.settled.get("pay_by")}
                if line["from"] == viewer.id:
                    pays.append({**row, "to_name": name})
                else:
                    gets.append({**row, "from_name": name})
        return {"pays": pays, "gets": gets}
