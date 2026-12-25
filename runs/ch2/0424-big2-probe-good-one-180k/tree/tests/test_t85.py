import json

from support import ClubTest, START

LEAVES = "2027-05-01T06:00:00Z"


class Kept(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy, self.dan = self.members("Ann Lee", "Bob Ray", "Cy Dee", "Dan Fox")
        self.walk = self.trip(places=3)
        self.url = f"/trips/{self.walk}"
        self.ok("PATCH", self.url, {"kit": [{"name": "Helmet", "count": 3}],
                                    "duties": [{"name": "Washing up", "people": 2}]})
        self.join(self.walk, self.ann, guest="Zed")
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cy)         # waiting? places=3: ann+guest =2, bob =1 -> cy waits
        self.ok("POST", f"{self.url}/kit/take", {"name": "Helmet", "count": 2}, who=self.ann)
        self.ok("POST", f"{self.url}/duties", {"name": "Washing up"}, who=self.ann)
        self.ok("POST", f"{self.url}/cars", {"seats": 2, "from": "Station", "leaves_at": LEAVES}, who=self.ann)
        self.ok("POST", f"{self.url}/cars/1/ride", {}, who=self.bob)

    def kit(self, who=1):
        return self.ok("GET", f"{self.url}/kit", who=who)["kit"][0]

    def cars(self, who=1):
        return self.ok("GET", f"{self.url}/cars", who=who)["cars"]

    def duties(self, who=1):
        return self.ok("GET", f"{self.url}/duties", who=who)["duties"][0]

    def drop(self, who):
        return self.ok("POST", f"{self.url}/dropout", {}, who=who)

    def test_kept_for_a_day(self):
        self.drop(self.ann)
        kit = self.kit()
        self.assertEqual(kit["free"], 1)
        self.assertEqual(kit["taken_by"][0]["kept_until"], "2027-04-02T12:00:00Z")
        self.assertEqual(self.duties()["free"], 1)
        self.assertEqual(self.duties()["done_by"][0]["kept_until"], "2027-04-02T12:00:00Z")
        self.assertEqual(self.cars(self.bob)[0]["kept_until"], "2027-04-02T12:00:00Z")
        self.assertEqual(self.mailed("car_gone"), [])
        self.at("2027-04-02T11:59:00Z")
        self.assertEqual(self.kit()["free"], 1)
        self.at("2027-04-02T12:00:00Z")
        self.assertEqual(self.kit()["free"], 3)
        self.assertEqual(self.kit()["taken_by"], [])
        self.assertEqual(self.duties()["done_by"], [])
        self.assertEqual(self.cars(), [])
        self.assertEqual(self.mailed("car_gone"), ["bob"])

    def test_nobody_else_can_have_it(self):
        self.drop(self.ann)
        self.ok("POST", f"{self.url}/kit/take", {"name": "Helmet", "count": 1}, who=self.bob)
        self.refused(409, "POST", f"{self.url}/kit/take", {"name": "Helmet", "count": 1}, who=self.cy)
        self.ok("POST", f"{self.url}/duties", {"name": "Washing up"}, who=self.bob)
        self.refused(409, "POST", f"{self.url}/duties", {"name": "Washing up"}, who=self.cy)

    def test_back_in_time_has_it_all(self):
        self.drop(self.ann)
        self.at("2027-04-02T08:00:00Z")
        self.leave(self.walk, self.cy)
        self.ok("POST", f"{self.url}/signup", {"guest_name": "Zed"}, who=self.ann)
        self.assertEqual(self.ok("GET", self.url, who=self.ann)["me"]["status"], "going")
        self.at("2027-04-03T12:00:00Z")
        self.assertEqual(self.kit()["taken_by"][0]["count"], 2)
        self.assertIsNone(self.kit()["taken_by"][0]["kept_until"])
        self.assertEqual(self.cars()[0]["driver_id"], self.ann)
        self.assertEqual(self.mailed("car_gone"), [])
        self.assertEqual(len(self.duties()["done_by"]), 1)

    def test_back_with_fewer_seats_has_less(self):
        self.drop(self.ann)
        self.at("2027-04-02T08:00:00Z")
        self.ok("POST", f"{self.url}/signup", {}, who=self.ann)       # without the guest this time
        self.at("2027-04-02T13:00:00Z")
        self.assertEqual(self.kit()["taken_by"][0]["count"], 1)

    def test_waiting_at_the_time_is_free(self):
        self.drop(self.ann)           # cy moves up into the free places; ann returns waiting
        self.at("2027-04-02T08:00:00Z")
        self.ok("POST", f"{self.url}/signup", {"guest_name": "Zed"}, who=self.ann)
        self.assertNotEqual(self.ok("GET", self.url, who=self.ann)["me"]["status"], "going")
        self.assertEqual(self.kit()["free"], 1)
        self.at("2027-04-02T12:00:00Z")
        self.assertEqual(self.kit()["free"], 3)

    def test_last_day_nothing_to_wait_for(self):
        self.at("2027-04-30T20:00:00Z")
        self.drop(self.ann)
        self.assertEqual(self.kit()["free"], 3)
        self.assertEqual(self.mailed("car_gone"), ["bob"])

    def test_until_24_hours_before_start(self):
        self.at("2027-04-30T00:00:00Z")
        self.drop(self.ann)
        self.assertEqual(self.kit()["taken_by"][0]["kept_until"], "2027-04-30T08:00:00Z")
        self.at("2027-04-30T08:00:00Z")
        self.assertEqual(self.kit()["free"], 3)

    def test_release(self):
        self.drop(self.ann)
        self.assertEqual(self.call("POST", f"{self.url}/kept/release", {"member_id": self.ann}, who=self.bob)[0], 403)
        self.refused(409, "POST", f"{self.url}/kept/release", {"member_id": self.dan})
        self.refused(409, "POST", f"{self.url}/kept/release", {"member_id": self.bob})
        self.refused(404, "POST", f"{self.url}/kept/release", {"member_id": 99})
        self.refused(400, "POST", f"{self.url}/kept/release", {})
        self.refused(404, "POST", "/trips/99/kept/release", {"member_id": self.ann})
        logged = len(self.ok("GET", "/log")["log"])
        self.assertEqual(self.call("POST", f"{self.url}/kept/release", {"member_id": self.ann}), (200, {}))
        self.assertEqual(len(self.ok("GET", "/log")["log"]), logged + 1)
        self.assertEqual(self.kit()["free"], 3)
        self.assertEqual(self.mailed("car_gone"), ["bob"])
        self.refused(409, "POST", f"{self.url}/kept/release", {"member_id": self.ann})

    def test_car_that_is_kept(self):
        self.ok("POST", f"{self.url}/cars/1/ride", {"ride": False}, who=self.bob)
        self.ok("POST", f"{self.url}/cars/1/ride", {}, who=self.bob)
        self.drop(self.ann)
        self.refused(409, "POST", f"{self.url}/cars/1/ride", {}, who=self.cy)
        self.assertEqual(self.cars(self.bob)[0]["riders"][0]["member_id"], self.bob)
        self.assertEqual(self.ok("POST", f"{self.url}/cars/1/ride", {"ride": False}, who=self.bob), {})
        self.assertEqual(self.cars(self.bob)[0]["riders"], [])

    def test_kept_rider_and_order(self):
        self.ok("POST", f"{self.url}/signup", {}, who=self.dan)    # waits
        self.drop(self.bob)
        car = self.cars(self.ann)[0]
        self.assertEqual(car["riders"][0]["kept_until"], "2027-04-02T12:00:00Z")
        self.assertEqual(car["free"], 1)
        self.assertIsNone(car["kept_until"])
        self.ok("PATCH", self.url, {"places": 5})
        self.ok("POST", f"{self.url}/kit/take", {"name": "Helmet", "count": 1}, who=self.cy)
        self.drop(self.ann)
        kit = self.kit()["taken_by"]
        self.assertEqual([t["member_id"] for t in kit], [self.cy, self.ann])
        self.assertEqual([t["kept_until"] is None for t in kit], [True, False])

    def test_left_the_club_or_cancelled_frees_at_once(self):
        self.drop(self.ann)
        self.ok("DELETE", f"/members/{self.ann}")
        self.assertEqual(self.kit()["free"], 3)
        self.assertEqual(self.mailed("car_gone"), ["bob"])

    def test_cancel_frees_at_once(self):
        self.drop(self.ann)
        self.ok("POST", f"{self.url}/cancel", {})
        self.assertEqual(self.kit()["free"], 3)
        self.assertEqual(self.office.record.trips[self.walk].kept, {})

    def test_other_ways_keep_nothing(self):
        self.ok("DELETE", f"/members/{self.bob}")
        self.assertEqual(self.office.record.trips[self.walk].kept, {})

    def test_sheet_leaves_out_what_is_kept(self):
        self.ok("PATCH", self.url, {"kit": [{"name": "Helmet", "count": 3}]})
        self.ok("POST", f"{self.url}/kit/take", {"name": "Helmet", "count": 1}, who=self.bob)
        before = self.ok("GET", f"{self.url}/sheet")
        self.assertIn("Helmet 3", json.dumps(before))
        self.drop(self.ann)
        after = json.dumps(self.ok("GET", f"{self.url}/sheet"))
        self.assertIn("Helmet 1", after)
        self.assertNotIn("Helmet 3", after)
        self.assertNotIn("Washing up: Ann Lee", after)

    def test_export_and_old_export(self):
        self.drop(self.ann)
        exported = self.ok("GET", "/export")
        self.assertIn("2027-04-02T12:00:00Z", json.dumps(exported["trips"]))
        for trip in exported["trips"]:
            trip.pop("kept", None)
        source = self.data / "old.json"
        source.write_text(json.dumps(exported))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.office.record.trips[self.walk].kept, {})
        self.assertEqual(self.kit()["free"], 3)
