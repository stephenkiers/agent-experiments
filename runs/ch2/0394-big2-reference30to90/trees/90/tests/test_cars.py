"""Lifts: offering a car, taking and giving up seats, taking cars away, mail, moving the trip, export."""

import json
import unittest

from support import ClubTest, START

LEAVES = "2027-05-01T06:00:00Z"


class CarsTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy, self.di = self.members("Ann Lee", "Bob Ray", "Cy Poe", "Di Fox")
        self.walk = self.trip()
        for who in (self.ann, self.bob, self.cy):
            self.join(self.walk, who)

    def url(self, *more):
        return "/".join([f"/trips/{self.walk}/cars", *map(str, more)])

    def offer(self, who, seats=3, **extra):
        body = {"seats": seats, "from": "The pub", "leaves_at": LEAVES, **extra}
        return self.call("POST", self.url(), body, who=who)

    def car(self, who=None, seats=3):
        status, reply = self.offer(who or self.ann, seats)
        self.assertEqual(status, 201, reply)
        return reply["id"]

    def ride(self, car, who, body=None):
        return self.call("POST", self.url(car, "ride"), {} if body is None else body, who=who)

    def cars(self, who=1):
        return self.ok("GET", self.url(), who=who)["cars"]

    def test_offer_and_list(self):
        car = self.car(self.ann, 3)
        self.assertEqual(self.ride(car, self.bob)[0], 200)
        shown = self.cars()
        self.assertEqual(shown, [{"id": car, "driver_id": self.ann, "driver_name": "Ann Lee", "from": "The pub",
                                  "leaves_at": LEAVES, "seats": 3, "free": 2,
                                  "kept_until": None,
                                  "riders": [{"member_id": self.bob, "name": "Bob Ray", "seats": 1,
                                              "kept_until": None}],
                                  "fuel_cost_id": None}])
        self.assertEqual(self.cars(self.cy)[0]["driver_name"], "Ann L.")
        self.assertEqual(self.car(self.cy, 1), car + 1)
        self.assertEqual([c["id"] for c in self.cars()], [car, car + 1])

    def test_who_can_look(self):
        self.refused(403, "GET", self.url(), who=self.di)
        self.join(self.walk, self.di)
        self.ok("GET", self.url(), who=self.di)
        self.refused(404, "GET", "/trips/99/cars")

    def test_bad_offers(self):
        for extra in ({"seats": 0}, {"seats": 9}, {"seats": 2.5}, {"seats": True}, {"seats": "2"}, {"seats": None},
                      {"from": ""}, {"from": "  "}, {"from": "a" * 201}, {"from": "a\nb"}, {"from": 5},
                      {"leaves_at": "2027-05-01T08:00:01Z"}, {"leaves_at": "soon"}, {"leaves_at": None}):
            status, reply = self.offer(self.ann, **extra)
            self.assertEqual(status, 400, (extra, reply))
        self.assertEqual(self.call("POST", self.url(), {"seats": 2, "from": "x"}, who=self.ann)[0], 400)
        self.assertEqual(self.offer(self.ann, 8, **{"from": "a" * 200, "leaves_at": START})[0], 201)
        self.assertEqual(self.cars()[0]["from"], "a" * 200)

    def test_offer_refusals(self):
        self.assertEqual(self.offer(self.di)[0], 409)  # not going
        self.assertEqual(self.offer(self.ann, 2)[0], 201)
        self.assertEqual(self.offer(self.ann, 2)[0], 409)  # a second car
        self.assertEqual(self.ride(1, self.bob)[0], 200)
        self.assertEqual(self.offer(self.bob)[0], 409)  # must give up the seat first
        self.ride(1, self.bob, {"ride": False})
        self.assertEqual(self.offer(self.bob)[0], 201)
        self.assertEqual(self.call("POST", "/trips/99/cars", {}, who=self.ann)[0], 404)

    def test_waiting_cannot_offer(self):
        small = self.trip(places=1)
        self.join(small, self.ann)
        self.join(small, self.bob)
        status, _ = self.call("POST", f"/trips/{small}/cars", {"seats": 1, "from": "x", "leaves_at": LEAVES},
                              who=self.bob)
        self.assertEqual(status, 409)

    def test_ride_rules(self):
        car = self.car(self.ann, 2)
        self.assertEqual(self.ride(car, self.ann)[0], 409)  # the driver
        self.assertEqual(self.ride(car, self.di)[0], 409)  # not going
        self.assertEqual(self.ride(car, self.bob)[0], 200)
        self.assertEqual(self.ride(car, self.bob)[0], 200)  # again: no change
        self.assertEqual(self.cars()[0]["free"], 1)
        other = self.car(self.cy, 2)
        self.assertEqual(self.ride(other, self.bob)[0], 409)  # a seat elsewhere already
        self.assertEqual(self.ride(car + 50, self.bob)[0], 404)
        self.assertEqual(self.ride(car, self.cy)[0], 409)  # a driver
        self.assertEqual(self.ride(car, self.bob, {"ride": "no"})[0], 400)
        self.assertEqual(self.ride(car, self.bob, {"ride": False})[0], 200)
        self.assertEqual(self.ride(car, self.bob, {"ride": False})[0], 200)  # nothing to give up
        self.assertEqual(self.cars()[0]["free"], 2)
        self.assertEqual(self.ride(other, self.bob)[0], 200)

    def test_guest_takes_two_seats(self):
        car = self.car(self.ann, 3)
        self.join(self.walk, self.di, guest="Gus")
        self.assertEqual(self.ride(car, self.di)[0], 200)
        self.assertEqual(self.cars()[0]["riders"][0]["seats"], 2)
        self.assertEqual(self.ride(car, self.bob)[0], 200)
        self.assertEqual(self.ride(car, self.cy)[0], 409)  # full
        self.assertEqual(self.cars()[0]["free"], 0)

    def test_too_few_seats_for_a_pair(self):
        car = self.car(self.ann, 1)
        self.join(self.walk, self.di, guest="Gus")
        self.assertEqual(self.ride(car, self.di)[0], 409)
        self.assertEqual(self.cars()[0]["riders"], [])

    def test_guest_added_later_needs_the_second_seat(self):
        car = self.car(self.ann, 3)
        self.ride(car, self.bob)
        self.join(self.walk, self.bob, guest="Gus")
        self.assertEqual(self.ride(car, self.bob)[0], 200)
        self.assertEqual(self.cars()[0]["riders"][0]["seats"], 2)
        self.assertEqual(self.cars()[0]["free"], 1)
        self.assertEqual(self.mailed("car_rider"), ["ann", "ann"])

    def test_late_guest_without_a_free_seat_keeps_first(self):
        car = self.car(self.ann, 2)
        self.ride(car, self.bob)
        self.ride(car, self.cy)
        self.join(self.walk, self.bob, guest="Gus")
        self.assertEqual(self.ride(car, self.bob)[0], 409)
        self.assertEqual([r["seats"] for r in self.cars()[0]["riders"]], [1, 1])

    def test_closed_trips(self):
        car = self.car(self.ann, 3)
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.assertEqual(self.offer(self.cy)[0], 409)
        self.assertEqual(self.cars(), [])  # cancelling takes every car away, without a mail each
        self.assertEqual(self.mails("car_gone"), [])
        self.ok("POST", f"/trips/{self.walk}/restore")
        car = self.car(self.ann, 3)  # a driver offers the car again
        self.assertEqual(self.ride(car, self.bob)[0], 200)
        self.at("2027-05-01T09:00:00Z")
        self.assertEqual(self.ride(car, self.cy)[0], 409)
        self.assertEqual(self.ride(car, self.bob, {"ride": False})[0], 409)
        self.assertEqual(self.offer(self.cy)[0], 409)

    def test_delete(self):
        car = self.car(self.ann)
        self.ride(car, self.bob)
        self.refused(403, "DELETE", self.url(car), who=self.bob)
        self.refused(404, "DELETE", self.url(car + 1), who=self.ann)
        self.ok("DELETE", self.url(car), who=self.ann)
        self.assertEqual(self.cars(), [])
        self.assertEqual(self.mailed("car_gone"), ["bob"])
        again = self.car(self.ann)
        self.assertNotEqual(again, car)
        self.ok("DELETE", self.url(again))  # an organiser
        self.assertEqual(self.mailed("car_gone"), ["bob"])  # no riders

    def test_car_gone_mail_names_trip_place_and_time(self):
        car = self.car(self.ann)
        self.ride(car, self.bob)
        self.ride(car, self.cy)
        self.ok("DELETE", self.url(car), who=self.ann)
        mails = self.mails("car_gone")
        self.assertEqual(sorted(m["to"] for m in mails), ["bob@example.org", "cy@example.org"])
        body = mails[0]["subject"] + mails[0]["body"]
        self.assertIn("Peak walk", body)
        self.assertIn("The pub", body)
        self.assertIn("07:00", body)  # 06:00Z in London

    def test_driver_stops_going(self):
        car = self.car(self.ann)
        self.ride(car, self.bob)
        self.leave(self.walk, self.ann)
        self.at("2027-04-02T13:00:00Z")
        self.assertEqual(self.cars(), [])
        self.assertEqual(self.mailed("car_gone"), ["bob"])
        self.ok("POST", f"/trips/{self.walk}/signup", {}, who=self.ann)
        self.assertEqual(self.cars(), [])

    def test_removed_member_takes_car(self):
        self.car(self.ann)
        self.ok("DELETE", f"/members/{self.ann}")
        self.assertEqual(self.cars(), [])

    def test_rider_mails(self):
        car = self.car(self.ann)
        self.ride(car, self.bob)
        self.ride(car, self.bob)
        self.assertEqual(self.mailed("car_rider"), ["ann"])
        mail = self.mails("car_rider")[0]
        self.assertIn("Bob R.", mail["body"])
        self.assertIn("Peak walk", mail["body"])
        self.ride(car, self.bob, {"ride": False})
        self.ride(car, self.bob, {"ride": False})
        self.assertEqual(self.mailed("car_rider"), ["ann", "ann"])
        self.ride(car, self.cy)
        self.leave(self.walk, self.cy)
        self.at("2027-04-02T13:00:00Z")
        self.assertEqual(self.mailed("car_rider"), ["ann"] * 4)
        self.assertEqual(self.cars()[0]["riders"], [])

    def test_trip_sheet_move_shifts_cars(self):
        car = self.car(self.ann)
        before = len(self.mails())
        self.ok("PATCH", f"/trips/{self.walk}", {"starts_at": "2027-05-01T10:00:00Z"})
        self.assertEqual(self.cars()[0]["leaves_at"], "2027-05-01T08:00:00Z")
        self.ok("PATCH", f"/trips/{self.walk}", {"starts_at": "2027-04-30T10:00:00Z", "title": "Peak"})
        self.assertEqual(self.cars()[0]["leaves_at"], "2027-04-30T08:00:00Z")
        self.assertEqual({m["kind"] for m in self.mails()[before:]}, {"changed"})
        self.assertEqual(car, self.cars()[0]["id"])

    def test_restore_drops_those_who_left_the_club(self):
        car = self.car(self.ann)
        self.ride(car, self.bob)
        self.ok("DELETE", f"/members/{self.bob}")
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.ok("POST", f"/trips/{self.walk}/restore")
        self.assertEqual(self.cars(), [])

    def test_copy_has_no_cars_and_export_round_trips(self):
        car = self.car(self.ann)
        self.ride(car, self.bob)
        copy = self.ok("POST", f"/trips/{self.walk}/copy", {"starts_at": "2027-06-01T08:00:00Z"})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{copy}/cars")["cars"], [])
        export = self.ok("GET", "/export")
        exported = [t for t in export["trips"] if t["id"] == self.walk][0]
        self.assertEqual(exported["cars"][0]["riders"], [{"member_id": self.bob, "seats": 1}])
        self.assertEqual(exported["cars"][0]["driver_id"], self.ann)
        self.assertEqual(self.car(self.cy), car + 1)
        self.ok("DELETE", self.url(car + 1))
        self.assertEqual(self.car(self.cy), car + 2)  # ids are not reused

    def test_import_with_and_without_cars(self):
        car = self.car(self.ann)
        self.ride(car, self.bob)
        export = self.ok("GET", "/export")
        old = json.loads(json.dumps(export))
        for trip in old["trips"]:
            trip.pop("cars", None)
            trip.pop("next_car_id", None)
        self._import(old, "old")
        self.assertEqual(self.cars(), [])
        self.assertEqual(self.car(self.ann), 1)
        self._import(export, "new")
        self.assertEqual(self.cars()[0]["riders"][0]["member_id"], self.bob)
        self.assertEqual(self.car(self.cy), car + 1)

    def _import(self, export, name):
        import tempfile
        from pathlib import Path
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / f"{name}.json"
        path.write_text(json.dumps(export))
        fresh = tempfile.TemporaryDirectory()
        self.addCleanup(fresh.cleanup)
        self.data = Path(fresh.name)
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(path))


if __name__ == "__main__":
    unittest.main()
