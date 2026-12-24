"""The trip pack: one member's room, meals and money for a trip they are going on, in one reply.

Nothing is worked out or kept here: each part is asked of whoever answers for it elsewhere, so the
pack shows what the caller would see there, as things stand now.
"""

from __future__ import annotations

from .clock import write_time
from .meal_desk import MealDesk
from .office import Caller, ClubOffice
from .refusals import Refusal
from .views import own_room

MEAL_KEYS = ("id", "name", "kind", "date", "eating", "cook_name")
MONEY_KEYS = ("owes_pence", "paid_pence", "balance_pence")


class PackDesk:
    def __init__(self, office: ClubOffice):
        self.office = office

    def show(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as places:
            viewer = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            if not trip.is_going(viewer.id):
                raise Refusal(403, "Only people going on this trip can see its pack.", "not_on_trip")
            meals = MealDesk(self.office).meals_seen_by(places, trip, viewer)
            money = self.office._budget(places).settlement(trip, viewer)
            # an organiser is shown everyone's figures, so pick out their own
            share = next((s for s in money["shares"] if s["member_id"] == viewer.id), {})
            return {
                "title": trip.title,
                "starts_at": write_time(trip.starts_at),
                "meeting_point": trip.meeting_point,
                **own_room(places.record, trip, viewer),
                "meals": [{key: meal[key] for key in MEAL_KEYS} for meal in meals],
                **{key: share.get(key, 0) for key in MONEY_KEYS},
                "pays": [{"to_name": p["to_name"], "amount_pence": p["amount_pence"]}
                         for p in money["payments"] if p["from"] == viewer.id],
                "gets": [{"from_name": p["from_name"], "amount_pence": p["amount_pence"]}
                         for p in money["payments"] if p["to"] == viewer.id],
            }


def pack_routes(office: ClubOffice) -> list[tuple[str, str, object]]:
    desk = PackDesk(office)
    return [("GET", r"/trips/(\d+)/pack", lambda caller, body, query, trip_id: desk.show(caller, trip_id))]
