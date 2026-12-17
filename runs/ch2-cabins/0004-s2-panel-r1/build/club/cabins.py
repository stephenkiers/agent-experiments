"""What the club keeps about who sleeps where on one trip.

Everything here belongs to that one trip: nothing carries over to the next. Members are held by
member number, except bunkmate requests, which are the addresses exactly as asked for (lower-cased),
whether or not anyone has them.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class Room:
    name: str
    beds: int
    accessible: bool = False      # no stairs


@dataclass
class Bed:
    """A booking's place in the plan: one bed, or two with a guest."""

    room: str
    beds: int


@dataclass
class Cabins:
    rooms: list[Room] = field(default_factory=list)
    requests: dict[int, list[str]] = field(default_factory=dict)    # who each member asked to share with
    step_free: list[int] = field(default_factory=list)              # members who cannot manage stairs
    pins: dict[int, str] = field(default_factory=dict)              # the organiser's placements
    together: list[list[int]] = field(default_factory=list)         # groups that must never be split
    plan: dict[int, Bed] = field(default_factory=dict)
    told: dict[int, str] = field(default_factory=dict)              # the room each member was last mailed
    announced: bool = False       # once true the plan is settled: people are not reshuffled

    def room(self, name: str) -> Room | None:
        return next((room for room in self.rooms if room.name == name), None)

    def beds_taken(self, name: str, leaving_out: int | None = None) -> int:
        return sum(bed.beds for member_id, bed in self.plan.items()
                   if bed.room == name and member_id != leaving_out)

    def to_dict(self) -> dict:
        data = asdict(self)
        for key in ("requests", "pins", "plan", "told"):
            data[key] = {str(member_id): value for member_id, value in data[key].items()}
        return data

    @classmethod
    def from_dict(cls, data: dict) -> Cabins:
        return cls(
            rooms=[Room(**room) for room in data.get("rooms", [])],
            requests={int(key): list(value) for key, value in data.get("requests", {}).items()},
            step_free=[int(member_id) for member_id in data.get("step_free", [])],
            pins={int(key): value for key, value in data.get("pins", {}).items()},
            together=[[int(member_id) for member_id in group] for group in data.get("together", [])],
            plan={int(key): Bed(**value) for key, value in data.get("plan", {}).items()},
            told={int(key): value for key, value in data.get("told", {}).items()},
            announced=bool(data.get("announced", False)),
        )
