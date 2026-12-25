"""The wording of the club's mail, and who each mail goes to.

Every mail has a kind; the kind picks a subject and a body from WORDING. A name in curly brackets is
filled in from the trip, the member and whatever the rules add for that kind of mail.
"""

from __future__ import annotations

from datetime import datetime

from . import audit
from .clock import club_time_text
from .records import ClubRecord, Member, Trip
from .settings import ClubSettings

GREETING = "Hello {name},"

WORDING = {
    audit.LOGIN: (
        "Your link to log in to {club_name}",
        "Here is your link to log in:\n\n{link}\n\nIt works for 7 days, as often as you like."),
    audit.REMINDER: (
        "Reminder: {trip_title} on {trip_time}",
        "This is a reminder that you have a place on {trip_title}, {trip_time}.\n\n"
        "If you can no longer come, please drop out so someone waiting can have your place."),
    audit.MOVED_UP: (
        "You have a place on {trip_title}",
        "A place came free and it is yours: you are going on {trip_title}, {trip_time}.\n\n"
        "If you can no longer come, please drop out."),
    audit.BOOKED: (
        "You are signed up for {trip_title}",
        "An organiser has signed you up for {trip_title}, {trip_time}. You have a place."),
    audit.PUT_ON_WAITING: (
        "You are on the waiting list for {trip_title}",
        "An organiser has put you on the waiting list for {trip_title}, {trip_time}. "
        "You are number {position}."),
    audit.DROPPED: (
        "You are no longer signed up for {trip_title}",
        "An organiser has taken you off {trip_title}, {trip_time}."),
    audit.HELD_OFFER: (
        "A place on {trip_title} is held for you",
        "One place has come free on {trip_title}, {trip_time}. It is held for you until {until}. "
        "There is room for you but not your guest."),
    audit.OPEN_OFFER: (
        "A place has come free on {trip_title}",
        "A place has come free on {trip_title}, {trip_time}. Everyone waiting has been told; "
        "the first to accept it gets it."),
    audit.PLACE_TAKEN: (
        "The place on {trip_title} has gone",
        "The place that came free on {trip_title} has been taken. You are still on the waiting list."),
    audit.CANCELLED: (
        "{trip_title} is cancelled",
        "{trip_title}, {trip_time}, has been cancelled."),
    audit.CHANGED: (
        "{trip_title} has changed",
        "The details of {trip_title} have changed. It is now on {trip_time}."),
    audit.EMPTY_PLACE: (
        "A place on {trip_title} is still empty",
        "{trip_title}, {trip_time}, still has {free_places} empty place(s) and {waiting_count} people "
        "waiting. Nobody has taken it yet."),
    audit.ROOM_TOLD: (
        "Your room for {trip_title}",
        "For {trip_title}, {trip_time}, you are in {room}. Sharing with: {mates}."),
    audit.ROOM_MOVED: (
        "Your room for {trip_title} has changed",
        "For {trip_title} you have been moved to {room}. Sharing with: {mates}."),
    audit.OWE: (
        "You owe {amount} for {trip_title}",
        "The costs of {trip_title}, {trip_time}, are settled. Please pay {payee} {amount}."),
}


class _Blanks(dict):
    """A name that nobody filled in is left as it was written."""

    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


def time_for(member: Member | None, moment: datetime, settings: ClubSettings) -> str:
    """A time as this member reads it in a mail."""
    return club_time_text(moment, settings.zone)


def trip_contacts(record: ClubRecord, trip: Trip) -> list[Member]:
    """The organisers who look after a trip: the ones on its list who are still organisers."""
    people = []
    for member_id in trip.contacts:
        member = record.member(member_id)
        if member is not None and member.active and member.organiser:
            people.append(member)
    return people


def signature(record: ClubRecord, trip: Trip | None, settings: ClubSettings) -> str:
    """Mail is signed by the trip's contacts, or by the club when there are none."""
    if trip is None:
        return settings.club_name
    names = [member.name for member in trip_contacts(record, trip)]
    if len(names) > 2:
        return ", ".join(names[:-1]) + " and " + names[-1]
    return " and ".join(names) or settings.club_name


def fields_for(record: ClubRecord, trip: Trip | None, member: Member | None, settings: ClubSettings) -> dict:
    """What every mail can use, whatever its kind."""
    fields = {"club_name": settings.club_name, "name": member.name if member else ""}
    if trip is not None:
        fields.update({
            "trip_title": trip.title,
            "trip_time": time_for(member, trip.starts_at, settings),
            "free_places": trip.free_places(),
            "waiting_count": len(trip.waiting),
        })
    return fields


def write_mail(record: ClubRecord, kind: str, trip: Trip | None, member: Member | None,
               settings: ClubSettings, **details: object) -> tuple[str, str]:
    """(subject, body) of one mail to one person."""
    fields = _Blanks(fields_for(record, trip, member, settings))
    for key, value in details.items():
        fields[key] = time_for(member, value, settings) if isinstance(value, datetime) else value
    subject, text = WORDING[kind]
    parts = [GREETING, text, signature(record, trip, settings)]
    return subject.format_map(fields), "\n\n".join(parts).format_map(fields) + "\n"


def addresses(record: ClubRecord, kind: str, trip: Trip | None, member: Member | None,
              settings: ClubSettings) -> list[str]:
    """Where a mail goes: to the member it is about, or for the trip's contacts one each."""
    if kind != audit.EMPTY_PLACE:
        return [member.email] if member else []
    found = [contact.email for contact in trip_contacts(record, trip)]
    if not found and settings.club_contact:
        found = [settings.club_contact]
    return found
