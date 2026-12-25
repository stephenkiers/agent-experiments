"""The trip's menu, by mail and to read."""

from __future__ import annotations

from datetime import date

from . import audit
from .audit import Entry
from .clock import club_day_text
from .meal_desk import MealDesk
from .meal_records import Diet
from .refusals import Refusal, bad_request, organisers_only


def routes(office):
    return [
        ("POST", r"/trips/(\d+)/menu", lambda caller, body, query, trip_id: send(office, caller, int(trip_id), body)),
        ("GET", r"/trips/(\d+)/menu", lambda caller, body, query, trip_id: show(office, caller, int(trip_id))),
    ]


def _meals(office, trip):
    plan = office.record.meal_plans.get(trip.id)
    meals = list(plan.meals) if plan else []
    meals.sort(key=lambda meal: (meal.date is None, meal.date or ""))
    return meals


def menu(office, book, trip, reader, text: str | None = None) -> str:
    """What the menu says to this reader: the text, a line for each meal, and the allergies."""
    record = office.record
    desk = MealDesk(office)
    lines = []
    for meal in _meals(office, trip):
        cook = "no cook yet"
        if meal.cook is not None:
            person = record.members.get(meal.cook)
            cook = "cook " + (person.shown_to(reader) if person is not None else "Former member")
        day = club_day_text(date.fromisoformat(meal.date)) + ": " if meal.date else ""
        line = f"{day}{meal.name} ({meal.kind}), {cook}"
        if reader.id in meal.skipped:
            line += " - not for you"
        lines.append(line)
        closes = desk._answer_by(meal, reader)
        if closes is not None and book.now < closes:
            lines.append("Answer by " + office.post.when(reader, closes))
    words = set()
    for item in trip.going:
        words.update((record.diets.get(item.member_id) or Diet()).allergies)
        for one in item.guests:
            words.update(one.get("allergies") or [])
    allergies = "Allergies: " + (", ".join(sorted(words)) if words else "none")
    parts = ([text] if text else []) + ["\n".join(lines), allergies]
    return "\n\n".join(parts)


def _check(office, book, caller, trip_id):
    who = office._who(book, caller)
    trip = office._trip(trip_id)
    return who, trip


def _need_meals(office, trip) -> None:
    if trip.cancelled:
        raise Refusal(409, "This trip has been cancelled, so it has no menu to send.", "trip_cancelled")
    if not _meals(office, trip):
        raise Refusal(409, "This trip has no meals planned, so there is no menu.", "no_meals")


def send(office, caller, trip_id: int, body: dict) -> dict:
    with office._work() as book:
        who, trip = _check(office, book, caller, trip_id)
        if not who.organiser and trip.leader_id != who.id:
            raise organisers_only()
        text = None
        if isinstance(body, dict) and "text" in body:
            text = body["text"]
            if not isinstance(text, str) or not 1 <= len(text.strip()) <= 500:
                raise bad_request("The text must be 1 to 500 characters.", "menu_text_bad")
            text = text.strip()
        office._intend(book, who, "sent the menu", trip=trip)
        _need_meals(office, trip)
        sent = 0
        for item in trip.going:
            reader = office.record.member(item.member_id)
            if reader is None or not reader.active:
                continue
            book.rows.append(Entry(audit.MENU, reader.id, trip.id, {"menu": menu(office, book, trip, reader, text)}))
            sent += 1
        if sent:
            office._did(book, who, "sent the menu", trip=trip)
        return {"sent": sent}


def show(office, caller, trip_id: int) -> dict:
    with office._work() as book:
        who, trip = _check(office, book, caller, trip_id)
        if not who.organiser and not trip.is_going(who.id):
            raise Refusal(403, "Only organisers and people going on the trip can read its menu.", "not_going")
        if not _meals(office, trip):
            raise Refusal(409, "This trip has no meals planned, so there is no menu.", "no_meals")
        row = Entry(audit.MENU, who.id, trip.id, {"menu": menu(office, book, trip, who)})
        post = office.post
        fields = {"name": who.name, **post._cells(office.record, trip, row, who)}
        return {"text": post._slip(audit.MENU, who.email, [], fields)["body"]}
