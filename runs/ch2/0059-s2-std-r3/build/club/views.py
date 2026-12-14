"""What each caller is shown. Full names and phone numbers are for organisers only."""

from typing import TypeAlias

from club import rules
from club.action import Action
from club.bookings import Standing
from club.models import Booking, BookingStatus, Member, Trip

JsonValue: TypeAlias = bool | int | str | list["JsonValue"] | dict[str, "JsonValue"] | None
JsonObject = dict[str, JsonValue]


def trip_summary(trip: Trip, bookings: list[Booking]) -> JsonObject:
    return {
        "id": trip.id,
        "title": trip.title,
        "starts_at": trip.starts_at.isoformat().replace("+00:00", "Z"),
        "places": trip.places,
        "places_taken": rules.places_taken(bookings),
        "cancelled": trip.cancelled,
    }


def trip_detail(action: Action, trip: Trip, viewer: Member) -> JsonObject:
    """Organisers see everyone; a member with a place sees short names of those going.

    Raises sqlite3.Error from storage.
    """
    bookings = action.tx.bookings(trip.id)
    view = trip_summary(trip, bookings)
    going = [b for b in bookings if b.status is BookingStatus.GOING]
    if viewer.organiser:
        view["going"] = [_contact_card(action, b) for b in going]
        view["waiting"] = [_contact_card(action, b) for b in rules.waiting_list(bookings)]
        view["contacts"] = [m.id for m in action.tx.contacts(trip.id)]
    elif any(b.member_id == viewer.id for b in going):
        names: list[JsonValue] = []
        for booking in going:
            if booking.member_id != viewer.id:
                name = action.member(booking.member_id).name
                names.append({"name": rules.short_name(name)})
            if booking.guest_name is not None:
                names.append({"name": rules.short_name(booking.guest_name)})
        view["going"] = names
    return view


def _contact_card(action: Action, booking: Booking) -> JsonValue:
    member = action.member(booking.member_id)
    card: JsonObject = {"member_id": member.id, "name": member.name, "phone": member.phone}
    if booking.guest_name is not None:
        card["guest_name"] = booking.guest_name
    return card


def standing(value: Standing) -> JsonObject:
    view: JsonObject = {"status": value.status.value}
    if value.position is not None:
        view["position"] = value.position
    return view
