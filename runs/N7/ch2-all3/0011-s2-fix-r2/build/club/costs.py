"""Trip costs: what was spent, who shares it, and who pays whom.

- A cost is shared by the people who went. A member's guest is one more head, placed right after
  the member, and the member pays the guest's share.
- Someone who dropped out in the late window still shares the costs (`late_dropout_pays`), keeping
  their place in the sign-up order. Someone who dropped out earlier, or never had a place, does not.
- The odd pennies of a split go one each to the first heads in sign-up order (the splitter in money.py).
- Settling is the organiser's act, once the trip has started. It freezes the costs until reopened.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from . import checks
from . import notices as tell
from .clock import write_time
from .money import MoneyRules, pence_text, read_amount
from .notices import Notice
from .records import ClubRecord, Cost, Member, Trip
from .refusals import Refusal, bad_request
from .settings import ClubSettings


@dataclass
class Settlement:
    total_pence: int
    shares: list[dict] = field(default_factory=list)
    payments: list[dict] = field(default_factory=list)


def sharing_heads(trip: Trip, settings: ClubSettings) -> list[int]:
    """Who the costs are shared between, one entry per head, in sign-up order."""
    entries: list[tuple[int, int, int]] = []  # (sign-up order, 0 for the member / 1 for their guest, member id)
    going = set()
    for booking in trip.going:
        going.add(booking.member_id)
        entries.append((booking.order, 0, booking.member_id))
        if booking.guest_name:
            entries.append((booking.order, 1, booking.member_id))
    if settings.late_dropout_pays:
        for member_id, leaver in trip.late_leavers.items():
            if member_id in going:
                continue
            entries.append((leaver.order, 0, member_id))
            if leaver.guest:
                entries.append((leaver.order, 1, member_id))
    return [member_id for _, _, member_id in sorted(entries)]


def paying_on_trip(trip: Trip, member_id: int, settings: ClubSettings) -> bool:
    """A member who went, or who dropped out late and still pays (B2, B6)."""
    if trip.is_going(member_id):
        return True
    return settings.late_dropout_pays and member_id in trip.late_leavers


def work_out(trip: Trip, settings: ClubSettings, money: MoneyRules) -> Settlement:
    heads = sharing_heads(trip, settings)
    owes: dict[int, int] = {}
    paid: dict[int, int] = {}
    total = 0
    for cost in trip.costs:
        total += cost.amount_pence
        paid[cost.paid_by] = paid.get(cost.paid_by, 0) + cost.amount_pence
        if not heads:
            continue  # nobody went to share it: it stays with whoever paid
        shares = money.split(cost.amount_pence, heads)
        if len(shares) != len(heads) or sum(shares) != cost.amount_pence:
            raise RuntimeError("The cost splitter did not share the cost exactly.")
        for member_id, pence in zip(heads, shares):
            owes[member_id] = owes.get(member_id, 0) + pence
    members = sorted(member_id for member_id in set(owes) | set(paid) if owes.get(member_id) or paid.get(member_id))
    shares = [{"member_id": member_id, "owes_pence": owes.get(member_id, 0),
               "paid_pence": paid.get(member_id, 0),
               "balance_pence": paid.get(member_id, 0) - owes.get(member_id, 0)}
              for member_id in members]
    payments = money.plan([{"member_id": share["member_id"], "balance_pence": share["balance_pence"]}
                           for share in shares])
    return Settlement(total, shares, payments)


def _name(record: ClubRecord, member_id: int, viewer: Member) -> str:
    member = record.member(member_id)
    if member is None:
        return "Former member"
    return member.name if viewer.organiser else member.short_name


def cost_figures(cost: Cost) -> dict:
    return {"description": cost.description, "amount_pence": cost.amount_pence, "paid_by": cost.paid_by}


def record_history(trip: Trip, action: str, by: Member, now: datetime, before: dict | None,
                   after: dict | None, cost_id: int) -> None:
    """Every add, change and delete, kept for organisers (B10)."""
    trip.cost_history.append({"action": action, "by": by.email, "at": write_time(now), "cost_id": cost_id,
                              "before": before, "after": after})


def refuse_if_settled(trip: Trip) -> None:
    if trip.settled:
        raise Refusal(409, "The costs for this trip are settled, so they cannot be changed. "
                           "An organiser can reopen them.", "costs_settled")


def costs_view(trip: Trip, record: ClubRecord, viewer: Member) -> dict:
    return {
        "total_pence": sum(cost.amount_pence for cost in trip.costs),
        "settled": trip.settled,
        "costs": [{"id": cost.id, "description": cost.description, "amount_pence": cost.amount_pence,
                   "paid_by": cost.paid_by, "paid_by_name": _name(record, cost.paid_by, viewer)}
                  for cost in trip.costs],
    }


def settlement_view(trip: Trip, record: ClubRecord, viewer: Member, settlement: Settlement) -> dict:
    """An organiser sees everyone. A member sees their own share and the payments they are part of."""
    shares = settlement.shares
    payments = settlement.payments
    if not viewer.organiser:
        shares = [share for share in shares if share["member_id"] == viewer.id]
        payments = [item for item in payments if viewer.id in (item["from"], item["to"])]
    return {
        "total_pence": settlement.total_pence,
        "settled": trip.settled,
        "shares": [{"member_id": share["member_id"], "name": _name(record, share["member_id"], viewer),
                    "owes_pence": share["owes_pence"], "paid_pence": share["paid_pence"],
                    "balance_pence": share["balance_pence"]} for share in shares],
        "payments": [{"from": item["from"], "to": item["to"],
                      "from_name": _name(record, item["from"], viewer),
                      "to_name": _name(record, item["to"], viewer),
                      "amount_pence": item["amount_pence"]} for item in payments],
    }


def owe_notices(trip: Trip, record: ClubRecord, settings: ClubSettings, settlement: Settlement,
                notices: list[Notice]) -> None:
    """One mail to each person who owes, naming who to pay and how much (in full names)."""
    by_payer: dict[int, list[dict]] = {}
    for item in settlement.payments:
        by_payer.setdefault(item["from"], []).append(item)
    for payer in sorted(by_payer):
        items = by_payer[payer]
        total = sum(item["amount_pence"] for item in items)
        payees = " and ".join(f"{_full(record, item['to'])} ({pence_text(item['amount_pence'], settings.currency_symbol)})"
                              if len(items) > 1 else _full(record, item["to"]) for item in items)
        notices.append(Notice(tell.OWES, payer, trip.id,
                              {"amount": pence_text(total, settings.currency_symbol), "payee": payees}))


def _full(record: ClubRecord, member_id: int) -> str:
    member = record.member(member_id)
    return member.name if member else "Former member"


def read_cost(body: dict, record: ClubRecord, asker: Member, existing: Cost | None) -> dict:
    """The fields of a cost sent in a request. A new cost needs all of them; a change needs any.

    Leaving out `paid_by` means the asker paid it. A member may name only themselves (B5).
    """
    values: dict = {}
    if existing is None or "description" in body:
        description = checks.text(body, "description", "description", required=existing is None) or ""
        if not description:
            raise bad_request("Please describe what the cost was for.", "description_required")
        values["description"] = description
    if existing is None or "amount" in body:
        if "amount" not in body:
            raise bad_request("Please give the amount.", "amount_required")
        values["amount_pence"] = read_amount(body["amount"])
    if existing is None or "paid_by" in body:
        paid_by = body.get("paid_by")
        if paid_by is None:
            paid_by = asker.id if existing is None else existing.paid_by
        if isinstance(paid_by, bool) or not isinstance(paid_by, int):
            raise bad_request("The person who paid must be given by member number.", "paid_by_bad")
        member = record.member(paid_by)
        if member is None or not member.active:
            raise bad_request("The person who paid must be a member of the club.", "paid_by_not_member")
        if not asker.organiser and paid_by != asker.id:
            raise Refusal(403, "You can only record a cost you paid yourself.", "not_your_payment")
        values["paid_by"] = paid_by
    return values
