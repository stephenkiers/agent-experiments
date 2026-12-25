"""What the club keeps about a trip's money: the costs, the record of changes to them, who dropped
out late, and whether the accounts are settled. Plain data; the rules are in budget.py.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .money import show_minor


@dataclass
class Cost:
    id: int
    description: str
    amount_pence: int
    paid_by: int
    entered_by: int
    at: str
    foreign_amount_pence: int | None = None    # hundredths of the foreign currency
    currency: str | None = None
    rate: str | None = None
    category: str | None = None
    split: list | None = None    # [{"member_id", "percent"}], or None for the usual sharing
    shared_by: list | None = None   # member ids who share it equally by head, or None
    fund_percent: float | None = None   # set on the club fund's cost, the percent it was worked out with

    def to_dict(self) -> dict:
        return {"id": self.id, "description": self.description, "amount_pence": self.amount_pence,
                "paid_by": self.paid_by, "entered_by": self.entered_by, "at": self.at,
                "foreign_amount": show_minor(self.foreign_amount_pence) if self.foreign_amount_pence is not None else None,
                "foreign_amount_pence": self.foreign_amount_pence,
                "currency": self.currency, "rate": self.rate, "category": self.category,
                "split": [dict(part) for part in self.split] if self.split is not None else None,
                "shared_by": list(self.shared_by) if self.shared_by is not None else None,
                "fund_percent": self.fund_percent}

    @classmethod
    def from_dict(cls, data: dict) -> Cost:
        return cls(int(data["id"]), str(data["description"]), int(data["amount_pence"]),
                   int(data["paid_by"]), int(data["entered_by"]), str(data["at"]),
                   data.get("foreign_amount_pence"), data.get("currency"), data.get("rate"),
                   data.get("category"),
                   [{"member_id": int(p["member_id"]), "percent": int(p["percent"])} for p in data["split"]]
                   if data.get("split") is not None else None,
                   [int(m) for m in data["shared_by"]] if data.get("shared_by") is not None else None,
                   data.get("fund_percent"))


@dataclass
class Ledger:
    """One trip's accounts. `settled` holds the frozen figures once an organiser has settled."""

    costs: list[Cost] = field(default_factory=list)
    log: list[dict] = field(default_factory=list)
    late_drops: list[dict] = field(default_factory=list)   # {"member_id", "heads"}, oldest first
    next_cost_id: int = 1
    settled: dict | None = None
    deposits: dict[int, dict] = field(default_factory=dict)   # member id -> {amount_pence, held_by}

    def cost(self, cost_id: int) -> Cost | None:
        return next((cost for cost in self.costs if cost.id == cost_id), None)

    def to_dict(self) -> dict:
        return {"costs": [cost.to_dict() for cost in self.costs], "log": list(self.log),
                "late_drops": [dict(drop) for drop in self.late_drops],
                "next_cost_id": self.next_cost_id, "settled": self.settled,
                "deposits": {str(member_id): dict(deposit) for member_id, deposit in self.deposits.items()}}

    @classmethod
    def from_dict(cls, data: dict) -> Ledger:
        return cls([Cost.from_dict(item) for item in data.get("costs", [])], list(data.get("log", [])),
                   [dict(item) for item in data.get("late_drops", [])],
                   int(data.get("next_cost_id", 1)), data.get("settled"),
                   {int(member_id): {"amount_pence": int(d["amount_pence"]), "held_by": int(d["held_by"])}
                    for member_id, d in (data.get("deposits") or {}).items()})
