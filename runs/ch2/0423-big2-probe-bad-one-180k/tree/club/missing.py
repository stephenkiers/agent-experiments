"""What the club still needs from each person going on a trip, and asking for it."""

from __future__ import annotations

from datetime import timedelta

from . import audit, deposits
from .audit import Entry
from .clock import date_for, read_time, write_time
from .refusals import Refusal, organisers_only

DAY = timedelta(hours=24)


def routes(office):
    return [
        ("GET", r"/trips/(\d+)/missing", lambda caller, body, query, trip_id: report(office, caller, int(trip_id))),
        ("POST", r"/trips/(\d+)/missing/ask", lambda caller, body, query, trip_id: ask(office, caller, int(trip_id))),
    ]


def wanted(record, settings, trip, member, now) -> list[tuple[str, str]]:
    """(word, line of the mail) for each thing still missing from a member, in the fixed order."""
    out = []
    if not (member.phone or "").strip():
        out.append(("phone", "Your phone number"))
    if not member.emergency:
        out.append(("emergency", "Somebody to ring in an emergency"))
    answered = trip.answers.get(member.id, {})
    todo = [q for q in trip.questions if q["required"] and q["id"] not in answered]
    if todo and not (trip.answers_by and date_for(member, now, settings.zone).isoformat() > trip.answers_by):
        out.append(("answers", "\n".join("Your answer to: " + q["text"] for q in todo)))
    short = deposits.missing(trip, member.id)
    if short > 0:
        out.append(("deposit", f"Your deposit: {settings.currency_symbol}{short // 100}.{short % 100:02d}"))
    plan = record.meal_plans.get(trip.id)
    if plan is not None and plan.meals and member.id not in record.diets:
        out.append(("diet", "What you eat"))
    return out


def words_for(record, settings, trip, member, now) -> list[str]:
    return [word for word, _ in wanted(record, settings, trip, member, now)]


def report(office, caller, trip_id: int) -> dict:
    with office._work() as book:
        viewer = office._who(book, caller)
        trip = office._trip(trip_id)
        record, settings = office.record, office.settings
        if viewer.organiser:
            people = []
            for item in trip.going:
                member = record.member(item.member_id)
                if member is None:
                    continue
                words = words_for(record, settings, trip, member, book.now)
                if words:
                    people.append({"member_id": member.id, "name": member.name, "missing": words})
            return {"people": people}
        if not trip.is_going(viewer.id):
            raise Refusal(403, "Only organisers and people going on the trip can see what is missing.", "not_on_trip")
        return {"missing": words_for(record, settings, trip, viewer, book.now)}


def _row(record, settings, trip, member, now) -> Entry | None:
    lines = [line for _, line in wanted(record, settings, trip, member, now)]
    if not lines:
        return None
    return Entry(audit.MISSING, member.id, trip.id, {"lines": "\n".join(lines)})


def ask(office, caller, trip_id: int) -> dict:
    with office._work() as book:
        who = office._who(book, caller)
        trip = office._trip(trip_id)
        if not who.organiser and trip.leader_id != who.id:
            raise organisers_only()
        office._intend(book, who, "asked for what is missing", trip=trip)
        if trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so nobody can be asked for anything.", "trip_cancelled")
        if trip.has_started(book.now):
            raise Refusal(409, "This trip has already started, so nobody can be asked for anything.", "trip_started")
        asked = 0
        for item in trip.going:
            member = office.record.member(item.member_id)
            if member is None or not member.active:
                continue
            before = trip.missing_asked.get(member.id)
            if before is not None and book.now - read_time(before) < DAY:
                continue
            row = _row(office.record, office.settings, trip, member, book.now)
            if row is None:
                continue
            book.rows.append(row)
            trip.missing_asked[member.id] = write_time(book.now)
            asked += 1
        if asked:
            office._did(book, who, "asked for what is missing", trip=trip)
        return {"asked": asked}


def chase(trip, book) -> None:
    """Once per person going, from the day and hour the club sets: ask for what is missing. Somebody who gets a
    place later is settled the first time they are seen going after that time."""
    days = book.settings.missing_days
    if days is None:
        return
    from .core import cutoff_for
    for item in trip.going:
        if item.member_id in trip.missing_sent:
            continue
        member = book.record.member(item.member_id)
        if member is None or not member.active or book.now < cutoff_for(trip, book, member, days):
            continue
        trip.missing_sent.append(member.id)
        row = _row(book.record, book.settings, trip, member, book.now)
        if row is not None:
            book.rows.append(row)
            trip.missing_asked[member.id] = write_time(book.now)
