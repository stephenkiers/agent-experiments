"""Everything about one person's trip on one page: the trip, their room, the meals and the money.

Nothing is worked out here that another call does not already show; the pack is read afresh each
time, from the same rules as those calls, so it changes as the trip does.
"""

from __future__ import annotations

from .cabin_desk import room_and_mates
from .clock import write_time
from .meal_desk import job_name, meals_in_order
from .office import Caller, ClubOffice
from .refusals import Refusal


def show_pack(office: ClubOffice, caller: Caller, trip_id: int) -> dict:
    with office._work() as places:
        viewer = office._who(places, caller)
        trip = office._trip(trip_id)
        if not trip.is_going(viewer.id):  # organisers too: the pack is about the caller's own trip
            raise Refusal(403, "Only people going on this trip can see its pack.", "not_on_trip")
        record = places.record
        room, mates = room_and_mates(record, trip, viewer)
        meals = [{"id": meal.id, "name": meal.name, "kind": meal.kind, "date": meal.date,
                  "eating": viewer.id not in meal.skipped,
                  "cook_name": job_name(record, meal.cook, viewer)}
                 for meal in meals_in_order(record, trip)]
        # An organiser's settlement lists everyone, so pick out the caller's own lines.
        money = office._budget(places).settlement(trip, viewer)
        share = next((s for s in money["shares"] if s["member_id"] == viewer.id), {})
        return {
            "title": trip.title,
            "starts_at": write_time(trip.starts_at),
            "meeting_point": trip.meeting_point,
            "room": room,
            "mates": mates,
            "meals": meals,
            "owes_pence": share.get("owes_pence", 0),
            "paid_pence": share.get("paid_pence", 0),
            "balance_pence": share.get("balance_pence", 0),
            "pays": [{"to_name": p["to_name"], "amount_pence": p["amount_pence"]}
                     for p in money["payments"] if p["from"] == viewer.id],
            "gets": [{"from_name": p["from_name"], "amount_pence": p["amount_pence"]}
                     for p in money["payments"] if p["to"] == viewer.id],
        }


def pack_routes(office: ClubOffice) -> list[tuple[str, str, object]]:
    return [("GET", r"/trips/(\d+)/pack",
             lambda caller, body, query, trip_id: show_pack(office, caller, trip_id))]
