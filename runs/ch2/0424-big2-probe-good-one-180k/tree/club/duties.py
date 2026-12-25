"""Duties on a trip, such as washing up: how many people each wants and who has put their name down."""

from __future__ import annotations

from .records import ClubRecord, Trip


def key(name: str) -> str:
    return name.strip().lower()


def find(trip: Trip, name: str) -> dict | None:
    return next((duty for duty in trip.duties if key(duty["name"]) == key(name)), None)


def replace(trip: Trip, new_duties: list[dict]) -> list[tuple[int, str]]:
    """Set the list. Returns (member id, duty name) for each person taken off a duty, in the old order."""
    wanted = {key(d["name"]): d for d in new_duties}
    removed: list[tuple[int, str]] = []
    kept: dict[str, list[int]] = {}
    for duty in trip.duties:
        new = wanted.get(key(duty["name"]))
        keep = duty["done_by"][:new["people"]] if new else []
        removed += [(member_id, duty["name"]) for member_id in duty["done_by"][len(keep):]]
        kept[key(duty["name"])] = keep
    trip.duties = [{"name": d["name"], "people": d["people"], "done_by": kept.get(key(d["name"]), [])}
                   for d in new_duties]
    return removed


def free_people_not_going(record: ClubRecord) -> None:
    """Whoever is not going (or has left the club) does no duty."""
    for trip in record.trips.values():
        for duty in trip.duties:
            duty["done_by"] = [m for m in duty["done_by"]
                               if (trip.is_going(m) or m in trip.kept)
                               and record.member(m) is not None and record.member(m).active]


def copy_of(trip: Trip) -> list[dict]:
    return [{"name": d["name"], "people": d["people"], "done_by": []} for d in trip.duties]


def sheet_lines(record: ClubRecord, trip: Trip, viewer=None) -> list[str]:
    plain = viewer is not None and not viewer.organiser
    lines = []
    for duty in trip.duties:
        names = []
        for member_id in duty["done_by"]:
            member = record.member(member_id)
            if member is None or not trip.is_going(member_id):
                continue
            names.append(member.short_name if plain and member.id != viewer.id else member.name)
        lines.append(f"{duty['name']}: {', '.join(names) or 'nobody'}")
    return lines


def note_line(trip: Trip, member_id: int) -> str | None:
    mine = [d["name"] for d in trip.duties if member_id in d["done_by"]]
    return "Duties: " + ", ".join(mine) if mine else None
