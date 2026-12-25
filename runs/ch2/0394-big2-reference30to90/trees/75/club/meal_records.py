"""What the club keeps for meals: each trip's plan, and each member's own dietary needs.

Both live in the club's record (`ClubRecord.meal_plans` and `.diets`), so the export and the
import carry them.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date


def read_day(value: str) -> str:
    """A real calendar day written YYYY-MM-DD, or ValueError."""
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError(f"not a date: {value}")
    date.fromisoformat(value)
    return value


@dataclass
class Ingredient:
    item: str
    per_person: float
    unit: str
    allergens: list[str] = field(default_factory=list)

    @property
    def key(self) -> str:
        """Lines of the same item and unit are one line on the shopping list."""
        return f"{self.item.strip().lower()}|{self.unit}"

    def to_dict(self) -> dict:
        return {"item": self.item, "per_person": self.per_person, "unit": self.unit,
                "allergens": list(self.allergens)}

    @classmethod
    def from_dict(cls, data: dict) -> Ingredient:
        return cls(str(data["item"]), data["per_person"], str(data["unit"]),
                   [str(a) for a in data.get("allergens", [])])


@dataclass
class Meal:
    id: int
    name: str
    kind: str
    ingredients: list[Ingredient]
    variants: dict[str, list[Ingredient]] = field(default_factory=dict)
    cook: int | None = None
    shopper: int | None = None
    skipped: list[int] = field(default_factory=list)   # members who are not eating this meal
    date: str | None = None   # the day it is on, YYYY-MM-DD

    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "kind": self.kind,
                "ingredients": [i.to_dict() for i in self.ingredients],
                "variants": {diet: [i.to_dict() for i in items] for diet, items in self.variants.items()},
                "cook": self.cook, "shopper": self.shopper, "skipped": list(self.skipped),
                "date": self.date}

    @classmethod
    def from_dict(cls, data: dict) -> Meal:
        return cls(int(data["id"]), str(data["name"]), str(data["kind"]),
                   [Ingredient.from_dict(i) for i in data.get("ingredients", [])],
                   {diet: [Ingredient.from_dict(i) for i in items]
                    for diet, items in data.get("variants", {}).items()},
                   data.get("cook"), data.get("shopper"), [int(m) for m in data.get("skipped", [])],
                   None if data.get("date") is None else read_day(data["date"]))


@dataclass
class Shopped:
    """The shopping that was done: what was bought, and what has already been flagged as short."""

    at: str
    by: int
    bought: dict[str, float]
    flagged: dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {"at": self.at, "by": self.by, "bought": dict(self.bought), "flagged": dict(self.flagged)}

    @classmethod
    def from_dict(cls, data: dict) -> Shopped:
        return cls(str(data["at"]), int(data["by"]), dict(data.get("bought", {})), dict(data.get("flagged", {})))


@dataclass
class TripMeals:
    meals: list[Meal] = field(default_factory=list)
    next_id: int = 1
    shopped: Shopped | None = None
    allergies_flagged: list[str] = field(default_factory=list)   # "meal id:allergen", told once
    shopping_cost_id: int | None = None   # the cost made from the shopping receipt, if any

    def meal(self, meal_id: int) -> Meal | None:
        return next((meal for meal in self.meals if meal.id == meal_id), None)

    def to_dict(self) -> dict:
        data = {"meals": [m.to_dict() for m in self.meals], "next_id": self.next_id,
                "shopped": self.shopped.to_dict() if self.shopped else None,
                "allergies_flagged": list(self.allergies_flagged)}
        if self.shopping_cost_id is not None:
            data["shopping_cost_id"] = self.shopping_cost_id
        return data

    @classmethod
    def from_dict(cls, data: dict) -> TripMeals:
        return cls([Meal.from_dict(m) for m in data.get("meals", [])], int(data.get("next_id", 1)),
                   Shopped.from_dict(data["shopped"]) if data.get("shopped") else None,
                   list(data.get("allergies_flagged", [])), data.get("shopping_cost_id"))


@dataclass
class Diet:
    """A member's own dietary needs. Private to them and the organisers."""

    diet: str = "none"
    allergies: list[str] = field(default_factory=list)
    notes: str = ""

    def to_dict(self) -> dict:
        return {"diet": self.diet, "allergies": list(self.allergies), "notes": self.notes}

    @classmethod
    def from_dict(cls, data: dict) -> Diet:
        return cls(str(data.get("diet", "none")), [str(a) for a in data.get("allergies", [])],
                   str(data.get("notes", "")))
