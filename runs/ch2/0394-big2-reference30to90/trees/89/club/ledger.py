"""What the club keeps about a trip's money: the costs, the record of changes to them, who dropped
out late, and whether the accounts are settled. Plain data; the rules are in budget.py.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from datetime import date

CATEGORIES = ("travel", "food", "beds", "other")   # what a cost may be spent on


def _copied(split: list[dict] | None) -> list[dict] | None:
    if split is None:
        return None
    return [{"member_id": int(part["member_id"]), "percent": int(part["percent"])} for part in split]


def _listed(shared_by: list[int] | None) -> list[int] | None:
    return None if shared_by is None else [int(member_id) for member_id in shared_by]


@dataclass
class Cost:
    id: int
    description: str
    amount_pence: int
    paid_by: int
    entered_by: int
    at: str
    # Set together for a cost paid in another currency, all None for an ordinary one.
    foreign_amount: str | None = None    # two figures after the point
    currency: str | None = None
    rate: str | None = None
    category: str | None = None          # one of CATEGORIES
    split: list[dict] | None = None      # [{"member_id", "percent"}]; None: shared the usual way
    bed_charge: bool = False             # made by charging for beds; the next charge replaces it
    shared_by: list[int] | None = None   # members who share it equally by head; None: the usual way
    fund_percent: int | float | None = None  # the club fund: the percent it was worked out with

    def to_dict(self) -> dict:
        data = {"id": self.id, "description": self.description, "amount_pence": self.amount_pence,
                "paid_by": self.paid_by, "entered_by": self.entered_by, "at": self.at,
                "foreign_amount": self.foreign_amount, "currency": self.currency, "rate": self.rate,
                "category": self.category, "split": _copied(self.split),
                "shared_by": _listed(self.shared_by)}
        if self.bed_charge:
            data["bed_charge"] = True
        if self.fund_percent is not None:
            data["fund_percent"] = self.fund_percent
        return data

    @classmethod
    def from_dict(cls, data: dict) -> Cost:
        return cls(int(data["id"]), str(data["description"]), int(data["amount_pence"]),
                   int(data["paid_by"]), int(data["entered_by"]), str(data["at"]),
                   data.get("foreign_amount"), data.get("currency"), data.get("rate"),
                   data.get("category"), _copied(data.get("split")),
                   bool(data.get("bed_charge", False)), _listed(data.get("shared_by")),
                   data.get("fund_percent"))


@dataclass
class Ledger:
    """One trip's accounts. `settled` holds the frozen figures once an organiser has settled."""

    costs: list[Cost] = field(default_factory=list)
    log: list[dict] = field(default_factory=list)
    late_drops: list[dict] = field(default_factory=list)   # {"member_id", "heads"}, oldest first
    next_cost_id: int = 1
    settled: dict | None = None
    deposits: dict[int, dict] = field(default_factory=dict)  # member id -> {"amount_pence", "held_by"}

    def cost(self, cost_id: int) -> Cost | None:
        return next((cost for cost in self.costs if cost.id == cost_id), None)

    def to_dict(self) -> dict:
        return {"costs": [cost.to_dict() for cost in self.costs], "log": list(self.log),
                "late_drops": [dict(drop) for drop in self.late_drops],
                "next_cost_id": self.next_cost_id, "settled": deepcopy(self.settled),
                "deposits": {str(member_id): dict(item) for member_id, item in self.deposits.items()}}

    @classmethod
    def from_dict(cls, data: dict) -> Ledger:
        return cls([Cost.from_dict(item) for item in data.get("costs", [])], list(data.get("log", [])),
                   [dict(item) for item in data.get("late_drops", [])],
                   int(data.get("next_cost_id", 1)), _settled(data.get("settled")),
                   {int(member_id): {"amount_pence": int(item["amount_pence"]), "held_by": int(item["held_by"])}
                    for member_id, item in (data.get("deposits") or {}).items()})


def _settled(data: dict | None) -> dict | None:
    """Figures frozen before there were pay-by dates have none, and nothing marked paid."""
    if data is None:
        return None
    settled = deepcopy(data)
    if settled.setdefault("pay_by", None) is not None:
        date.fromisoformat(settled["pay_by"])
    for payment in settled["payments"]:
        payment.setdefault("paid", False)
        payment.setdefault("parts", [])
    return settled
