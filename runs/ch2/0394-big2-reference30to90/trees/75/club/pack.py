"""The trip pack: one member's room, meals and money for a trip, on one page.

Nothing is kept: each figure is worked out when asked for, by the same rules as the calls for
rooms, meals and the settlement, so the pack changes as the trip does.
"""

from __future__ import annotations

from .cabin_desk import room_and_mates
from .clock import write_time
from .meal_desk import MealDesk
from .office import Caller, ClubOffice
from .places import TripPlaces
from .records import Member, Trip
from .refusals import Refusal


class TripPack:
    def __init__(self, office: ClubOffice):
        self.office = office
        self.meals = MealDesk(office)

    def show(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as places:
            viewer = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            if not trip.is_going(viewer.id):
                raise Refusal(403, "Only someone going on this trip has a pack for it.", "not_on_trip")
            return {"title": trip.title, "starts_at": write_time(trip.starts_at),
                    "meeting_point": trip.meeting_point,
                    **self._room(places, trip, viewer),
                    "meals": self._meals(places, trip, viewer),
                    **self._money(places, trip, viewer)}

    def _room(self, places: TripPlaces, trip: Trip, viewer: Member) -> dict:
        """A held plan is kept from members; organisers see it, with full names, as on the rooms."""
        if trip.rooms_held and not viewer.organiser:
            return {"room": None, "mates": []}
        room, others = room_and_mates(trip, viewer.id)
        mates = [places.record.member(m) for m in others]
        return {"room": room,
                "mates": [{"name": mate.shown_name if viewer.organiser else mate.short_name} for mate in mates]}

    def _meals(self, places: TripPlaces, trip: Trip, viewer: Member) -> list[dict]:
        return [{"id": meal.id, "name": meal.name, "kind": meal.kind, "date": meal.date,
                 "eating": viewer.id not in meal.skipped,
                 "cook_name": self.meals.holder_name(places.record, meal.cook, viewer)}
                for meal in self.meals.meals_in_order(places, trip)]

    def _money(self, places: TripPlaces, trip: Trip, viewer: Member) -> dict:
        """An organiser's settlement lists everyone, so pick out the caller's own lines."""
        settlement = self.office._budget(places).settlement(trip, viewer)
        own = next((s for s in settlement["shares"] if s["member_id"] == viewer.id), {})
        payments = settlement["payments"]
        return {**{key: own.get(key, 0) for key in ("owes_pence", "paid_pence", "balance_pence")},
                "pays": [{"to_name": p["to_name"], "amount_pence": p["amount_pence"]}
                         for p in payments if p["from"] == viewer.id],
                "gets": [{"from_name": p["from_name"], "amount_pence": p["amount_pence"]}
                         for p in payments if p["to"] == viewer.id]}


def pack_routes(office: ClubOffice) -> list[tuple[str, str, object]]:
    pack = TripPack(office)
    return [("GET", r"/trips/(\d+)/pack", lambda caller, body, query, trip_id: pack.show(caller, trip_id))]
