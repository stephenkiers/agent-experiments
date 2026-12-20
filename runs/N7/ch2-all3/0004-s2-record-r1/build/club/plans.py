"""Plain records a trip keeps for its rooms, meals, shopping and costs.

Each class turns into JSON and back again, so the club's export carries them whole. The rules that
act on them live in `cabins.py`, `meals.py` and `costs.py`; nothing here decides anything.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Room:
    name: str
    beds: int
    accessible: bool = False

    def to_dict(self) -> dict:
        return {"name": self.name, "beds": self.beds, "accessible": self.accessible}

    @classmethod
    def from_dict(cls, data: dict) -> Room:
        return cls(str(data["name"]), int(data["beds"]), bool(data.get("accessible", False)))


@dataclass
class CabinPlan:
    rooms: list[Room] = field(default_factory=list)
    seats: dict[int, str] = field(default_factory=dict)            # member id -> room name
    pins: dict[int, str] = field(default_factory=dict)             # member id -> room the organiser chose
    together: list[list[int]] = field(default_factory=list)        # groups that must never be split
    requests: dict[int, list[str]] = field(default_factory=dict)   # member id -> addresses they named
    accessible: list[int] = field(default_factory=list)            # members who need an accessible room
    told: dict[int, str] = field(default_factory=dict)             # member id -> room they were last told of
    mutual_checked: list[list[int]] = field(default_factory=list)  # mutual pairs already acted on

    def to_dict(self) -> dict:
        return {
            "rooms": [room.to_dict() for room in self.rooms],
            "seats": {str(member): room for member, room in self.seats.items()},
            "pins": {str(member): room for member, room in self.pins.items()},
            "together": [list(group) for group in self.together],
            "requests": {str(member): list(names) for member, names in self.requests.items()},
            "accessible": list(self.accessible),
            "told": {str(member): room for member, room in self.told.items()},
            "mutual_checked": [list(pair) for pair in self.mutual_checked],
        }

    @classmethod
    def from_dict(cls, data: dict) -> CabinPlan:
        seats = {int(k): str(v) for k, v in data.get("seats", {}).items()}
        # a plan saved before `told` existed: everyone seated then has already been told
        told = data.get("told", data.get("seats", {}))
        return cls(
            rooms=[Room.from_dict(item) for item in data.get("rooms", [])],
            seats=seats,
            pins={int(k): str(v) for k, v in data.get("pins", {}).items()},
            together=[[int(member) for member in group] for group in data.get("together", [])],
            requests={int(k): [str(a) for a in v] for k, v in data.get("requests", {}).items()},
            accessible=[int(member) for member in data.get("accessible", [])],
            told={int(k): str(v) for k, v in told.items()},
            mutual_checked=[[int(member) for member in pair] for pair in data.get("mutual_checked", [])],
        )


@dataclass
class Ingredient:
    item: str
    per_person: float
    unit: str
    allergens: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"item": self.item, "per_person": self.per_person, "unit": self.unit,
                "allergens": list(self.allergens)}

    @classmethod
    def from_dict(cls, data: dict) -> Ingredient:
        return cls(str(data["item"]), data["per_person"], str(data["unit"]),
                   [str(word) for word in data.get("allergens", [])])


@dataclass
class Meal:
    id: int
    name: str
    kind: str
    ingredients: list[Ingredient] = field(default_factory=list)
    variants: dict[str, list[Ingredient]] = field(default_factory=dict)  # diet -> its own ingredients
    cook: int | None = None
    shopper: int | None = None
    skips: list[int] = field(default_factory=list)     # members who are not eating this meal
    flagged: list[str] = field(default_factory=list)   # allergens with a conflict right now

    def to_dict(self) -> dict:
        return {
            "id": self.id, "name": self.name, "kind": self.kind,
            "ingredients": [item.to_dict() for item in self.ingredients],
            "variants": {diet: [item.to_dict() for item in items] for diet, items in self.variants.items()},
            "cook": self.cook, "shopper": self.shopper,
            "skips": list(self.skips), "flagged": list(self.flagged),
        }

    @classmethod
    def from_dict(cls, data: dict) -> Meal:
        return cls(
            id=int(data["id"]), name=str(data["name"]), kind=str(data["kind"]),
            ingredients=[Ingredient.from_dict(item) for item in data.get("ingredients", [])],
            variants={str(diet): [Ingredient.from_dict(item) for item in items]
                      for diet, items in data.get("variants", {}).items()},
            cook=data.get("cook"), shopper=data.get("shopper"),
            skips=[int(member) for member in data.get("skips", [])],
            flagged=[str(word) for word in data.get("flagged", [])],
        )


@dataclass
class Shopping:
    """What the shopper has bought, and how much of each line was last mailed as a top-up."""

    shopped: bool = False
    bought: dict[str, dict] = field(default_factory=dict)   # line key -> {item, unit, quantity}
    mailed: dict[str, int] = field(default_factory=dict)    # line key -> top-up already mailed

    def to_dict(self) -> dict:
        return {"shopped": self.shopped, "bought": {k: dict(v) for k, v in self.bought.items()},
                "mailed": dict(self.mailed)}

    @classmethod
    def from_dict(cls, data: dict) -> Shopping:
        return cls(bool(data.get("shopped", False)),
                   {str(k): dict(v) for k, v in data.get("bought", {}).items()},
                   {str(k): int(v) for k, v in data.get("mailed", {}).items()})


@dataclass
class Cost:
    id: int
    description: str
    amount_pence: int
    paid_by: int
    added_by: int

    def to_dict(self) -> dict:
        return {"id": self.id, "description": self.description, "amount_pence": self.amount_pence,
                "paid_by": self.paid_by, "added_by": self.added_by}

    @classmethod
    def from_dict(cls, data: dict) -> Cost:
        return cls(int(data["id"]), str(data["description"]), int(data["amount_pence"]),
                   int(data["paid_by"]), int(data.get("added_by", data["paid_by"])))
