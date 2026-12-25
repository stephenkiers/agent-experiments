"""The menu by mail: what the meals of a trip are, who cooks, and what to avoid, written for one reader.

The text is worked out whenever it is asked for, so the mail and `GET /trips/{id}/menu` agree.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Callable

from .meal_rules import eaters_going
from .meals_when import answer_by
from .privacy import without_contacts
from .records import ClubRecord, Member, Trip
from .settings import ClubSettings

TEXT_LONGEST = 500


def _one_line(text: str) -> str:
    return " ".join(text.split())


def _day_text(value: str) -> str:
    day = date.fromisoformat(value)
    return f"{day:%A} {day.day} {day:%B} {day.year}"


def sorted_meals(record: ClubRecord, trip: Trip) -> list:
    """Dated meals first, earliest first; the order of adding otherwise."""
    plan = record.meal_plans.get(trip.id)
    return sorted(plan.meals, key=lambda meal: (meal.date is None, meal.date or "")) if plan else []


def menu_body(record: ClubRecord, trip: Trip, reader: Member, settings: ClubSettings, now: datetime,
              time_text: Callable[[datetime], str], text: str | None = None) -> str:
    """The body for this reader, with `text` first if there is one. Others' contact details are taken out."""
    typed: dict[str, str] = {"text": text or ""}
    meals = sorted_meals(record, trip)
    for meal in meals:
        cook = record.member(meal.cook) if meal.cook is not None else None
        if meal.cook is None:
            cook_text = "no cook yet"
        else:
            cook_text = "cook " + (cook.name_seen_by(reader) if cook else "Former member")
        typed[f"name{meal.id}"] = _one_line(meal.name)
        typed[f"cook{meal.id}"] = _one_line(cook_text)
    allergies = {_one_line(word) for person in eaters_going(record, trip) for word in person.allergies} - {""}
    typed["allergies"] = ", ".join(sorted(allergies)) or "none"
    typed = without_contacts(typed, record.members.values(), reader.email)
    lines = [typed["text"]] if text else []
    going = trip.is_going(reader.id)
    for meal in meals:
        line = f"{_day_text(meal.date)}: " if meal.date else ""
        line += f"{typed[f'name{meal.id}']} ({_one_line(meal.kind)}), {typed[f'cook{meal.id}']}"
        if reader.id in meal.skipped:
            line += " - not for you"
        lines.append(line)
        last = answer_by(meal, reader, settings) if going else None
        if last is not None and now < last:
            lines.append(f"Answer by {time_text(last)}")
    lines.append(f"Allergies: {typed['allergies']}")
    return "\n".join(lines)
