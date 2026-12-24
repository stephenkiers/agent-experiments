"""What the club keeps about a trip's money: the costs, the record of changes to them, who dropped
out late, and whether the accounts are settled. Plain data; the rules are in budget.py.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Cost:
    id: int
    description: str
    amount_pence: int
    paid_by: int
    entered_by: int
    at: str
    foreign_amount: str | None = None    # paid in another currency: what was paid, e.g. "1500.00"
    currency: str | None = None          # ... in which currency, e.g. "KGS"
    rate: str | None = None              # ... and what one unit of it was worth, e.g. "0.0091"
    category: str | None = None          # what it went on: travel, food, beds or other
    split: list | None = None            # shared unevenly: [{"member_id", "percent"}], else shared as usual

    def to_dict(self) -> dict:
        return {"id": self.id, "description": self.description, "amount_pence": self.amount_pence,
                "paid_by": self.paid_by, "entered_by": self.entered_by, "at": self.at,
                "foreign_amount": self.foreign_amount, "currency": self.currency, "rate": self.rate,
                "category": self.category,
                "split": [dict(part) for part in self.split] if self.split else None}

    @classmethod
    def from_dict(cls, data: dict) -> Cost:
        return cls(int(data["id"]), str(data["description"]), int(data["amount_pence"]),
                   int(data["paid_by"]), int(data["entered_by"]), str(data["at"]),
                   data.get("foreign_amount"), data.get("currency"), data.get("rate"), data.get("category"),
                   [dict(part) for part in data["split"]] if data.get("split") else None)


@dataclass
class Ledger:
    """One trip's accounts. `settled` holds the frozen figures once an organiser has settled."""

    costs: list[Cost] = field(default_factory=list)
    log: list[dict] = field(default_factory=list)
    late_drops: list[dict] = field(default_factory=list)   # {"member_id", "heads"}, oldest first
    next_cost_id: int = 1
    settled: dict | None = None

    def cost(self, cost_id: int) -> Cost | None:
        return next((cost for cost in self.costs if cost.id == cost_id), None)

    def to_dict(self) -> dict:
        return {"costs": [cost.to_dict() for cost in self.costs], "log": list(self.log),
                "late_drops": [dict(drop) for drop in self.late_drops],
                "next_cost_id": self.next_cost_id, "settled": self.settled}

    @classmethod
    def from_dict(cls, data: dict) -> Ledger:
        return cls([Cost.from_dict(item) for item in data.get("costs", [])], list(data.get("log", [])),
                   [dict(item) for item in data.get("late_drops", [])],
                   int(data.get("next_cost_id", 1)), data.get("settled"))
