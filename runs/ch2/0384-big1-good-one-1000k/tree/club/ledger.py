"""What the club keeps about a trip's money: the costs, the record of changes to them, who dropped
out late, and whether the accounts are settled. Plain data; the rules are in budget.py.
"""

from __future__ import annotations

from dataclasses import dataclass, field


CATEGORIES = ("travel", "food", "beds", "other")


@dataclass
class Cost:
    id: int
    description: str
    amount_pence: int
    paid_by: int
    entered_by: int
    at: str
    foreign_amount_pence: int | None = None   # an amount in another currency, in its hundredths
    currency: str | None = None
    rate: str | None = None                   # what one unit is worth in the club's money, as given
    source: str | None = None                 # set for costs the club made itself, such as the shopping
    category: str | None = None               # what the money went on: one of CATEGORIES
    split: list[dict] | None = None           # [{"member_id", "percent"}] when only some share the cost

    def to_dict(self) -> dict:
        return {"id": self.id, "description": self.description, "amount_pence": self.amount_pence,
                "paid_by": self.paid_by, "entered_by": self.entered_by, "at": self.at,
                "foreign_amount_pence": self.foreign_amount_pence, "currency": self.currency,
                "rate": self.rate, "source": self.source, "category": self.category,
                "split": [dict(part) for part in self.split] if self.split is not None else None}

    @classmethod
    def from_dict(cls, data: dict) -> Cost:
        foreign = data.get("foreign_amount_pence")
        return cls(int(data["id"]), str(data["description"]), int(data["amount_pence"]),
                   int(data["paid_by"]), int(data["entered_by"]), str(data["at"]),
                   int(foreign) if foreign is not None else None,
                   data.get("currency"), data.get("rate"), data.get("source"), data.get("category"),
                   [{"member_id": int(p["member_id"]), "percent": int(p["percent"])} for p in data["split"]]
                   if data.get("split") else None)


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
