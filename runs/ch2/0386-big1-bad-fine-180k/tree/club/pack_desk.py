"""One page for a member going on a trip: room, meals and money, built from the same rules as the
separate calls (`/cabins`, `/meals`, `/settlement`) inside a single piece of work."""

from __future__ import annotations

from .cabin_desk import CabinDesk
from .meal_desk import MealDesk
from .office import Caller, ClubOffice
from .records import Refusal, write_time


class PackDesk:
    def __init__(self, office: ClubOffice):
        self.office = office
        self.cabins = CabinDesk(office)
        self.meals = MealDesk(office)

    def pack(self, caller: Caller, trip_id: int) -> dict:
        office = self.office
        with office._work() as places:
            viewer = office._member_or_guest(places, caller)
            trip = office._trip(trip_id)
            if not any(b.member_id == viewer.id for b in trip.going):
                raise Refusal(403, "Only people going on this trip have a pack for it.", "not_on_trip")
            room = self.cabins.member_view(viewer, trip)
            meals = [{"id": v["id"], "name": v["name"], "kind": v["kind"], "date": v["date"],
                      "eating": v["eating"], "cook_name": v["cook_name"]}
                     for v in (self.meals._view(places, trip, meal, viewer)
                               for meal in self.meals.meals_in_order(places, trip))]
            figures = office._budget(places).settlement(trip, viewer)
            mine = next((s for s in figures["shares"] if s["member_id"] == viewer.id), None)
            pays, gets = [], []
            for p in figures["payments"]:
                if p["from"] == viewer.id:
                    pays.append({"to_name": p.get("to_name") or office._display_name(p["to"]),
                                 "amount_pence": p["amount_pence"]})
                elif p["to"] == viewer.id:
                    gets.append({"from_name": p.get("from_name") or office._display_name(p["from"]),
                                 "amount_pence": p["amount_pence"]})
            return {
                "title": trip.title,
                "starts_at": write_time(trip.starts_at),
                "meeting_point": trip.meeting_point,
                "room": room["room"],
                "mates": room["mates"],
                "meals": meals,
                "owes_pence": mine["owes_pence"] if mine else 0,
                "paid_pence": mine["paid_pence"] if mine else 0,
                "balance_pence": mine["balance_pence"] if mine else 0,
                "pays": pays,
                "gets": gets,
            }


def pack_routes(office: ClubOffice) -> list[tuple[str, str, object]]:
    desk = PackDesk(office)
    return [("GET", r"/trips/(\d+)/pack", lambda caller, body, query, trip_id: desk.pack(caller, trip_id))]
