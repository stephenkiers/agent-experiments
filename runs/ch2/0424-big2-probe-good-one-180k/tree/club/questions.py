"""Questions a trip asks when people book, and the answers they give."""

from __future__ import annotations

from datetime import datetime, timedelta

from .clock import local_date
from .records import ClubRecord, Trip
from .refusals import Refusal, bad_request


def with_ids(trip: Trip, entries: list[dict]) -> list[dict]:
    """The wanted list with every entry numbered; an id the trip does not have is refused."""
    have = {q["id"] for q in trip.questions}
    made = trip.questions_made
    result = []
    for entry in entries:
        if entry["id"] is not None and entry["id"] not in have:
            raise bad_request("The trip has no question with that id.", "question_id_bad")
        if entry["id"] is None:
            made += 1
        result.append({**entry, "id": entry["id"] if entry["id"] is not None else made})
    return result


def replace(trip: Trip, entries: list[dict]) -> None:
    """Make `entries` (from `with_ids`) the trip's questions; answers follow the questions that stay."""
    made = max([trip.questions_made] + [q["id"] for q in entries])
    by_id = {q["id"]: q for q in entries}
    for member_id in list(trip.answers):
        kept = {}
        for number, reply in trip.answers[member_id].items():
            question = by_id.get(number)
            if question is not None and (question["choices"] is None or reply in question["choices"]):
                kept[number] = reply
        if kept:
            trip.answers[member_id] = kept
        else:
            del trip.answers[member_id]
    trip.questions = [dict(q) for q in entries]
    trip.questions_made = made


def start_with(trip: Trip, entries: list[dict]) -> None:
    replace(trip, with_ids(trip, entries))


def view(trip: Trip) -> list[dict]:
    return [{"id": q["id"], "text": q["text"], "choices": None if q["choices"] is None else list(q["choices"]),
             "required": q["required"]} for q in trip.questions]


def copy_of(trip: Trip) -> list[dict]:
    """The questions for a copy of the trip: the same, numbered afresh."""
    return [{"id": None, "text": q["text"], "required": q["required"],
             "choices": None if q["choices"] is None else list(q["choices"])}
            for q in trip.questions]


def check_answers(trip: Trip, given: object) -> dict[int, str | None]:
    if not isinstance(given, dict):
        raise bad_request("Please give the answers as an object of question number and answer.", "answers_bad")
    result: dict[int, str | None] = {}
    for key, reply in given.items():
        question = next((q for q in trip.questions if str(q["id"]) == str(key)), None)
        if question is None:
            raise bad_request(f"The trip has no question {key}.", "question_unknown")
        if reply is None:
            result[question["id"]] = None
        elif not isinstance(reply, str):
            raise bad_request("An answer must be text, or null to clear it.", "answer_bad")
        elif question["choices"] is not None:
            if reply not in question["choices"]:
                raise bad_request(f"The answer to question {key} must be one of its choices.", "answer_bad")
            result[question["id"]] = reply
        elif not 1 <= len(reply.strip()) <= 500:
            raise bad_request("An answer must be 1 to 500 characters.", "answer_bad")
        else:
            result[question["id"]] = reply.strip()
    return result


def keep(trip: Trip, member_id: int, replies: dict[int, str | None]) -> None:
    mine = trip.answers.setdefault(member_id, {})
    for number, reply in replies.items():
        if reply is None:
            mine.pop(number, None)
        else:
            mine[number] = reply
    if not mine:
        del trip.answers[member_id]


def too_late(trip: Trip, member, now: datetime, zone) -> bool:
    return trip.answers_by is not None and local_date(now, member, zone).isoformat() > trip.answers_by


def missing(trip: Trip, member_id: int) -> list[int]:
    mine = trip.answers.get(member_id, {})
    return [q["id"] for q in trip.questions if q["required"] and q["id"] not in mine]


def counts(trip: Trip) -> dict[str, dict[str, int]]:
    result = {}
    for q in trip.questions:
        if q["choices"] is None:
            continue
        tally = {choice: 0 for choice in q["choices"]}
        for booking in trip.going:
            reply = trip.answers.get(booking.member_id, {}).get(q["id"])
            if reply in tally:
                tally[reply] += 1
        result[str(q["id"])] = tally
    return result


def drop_answers_of_people_not_booked(record: ClubRecord) -> None:
    for trip in record.trips.values():
        for member_id in list(trip.answers):
            member = record.member(member_id)
            if trip.booking_of(member_id) is None or member is None or not member.active:
                del trip.answers[member_id]
