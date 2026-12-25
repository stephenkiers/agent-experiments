"""What we still need from people going: a phone number, an emergency contact, answers, a deposit and
what they eat. Worked out whenever it is asked for, so the list, the mail and the reminder agree.

A mail of kind `missing` is sent by hand (`POST /trips/{id}/missing/ask`, at most once in 24 hours to
one person for one trip) and, with the `missing_days` setting, once per person and trip on its own
(`Trip.missing_noted`). `Trip.missing_asked` holds when each person last had such a mail.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from . import notices as tell
from .clock import member_zone
from .deposit_watch import deposit_missing
from .money import show_amount
from .notices import Notice
from .records import ClubRecord, Member, Trip
from .settings import ClubSettings

PHONE, EMERGENCY, ANSWERS, DEPOSIT, DIET = "phone", "emergency", "answers", "deposit", "diet"
ASK_AGAIN_AFTER = timedelta(hours=24)


def _one_line(text: str) -> str:
    return " ".join(text.split())


def _open_questions(trip: Trip, member: Member | None, member_id: int, now: datetime, settings: ClubSettings) -> list:
    """Required questions this person has not answered and can still answer."""
    booking = trip.booking_of(member_id)
    if booking is None or trip.cancelled:
        return []
    if trip.answers_by:
        zone = member_zone(member.timezone if member else None, settings.zone)
        if now.astimezone(zone).date() > date.fromisoformat(trip.answers_by):
            return []
    return [q for q in trip.questions if q.required and q.id not in booking.answers]


def missing_lines(record: ClubRecord, settings: ClubSettings, trip: Trip, member_id: int,
                  now: datetime) -> list[tuple[str, str]]:
    """(word, line of the mail) for each thing missing from this person, in the fixed order."""
    member = record.member(member_id)
    found: list[tuple[str, str]] = []
    if member is None or not member.phone.strip():
        found.append((PHONE, "Your phone number"))
    if member is None or not member.emergency:
        found.append((EMERGENCY, "Somebody to ring in an emergency"))
    for question in _open_questions(trip, member, member_id, now, settings):
        found.append((ANSWERS, "Your answer to: " + _one_line(question.text)))
    owed = deposit_missing(record, trip, member_id)
    if owed > 0:
        found.append((DEPOSIT, "Your deposit: " + show_amount(owed, settings.currency_symbol)))
    plan = record.meal_plans.get(trip.id)
    if plan is not None and plan.meals and member_id not in record.diets:
        found.append((DIET, "What you eat"))
    return found


def words_missing(record: ClubRecord, settings: ClubSettings, trip: Trip, member_id: int, now: datetime) -> list[str]:
    words: list[str] = []
    for word, _ in missing_lines(record, settings, trip, member_id, now):
        if word not in words:
            words.append(word)
    return words


def missing_text(record: ClubRecord, settings: ClubSettings, trip: Trip, member_id: int, now: datetime) -> str:
    return "\n".join(line for _, line in missing_lines(record, settings, trip, member_id, now))


def missing_time(trip: Trip, record: ClubRecord, settings: ClubSettings, member_id: int) -> datetime | None:
    """When this member's mail falls due: `missing_days` before the trip's day at `reminder_hour`, where they are."""
    if settings.missing_days is None:
        return None
    member = record.member(member_id)
    zone = member_zone(member.timezone if member else None, settings.zone)
    try:
        day = trip.starts_at.astimezone(trip.date_zone(zone)).date() - timedelta(days=settings.missing_days)
        local = datetime(day.year, day.month, day.day, settings.reminder_hour, tzinfo=zone)
        return local.astimezone(trip.starts_at.tzinfo)
    except (OverflowError, ValueError):
        return None


def can_be_mailed(record: ClubRecord, member_id: int) -> bool:
    member = record.member(member_id)
    return member is not None and member.active


def mark_asked(trip: Trip, member_id: int, now: datetime) -> None:
    trip.missing_asked[member_id] = now


def asked_lately(trip: Trip, member_id: int, now: datetime) -> bool:
    at = trip.missing_asked.get(member_id)
    return at is not None and now - at < ASK_AGAIN_AFTER


def ask_by_hand(trip: Trip, record: ClubRecord, settings: ClubSettings, now: datetime,
                notices: list[Notice], left_out: int | None = None) -> int:
    """Mail each person going who is missing something and was not mailed in the last 24 hours.

    `left_out` is the one who asked, when they do not want copies of what they do themselves."""
    asked = 0
    for booking in list(trip.going):
        member_id = booking.member_id
        if (member_id == left_out or not can_be_mailed(record, member_id) or asked_lately(trip, member_id, now)
                or not missing_lines(record, settings, trip, member_id, now)):
            continue
        mark_asked(trip, member_id, now)
        notices.append(Notice(tell.MISSING, member_id, trip.id))
        asked += 1
    return asked


def send_due(trip: Trip, record: ClubRecord, settings: ClubSettings, now: datetime, notices: list[Notice]) -> None:
    """Once per person and trip, from the due time on: whoever has nothing missing then is never written to."""
    for booking in list(trip.going):
        member_id = booking.member_id
        if member_id in trip.missing_noted:
            continue
        due = missing_time(trip, record, settings, member_id)
        if due is None or now < due:
            continue
        trip.missing_noted.append(member_id)
        if can_be_mailed(record, member_id) and missing_lines(record, settings, trip, member_id, now):
            mark_asked(trip, member_id, now)
            notices.append(Notice(tell.MISSING, member_id, trip.id))
