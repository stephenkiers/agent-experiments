"""Lifts to the start: a member going offers seats in a car, others going take them."""

from __future__ import annotations

import math
from decimal import Decimal
from fractions import Fraction

from . import audit, checks
from .audit import Entry
from .clock import read_time, write_time
from .common import round_pence
from .office import Caller, ClubOffice
from .records import Member, Trip
from .refusals import Refusal, bad_request, not_found


class Lifts:
    def __init__(self, office: ClubOffice):
        self.office = office

    def routes(self) -> list[tuple[str, str, object]]:
        return [
            ("POST", r"/trips/(\d+)/cars", lambda caller, body, query, trip_id: (201, self.offer(caller, trip_id, body))),
            ("GET", r"/trips/(\d+)/cars", lambda caller, body, query, trip_id: self.report(caller, trip_id)),
            ("POST", r"/trips/(\d+)/cars/(\d+)/ride",
             lambda caller, body, query, trip_id, car_id: self.ride(caller, trip_id, car_id, body)),
            ("POST", r"/trips/(\d+)/cars/(\d+)/fuel",
             lambda caller, body, query, trip_id, car_id: self.fuel(caller, trip_id, car_id, body)),
            ("DELETE", r"/trips/(\d+)/cars/(\d+)",
             lambda caller, body, query, trip_id, car_id: self.remove(caller, trip_id, car_id)),
        ]

    def _open_for_changes(self, book, trip: Trip, member: Member) -> None:
        if trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so its lifts cannot change.", "trip_cancelled")
        if trip.has_started(book.now):
            raise Refusal(409, "This trip has already started, so its lifts cannot change.", "trip_started")
        if not trip.is_going(member.id):
            raise Refusal(409, "Only someone going on the trip can offer or take a lift.", "not_going")

    def offer(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self.office._work() as book:
            member = self.office._who(book, caller)
            trip = self.office._trip(trip_id)
            seats = body.get("seats")
            if isinstance(seats, bool) or not isinstance(seats, int) or not 1 <= seats <= 8:
                raise bad_request("The seats to offer must be a whole number from 1 to 8.", "seats_bad")
            start = checks.text(body, "from", "place the car leaves from")
            if not 1 <= len(start) <= 200 or "\n" in start or "\r" in start:
                raise bad_request("Where the car leaves from must be one line of 1 to 200 characters.", "from_bad")
            leaves = checks.time(body, "leaves_at", "time the car leaves")
            if leaves > trip.starts_at:
                raise bad_request("The car must leave by the time the trip starts.", "leaves_at_bad")
            self.office._intend(book, member, "offered a lift", member=member, trip=trip)
            self._open_for_changes(book, trip, member)
            if any(car["driver_id"] == member.id for car in trip.cars):
                raise Refusal(409, "You are already offering a car on this trip.", "already_driving")
            if trip.car_seat_of(member.id) is not None:
                raise Refusal(409, "You have a seat in another car; give it up before you offer one.", "has_a_seat")
            used = [car["id"] for one in self.office.record.trips.values() for car in one.cars]
            number = max(used, default=0) + 1
            trip.cars.append({"id": number, "driver_id": member.id, "from": start, "leaves_at": write_time(leaves),
                              "seats": seats, "fuel_cost_id": None, "riders": []})
            self.office._did(book, member, "offered a lift", member=member, trip=trip)
            return {"id": number}

    def _car(self, trip: Trip, car_id: int) -> dict:
        car = trip.car(car_id)
        if car is None:
            raise not_found("car")
        return car

    def ride(self, caller: Caller, trip_id: int, car_id: int, body: dict) -> dict:
        with self.office._work() as book:
            member = self.office._who(book, caller)
            trip = self.office._trip(trip_id)
            car = self._car(trip, car_id)
            wanted = body.get("ride", True)
            if not isinstance(wanted, bool):
                raise bad_request("Ride must be true or false.", "ride_bad")
            self.office._intend(book, member, "took a seat in a car" if wanted else "gave up a seat in a car",
                                member=member, trip=trip)
            self._open_for_changes(book, trip, member)
            driver = self.office.record.member(car["driver_id"])
            mine = next((r for r in car["riders"] if r["member_id"] == member.id), None)
            if not wanted:
                if mine is not None:
                    car["riders"].remove(mine)
                    self._tell(book, trip, car, member, "has given up their seat")
                    self.office._did(book, member, "gave up a seat in a car", member=member, trip=trip)
                return {}
            if any(one["driver_id"] == member.id for one in trip.cars):
                raise Refusal(409, "You are driving on this trip, so you cannot take a seat.", "is_driving")
            elsewhere = trip.car_seat_of(member.id)
            if elsewhere is not None and elsewhere is not car:
                raise Refusal(409, "You already have a seat in another car on this trip.", "has_a_seat")
            need = trip.lookup(member.id).weight
            have = mine["seats"] if mine else 0
            if have >= need:
                return {}
            if car["driver_id"] in trip.kept:
                raise Refusal(409, "The driver is not going now and the car is only being kept for them, so "
                                   "nobody new can get in.", "car_kept")
            if trip.car_free(car) < need - have:
                raise Refusal(409, "There are not enough free seats in that car.", "car_full")
            if mine is None:
                car["riders"].append({"member_id": member.id, "seats": need})
                self._tell(book, trip, car, member, "has taken a seat" if need == 1 else "has taken two seats")
                self.office._did(book, member, "took a seat in a car", member=member, trip=trip)
            else:
                mine["seats"] = need
                self._tell(book, trip, car, member, "has taken a second seat")
                self.office._did(book, member, "took a seat in a car", member=member, trip=trip)
            return {}

    def _tell(self, book, trip: Trip, car: dict, rider: Member, change: str) -> None:
        driver = self.office.record.member(car["driver_id"])
        if driver is not None and driver.active:
            book.rows.append(Entry(audit.CAR_RIDER, driver.id, trip.id,
                                   {"rider": rider.shown_to(driver), "change": change + " in your car"}))

    def fuel(self, caller: Caller, trip_id: int, car_id: int, body: dict) -> dict:
        """Petrol money: the driver paid, and the people in the car share it."""
        with self.office._work() as book:
            member = self.office._who(book, caller)
            trip = self.office._trip(trip_id)
            car = self._car(trip, car_id)
            if car["driver_id"] != member.id and not member.organiser:
                raise Refusal(403, "Only the driver or an organiser can record the petrol.", "not_your_car")
            timetable = self.office._timetable(book)
            typed = [key for key in ("amount", "foreign_amount", "currency", "rate") if key in body]
            if "miles" in body and typed:
                raise bad_request("Give either the amount or the miles, not both.", "amount_and_miles")
            if "miles" in body:
                money = self._miles(body["miles"])
            elif typed:
                money = timetable._money(body, required=True)
            else:
                raise bad_request("Please give either the amount or the miles.", "amount_required")
            riders = [r["member_id"] for r in car["riders"]]
            self.office._intend(book, member, "recorded the petrol for a car", trip=trip,
                                member=self.office.record.member(car["driver_id"]))
            cost_id, changed = timetable.fuel_slot(trip, member, car.get("fuel_cost_id"), money,
                                                   car["driver_id"], riders)
            car["fuel_cost_id"] = cost_id
            if changed:
                self.office._did(book, member, "recorded the petrol for a car", trip=trip,
                                 member=self.office.record.member(car["driver_id"]))
            return {"cost_id": cost_id}

    def _miles(self, given: object) -> dict:
        rate = self.office.settings.mileage_rate
        message = "The miles must be a number above 0 with at most one figure after the point."
        if isinstance(given, bool) or not isinstance(given, (int, float)) or not math.isfinite(given):
            raise bad_request(message, "miles_bad")
        miles = Decimal(str(given))
        if miles <= 0 or miles.as_tuple().exponent < -1 or miles > 100000:
            raise bad_request(message, "miles_bad")
        if rate is None:
            raise bad_request("The club has no mileage rate, so please give the amount.", "no_mileage_rate")
        pence = Fraction(miles) * Fraction(Decimal(str(rate))) * 100
        if pence < 1:
            raise bad_request("Those miles come to less than a penny.", "amount_bad")
        return {"amount_pence": round_pence(pence), "foreign_amount": None, "currency": None, "rate": None}

    def remove(self, caller: Caller, trip_id: int, car_id: int) -> dict:
        with self.office._work() as book:
            member = self.office._who(book, caller)
            trip = self.office._trip(trip_id)
            car = self._car(trip, car_id)
            if car["driver_id"] != member.id and not member.organiser:
                raise Refusal(403, "Only the driver or an organiser can take a car away.", "not_your_car")
            trip.cars.remove(car)
            for rider in car["riders"]:
                book.rows.append(Entry(audit.CAR_GONE, rider["member_id"], trip.id, {
                    "leaving_from": car["from"], "leaves_at": read_time(car["leaves_at"])}))
            self.office._did(book, member, "took a car away from a trip",
                             member=self.office.record.member(car["driver_id"]), trip=trip)
            return {}

    def _fuel_cost(self, trip: Trip, car: dict) -> int | None:
        sheet = self.office.record.ledgers.get(trip.id)
        cost_id = car.get("fuel_cost_id")
        return cost_id if sheet is not None and cost_id is not None and sheet.cost(cost_id) is not None else None

    def report(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as book:
            viewer = self.office._who(book, caller)
            trip = self.office._trip(trip_id)
            if not viewer.organiser and not trip.is_going(viewer.id):
                raise Refusal(403, "Only organisers and people going can see the lifts.", "not_going")
            record = self.office.record

            def called(member_id: int) -> str:
                person = record.member(member_id)
                return person.shown_to(viewer) if person else "Former member"

            cars = [car for car in trip.cars if car["driver_id"] not in trip.kept]
            cars += [car for car in trip.cars if car["driver_id"] in trip.kept]
            return {"cars": [{
                "id": car["id"], "driver_id": car["driver_id"], "driver_name": called(car["driver_id"]),
                "from": car["from"], "leaves_at": car["leaves_at"], "seats": car["seats"],
                "free": trip.car_free(car), "fuel_cost_id": self._fuel_cost(trip, car),
                "kept_until": trip.kept_until(car["driver_id"]),
                "riders": [{"member_id": r["member_id"], "name": called(r["member_id"]), "seats": r["seats"],
                            "kept_until": trip.kept_until(r["member_id"])}
                           for r in sorted(car["riders"], key=lambda r: r["member_id"] in trip.kept)]}
                for car in cars]}
