"""One page about a trip for someone going on it: where and when, their room, the meals and what they owe."""

from __future__ import annotations

from . import meal_rules as rules
from .office import Caller, ClubOffice
from .records import Refusal, TripMeals, write_time
from .room_mail import member_view


def pack_routes(office: ClubOffice) -> list[tuple[str, str, object]]:
    return [("GET", r"/trips/(\d+)/pack", lambda caller, body, query, trip_id: pack(office, caller, trip_id))]


def pack(office: ClubOffice, caller: Caller, trip_id: int) -> dict:
    with office._work() as places:
        me = office._member_or_guest(places, caller)
        trip = office._trip(trip_id)
        if not trip.is_going(me.id):
            raise Refusal(403, "Only people going on this trip can see its pack.", "not_going")
        record = places.record
        room = member_view(record, trip, me.id)
        plan = record.meal_plans.get(trip.id) or TripMeals()
        meals = []
        for meal in rules.in_order(plan.meals):
            cook = record.member(meal.cook) if meal.cook is not None else None
            meals.append({"id": meal.id, "name": meal.name, "kind": meal.kind, "date": meal.date,
                          "eating": me.id not in meal.skipped,
                          "cook_name": cook.name_seen_by(me) if cook else
                          ("Former member" if meal.cook is not None else None)})
        money = office._budget(places).settlement(trip, me)
        own = next((share for share in money["shares"] if share["member_id"] == me.id), None) or {}
        return {
            "title": trip.title, "starts_at": write_time(trip.starts_at), "meeting_point": trip.meeting_point,
            "room": room["room"], "mates": room["mates"], "meals": meals,
            "owes_pence": own.get("owes_pence", 0), "paid_pence": own.get("paid_pence", 0),
            "balance_pence": own.get("balance_pence", 0),
            "pays": [{"to_name": p["to_name"], "amount_pence": p["amount_pence"]}
                     for p in money["payments"] if p["from"] == me.id],
            "gets": [{"from_name": p["from_name"], "amount_pence": p["amount_pence"]}
                     for p in money["payments"] if p["to"] == me.id],
        }
