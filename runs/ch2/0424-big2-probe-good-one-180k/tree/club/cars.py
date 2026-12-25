"""Lifts to the start of a trip: a driver offers seats, people going take them."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from . import notices as tell
from .clock import read_time, write_time
from .notices import Notice


@dataclass
class Car:
    id: int
    driver_id: int
    leaves_from: str
    leaves_at: datetime
    seats: int                                   # seats for others
    riders: list[dict] = field(default_factory=list)   # [{"member_id", "seats"}] in the order they took them
    fuel_cost_id: int | None = None

    def taken(self) -> int:
        return sum(rider["seats"] for rider in self.riders)

    def free(self) -> int:
        return self.seats - self.taken()

    def rider(self, member_id: int) -> dict | None:
        return next((r for r in self.riders if r["member_id"] == member_id), None)

    def to_dict(self) -> dict:
        return {"id": self.id, "driver_id": self.driver_id, "from": self.leaves_from,
                "leaves_at": write_time(self.leaves_at), "seats": self.seats,
                "riders": [dict(rider) for rider in self.riders], "fuel_cost_id": self.fuel_cost_id}

    @classmethod
    def from_dict(cls, data: dict) -> Car:
        return cls(int(data["id"]), int(data["driver_id"]), str(data["from"]), read_time(data["leaves_at"]),
                   int(data["seats"]), [{"member_id": int(r["member_id"]), "seats": int(r["seats"])}
                                        for r in data.get("riders", [])],
                   None if data.get("fuel_cost_id") is None else int(data["fuel_cost_id"]))


def _name_for(reader, member) -> str:
    return member.name if reader.organiser else member.short_name


def tell_driver(places, trip, car: Car, rider_id: int, change: str) -> None:
    driver, rider = places.record.member(car.driver_id), places.record.member(rider_id)
    if driver is None or rider is None:
        return
    places.notices.append(Notice(tell.CAR_RIDER, driver.id, trip.id,
                                 {"rider": _name_for(driver, rider), "change": change}))


def tell_riders_car_is_gone(places, trip, car: Car, except_ids=()) -> None:
    for rider in car.riders:
        if rider["member_id"] in except_ids:
            continue
        places.notices.append(Notice(tell.CAR_GONE, rider["member_id"], trip.id,
                                     {"car_from": car.leaves_from, "leaves_at": car.leaves_at}))


def free_cars_of_people_not_going(places) -> None:
    """Whoever is not going (or has left the club) drives and rides no more; the people concerned are told."""
    record = places.record
    for trip in record.trips.values():
        if not trip.cars:
            continue
        bookings = {b.member_id: b for b in trip.going}

        def here(member_id: int) -> bool:
            member = record.member(member_id)
            return (member_id in bookings or member_id in trip.kept) and member is not None and member.active

        for car in list(trip.cars):
            if not here(car.driver_id):
                trip.cars.remove(car)
                tell_riders_car_is_gone(places, trip, car,
                                        except_ids=[r["member_id"] for r in car.riders if not here(r["member_id"])])
                continue
            for rider in list(car.riders):
                if not here(rider["member_id"]):
                    car.riders.remove(rider)
                    tell_driver(places, trip, car, rider["member_id"], "is no longer going")
                elif rider["member_id"] in bookings and rider["seats"] > bookings[rider["member_id"]].seats:
                    rider["seats"] = bookings[rider["member_id"]].seats
