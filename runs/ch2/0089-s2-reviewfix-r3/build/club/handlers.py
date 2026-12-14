"""Translate requests into calls on the rules, and the results into replies. No rules here."""
from dataclasses import dataclass
from http import HTTPStatus
from typing import Callable, Dict, List, Mapping, Optional, Tuple

from . import auth, bookings, members, trips
from .clock import local_short, to_iso
from .limits import FAILURES_PAGE, LOG_PAGE, MEMBERS_PAGE, TRIPS_PAGE
from .models import Booking, BookingStatus, LogEntry, Mail, MailState, Member, Seat, Trip
from .parsing import (parse_booking_request, parse_cancellation, parse_include_past,
                      parse_log_query, parse_login, parse_login_request, parse_logout,
                      parse_member_changes, parse_new_member, parse_new_trip,
                      parse_trip_changes)
from .unit import Unit

Json = Dict[str, object]
Reply = Tuple[HTTPStatus, Json]


@dataclass(frozen=True)
class Call:
    """The parts of an HTTP request that a handler may use."""
    ids: Tuple[int, ...]          # numbers from the path
    body: Mapping[str, object]
    query: Mapping[str, str]
    session: str
    status_report: Callable[[], Json]


def _ok(body: Optional[Json] = None) -> Reply:
    return HTTPStatus.OK, body or {}


# --- logging in ----------------------------------------------------------------------------

def request_link(unit: Unit, call: Call) -> Reply:
    auth.request_login_link(unit, parse_login_request(call.body))
    return _ok({"message": "If that address belongs to a member, a link is on its way."})


def log_in(unit: Unit, call: Call) -> Reply:
    session, member = auth.log_in(unit, parse_login(call.body))
    return _ok({"session": session, "member_id": member.id, "organiser": member.organiser})


def log_out(unit: Unit, call: Call) -> Reply:
    auth.log_out(unit, call.session, parse_logout(call.body))
    return _ok()


# --- members -------------------------------------------------------------------------------

def _member_view(member: Member) -> Json:
    return {"id": member.id, "email": member.email, "name": member.name, "phone": member.phone,
            "organiser": member.organiser, "active": member.active}


def list_members(unit: Unit, call: Call) -> Reply:
    found = unit.repo.members(MEMBERS_PAGE + 1)
    return _ok({"members": [_member_view(m) for m in found[:MEMBERS_PAGE]],
                "truncated": len(found) > MEMBERS_PAGE})


def add_member(unit: Unit, call: Call) -> Reply:
    member_id = members.add_member(unit, parse_new_member(call.body))
    return HTTPStatus.CREATED, {"id": member_id}


def change_member(unit: Unit, call: Call) -> Reply:
    members.change_member(unit, call.ids[0], parse_member_changes(call.body))
    return _ok()


def remove_member(unit: Unit, call: Call) -> Reply:
    members.remove_member(unit, call.ids[0])
    return _ok()


# --- trips ---------------------------------------------------------------------------------

def _booking_view(unit: Unit, booking: Booking) -> Json:
    view: Json = {"status": booking.status.value}
    if booking.status is BookingStatus.WAITING:
        view["position"] = bookings.waiting_position(unit, booking)
        if booking.accept_from is not None and unit.now < booking.accept_from:
            view["accept_from"] = to_iso(booking.accept_from)
    if booking.guests:
        view["guest_name"] = ", ".join(booking.guests)
    return view


def _trip_summary(unit: Unit, trip: Trip) -> Json:
    assert unit.actor is not None
    mine = unit.repo.booking(trip.id, unit.actor.id)
    taken = bookings.places_taken(unit, trip.id)
    return {
        "id": trip.id, "title": trip.title, "starts_at": to_iso(trip.starts_at),
        "starts_at_local": local_short(trip.starts_at, unit.settings.zone),
        "places": trip.places, "places_taken": taken, "going_count": taken,
        "cancelled": trip.cancelled,
        "contacts": [c.id for c in unit.repo.contacts(trip.id)],
        "you": _booking_view(unit, mine) if mine else None}


def _organiser_seat(seat: Seat) -> Json:
    guests = list(seat.booking.guests)
    return {"member_id": seat.member.id, "name": seat.member.name, "phone": seat.member.phone,
            "guests": guests, "guest_name": ", ".join(guests) or None}


def _short_name(name: str) -> str:
    """'Mary Jane O'Brien' is shown to other members as 'Mary O.'"""
    parts = name.split()
    return parts[0] if len(parts) == 1 else f"{parts[0]} {parts[-1][0].upper()}."


