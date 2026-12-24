"""One page for someone going on a trip: where to be, their room, their meals and what they owe."""

from __future__ import annotations

from .cabin_desk import own_room
from .meal_desk import dated_first
from .office import Caller, ClubOffice
from .records import Hut, Refusal, TripMeals
from .office import _time_or_none


class PackDesk:
    def __init__(self, office: ClubOffice):
        self.office = office

    def routes(self) -> list[tuple[str, str, object]]:
        return [("GET", r"/trips/(\d+)/pack", lambda caller, body, query, trip_id: self.pack(caller, trip_id))]

    def pack(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as places:
            who = self.office._member_or_guest(places, caller)
            trip = self.office._trip(trip_id)
            if not any(booking.member_id == who.id for booking in trip.going):
                raise Refusal(403, "The pack is for people who are going on the trip.", "not_going")
            room, mates = self._room(trip, who)
            plan = places.record.meal_plans.get(trip.id) or TripMeals()
            meals = [{"id": meal.id, "name": meal.name, "kind": meal.kind, "date": meal.date,
                      "eating": who.id not in meal.skipped,
                      "cook_name": self._name(meal.cook, who)} for meal in dated_first(plan.meals)]
            settlement = self.office._budget(places).settlement(trip, who)
            share = next((s for s in settlement["shares"] if s["member_id"] == who.id), None) or {}
            return {
                "title": trip.title, "starts_at": _time_or_none(trip.starts_at),
                "meeting_point": trip.meeting_point,
                "room": room, "mates": mates, "meals": meals,
                "owes_pence": share.get("owes_pence", 0), "paid_pence": share.get("paid_pence", 0),
                "balance_pence": share.get("balance_pence", 0),
                "pays": [{"to_name": p["to_name"], "amount_pence": p["amount_pence"]}
                         for p in settlement["payments"] if p["from"] == who.id],
                "gets": [{"from_name": p["from_name"], "amount_pence": p["amount_pence"]}
                         for p in settlement["payments"] if p["to"] == who.id],
            }

    def _name(self, member_id: int | None, viewer) -> str | None:
        if member_id is None:
            return None
        member = self.office.record.member(member_id)
        if member is None:
            return "Former member"
        return member.name if viewer.organiser else member.short_name

    def _room(self, trip, who) -> tuple[str | None, list[dict]]:
        """The room and room-mates as `GET /trips/{id}/cabins` shows them to this person."""
        hut = trip.hut or Hut()
        room = own_room(trip, who)
        order = {booking.member_id: place for place, booking in enumerate(trip.going)}
        mates = [{"name": self._name(m, who)} for m in (hut.occupants(room, order) if room else [])
                 if m != who.id]
        return room, mates
