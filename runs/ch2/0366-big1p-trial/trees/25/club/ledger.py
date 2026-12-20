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
    # set together for a cost paid in another currency, all None for an ordinary one
    foreign_amount: str | None = None
    currency: str | None = None
    rate: str | None = None
    category: str | None = None   # one of budget.CATEGORIES
    split: list[dict] | None = None   # [{"member_id", "percent"}], None when shared the usual way

    def to_dict(self) -> dict:
        return {"id": self.id, "description": self.description, "amount_pence": self.amount_pence,
                "paid_by": self.paid_by, "entered_by": self.entered_by, "at": self.at,
                "foreign_amount": self.foreign_amount, "currency": self.currency, "rate": self.rate,
                "category": self.category, "split": _copied(self.split)}

    @classmethod
    def from_dict(cls, data: dict) -> Cost:
        return cls(int(data["id"]), str(data["description"]), int(data["amount_pence"]),
                   int(data["paid_by"]), int(data["entered_by"]), str(data["at"]),
                   data.get("foreign_amount"), data.get("currency"), data.get("rate"),
                   data.get("category"), _copied(data.get("split")))


def _copied(split: list[dict] | None) -> list[dict] | None:
    return None if split is None else [dict(part) for part in split]


@dataclass
class Ledger:
    """One trip's accounts. `settled` holds the frozen figures once an organiser has settled."""

    costs: list[Cost] = field(default_factory=list)
    log: list[dict] = field(default_factory=list)
    late_drops: list[dict] = field(default_factory=list)   # {"member_id", "heads"}, oldest first
    next_cost_id: int = 1
    settled: dict | None = None
    shopping_cost_id: int | None = None   # the cost made when the shopping was marked done
    bed_cost_ids: list[int] = field(default_factory=list)   # the costs from the last charge for beds

    def cost(self, cost_id: int) -> Cost | None:
        return next((cost for cost in self.costs if cost.id == cost_id), None)

    def to_dict(self) -> dict:
        data = {"costs": [cost.to_dict() for cost in self.costs], "log": list(self.log),
                "late_drops": [dict(drop) for drop in self.late_drops],
                "next_cost_id": self.next_cost_id, "settled": self.settled,
                "shopping_cost_id": self.shopping_cost_id}
        if self.bed_cost_ids:  # left out when empty, so other trips' records look as before
            data["bed_cost_ids"] = list(self.bed_cost_ids)
        return data

    @classmethod
    def from_dict(cls, data: dict) -> Ledger:
        return cls([Cost.from_dict(item) for item in data.get("costs", [])], list(data.get("log", [])),
                   [dict(item) for item in data.get("late_drops", [])],
                   int(data.get("next_cost_id", 1)), _settled(data.get("settled")),
                   data.get("shopping_cost_id"), [int(i) for i in data.get("bed_cost_ids", [])])


def _settled(figures: dict | None) -> dict | None:
    """Settled figures keep money as pence only; earlier versions also kept each payment as text.

    Beside the frozen figures are the date to pay by (None when there is none), which payments are
    marked `paid`, and who has already been told they are late (`late_told`). Figures from before
    there was a date to pay by have none of these."""
    if figures is None:
        return None
    return {**figures, "pay_by": figures.get("pay_by"), "late_told": list(figures.get("late_told", [])),
            "payments": [{**{key: value for key, value in payment.items() if key != "amount"},
                          "paid": bool(payment.get("paid", False))}
                         for payment in figures["payments"]]}
