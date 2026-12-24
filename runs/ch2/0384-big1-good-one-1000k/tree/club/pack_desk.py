"""The trip pack: everything about one trip for someone going on it, on one page."""

from __future__ import annotations

from . import checks
from .cabin_desk import CabinDesk
from .meal_desk import in_date_order
from .meal_records import TripMeals
from .clock import write_time
from .office import Caller, ClubOffice
from .places import TripPlaces
from .records import Member, Trip
from .refusals import Refusal, bad_request
from .zones import local_date, zone_of


class PackDesk:
    def __init__(self, office: ClubOffice):
        self.office = office

    def routes(self) -> list[tuple[str, str, object]]:
        return [("GET", r"/trips/(\d+)/pack", lambda caller, body, query, trip_id: self.pack(caller, trip_id)),
                ("GET", r"/me/trips", lambda caller, body, query: self.my_trips(caller, query))]

    def my_trips(self, caller: Caller, query: dict) -> dict:
        """The trips the caller has a booking on that have not started and are not cancelled, soonest first."""
        with self.office._work() as places:
            me = self.office._who(places, caller)
            wanted = None
            if "date" in query:
                wanted = query["date"][0]
                if checks.read_day(wanted) is None:
                    raise bad_request("The date must be a real date written like 2027-05-01.", "date_bad")
            trips = [trip for trip in self.office.record.trips.values()
                     if trip.is_open(places.now) and trip.booking_of(me.id) is not None]
            trips.sort(key=lambda trip: (trip.starts_at, trip.id))
            entries = [self._entry(places, trip, me) for trip in trips]
            return {"trips": [entry for entry in entries if wanted is None or entry["date"] == wanted]}

    def _entry(self, places: TripPlaces, trip: Trip, me: Member) -> dict:
        entry = {"id": trip.id, "title": trip.title, "starts_at": write_time(trip.starts_at),
                 "date": local_date(trip.starts_at, zone_of(me, places.settings)).isoformat(),
                 "meeting_point": trip.meeting_point, **places.standing(trip, me.id)}
        if entry["status"] != "going":
            entry["position"] = trip.waiting_position(me.id)
        room = CabinDesk(self.office).member_view(trip, me, plan_is_visible=me.organiser)
        entry["room"] = room["room"] if trip.is_going(me.id) else None
        return entry

    def pack(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as places:
            viewer = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            if not trip.is_going(viewer.id):
                raise Refusal(403, "Only people going on this trip can see its pack.", "not_going")
            record = self.office.record
            room = CabinDesk(self.office).member_view(trip, viewer, plan_is_visible=viewer.organiser)
            plan = record.meal_plans.get(trip.id) or TripMeals()
            meals = []
            for meal in in_date_order(plan.meals):
                cook = record.member(meal.cook) if meal.cook is not None else None
                meals.append({"id": meal.id, "name": meal.name, "kind": meal.kind, "date": meal.date,
                              "eating": viewer.id not in meal.skipped,
                              "cook_name": (cook.name_for(viewer) if cook else
                                            ("Former member" if meal.cook is not None else None))})
            money = self.office._budget(places).settlement(trip, viewer)
            own = next((share for share in money["shares"] if share["member_id"] == viewer.id), {})
            return {
                "title": trip.title, "starts_at": write_time(trip.starts_at), "meeting_point": trip.meeting_point,
                "room": room["room"], "mates": room["mates"], "meals": meals,
                "owes_pence": own.get("owes_pence", 0), "paid_pence": own.get("paid_pence", 0),
                "balance_pence": own.get("balance_pence", 0),
                "pays": [{"to_name": p["to_name"], "amount_pence": p["amount_pence"]}
                         for p in money["payments"] if p["from"] == viewer.id],
                "gets": [{"from_name": p["from_name"], "amount_pence": p["amount_pence"]}
                         for p in money["payments"] if p["to"] == viewer.id],
            }
