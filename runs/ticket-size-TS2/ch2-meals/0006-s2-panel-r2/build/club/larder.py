"""What the club keeps about food: meals, members' diets and what has been bought for each trip."""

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
    """One meal on a trip. `variants` holds a whole ingredient list for each diet that has its own."""

    id: int
    trip_id: int
    name: str
    kind: str
    ingredients: list[Ingredient]
    variants: dict[str, list[Ingredient]] = field(default_factory=dict)
    cook: int | None = None
    shopper: int | None = None
    skipping: list[int] = field(default_factory=list)  # members (and so their guests) not eating it
    warned: dict[str, list[int]] = field(default_factory=dict)  # current allergy clashes: who has been told

    def to_dict(self) -> dict:
        return {
            "id": self.id, "trip_id": self.trip_id, "name": self.name, "kind": self.kind,
            "ingredients": [ingredient.to_dict() for ingredient in self.ingredients],
            "variants": {diet: [i.to_dict() for i in items] for diet, items in self.variants.items()},
            "cook": self.cook, "shopper": self.shopper, "skipping": list(self.skipping),
            "warned": {allergen: list(told) for allergen, told in self.warned.items()},
        }

    @classmethod
    def from_dict(cls, data: dict) -> Meal:
        return cls(
            id=int(data["id"]), trip_id=int(data["trip_id"]), name=str(data["name"]), kind=str(data["kind"]),
            ingredients=[Ingredient.from_dict(item) for item in data.get("ingredients", [])],
            variants={diet: [Ingredient.from_dict(item) for item in items]
                      for diet, items in data.get("variants", {}).items()},
            cook=data.get("cook"), shopper=data.get("shopper"), skipping=list(data.get("skipping", [])),
            warned={allergen: list(told) for allergen, told in data.get("warned", {}).items()},
        )


@dataclass
class Diet:
    """What a member has told us. `notes` are for the member alone and are never shown to others."""

    diet: str
    allergies: list[str] = field(default_factory=list)
    notes: str = ""

    def to_dict(self, include_private: bool) -> dict:
        data = {"diet": self.diet, "allergies": list(self.allergies)}
        if include_private:
            data["notes"] = self.notes
        return data

    @classmethod
    def from_dict(cls, data: dict) -> Diet:
        return cls(str(data["diet"]), list(data.get("allergies", [])), str(data.get("notes", "")))


@dataclass
class Shopping:
    """A trip's shopping, once marked done.

    `bought` is one line per item and unit and never shrinks. `top_up_announced` is the extra each
    line needed when last looked at, and `top_up_told` who has been mailed about it.
    """

    bought: list[dict] = field(default_factory=list)
    top_up_announced: dict[str, float] = field(default_factory=dict)
    top_up_told: list[int] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"bought": [dict(line) for line in self.bought],
                "top_up_announced": dict(self.top_up_announced), "top_up_told": list(self.top_up_told)}

    @classmethod
    def from_dict(cls, data: dict) -> Shopping:
        return cls([dict(line) for line in data.get("bought", [])], dict(data.get("top_up_announced", {})),
                   list(data.get("top_up_told", [])))
