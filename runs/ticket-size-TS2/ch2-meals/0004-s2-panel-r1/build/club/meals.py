"""What the club keeps about food: meals, their ingredients, and each member's diet."""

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


def _ingredients(data: list) -> list[Ingredient]:
    return [Ingredient.from_dict(item) for item in data]


@dataclass
class Meal:
    id: int
    name: str
    kind: str
    ingredients: list[Ingredient] = field(default_factory=list)
    variants: dict[str, list[Ingredient]] = field(default_factory=dict)  # diet -> what they eat instead
    cook: int | None = None
    shopper: int | None = None
    out: list[int] = field(default_factory=list)  # members skipping this meal (their guest with them)
    alerted: list[str] = field(default_factory=list)  # allergen clashes already mailed and still there
    alerted_cook: int | None = None  # the cook who has been told of them

    def to_dict(self) -> dict:
        return {
            "id": self.id, "name": self.name, "kind": self.kind,
            "ingredients": [item.to_dict() for item in self.ingredients],
            "variants": {diet: [item.to_dict() for item in items] for diet, items in self.variants.items()},
            "cook": self.cook, "shopper": self.shopper, "out": list(self.out),
            "alerted": list(self.alerted), "alerted_cook": self.alerted_cook,
        }

    @classmethod
    def from_dict(cls, data: dict) -> Meal:
        return cls(
            id=int(data["id"]), name=str(data["name"]), kind=str(data["kind"]),
            ingredients=_ingredients(data.get("ingredients", [])),
            variants={diet: _ingredients(items) for diet, items in data.get("variants", {}).items()},
            cook=data.get("cook"), shopper=data.get("shopper"), out=list(data.get("out", [])),
            alerted=list(data.get("alerted", [])), alerted_cook=data.get("alerted_cook"),
        )


@dataclass
class Diet:
    """A member's diet and allergies. Free-text notes are deliberately not kept: nobody may read them."""

    diet: str
    allergies: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"diet": self.diet, "allergies": list(self.allergies)}

    @classmethod
    def from_dict(cls, data: dict) -> Diet:
        return cls(str(data["diet"]), list(data.get("allergies", [])))
