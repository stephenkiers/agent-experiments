"""Calls about lifts: offering a car, taking a seat, taking a car away, the list."""

from __future__ import annotations

from fractions import Fraction

from . import cars as lifts
from .cars import Car
from .clock import write_time
from .money import BadAmount, parse_amount, pence_of
from .office import Caller, ClubOffice
from . import checks
from .refusals import Refusal, bad_request, not_found
from .views import name_for


class CarDesk:
    def __init__(self, office: ClubOffice):
        self.office = office

    def _car(self, trip, car_id: int) -> Car:
        car = next((c for c in trip.cars if c.id == car_id), None)
        if car is None:
            raise not_found("car")
        return car

    def offer(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self.office._work() as places:
            driver = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            seats = body.get("seats")
            if isinstance(seats, bool) or not isinstance(seats, int) or not 1 <= seats <= 8:
                raise bad_request("The seats for others must be a whole number from 1 to 8.", "seats_bad")
            origin = checks.one_line(body, "from", "place the car leaves from", 200)
            if not origin:
                raise bad_request("Please say where the car leaves from, in 1 to 200 characters.", "from_bad")
            leaves_at = checks.time(body, "leaves_at", "time the car leaves")
            if leaves_at > trip.starts_at:
                raise bad_request("The car must leave by the time the trip starts.", "leaves_at_bad")
            self.office._intend(places, driver, "offered a lift", member=driver, trip=trip)
            self._open_to_those_going(places, trip, driver)
            if any(car.driver_id == driver.id for car in trip.cars):
                raise Refusal(409, "You are already offering a car on this trip.", "already_driving")
            if any(car.rider(driver.id) for car in trip.cars):
                raise Refusal(409, "You have a seat in another car: give it up before offering a car.", "is_riding")
            number = max([c.id for c in trip.cars] + [trip.cars_made]) + 1
            trip.cars_made = number
            trip.cars.append(Car(number, driver.id, origin, leaves_at, seats))
            self.office._log_call(places, driver, "offered a lift", member=driver, trip=trip)
            return {"id": number}

    def _open_to_those_going(self, places, trip, member) -> None:
        if not trip.is_going(member.id):
            raise Refusal(409, "Only people going on the trip can use its lifts.", "not_going")
        if trip.cancelled or trip.has_started(places.now):
            raise Refusal(409, "The lifts of a trip that is cancelled or has started cannot change.", "trip_closed")

    def ride(self, caller: Caller, trip_id: int, car_id: int, body: dict) -> dict:
        with self.office._work() as places:
            rider = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            car = self._car(trip, car_id)
            wanted = body.get("ride", True)
            if not isinstance(wanted, bool):
                raise bad_request("The ride must be true or false.", "ride_bad")
            self.office._intend(places, rider, "got into a car" if wanted else "got out of a car",
                                member=rider, trip=trip)
            self._open_to_those_going(places, trip, rider)
            held = car.rider(rider.id)
            if not wanted:
                if held:
                    car.riders.remove(held)
                    lifts.tell_driver(places, trip, car, rider.id, "has given up their seat")
                    self.office._log_call(places, rider, "got out of a car", member=rider, trip=trip)
                return {}
            if not trip.is_going(car.driver_id):
                raise Refusal(409, "The driver of that car is not going just now, so nobody new can get in.",
                              "car_kept")
            if any(c.driver_id == rider.id for c in trip.cars):
                raise Refusal(409, "You are driving on this trip, so you cannot take a seat.", "is_driving")
            if any(c.rider(rider.id) for c in trip.cars if c is not car):
                raise Refusal(409, "You already have a seat in another car: give it up first.", "is_riding")
            need = trip.booking_of(rider.id).seats
            have = held["seats"] if held else 0
            if need <= have:
                return {}
            if car.free() < need - have:
                raise Refusal(409, "There are not enough free seats in that car.", "car_full")
            if held:
                held["seats"] = need
            else:
                car.riders.append({"member_id": rider.id, "seats": need})
            lifts.tell_driver(places, trip, car, rider.id,
                              "has taken a second seat" if held else
                              ("has taken two seats" if need == 2 else f"has taken {need} seats") if need > 1
                              else "has taken a seat")
            self.office._log_call(places, rider, "got into a car", member=rider, trip=trip)
            return {}

    def take_away(self, caller: Caller, trip_id: int, car_id: int) -> dict:
        with self.office._work() as places:
            asker = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            car = self._car(trip, car_id)
            if car.driver_id != asker.id and not asker.organiser:
                raise Refusal(403, "Only the driver or an organiser can take a car away.", "not_your_car")
            trip.cars.remove(car)
            lifts.tell_riders_car_is_gone(places, trip, car)
            self.office._log_call(places, asker, "took a car away", member=self.office.record.member(car.driver_id),
                                  trip=trip)
            return {}

    def fuel(self, caller: Caller, trip_id: int, car_id: int, body: dict) -> dict:
        with self.office._work() as places:
            asker = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            car = self._car(trip, car_id)
            if car.driver_id != asker.id and not asker.organiser:
                raise Refusal(403, "Only the driver or an organiser can record the petrol.", "not_your_car")
            self.office._intend(places, asker, "recorded the petrol of a car",
                                member=self.office.record.member(car.driver_id), trip=trip)
            pence = self._fuel_pence(body)
            budget = self.office._budget(places)
            sharers = [car.driver_id] + [r["member_id"] for r in car.riders]
            cost_id = budget.record_fuel(trip, asker, car.driver_id, pence, sharers,
                                         car.fuel_cost_id if budget.has_cost(trip, car.fuel_cost_id) else None)
            car.fuel_cost_id = cost_id
            self.office._log_call(places, asker, "recorded the petrol of a car",
                                  member=self.office.record.member(car.driver_id), trip=trip)
            return {"cost_id": cost_id}

    def _fuel_pence(self, body: dict) -> int:
        amount, miles = body.get("amount"), body.get("miles")
        if (amount is None) == (miles is None):
            raise bad_request("Give either the amount or the miles, not both and not neither.", "fuel_bad")
        if amount is not None:
            try:
                pence = parse_amount(amount)
            except BadAmount as problem:
                raise bad_request(str(problem), "amount_bad")
            if pence < 1:
                raise bad_request("The amount must be more than nothing.", "amount_bad")
            return pence
        if isinstance(miles, bool) or not isinstance(miles, (int, float)) or not 0 < miles \
                or miles == float("inf") or round(miles * 10) / 10 != miles:
            raise bad_request("The miles must be a number above 0 with at most one figure after the point.",
                              "miles_bad")
        rate = self.office.settings.mileage_rate
        if rate is None:
            raise bad_request("The club has no mileage rate, so please give the amount instead.", "no_mileage_rate")
        pence = pence_of(Fraction(repr(miles)) * Fraction(rate) * 100)
        if pence < 1:
            raise bad_request("Those miles come to less than a penny.", "miles_bad")
        return pence

    def show(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as places:
            viewer = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            if not viewer.organiser and not trip.is_going(viewer.id):
                raise Refusal(403, "Only organisers and people going on this trip can see its lifts.", "not_on_trip")
            record = self.office.record
            budget = self.office._budget(places)

            def name(member_id: int) -> str:
                member = record.member(member_id)
                return name_for(viewer, member) if member else "A former member"

            def until(member_id: int) -> str | None:
                moment = trip.kept_until(member_id)
                return write_time(moment) if moment else None

            def kept_last(things, member_of):
                return sorted(things, key=lambda thing: trip.kept_until(member_of(thing)) is not None)

            return {"cars": [{"id": car.id, "driver_id": car.driver_id, "driver_name": name(car.driver_id),
                              "from": car.leaves_from, "leaves_at": write_time(car.leaves_at),
                              "seats": car.seats, "free": car.free(),
                              "fuel_cost_id": car.fuel_cost_id if budget.has_cost(trip, car.fuel_cost_id) else None,
                              "kept_until": until(car.driver_id),
                              "riders": [{"member_id": r["member_id"], "name": name(r["member_id"]),
                                          "seats": r["seats"], "kept_until": until(r["member_id"])}
                                         for r in kept_last(car.riders, lambda r: r["member_id"])]}
                             for car in kept_last(trip.cars, lambda c: c.driver_id)]}


def car_routes(office: ClubOffice) -> list[tuple[str, str, object]]:
    desk = CarDesk(office)
    return [
        ("POST", r"/trips/(\d+)/cars", lambda caller, body, query, trip_id: (201, desk.offer(caller, int(trip_id), body))),
        ("GET", r"/trips/(\d+)/cars", lambda caller, body, query, trip_id: desk.show(caller, int(trip_id))),
        ("POST", r"/trips/(\d+)/cars/(\d+)/ride",
         lambda caller, body, query, trip_id, car_id: desk.ride(caller, int(trip_id), int(car_id), body)),
        ("POST", r"/trips/(\d+)/cars/(\d+)/fuel",
         lambda caller, body, query, trip_id, car_id: desk.fuel(caller, int(trip_id), int(car_id), body)),
        ("DELETE", r"/trips/(\d+)/cars/(\d+)",
         lambda caller, body, query, trip_id, car_id: desk.take_away(caller, int(trip_id), int(car_id))),
    ]
