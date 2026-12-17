"""What the club keeps about food: each member's needs, and the meals planned for a trip.

An ingredient is a plain dict: `item`, `per_person`, `unit` and `allergens`.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

UNITS = ("g", "ml", "each")
NO_DIET = "none"


@dataclass
class FoodNeeds:
    """A diet and allergies. `notes` belong to the member alone and are never shown to others."""

    diet: str = NO_DIET
    allergies: list[str] = field(default_factory=list)
    notes: str = ""

    def to_dict(self, keep_notes: bool = True) -> dict:
        data = asdict(self)
        if not keep_notes:
            del data["notes"]
        return data

    @classmethod
    def from_dict(cls, data: dict) -> FoodNeeds:
        return cls(str(data.get("diet", NO_DIET)), list(data.get("allergies", [])), str(data.get("notes", "")))


@dataclass
class Meal:
    id: int
    name: str
    kind: str
    ingredients: list[dict]
    variants: dict[str, list[dict]] = field(default_factory=dict)  # diet -> what they eat instead
    cook: int | None = None
    shopper: int | None = None
    skipping: list[int] = field(default_factory=list)             # members (and guests) not eating
    alerted: dict[str, list[int]] = field(default_factory=dict)   # clashing allergen -> cooks told

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> Meal:
        return cls(**data)
