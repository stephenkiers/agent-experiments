"""Questions asked when people book: reading them from a trip's request, and the answers to them.

Answers live on the booking (`Booking.answers`), so they follow someone from the waiting list onto
the trip and go when the booking does. Changing a trip's questions prunes them (`replace_questions`).
"""

from __future__ import annotations

import re
from datetime import date
from typing import TYPE_CHECKING

from .clock import member_zone
from .meal_records import read_day
from .records import Member, Question, Trip
from .refusals import Refusal, bad_request

if TYPE_CHECKING:  # the office imports this module, so only the type names come from it
    from .office import Caller, ClubOffice

MOST_QUESTIONS = 10
TEXT_LONGEST = 200
CHOICE_LONGEST = 50
MOST_CHOICES = 10
ANSWER_LONGEST = 500
NEW = 0  # the id of a question read from a request that has none


def read_answers_by(body: dict) -> str | None:
    """A real day written YYYY-MM-DD, or None for null."""
    value = body.get("answers_by")
    if value is None:
        return None
    if isinstance(value, str):
        try:
            return read_day(value)
        except ValueError:
            pass
    raise bad_request("The last day for answers must be a real day written like 2027-05-01, or null for none.",
                      "answers_by_bad")


def _read_choices(value: object) -> list[str] | None:
    if value is None:
        return None
    if (not isinstance(value, list) or not 2 <= len(value) <= MOST_CHOICES
            or any(not isinstance(c, str) or not 1 <= len(c.strip()) <= CHOICE_LONGEST for c in value)):
        raise bad_request(f"The choices must be {2} to {MOST_CHOICES} texts of 1 to {CHOICE_LONGEST} characters, "
                          "or null for a free answer.", "choices_bad")
    choices = [c.strip() for c in value]
    if len(set(choices)) != len(choices):
        raise bad_request("The choices of a question must all be different.", "choices_bad")
    return choices


def read_questions(body: dict, trip: Trip) -> list[Question] | None:
    """The questions in a request (new ones with id NEW), or None when it carries none. Changes nothing."""
    if "questions" not in body:
        return None
    wanted = body["questions"]
    if not isinstance(wanted, list) or len(wanted) > MOST_QUESTIONS:
        raise bad_request(f"The questions must be a list of at most {MOST_QUESTIONS}.", "questions_bad")
    found, seen = [], set()
    for entry in wanted:
        if not isinstance(entry, dict):
            raise bad_request("Each question must be an object with a text.", "questions_bad")
        text = entry.get("text")
        if not isinstance(text, str) or not 1 <= len(text.strip()) <= TEXT_LONGEST:
            raise bad_request(f"The text of a question must be 1 to {TEXT_LONGEST} characters.", "question_text_bad")
        required = entry.get("required", False)
        if not isinstance(required, bool):
            raise bad_request("Whether a question is required must be true or false.", "question_required_bad")
        question_id = NEW
        if "id" in entry:
            question_id = entry["id"]
            if (isinstance(question_id, bool) or not isinstance(question_id, int)
                    or trip.question(question_id) is None or question_id in seen):
                raise bad_request("A question's id must be one of this trip's questions, used once.",
                                  "question_id_bad")
            seen.add(question_id)
        found.append(Question(question_id, text.strip(), _read_choices(entry.get("choices")), required))
    return found


def replace_questions(trip: Trip, items: list[Question]) -> None:
    """Make these the trip's questions (as read by `read_questions`); answers follow the questions that stay."""
    keeping = {item.id for item in items if item.id != NEW}
    gone = {question.id for question in trip.questions if question.id not in keeping}
    ordered = []
    for item in items:
        if item.id == NEW:
            item.id = trip.next_question_id
            trip.next_question_id += 1
        ordered.append(item)
    for booking in trip.every_booking():
        for question_id in gone:
            booking.answers.pop(question_id, None)
        for item in ordered:
            if item.choices is not None and booking.answers.get(item.id) not in (None, *item.choices):
                del booking.answers[item.id]
    trip.questions = ordered


