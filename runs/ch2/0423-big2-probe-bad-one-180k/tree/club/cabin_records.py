"""What the club keeps about rooms on a trip (saved and exported with the trip)."""

from __future__ import annotations

from dataclasses import dataclass, field

@dataclass
class Room:
    name: str
    beds: int
    accessible: bool = False
    price_pence: int | None = None   # one bed for the trip

    def to_dict(self) -> dict:
        return {"name": self.name, "beds": self.beds, "accessible": self.accessible,
                "price_pence": self.price_pence}

    @classmethod
    def from_dict(cls, data: dict) -> Room:
        return cls(str(data["name"]), int(data["beds"]), bool(data.get("accessible", False)),
                   None if data.get("price_pence") is None else int(data["price_pence"]))


@dataclass
class Hut:
    rooms: list[Room] = field(default_factory=list)
    assigned: dict[int, str] = field(default_factory=dict)      # member id -> room name
    told: dict[int, str] = field(default_factory=dict)          # member id -> room they were last told
    requests: dict[int, list[str]] = field(default_factory=dict)  # member id -> addresses asked for
    needs: list[int] = field(default_factory=list)              # members who need an accessible room
    pins: dict[int, str] = field(default_factory=dict)          # organiser placements
    groups: list[list[int]] = field(default_factory=list)       # people who stay together
    bedless: list[int] = field(default_factory=list)            # members already reported as having no bed
    charged: list[int] = field(default_factory=list)            # ids of the bed costs of the last charge
    held: bool = False                                          # the plan is not told to anyone yet
    seats: dict[int, int] = field(default_factory=dict, repr=False)  # beds a booking needs (member, plus guest); not saved
    nobed: set[int] = field(default_factory=set, repr=False)    # going members who need no bed; not saved

    def room(self, name: str) -> Room | None:
        return next((room for room in self.rooms if room.name == name), None)

    def occupants(self, name: str, order: dict[int, int]) -> list[int]:
        return sorted((m for m, room in self.assigned.items() if room == name), key=order.get)

    def to_dict(self) -> dict:
        return {
            "rooms": [room.to_dict() for room in self.rooms],
            "assigned": {str(m): room for m, room in self.assigned.items()},
            "told": {str(m): room for m, room in self.told.items()},
            "requests": {str(m): list(emails) for m, emails in self.requests.items()},
            "needs": list(self.needs),
            "pins": {str(m): room for m, room in self.pins.items()},
            "groups": [list(group) for group in self.groups],
            "bedless": list(self.bedless),
            "charged": list(self.charged),
            "held": self.held,
        }

    @classmethod
    def from_dict(cls, data: dict) -> Hut:
        return cls(
            rooms=[Room.from_dict(item) for item in data.get("rooms", [])],
            assigned={int(m): str(room) for m, room in data.get("assigned", {}).items()},
            told={int(m): str(room) for m, room in data.get("told", {}).items()},
            requests={int(m): [str(e) for e in emails] for m, emails in data.get("requests", {}).items()},
            needs=[int(m) for m in data.get("needs", [])],
            pins={int(m): str(room) for m, room in data.get("pins", {}).items()},
            groups=[[int(m) for m in group] for group in data.get("groups", [])],
            bedless=[int(m) for m in data.get("bedless", [])],
            charged=[int(c) for c in data.get("charged", [])],
            held=bool(data.get("held", False)),
        )
