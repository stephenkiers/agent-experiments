"""Lifts on a trip: offering a car, taking and giving up a seat, taking a car away, and who is in what.

Who is going, and what follows when someone stops (`TripPlaces.reconcile_cars`), is with the places.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from . import checks
from .clock import write_time
from .records import Car, Member, Trip
from .refusals import Refusal, bad_request, not_found

if TYPE_CHECKING:  # the office imports this module, so only the type names come from it
    from .office import Caller, ClubOffice

FROM_LONGEST = 200
MOST_SEATS = 8


def _read_car(body: dict, trip: Trip) -> tuple[int, str, object]:
    seats = body.get("seats")
    if isinstance(seats, bool) or not isinstance(seats, int) or not 1 <= seats <= MOST_SEATS:
        raise bad_request(f"The seats must be a whole number from 1 to {MOST_SEATS}.", "seats_bad")
    origin = body.get("from")
    if (not isinstance(origin, str) or not 1 <= len(origin.strip()) <= FROM_LONGEST
            or len(origin.strip().splitlines()) > 1):
        raise bad_request(f"Where the car leaves from must be one line of 1 to {FROM_LONGEST} characters.",
                          "from_bad")
    leaves_at = checks.time(body, "leaves_at", "time the car leaves")
    if leaves_at > trip.starts_at:
        raise bad_request("The car cannot leave after the trip starts.", "leaves_at_bad")
    return seats, origin.strip(), leaves_at


class CarDesk:
    def __init__(self, office: ClubOffice):
        self.office = office

    def _going(self, places, trip: Trip, member: Member) -> None:
        """Refuse (409) unless the trip is open and the member is going on it."""
        if not trip.is_open(places.now):
            raise Refusal(409, "This trip is cancelled or has started, so its cars cannot change.", "trip_closed")
        if not trip.is_going(member.id):
            raise Refusal(409, "You must be going on the trip to do that.", "not_going")

    def offer(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self.office._work() as places:
            member = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            seats, origin, leaves_at = _read_car(body, trip)
            with self.office._refusal_logged(places, member, "offered a car", member=member, trip=trip):
                self._going(places, trip, member)
                if any(car.driver_id == member.id for car in trip.cars):
                    raise Refusal(409, "You are already offering a car on this trip.", "car_twice")
                if trip.car_of_rider(member.id):
                    raise Refusal(409, "You have a seat in a car on this trip; give it up before offering your own.",
                                  "is_rider")
                begun = self.office._begin(places)
                car = Car(trip.next_car_id, member.id, origin, leaves_at, seats)
                trip.next_car_id += 1
                trip.cars.append(car)
            self.office._log_if_changed(places, begun, member, "offered a car", member=member, trip=trip)
            return {"id": car.id}

    def ride(self, caller: Caller, trip_id: int, car_id: int, body: dict) -> dict:
        with self.office._work() as places:
            member = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            wanted = body.get("ride", True)
            if not isinstance(wanted, bool):
                raise bad_request("The ride must be true or false.", "ride_bad")
            car = trip.car(car_id)
            if car is None:
                raise not_found("car")
            with self.office._refusal_logged(places, member, "took a seat in a car" if wanted
                                                else "gave up a seat in a car", member=member, trip=trip):
                self._going(places, trip, member)
                begun = self.office._begin(places)
                if not wanted:
                    if car.riders.pop(member.id, None) is not None:
                        places.tell_driver(trip, car, member.id, "has given up a seat in")
                    self.office._log_if_changed(places, begun, member, "gave up a seat in a car", member=member,
                                                trip=trip)
                    return {}
                if any(other.driver_id == member.id for other in trip.cars):
                    raise Refusal(409, "You are driving on this trip, so you cannot have a seat in a car.", "is_driver")
                other = trip.car_of_rider(member.id)
                if other is not None and other is not car:
                    raise Refusal(409, "You already have a seat in another car on this trip.", "has_seat")
                need = trip.booking_of(member.id).seats
                have = car.riders.get(member.id, 0)
                if have >= need:
                    return {}
                if have == 0 and trip.kept_until(car.driver_id) is not None:
                    raise Refusal(409, "The driver has dropped out and their car is only being kept for them, so "
                                       "nobody new can take a seat in it.", "car_kept")
                if need - have > car.free:
                    raise Refusal(409, "There are not enough free seats in that car.", "car_full")
                car.riders[member.id] = need
                places.tell_driver(trip, car, member.id, "has taken a seat in")
            self.office._log_if_changed(places, begun, member, "took a seat in a car", member=member, trip=trip)
            return {}

    def remove(self, caller: Caller, trip_id: int, car_id: int) -> dict:
        with self.office._work() as places:
            member = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            car = trip.car(car_id)
            if car is None:
                raise not_found("car")
            if not (member.organiser or car.driver_id == member.id):
                raise Refusal(403, "Only the driver or an organiser can take a car away.", "not_driver")
            begun = self.office._begin(places)
            driver = places.record.member(car.driver_id)
            with self.office._refusal_logged(places, member, "took a car away", member=driver, trip=trip):
                places.take_car_away(trip, car)
            self.office._log_if_changed(places, begun, member, "took a car away", member=driver, trip=trip)
            return {}

    def fuel(self, caller: Caller, trip_id: int, car_id: int, body: dict) -> dict:
        with self.office._work() as places:
            member = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            car = trip.car(car_id)
            if car is None:
                raise not_found("car")
            if not (member.organiser or car.driver_id == member.id):
                raise Refusal(403, "Only the driver or an organiser can record the petrol for a car.",
                              "not_driver")
            driver = places.record.member(car.driver_id)
            begun = self.office._begin(places)
            with self.office._refusal_logged(places, member, "put in the fuel for a car", member=driver, trip=trip):
                cost_id = self.office._budget(places).record_fuel(trip, car, member, driver, body)
            self.office._log_if_changed(places, begun, member, "put in the fuel for a car", member=driver, trip=trip)
            return {"cost_id": cost_id}

    def _fuel_cost_id(self, trip: Trip, car: Car) -> int | None:
        if car.fuel_cost_id is None:
            return None
        ledger = self.office.record.ledgers.get(trip.id)
        return car.fuel_cost_id if ledger is not None and ledger.cost(car.fuel_cost_id) else None

    def show(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as places:
            viewer = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            if not (viewer.organiser or trip.is_going(viewer.id)):
                raise Refusal(403, "Only an organiser or someone going can see the cars.", "not_on_trip")
            record = places.record

            def name(member_id: int) -> str:
                member = record.member(member_id)
                return member.name_seen_by(viewer) if member else "Former member"

            def until(member_id: int) -> str | None:
                kept = trip.kept_until(member_id)
                return write_time(kept) if kept is not None else None

            def last_kept(member_ids):  # those for whom something is kept come last
                return sorted(member_ids, key=lambda m: trip.kept_until(m) is not None)

            cars = sorted(trip.cars, key=lambda car: trip.kept_until(car.driver_id) is not None)
            return {"cars": [
                {"id": car.id, "driver_id": car.driver_id, "driver_name": name(car.driver_id),
                 "from": car.origin, "leaves_at": write_time(car.leaves_at), "seats": car.seats, "free": car.free,
                 "kept_until": until(car.driver_id),
                 "riders": [{"member_id": m, "name": name(m), "seats": car.riders[m], "kept_until": until(m)}
                            for m in last_kept(car.riders)],
                 "fuel_cost_id": self._fuel_cost_id(trip, car)}
                for car in cars]}


def car_routes(office: ClubOffice) -> list[tuple[str, str, object]]:
    desk = CarDesk(office)
    return [
        ("POST", r"/trips/(\d+)/cars", lambda caller, body, query, trip_id: (201, desk.offer(caller, trip_id, body))),
        ("GET", r"/trips/(\d+)/cars", lambda caller, body, query, trip_id: desk.show(caller, trip_id)),
        ("POST", r"/trips/(\d+)/cars/(\d+)/ride",
         lambda caller, body, query, trip_id, car_id: desk.ride(caller, trip_id, car_id, body)),
        ("POST", r"/trips/(\d+)/cars/(\d+)/fuel",
         lambda caller, body, query, trip_id, car_id: desk.fuel(caller, trip_id, car_id, body)),
        ("DELETE", r"/trips/(\d+)/cars/(\d+)",
         lambda caller, body, query, trip_id, car_id: desk.remove(caller, trip_id, car_id)),
    ]
