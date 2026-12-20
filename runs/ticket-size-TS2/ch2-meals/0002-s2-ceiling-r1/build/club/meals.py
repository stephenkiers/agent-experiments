"""What the club keeps about food: a trip's meals and what has been bought for it.

Plain data only; the rules are in `catering.py`.
"""

from __future__ import annotations

from dataclasses import dataclass, field

UNITS = ("g", "ml", "each")


@dataclass
class Ingredient:
    item: str
    per_person: float
    unit: str
    allergens: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        data = {"item": self.item, "per_person": self.per_person, "unit": self.unit}
        if self.allergens:
            data["allergens"] = list(self.allergens)
        return data

    @classmethod
    def from_dict(cls, data: dict) -> Ingredient:
        return cls(str(data["item"]), data["per_person"], str(data["unit"]), list(data.get("allergens", [])))


@dataclass
class Meal:
    id: int
    name: str
    kind: str
    ingredients: list[Ingredient] = field(default_factory=list)
    variants: dict[str, list[Ingredient]] = field(default_factory=dict)  # diet -> what it eats instead
    cook: int | None = None
    shopper: int | None = None
    skips: list[int] = field(default_factory=list)     # members going on the trip but not eating this
    alerted: list[str] = field(default_factory=list)   # allergy conflicts already mailed, still present

    def to_dict(self) -> dict:
        return {
            "id": self.id, "name": self.name, "kind": self.kind,
            "ingredients": [ingredient.to_dict() for ingredient in self.ingredients],
            "variants": {diet: [i.to_dict() for i in items] for diet, items in self.variants.items()},
            "cook": self.cook, "shopper": self.shopper,
            "skips": list(self.skips), "alerted": list(self.alerted),
        }

    @classmethod
    def from_dict(cls, data: dict) -> Meal:
        return cls(
            id=int(data["id"]), name=str(data["name"]), kind=str(data["kind"]),
            ingredients=[Ingredient.from_dict(item) for item in data.get("ingredients", [])],
            variants={diet: [Ingredient.from_dict(item) for item in items]
                      for diet, items in data.get("variants", {}).items()},
            cook=data.get("cook"), shopper=data.get("shopper"),
            skips=[int(member_id) for member_id in data.get("skips", [])],
            alerted=list(data.get("alerted", [])),
        )


@dataclass
class Shopped:
    """A trip's shopping once it has been marked done.

    Both maps are keyed by shopping line. `bought` holds what was bought and never shrinks.
    `told` is how much of each line somebody already knows about (bought, or mailed as a top-up),
    so that each increase is mailed once.
    """

    bought: dict[str, dict] = field(default_factory=dict)  # key -> {"item", "quantity", "unit"}
    told: dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {"bought": {key: dict(line) for key, line in self.bought.items()}, "told": dict(self.told)}

    @classmethod
    def from_dict(cls, data: dict) -> Shopped:
        return cls({key: dict(line) for key, line in data.get("bought", {}).items()},
                   dict(data.get("told", {})))
