"""Lifts to the start."""

import json
import unittest

from support import ClubTest, NOW, START

LEAVES = "2027-05-01T06:00:00Z"


class CarTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan, self.eve = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe", "Eve Moss")
        self.walk = self.trip(places=6)
        self.url = f"/trips/{self.walk}"
        for who in (self.ann, self.bob, self.cat, self.dan):
            self.join(self.walk, who)

    def offer(self, who, seats=3, **extra):
        body = {"seats": seats, "from": "Station", "leaves_at": LEAVES, **extra}
        return self.ok("POST", self.url + "/cars", body, who=who)["id"]

    def ride(self, who, car, **body):
        return self.ok("POST", f"{self.url}/cars/{car}/ride", body, who=who)

    def cars(self, who=1):
        return self.ok("GET", self.url + "/cars", who=who)["cars"]

    def test_offer_and_list(self):
        car = self.offer(self.ann)
        self.assertEqual(car, 1)
        self.assertEqual(self.cars(self.bob), [{
            "id": 1, "driver_id": self.ann, "driver_name": "Ann L.", "from": "Station", "leaves_at": LEAVES,
            "seats": 3, "free": 3, "fuel_cost_id": None, "kept_until": None, "riders": []}])
        self.assertEqual(self.cars()[0]["driver_name"], "Ann Lee")
        self.assertEqual(self.offer(self.bob, seats=8), 2)
        self.assertEqual([c["id"] for c in self.cars()], [1, 2])

    def test_offer_validation(self):
        base = {"seats": 2, "from": "Station", "leaves_at": LEAVES}
        for change in ({"seats": 0}, {"seats": 9}, {"seats": "2"}, {"seats": True}, {"seats": 1.5}, {"seats": None},
                       {"from": ""}, {"from": "  "}, {"from": "x" * 201}, {"from": "a\nb"}, {"from": 5}, {"from": None},
                       {"leaves_at": "soon"}, {"leaves_at": None}, {"leaves_at": "2027-05-01T08:00:01Z"}):
            self.refused(400, "POST", self.url + "/cars", {**base, **change}, who=self.ann)
        self.ok("POST", self.url + "/cars", {**base, "from": "x" * 200, "leaves_at": START, "seats": 8}, who=self.ann)
        self.assertEqual(len(self.cars()), 1)

    def test_offer_refusals(self):
        self.refused(409, "POST", self.url + "/cars", {"seats": 1, "from": "S", "leaves_at": LEAVES}, who=self.eve)
        self.refused(404, "POST", "/trips/99/cars", {"seats": 1, "from": "S", "leaves_at": LEAVES}, who=self.ann)
        self.offer(self.ann)
        self.refused(409, "POST", self.url + "/cars", {"seats": 1, "from": "S", "leaves_at": LEAVES}, who=self.ann)
        self.ride(self.bob, 1)
        self.refused(409, "POST", self.url + "/cars", {"seats": 1, "from": "S", "leaves_at": LEAVES}, who=self.bob)
        self.ride(self.bob, 1, ride=False)
        self.offer(self.bob)

    def test_ride_and_give_up(self):
        car = self.offer(self.ann, seats=2)
        self.ride(self.bob, car)
        self.ride(self.bob, car)
        self.assertEqual(self.cars()[0]["riders"], [{"member_id": self.bob, "name": "Bob Ray", "seats": 1,
                                                       "kept_until": None}])
        self.assertEqual(self.cars()[0]["free"], 1)
        self.ride(self.cat, car)
        self.refused(409, "POST", f"{self.url}/cars/{car}/ride", {}, who=self.dan)
        self.ride(self.bob, car, ride=False)
        self.ride(self.bob, car, ride=False)
        self.assertEqual(self.cars()[0]["free"], 1)
        self.ride(self.dan, car)
        self.assertEqual([r["member_id"] for r in self.cars()[0]["riders"]], [self.cat, self.dan])

    def test_ride_refusals(self):
        car = self.offer(self.ann)
        other = self.offer(self.bob)
        self.refused(400, "POST", f"{self.url}/cars/{car}/ride", {"ride": "no"}, who=self.cat)
        self.refused(409, "POST", f"{self.url}/cars/{car}/ride", {}, who=self.eve)
        self.refused(409, "POST", f"{self.url}/cars/{car}/ride", {}, who=self.ann)
        self.refused(409, "POST", f"{self.url}/cars/{car}/ride", {}, who=self.bob)
        self.refused(404, "POST", f"{self.url}/cars/99/ride", {}, who=self.cat)
        self.refused(404, "POST", f"/trips/99/cars/{car}/ride", {}, who=self.cat)
        self.ride(self.cat, car)
        self.refused(409, "POST", f"{self.url}/cars/{other}/ride", {}, who=self.cat)
        self.ride(self.cat, other, ride=False)  # not a rider of that car: changes nothing
        self.assertEqual(len(self.cars()[0]["riders"]), 1)

    def test_guest_takes_two_seats(self):
        car = self.offer(self.ann, seats=3)
        self.ok("POST", self.url + "/signup", {"guest_name": "Gus"}, who=self.bob)
        self.ride(self.bob, car)
        self.assertEqual(self.cars()[0]["riders"][0]["seats"], 2)
        self.ride(self.cat, car)
        self.assertEqual(self.cars()[0]["free"], 0)

    def test_guest_added_later_gets_second_seat(self):
        car = self.offer(self.ann, seats=2)
        self.ride(self.bob, car)
        self.ok("POST", self.url + "/signup", {"guest_name": "Gus"}, who=self.bob)
        self.ride(self.bob, car)
        self.assertEqual(self.cars()[0]["riders"][0]["seats"], 2)
        self.assertEqual(self.mailed("car_rider"), ["ann", "ann"])

    def test_second_seat_refused_when_full(self):
        car = self.offer(self.ann, seats=2)
        self.ride(self.bob, car)
        self.ride(self.cat, car)
        self.ok("POST", self.url + "/signup", {"guest_name": "Gus"}, who=self.bob)
        self.refused(409, "POST", f"{self.url}/cars/{car}/ride", {}, who=self.bob)
        self.assertEqual([r["seats"] for r in self.cars()[0]["riders"]], [1, 1])

    def test_mail_to_driver(self):
        car = self.offer(self.ann)
        self.ride(self.bob, car)
        self.assertEqual(self.mailed("car_rider"), ["ann"])
        self.assertIn("Bob R.", self.mails("car_rider")[0]["body"])
        self.assertNotIn("@", self.mails("car_rider")[0]["body"])
        self.assertIn("Peak walk", self.mails("car_rider")[0]["subject"])
        self.ride(self.bob, car)
        self.assertEqual(self.mailed("car_rider"), ["ann"])
        self.ride(self.bob, car, ride=False)
        self.assertEqual(self.mailed("car_rider"), ["ann", "ann"])
        self.ride(self.bob, car, ride=False)
        self.assertEqual(self.mailed("car_rider"), ["ann", "ann"])

    def test_rider_who_stops_going(self):
        car = self.offer(self.ann)
        self.ride(self.bob, car)
        self.ride(self.cat, car)
        self.leave(self.walk, self.bob)
        self.at("2027-04-03T00:00:00Z")   # the seat was kept for a day
        self.assertEqual([r["member_id"] for r in self.cars()[0]["riders"]], [self.cat])
        self.assertEqual(self.mailed("car_rider"), ["ann", "ann", "ann"])
        self.assertIn("no longer going", self.mails("car_rider")[-1]["body"])
        self.ok("POST", self.url + "/dropout", {"member_id": self.cat})
        self.at("2027-04-06T00:00:00Z")
        self.assertEqual(self.cars()[0]["riders"], [])

    def test_organiser_dropping_the_driver_is_left_out_of_mail(self):
        car = self.offer(1) if False else None
        self.ok("POST", self.url + "/signup", {}, who=1)
        car = self.offer(1)
        self.ride(self.bob, car)
        self.assertEqual(self.mailed("car_rider"), ["boss"])
        self.ok("POST", self.url + "/dropout", {"member_id": self.bob})
        self.assertEqual(self.mailed("car_rider"), ["boss"])  # the organiser did it, so is not told

    def test_driver_stops_going(self):
        car = self.offer(self.ann)
        self.ride(self.bob, car)
        self.ride(self.cat, car)
        self.leave(self.walk, self.ann)
        self.at("2027-04-03T00:00:00Z")   # the car was kept for a day
        self.assertEqual(self.cars(), [])
        self.assertEqual(sorted(self.mailed("car_gone")), ["bob", "cat"])
        body = self.mails("car_gone")[0]["body"]
        self.assertIn("Station", body)
        self.assertIn("Peak walk", body)
        self.assertEqual(self.mailed("car_rider"), ["ann", "ann"])
        self.assertFalse([m for m in self.mails("car_rider") if "no longer going" in m["body"]])

    def test_delete_rules(self):
        car = self.offer(self.ann)
        self.ride(self.bob, car)
        self.refused(403, "DELETE", f"{self.url}/cars/{car}", who=self.bob)
        self.refused(403, "DELETE", f"{self.url}/cars/{car}", who=self.eve)
        self.refused(404, "DELETE", f"{self.url}/cars/99")
        self.refused(404, "DELETE", f"/trips/99/cars/{car}")
        before = len(self.ok("GET", "/log")["log"])
        self.ok("DELETE", f"{self.url}/cars/{car}")
        self.assertEqual(self.mailed("car_gone"), ["bob"])
        self.assertEqual(self.cars(), [])
        new = self.ok("GET", "/log")["log"][before:]
        self.assertEqual([(n["member"], n["trip_id"]) for n in new], [("ann@example.org", self.walk)])
        mine = self.offer(self.ann)
        self.ok("DELETE", f"{self.url}/cars/{mine}", who=self.ann)
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before + 3)   # the offer and the car taken away: ann's own
        self.assertEqual(self.mailed("car_gone"), ["bob"])

    def test_organiser_rider_is_mailed_when_deleting(self):
        self.ok("POST", self.url + "/signup", {}, who=1)
        car = self.offer(self.ann)
        self.ride(1, car)
        self.ride(self.bob, car)
        self.ok("DELETE", f"{self.url}/cars/{car}")
        self.assertEqual(self.mailed("car_gone"), ["boss", "bob"])

    def test_listing_access(self):
        self.offer(self.ann)
        self.refused(403, "GET", self.url + "/cars", who=self.eve)
        self.refused(404, "GET", "/trips/99/cars")
        small = self.trip(places=1, title="Small")
        self.join(small, self.ann)
        self.join(small, self.bob)
        self.refused(403, "GET", f"/trips/{small}/cars", who=self.bob)

    def test_cancelled_and_started(self):
        car = self.offer(self.ann)
        self.ride(self.bob, car)
        self.ok("POST", self.url + "/cancel", {})
        self.assertEqual(len(self.cars()), 0)   # Change 74: cancelling frees the lifts
        self.assertEqual(self.mails("car_gone"), [])
        self.refused(409, "POST", self.url + "/cars", {"seats": 1, "from": "S", "leaves_at": LEAVES}, who=self.cat)
        self.ok("POST", self.url + "/restore", {})
        self.assertEqual(self.cars(), [])   # a driver offers the car again
        car = self.offer(self.ann)
        self.set_time("2027-05-01T09:00:00Z")
        self.refused(409, "POST", self.url + "/cars", {"seats": 1, "from": "S", "leaves_at": LEAVES}, who=self.cat)
        self.refused(409, "POST", f"{self.url}/cars/{car}/ride", {}, who=self.cat)

    def test_moving_the_start_moves_leaves_at(self):
        self.offer(self.ann)
        before = len(self.mails("changed"))
        self.ok("PATCH", self.url, {"starts_at": "2027-05-02T09:00:00Z"})
        self.assertEqual(self.cars()[0]["leaves_at"], "2027-05-02T07:00:00Z")
        self.assertEqual(len(self.mails("changed")) - before, 4)
        self.assertEqual(self.mails("car_gone"), [])
        self.ok("PATCH", self.url, {"starts_at": "2027-05-02T07:30:00Z"})
        self.assertEqual(self.cars()[0]["leaves_at"], "2027-05-02T05:30:00Z")
        self.ok("PATCH", self.url, {"title": "Renamed"})
        self.assertEqual(self.cars()[0]["leaves_at"], "2027-05-02T05:30:00Z")

    def test_copy_has_none(self):
        self.offer(self.ann)
        copy = self.ok("POST", self.url + "/copy", {"starts_at": "2027-06-01T08:00:00Z"})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{copy}/cars")["cars"], [])

    def test_removed_member(self):
        car = self.offer(self.ann)
        self.ride(self.bob, car)
        self.ok("DELETE", f"/members/{self.bob}")
        self.assertEqual(self.cars()[0]["riders"], [])
        self.ok("DELETE", f"/members/{self.ann}")
        self.assertEqual(self.cars(), [])

    def test_export_and_old_import(self):
        car = self.offer(self.ann)
        self.ride(self.bob, car)
        data = self.ok("GET", "/export")
        mine = [t for t in data["trips"] if t["id"] == self.walk][0]
        self.assertEqual(mine["cars"][0]["riders"], [{"member_id": self.bob, "seats": 1}])
        for item in data["trips"]:
            del item["cars"]
        path = self.data / "old.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        self.assertEqual(self.cars(), [])

    def test_export_roundtrip(self):
        car = self.offer(self.ann)
        self.ride(self.bob, car)
        path = self.data / "new.json"
        path.write_text(json.dumps(self.ok("GET", "/export")))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        self.assertEqual(self.cars()[0]["riders"][0]["member_id"], self.bob)


if __name__ == "__main__":
    unittest.main()
