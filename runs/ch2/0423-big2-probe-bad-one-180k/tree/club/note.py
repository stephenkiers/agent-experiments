"""The joining note: the six things everyone asks a few days before a trip, in one mail."""

from __future__ import annotations

from .cabin_records import Hut
from .clock import read_time
from .records import ClubRecord, Member, Trip
from .refusals import Refusal


def _room_lines(record: ClubRecord, trip: Trip, member: Member) -> list[str]:
    booking = next(item for item in trip.going if item.member_id == member.id)
    if not booking.bed:
        return ["Room: no bed needed"]
    hut = trip.hut or Hut()
    room = None if hut.held else hut.assigned.get(member.id)
    if not room:
        return ["Room: not known yet"]
    order = {item.member_id: place for place, item in enumerate(trip.going)}
    mates = [record.member(m) for m in hut.occupants(room, order) if m != member.id]
    lines = [f"Room: {room}"]
    names = [person.shown_to(member) if person else "Former member" for person in mates]
    if names:
        lines.append("Sharing with: " + ", ".join(names))
    return lines


def _lift_lines(record: ClubRecord, trip: Trip, member: Member, when) -> list[str]:
    if any(car["driver_id"] == member.id for car in trip.cars):
        return ["Lift: you are driving"]
    car = trip.car_seat_of(member.id)
    if car is None:
        return []
    driver = record.member(car["driver_id"])
    name = driver.shown_to(member) if driver else "Former member"
    return [f"Lift: {name} from {car['from']} at {when(member, read_time(car['leaves_at']), trip)}"]


def text(record: ClubRecord, trip: Trip, member: Member, when) -> str:
    """The note for a member going on the trip; `when(member, moment)` writes a time as they read it."""
    leader = record.member(trip.leader_id) if trip.leader_id is not None else None
    lines = [f"When: {when(member, trip.starts_at, trip)}",
             f"Meet: {trip.meeting_point or 'to be told'}",
             f"Leader: {leader.shown_to(member) if leader else 'none'}"]
    lines += _room_lines(record, trip, member)
    lines += _lift_lines(record, trip, member, when)
    plan = record.meal_plans.get(trip.id)
    meals = sorted(plan.meals if plan else [], key=lambda meal: (meal.date is None, meal.date or ""))
    eating = [meal.name for meal in meals if member.id not in meal.skipped]
    lines.append("Meals: " + (", ".join(eating) if eating else "none"))
    mine = [duty["name"] for duty in trip.duties if member.id in duty["done_by"]]
    if mine:
        lines.append("Duties: " + ", ".join(mine))
    return "\n".join(lines)


def routes(office):
    return [("GET", r"/trips/(\d+)/note", lambda caller, body, query, trip_id: show(office, caller, trip_id))]


def show(office, caller, trip_id: int) -> dict:
    with office._work() as book:
        viewer = office._who(book, caller)
        trip = office._trip(trip_id)
        if not trip.is_going(viewer.id):
            raise Refusal(403, "Only people going on the trip can read its note.", "not_going")
        return {"text": text(office.record, trip, viewer, office.post.when)}
