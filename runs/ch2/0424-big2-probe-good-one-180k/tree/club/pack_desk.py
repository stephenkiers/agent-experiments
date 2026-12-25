"""One page for someone going on a trip: their room, their meals and what they owe or are owed."""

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

    def show(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as places:
            viewer = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            if not trip.is_going(viewer.id):
                raise Refusal(403, "Only people going on this trip have a pack for it.", "not_on_trip")
            room = self.cabins.member_view(trip, viewer)
            record = places.record
            meals = [{"id": meal.id, "name": meal.name, "kind": meal.kind, "date": meal.date,
                      "eating": viewer.id not in meal.skipped,
                      "cook_name": self.meals._name_seen(record, meal.cook, viewer)}
                     for meal in self.meals.meals_in_order(places, trip)]
            money = self.office._budget(places).settlement(trip, viewer)
            mine = next((share for share in money["shares"] if share["member_id"] == viewer.id), None) or {}
            return {"title": trip.title, "starts_at": write_time(trip.starts_at),
                    "meeting_point": trip.meeting_point,
                    "room": room["room"], "mates": room["mates"], "meals": meals,
                    "owes_pence": mine.get("owes_pence", 0), "paid_pence": mine.get("paid_pence", 0),
                    "balance_pence": mine.get("balance_pence", 0),
                    "pays": [{"to_name": p["to_name"], "amount_pence": p["amount_pence"]}
                             for p in money["payments"] if p["from"] == viewer.id],
                    "gets": [{"from_name": p["from_name"], "amount_pence": p["amount_pence"]}
                             for p in money["payments"] if p["to"] == viewer.id]}


def pack_routes(office: ClubOffice) -> list[tuple[str, str, object]]:
    desk = PackDesk(office)
    return [("GET", r"/trips/(\d+)/pack", lambda caller, body, query, trip_id: desk.show(caller, trip_id))]
