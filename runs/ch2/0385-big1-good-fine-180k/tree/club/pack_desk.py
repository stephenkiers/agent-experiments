"""One page for a member going on a trip: room, meals and what they owe, gathered from the other desks."""

from __future__ import annotations

from .cabin_desk import CabinDesk
from .clock import write_time
from .meal_desk import MealDesk
from .office import Caller, ClubOffice
from .refusals import Refusal


class PackDesk:
    def __init__(self, office: ClubOffice):
        self.office = office
        self.cabins = CabinDesk(office)
        self.meals = MealDesk(office)

    def pack(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as places:
            viewer = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            if not trip.is_going(viewer.id):
                raise Refusal(403, "Only people going on this trip have a pack for it.", "not_on_trip")
            seat = self.cabins.seat_of(viewer, trip)
            meals = [{key: meal[key] for key in ("id", "name", "kind", "date", "eating", "cook_name")}
                     for meal in self.meals.meals_of(places, trip, viewer)]
            settlement = self.office._budget(places).settlement(trip, viewer)
            mine = next((s for s in settlement["shares"] if s["member_id"] == viewer.id), {})
            payments = settlement["payments"]
            return {
                "title": trip.title, "starts_at": write_time(trip.starts_at), "meeting_point": trip.meeting_point,
                "room": seat["room"], "mates": seat["mates"], "meals": meals,
                "owes_pence": mine.get("owes_pence", 0), "paid_pence": mine.get("paid_pence", 0),
                "balance_pence": mine.get("balance_pence", 0),
                "pays": [{"to_name": p["to_name"], "amount_pence": p["amount_pence"]}
                         for p in payments if p["from"] == viewer.id],
                "gets": [{"from_name": p["from_name"], "amount_pence": p["amount_pence"]}
                         for p in payments if p["to"] == viewer.id],
            }


def pack_routes(office: ClubOffice) -> list[tuple[str, str, object]]:
    desk = PackDesk(office)
    return [("GET", r"/trips/(\d+)/pack", lambda caller, body, query, trip_id: desk.pack(caller, trip_id))]