def _organiser_detail(unit: Unit, trip: Trip) -> Json:
    return {status.value: [_organiser_seat(s) for s in unit.repo.seats(trip.id, status)]
            for status in BookingStatus}


def _member_detail(unit: Unit, trip: Trip) -> Json:
    """Only those with a place see who else is going: no ids, phones or guest names."""
    assert unit.actor is not None
    seats = unit.repo.seats(trip.id, BookingStatus.GOING)
    if all(s.member.id != unit.actor.id for s in seats):
        return {}
    return {"going": [{"name": _short_name(s.member.name), "guests": len(s.booking.guests)}
                      for s in seats if s.member.id != unit.actor.id]}


def list_trips(unit: Unit, call: Call) -> Reply:
    if parse_include_past(call.query):
        found = unit.repo.latest_trips(TRIPS_PAGE + 1)
        shown, truncated = found[-TRIPS_PAGE:], len(found) > TRIPS_PAGE
    else:
        found = unit.repo.upcoming_trips(unit.now, TRIPS_PAGE + 1)
        shown, truncated = found[:TRIPS_PAGE], len(found) > TRIPS_PAGE
    return _ok({"trips": [_trip_summary(unit, t) for t in shown], "truncated": truncated})


def show_trip(unit: Unit, call: Call) -> Reply:
    assert unit.actor is not None
    trip = bookings.require_trip(unit, call.ids[0])
    detail = _organiser_detail if unit.actor.organiser else _member_detail
    return _ok({**_trip_summary(unit, trip), **detail(unit, trip)})


def create_trip(unit: Unit, call: Call) -> Reply:
    return HTTPStatus.CREATED, {"id": trips.create_trip(unit, parse_new_trip(call.body))}


def change_trip(unit: Unit, call: Call) -> Reply:
    trips.change_trip(unit, call.ids[0], parse_trip_changes(call.body))
    return _ok()


def cancel_trip(unit: Unit, call: Call) -> Reply:
    trips.cancel_trip(unit, call.ids[0], parse_cancellation(call.body))
    return _ok()


def sign_up(unit: Unit, call: Call) -> Reply:
    booking = bookings.sign_up(unit, call.ids[0], parse_booking_request(call.body))
    return _ok(_booking_view(unit, booking))


def accept_place(unit: Unit, call: Call) -> Reply:
    booking = bookings.accept_free_place(unit, call.ids[0], parse_booking_request(call.body))
    return _ok(_booking_view(unit, booking))


def drop_out(unit: Unit, call: Call) -> Reply:
    bookings.drop_out(unit, call.ids[0], parse_booking_request(call.body))
    return _ok()


# --- for organisers ------------------------------------------------------------------------

def _log_view(unit: Unit, entry: LogEntry) -> Json:
    return {"id": entry.id, "at": to_iso(entry.at),
            "at_local": local_short(entry.at, unit.settings.zone),
            "action": entry.action.value, "actor_id": entry.actor_id,
            "actor_name": entry.actor_name, "member_id": entry.member_id,
            "member_name": entry.member_name, "trip_id": entry.trip_id,
            "trip_title": entry.trip_title, "detail": entry.detail}


def read_log(unit: Unit, call: Call) -> Reply:
    wanted = parse_log_query(call.query)
    found = unit.repo.log_entries(wanted.trip_id, wanted.member_id, wanted.before, LOG_PAGE + 1)
    shown: List[LogEntry] = found[-LOG_PAGE:]
    return _ok({"log": [_log_view(unit, e) for e in shown], "truncated": len(found) > LOG_PAGE})


def _failure_view(unit: Unit, mail: Mail) -> Json:
    """Bodies are not shown: they are the member's own."""
    member = None if mail.member_id is None else unit.repo.member(mail.member_id)
    return {"id": mail.id, "to": member.email if member else mail.to_addr,
            "kind": mail.kind.value, "subject": mail.subject, "trip_id": mail.trip_id,
            "created_at": to_iso(mail.created_at),
            "last_attempt_at": to_iso(mail.last_attempt_at) if mail.last_attempt_at else None,
            "attempts": mail.attempts, "error": mail.last_error,
            "will_retry": mail.state is MailState.PENDING}


def mail_failures(unit: Unit, call: Call) -> Reply:
    found = unit.repo.failed_mail(FAILURES_PAGE + 1)
    shown = list(reversed(found[:FAILURES_PAGE]))
    return _ok({"failures": [_failure_view(unit, m) for m in shown],
                "truncated": len(found) > FAILURES_PAGE})


def status(unit: Unit, call: Call) -> Reply:
    return _ok(call.status_report())
