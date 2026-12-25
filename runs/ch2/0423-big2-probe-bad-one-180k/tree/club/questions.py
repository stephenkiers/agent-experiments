"""Questions we ask when people book: set on a trip by organisers, answered by those booked."""

from __future__ import annotations

from . import checks
from .clock import date_for
from .meal_input import day
from .records import Trip
from .refusals import Refusal, bad_request, not_found

MISSING = checks.MISSING
_BAD = ("Questions must be a list of up to 10, each with text of 1 to 200 characters, optional choices "
        "(2 to 10 different texts of 1 to 50 characters) and an optional true or false required.")


def _line(value, low: int, high: int) -> bool:
    return isinstance(value, str) and low <= len(value.strip()) <= high


def read(body: dict, known_ids=None):
    """The questions in a request, or MISSING. Each is {"id" or None, "text", "choices", "required"}.
    `known_ids` are the ids that exist on the trip; none for a new trip."""
    value = body.get("questions", MISSING)
    if value is MISSING:
        return value
    if not isinstance(value, list) or len(value) > 10:
        raise bad_request(_BAD, "questions_bad")
    out, seen = [], set()
    for item in value:
        if not isinstance(item, dict):
            raise bad_request(_BAD, "questions_bad")
        text, choices, required = item.get("text"), item.get("choices"), item.get("required", False)
        qid = item.get("id")
        if qid is not None:
            if isinstance(qid, bool) or not isinstance(qid, int) or qid not in (known_ids or ()) or qid in seen:
                raise bad_request("A question's id must be one the trip has, used once.", "question_id_bad")
            seen.add(qid)
        if not _line(text, 1, 200) or not isinstance(required, bool):
            raise bad_request(_BAD, "questions_bad")
        if choices is not None:
            if not isinstance(choices, list) or not 2 <= len(choices) <= 10 \
                    or any(not _line(one, 1, 50) for one in choices):
                raise bad_request(_BAD, "questions_bad")
            choices = [one.strip() for one in choices]
            if len(set(choices)) != len(choices):
                raise bad_request(_BAD, "questions_bad")
        out.append({"id": qid, "text": text.strip(), "choices": choices, "required": required})
    return out


def answers_by(body: dict):
    if "answers_by" not in body:
        return MISSING
    return day(body["answers_by"], "last day for answers")


def install(trip: Trip, items: list) -> None:
    """Replace the trip's questions, keeping the answers of those that stay."""
    old = {q["id"]: q for q in trip.questions}
    fresh = []
    for item in items:
        qid = item["id"]
        if qid is None:
            qid = trip.next_question_id
            trip.next_question_id += 1
        fresh.append({"id": qid, "text": item["text"], "choices": item["choices"], "required": item["required"]})
    trip.questions = fresh
    sweep(trip)


def copy(old: Trip) -> tuple[list, int]:
    """The questions of another trip, numbered again from 1 and with no answers."""
    items = [{"id": n, "text": q["text"], "choices": list(q["choices"]) if q["choices"] else None,
              "required": q["required"]} for n, q in enumerate(old.questions, 1)]
    return items, len(items) + 1


def shown(trip: Trip) -> list:
    return [{"id": q["id"], "text": q["text"], "choices": list(q["choices"]) if q["choices"] else None,
             "required": q["required"]} for q in trip.questions]


def sweep(trip: Trip) -> None:
    """Answers go with a booking, with a question, or with a choice that was taken away."""
    booked = {item.member_id for item in [*trip.going, *trip.waiting]}
    by_id = {q["id"]: q for q in trip.questions}
    for member_id in list(trip.answers):
        if member_id not in booked:
            del trip.answers[member_id]
            continue
        kept = {}
        for qid, text in trip.answers[member_id].items():
            q = by_id.get(qid)
            if q is not None and (not q["choices"] or text in q["choices"]):
                kept[qid] = text
        if kept:
            trip.answers[member_id] = kept
        else:
            del trip.answers[member_id]


def routes(office):
    return [
        ("PUT", r"/trips/(\d+)/answers", lambda caller, body, query, trip_id: put(office, caller, trip_id, body)),
        ("GET", r"/trips/(\d+)/answers", lambda caller, body, query, trip_id: get(office, caller, trip_id)),
    ]


def put(office, caller, trip_id: int, body: dict) -> dict:
    with office._work() as book:
        asker = office._who(book, caller)
        trip = office._trip(trip_id)
        member, other = office._member_acted_for(asker, body)
        given = body.get("answers")
        if not isinstance(given, dict):
            raise bad_request('Please give "answers" as an object of question number to answer.', "answers_bad")
        by_id = {q["id"]: q for q in trip.questions}
        parsed = {}
        for key, value in given.items():
            if not isinstance(key, str) or not key.isascii() or not key.isdigit() or int(key) not in by_id:
                raise bad_request("That question is not on this trip.", "question_unknown")
            q = by_id[int(key)]
            if value is None:
                parsed[q["id"]] = None
            elif not isinstance(value, str):
                raise bad_request("An answer must be text, or null to clear it.", "answer_bad")
            elif q["choices"]:
                if value not in q["choices"]:
                    raise bad_request("The answer must be one of the choices.", "answer_bad")
                parsed[q["id"]] = value
            else:
                if not 1 <= len(value.strip()) <= 500:
                    raise bad_request("An answer must be 1 to 500 characters.", "answer_bad")
                parsed[q["id"]] = value.strip()
        office._intend(book, asker, "answered questions for a member" if other else "answered questions",
                       member=member, trip=trip)
        if trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so its questions cannot be answered.", "trip_cancelled")
        if trip.lookup(member.id) is None:
            raise Refusal(409, "Only someone booked on the trip can answer its questions.", "not_booked")
        if trip.answers_by and not other:
            today = date_for(member, book.now, office.settings.zone).isoformat()
            if today > trip.answers_by:
                raise Refusal(409, "The last day for answers has passed.", "answers_closed")
        mine = dict(trip.answers.get(member.id, {}))
        for qid, value in parsed.items():
            if value is None:
                mine.pop(qid, None)
            else:
                mine[qid] = value
        if mine != trip.answers.get(member.id, {}):
            if mine:
                trip.answers[member.id] = mine
            else:
                trip.answers.pop(member.id, None)
            office._did(book, asker, "answered questions for a member" if other else "answered questions",
                        member=member, trip=trip)
        return {}


def get(office, caller, trip_id: int) -> dict:
    with office._work() as book:
        viewer = office._who(book, caller)
        trip = office._trip(trip_id)
        if not viewer.organiser:
            if trip.lookup(viewer.id) is None:
                raise Refusal(403, "Only organisers and people booked on the trip can see its answers.", "not_on_trip")
            return {"answers": {str(q): a for q, a in sorted(trip.answers.get(viewer.id, {}).items())}}
        people = []
        for status, rows in (("going", trip.going), ("waiting", trip.waiting)):
            for item in rows:
                person = office.record.member(item.member_id)
                have = trip.answers.get(item.member_id, {})
                people.append({"member_id": item.member_id,
                               "name": person.name if person else "Former member", "status": status,
                               "answers": {str(q): a for q, a in sorted(have.items())},
                               "missing": [q["id"] for q in trip.questions if q["required"] and q["id"] not in have]})
        counts = {}
        for q in trip.questions:
            if q["choices"]:
                row = {choice: 0 for choice in q["choices"]}
                for item in trip.going:
                    answer = trip.answers.get(item.member_id, {}).get(q["id"])
                    if answer in row:
                        row[answer] += 1
                counts[str(q["id"])] = row
        return {"people": people, "counts": counts}
