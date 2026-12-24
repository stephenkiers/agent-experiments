"""The sheet leaders take to the meeting point: who is going, where they sleep, what they eat."""

from __future__ import annotations

from .meal_settings import NO_DIET
from .records import ClubRecord, Diet, Trip
from .settings import ClubSettings
from .zones import time_text


def sheet_text(record: ClubRecord, trip: Trip, settings: ClubSettings) -> str:
    """The title, time (club time, whoever reads it) and meeting point; a line for each person going;
    how many of each diet; the allergies among them."""
    hut = trip.hut
    lines = [trip.title, time_text(trip.starts_at, None, settings),
             "Meeting point: " + (trip.meeting_point or "not set"), "", "Going:"]
    diets: dict[str, int] = {}
    allergies: set[str] = set()
    for booking in trip.going:
        member = record.member(booking.member_id)
        name = member.name if member else "Former member"
        line = name + (f" + {booking.guest_name}" if booking.guest_name else "")
        lines.append(f"{line}: {hut.assigned.get(booking.member_id) if hut and booking.member_id in hut.assigned else 'no room'}")
        own = record.diets.get(booking.member_id) or Diet()
        diets[own.diet] = diets.get(own.diet, 0) + 1
        allergies.update(own.allergies)
        if booking.guest_name:
            diets[booking.guest_diet or NO_DIET] = diets.get(booking.guest_diet or NO_DIET, 0) + 1
            allergies.update(booking.guest_allergies)
    lines.append("")
    lines.append("Diets: " + ", ".join(f"{diet} {count}" for diet, count in sorted(diets.items())))
    lines.append("Allergies: " + (", ".join(sorted(allergies)) if allergies else "none"))
    return "\n".join(lines)
