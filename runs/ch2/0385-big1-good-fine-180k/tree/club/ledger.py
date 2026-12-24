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
    foreign_hundredths: int | None = None
    currency: str | None = None
    rate: str | None = None
    category: str | None = None
    split: list[dict] | None = None   # [{"member_id", "percent"}]; None shares it equally

    def foreign_amount(self) -> str | None:
        if self.foreign_hundredths is None:
            return None
        return f"{self.foreign_hundredths // 100}.{self.foreign_hundredths % 100:02d}"

    def to_dict(self) -> dict:
        return {"id": self.id, "description": self.description, "amount_pence": self.amount_pence,
                "paid_by": self.paid_by, "entered_by": self.entered_by, "at": self.at,
                "foreign_amount": self.foreign_amount(), "currency": self.currency, "rate": self.rate,
                "category": self.category,
                "split": [dict(part) for part in self.split] if self.split is not None else None}

    @classmethod
    def from_dict(cls, data: dict) -> Cost:
        foreign = data.get("foreign_amount")
        hundredths = None
        if foreign is not None:
            whole, _, part = str(foreign).partition(".")
            hundredths = int(whole) * 100 + int(part.ljust(2, "0")[:2] or 0)
        return cls(int(data["id"]), str(data["description"]), int(data["amount_pence"]),
                   int(data["paid_by"]), int(data["entered_by"]), str(data["at"]),
                   hundredths, data.get("currency"), data.get("rate"), data.get("category"),
                   [{"member_id": int(part["member_id"]), "percent": int(part["percent"])}
                    for part in data["split"]] if data.get("split") is not None else None)


@dataclass
class Ledger:
    """One trip's accounts. `settled` holds the frozen figures once an organiser has settled."""

    costs: list[Cost] = field(default_factory=list)
    log: list[dict] = field(default_factory=list)
    late_drops: list[dict] = field(default_factory=list)   # {"member_id", "heads"}, oldest first
    next_cost_id: int = 1
    settled: dict | None = None
    bed_cost_ids: list[int] = field(default_factory=list)  # costs made by the last bed charge

    def cost(self, cost_id: int) -> Cost | None:
        return next((cost for cost in self.costs if cost.id == cost_id), None)

    def to_dict(self) -> dict:
        return {"costs": [cost.to_dict() for cost in self.costs], "log": list(self.log),
                "late_drops": [dict(drop) for drop in self.late_drops],
                "next_cost_id": self.next_cost_id, "settled": _without_shown(self.settled),
                "bed_cost_ids": list(self.bed_cost_ids)}

    @classmethod
    def from_dict(cls, data: dict) -> Ledger:
        return cls([Cost.from_dict(item) for item in data.get("costs", [])], list(data.get("log", [])),
                   [dict(item) for item in data.get("late_drops", [])],
                   int(data.get("next_cost_id", 1)), data.get("settled"),
                   [int(i) for i in data.get("bed_cost_ids", [])])


def _without_shown(settled: dict | None) -> dict | None:
    """The frozen figures as kept: money only as whole pence (the shown text is made again when read)."""
    if settled is None:
        return None
    return {**settled, "payments": [{k: v for k, v in p.items() if k != "amount"}
                                    for p in settled.get("payments", [])]}