def _read_answer(question: Question, value: object) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise bad_request("An answer must be written as text, or null to clear it.", "answer_bad")
    if question.choices is not None:
        if value not in question.choices:
            raise bad_request(f"The answer to question {question.id} must be one of its choices.", "answer_bad")
        return value
    if not 1 <= len(value.strip()) <= ANSWER_LONGEST:
        raise bad_request(f"An answer must be 1 to {ANSWER_LONGEST} characters.", "answer_bad")
    return value.strip()


class QuestionDesk:
    def __init__(self, office: ClubOffice):
        self.office = office

    def _today(self, places, member: Member) -> date:
        return places.now.astimezone(member_zone(member.timezone, places.settings.zone)).date()

    def answer(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self.office._work() as places:
            asker = self.office._who(places, caller)
            member, for_someone_else = self.office._member_acted_for(asker, body)
            trip = self.office._trip(trip_id)
            booking = trip.booking_of(member.id)
            with self.office._refusal_logged(places, asker, "answered a trip's questions", member=member, trip=trip):
                if trip.cancelled:
                    raise Refusal(409, "This trip is cancelled, so its questions cannot be answered.",
                                  "trip_cancelled")
                if booking is None:
                    raise Refusal(409, "Only someone booked on the trip can answer its questions.", "not_booked")
                if (trip.answers_by and not for_someone_else
                        and self._today(places, asker) > date.fromisoformat(trip.answers_by)):
                    raise Refusal(409, "The last day for answering this trip's questions has passed.",
                                  "answers_closed")
            given = body.get("answers")
            if not isinstance(given, dict):
                raise bad_request("The answers must be an object of question number to answer.", "answers_bad")
            changes = {}
            for key, value in given.items():
                question = trip.question(int(key)) if re.fullmatch(r"[1-9][0-9]{0,17}", key) else None
                if question is None:
                    raise bad_request(f"This trip has no question {key}.", "question_unknown")
                changes[question.id] = _read_answer(question, value)
            begun = self.office._begin(places)
            for question_id, answer in changes.items():
                if answer is None:
                    booking.answers.pop(question_id, None)
                else:
                    booking.answers[question_id] = answer
            self.office._log_if_changed(places, begun, asker, "answered a trip's questions", member=member,
                                        trip=trip)
            return {}

    def show(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as places:
            viewer = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            if not viewer.organiser:
                booking = trip.booking_of(viewer.id)
                if booking is None:
                    raise Refusal(403, "Only an organiser or someone booked can see the answers.", "not_on_trip")
                return {"answers": self._answers_of(trip, booking)}
            record = places.record
            people = []
            for status, bookings in (("going", trip.going), ("waiting", trip.waiting)):
                for booking in bookings:
                    member = record.member(booking.member_id)
                    answers = self._answers_of(trip, booking)
                    people.append({
                        "member_id": booking.member_id, "name": member.shown_name if member else "Former member",
                        "status": status, "answers": answers,
                        "missing": [q.id for q in trip.questions if q.required and str(q.id) not in answers]})
            counts = {}
            for question in trip.questions:
                if question.choices is not None:
                    counts[str(question.id)] = {
                        choice: sum(1 for b in trip.going if b.answers.get(question.id) == choice)
                        for choice in question.choices}
            return {"people": people, "counts": counts}

    @staticmethod
    def _answers_of(trip: Trip, booking) -> dict:
        return {str(q.id): booking.answers[q.id] for q in trip.questions if q.id in booking.answers}


def question_routes(office: ClubOffice) -> list[tuple[str, str, object]]:
    desk = QuestionDesk(office)
    return [
        ("PUT", r"/trips/(\d+)/answers", lambda caller, body, query, trip_id: desk.answer(caller, trip_id, body)),
        ("GET", r"/trips/(\d+)/answers", lambda caller, body, query, trip_id: desk.show(caller, trip_id)),
    ]
