"""The costs desk: what a trip spent, who shares it, and settling up, as the web layer calls it.

Every method checks what it was asked before it changes anything, because a refused call is saved
as far as it went. The rules are in `costs.py`; who pays whom is worked out by `money.py`.
"""

from __future__ import annotations

from . import costs
from .records import Cost, Member, Trip
from .refusals import Refusal, not_found
from .settings import ClubSettings


def _may_record(trip: Trip, asker: Member, settings: ClubSettings) -> None:
    if not (asker.organiser or costs.paying_on_trip(trip, asker.id, settings)):
        raise Refusal(403, "Only people on the trip can record its costs.", "not_on_trip")


def _may_see(trip: Trip, viewer: Member, settings: ClubSettings) -> None:
    if not (viewer.organiser or costs.paying_on_trip(trip, viewer.id, settings)):
        raise Refusal(403, "Only people who went on the trip can see its costs.", "not_on_trip")


class CostsDesk:
    """Mixed into the club office."""

    def list_costs(self, caller, trip_id: int) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            trip = self._trip(trip_id)
            _may_see(trip, viewer, self.settings)
            return costs.costs_view(trip, self.record, viewer)

    def add_cost(self, caller, trip_id: int, body: dict):
        with self._work() as places:
            asker = self._who(places, caller)
            trip = self._trip(trip_id)
            _may_record(trip, asker, self.settings)
            costs.refuse_if_settled(trip)
            values = costs.read_cost(body, self.record, asker, None)
            cost = Cost(id=trip.next_cost_id, recorded_by=asker.id, **values)
            trip.next_cost_id += 1
            trip.costs.append(cost)
            costs.record_history(trip, "added", asker, places.now, None, costs.cost_figures(cost), cost.id)
            return 201, {"id": cost.id}

    def change_cost(self, caller, trip_id: int, cost_id: int, body: dict) -> dict:
        with self._work() as places:
            asker = self._who(places, caller)
            trip = self._trip(trip_id)
            _may_record(trip, asker, self.settings)
            costs.refuse_if_settled(trip)
            cost = _cost(trip, cost_id)
            _may_touch(cost, asker)
            values = costs.read_cost(body, self.record, asker, cost)
            before = costs.cost_figures(cost)
            for key, value in values.items():
                setattr(cost, key, value)
            costs.record_history(trip, "changed", asker, places.now, before, costs.cost_figures(cost), cost.id)
            return {}

    def remove_cost(self, caller, trip_id: int, cost_id: int) -> dict:
        with self._work() as places:
            asker = self._who(places, caller)
            trip = self._trip(trip_id)
            _may_record(trip, asker, self.settings)
            costs.refuse_if_settled(trip)
            cost = _cost(trip, cost_id)
            _may_touch(cost, asker)
            trip.costs.remove(cost)
            costs.record_history(trip, "deleted", asker, places.now, costs.cost_figures(cost), None, cost.id)
            return {}

    def cost_history(self, caller, trip_id: int) -> dict:
        with self._work() as places:
            self._organiser(places, caller)
            trip = self._trip(trip_id)
            return {"history": list(trip.cost_history)}

    def settlement(self, caller, trip_id: int) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            trip = self._trip(trip_id)
            _may_see(trip, viewer, self.settings)
            result = costs.work_out(trip, self.settings, self.money)
            return costs.settlement_view(trip, self.record, viewer, result)

    def settle(self, caller, trip_id: int) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            if not trip.has_started(places.now):
                raise Refusal(409, "The trip has not started yet, so its costs cannot be settled.", "not_started")
            if trip.settled:
                return {"settled": True}  # settling twice does nothing new and mails nobody again
            trip.settled = True
            trip.settled_at = places.now
            result = costs.work_out(trip, self.settings, self.money)
            costs.owe_notices(trip, self.record, self.settings, result, places.notices)
            self._log(places, organiser, "settled the costs", trip=trip)
            return {"settled": True}

    def reopen_costs(self, caller, trip_id: int) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            if trip.settled:
                trip.settled = False
                trip.settled_at = None
                self._log(places, organiser, "reopened the costs", trip=trip)
            return {"settled": trip.settled}


def _cost(trip: Trip, cost_id: int) -> Cost:
    cost = trip.cost(cost_id)
    if cost is None:
        raise not_found("cost")
    return cost


def _may_touch(cost: Cost, asker: Member) -> None:
    """A member changes or removes only the costs they recorded as paid by them; an organiser any (B5)."""
    if not asker.organiser and (cost.recorded_by != asker.id or cost.paid_by != asker.id):
        raise Refusal(403, "You can only change or remove a cost you recorded.", "not_your_cost")
