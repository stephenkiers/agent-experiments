from support import ClubTest

LEAVES = "2027-05-01T06:00:00Z"


class Cars(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan, self.eve = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe", "Eve Moss")
        self.walk = self.trip(places=6)
        self.url = f"/trips/{self.walk}"
        for member in (self.ann, self.bob, self.cat):
            self.join(self.walk, member)
        self.join(self.walk, self.dan, guest="Dee")

    def offer(self, who, seats=2, origin="Station", leaves=LEAVES):
        return self.call("POST", f"{self.url}/cars", {"seats": seats, "from": origin, "leaves_at": leaves}, who=who)

    def car(self, who=1, index=0):
        return self.ok("GET", f"{self.url}/cars", who=who)["cars"][index]

    def ride(self, car, who, **body):
        return self.call("POST", f"{self.url}/cars/{car}/ride", body, who=who)

    def test_offer_and_list(self):
        status, reply = self.offer(self.ann, seats=3)
        self.assertEqual((status, reply), (201, {"id": 1}))
        self.assertEqual(self.car(self.bob), {"id": 1, "driver_id": self.ann, "driver_name": "Ann L.", "from": "Station",
                                              "leaves_at": LEAVES, "seats": 3, "free": 3, "fuel_cost_id": None, "kept_until": None, "riders": []})
        self.assertEqual(self.car(1)["driver_name"], "Ann Lee")
        self.assertEqual(self.call("GET", f"{self.url}/cars", who=self.eve)[0], 403)

    def test_bad_offers(self):
        for body in ({"seats": 0}, {"seats": 9}, {"seats": True}, {"seats": 1.5}, {"seats": "2"},
                     {"from": ""}, {"from": "a\nb"}, {"from": "x" * 201}, {"from": 5},
                     {"leaves_at": "soon"}, {"leaves_at": "2027-05-01T08:00:01Z"}, {"leaves_at": None}):
            full = {"seats": 2, "from": "Station", "leaves_at": LEAVES, **body}
            status, reply = self.call("POST", f"{self.url}/cars", full, who=self.ann)
            self.assertEqual(status, 400, body)
            self.assertTrue(reply["message"])
        self.assertEqual(self.offer(self.ann, seats=8, leaves="2027-05-01T08:00:00Z")[0], 201)

    def test_offer_refusals(self):
        self.assertEqual(self.offer(self.eve)[0], 409)        # not going
        self.assertEqual(self.offer(self.ann)[0], 201)
        self.assertEqual(self.offer(self.ann)[0], 409)        # second car
        self.ride(1, self.bob)
        self.assertEqual(self.offer(self.bob)[0], 409)        # rider must give up first
        self.ride(1, self.bob, ride=False)
        self.assertEqual(self.offer(self.bob)[0], 201)
        self.assertEqual(self.call("POST", "/trips/99/cars", {}, who=self.ann)[0], 404)

    def test_riding(self):
        self.offer(self.ann, seats=2)
        self.assertEqual(self.ride(1, self.bob)[0], 200)
        self.assertEqual(self.ride(1, self.bob)[0], 200)      # again: nothing changes
        self.assertEqual(self.car()["riders"], [{"member_id": self.bob, "name": "Bob Ray", "seats": 1,
                                                   "kept_until": None}])
        self.assertEqual(self.mailed("car_rider"), ["ann"])
        self.assertEqual(self.ride(1, self.dan)[0], 409)      # two seats needed, one free
        self.assertEqual(self.ride(1, self.cat)[0], 200)
        self.assertEqual(self.car()["free"], 0)
        self.assertEqual(self.ride(1, self.ann)[0], 409)      # the driver
        self.assertEqual(self.ride(1, self.eve)[0], 409)      # not going
        self.assertEqual(self.call("POST", f"{self.url}/cars/9/ride", {}, who=self.bob)[0], 404)
        self.assertEqual(self.ride(1, self.bob, ride="no")[0], 400)

    def test_guest_takes_two_seats_and_late_guest(self):
        self.offer(self.ann, seats=3)
        self.ride(1, self.dan)
        self.assertEqual(self.car()["riders"][0]["seats"], 2)
        self.ride(1, self.bob)
        self.assertEqual(self.car()["free"], 0)
        # bob adds a guest later: no second seat, keeps the first
        self.ok("POST", f"{self.url}/signup", {"guest_name": "Bea"}, who=self.bob)
        self.assertEqual(self.ride(1, self.bob)[0], 409)
        self.assertEqual(self.car()["riders"][1]["seats"], 1)
        self.ride(1, self.dan, ride=False)
        self.assertEqual(self.ride(1, self.bob)[0], 200)
        self.assertEqual(self.car()["riders"][0]["seats"], 2)

    def test_one_seat_in_one_car(self):
        self.offer(self.ann)
        self.offer(self.bob)
        self.assertEqual(self.ride(1, self.cat)[0], 200)
        self.assertEqual(self.ride(2, self.cat)[0], 409)
        self.assertEqual(self.ride(2, self.ann)[0], 409)    # a driver
        self.ride(1, self.cat, ride=False)
        self.assertEqual(self.ride(2, self.cat)[0], 200)

    def test_giving_up(self):
        self.offer(self.ann)
        self.ride(1, self.bob)
        self.assertEqual(self.ride(1, self.cat, ride=False)[0], 200)     # has none: nothing
        self.assertEqual(self.mailed("car_rider"), ["ann"])
        self.ride(1, self.bob, ride=False)
        self.assertEqual(self.mailed("car_rider"), ["ann", "ann"])
        self.assertIn("given up", self.mails("car_rider")[1]["body"])
        self.assertIn("Bob R.", self.mails("car_rider")[1]["body"])
        self.assertEqual(self.car()["riders"], [])

    def test_taking_a_car_away(self):
        self.offer(self.ann)
        self.ride(1, self.bob)
        self.ride(1, self.cat)
        self.assertEqual(self.call("DELETE", f"{self.url}/cars/1", who=self.bob)[0], 403)
        self.assertEqual(self.call("DELETE", f"{self.url}/cars/7", who=self.ann)[0], 404)
        before = len(self.ok("GET", "/log")["log"])
        self.ok("DELETE", f"{self.url}/cars/1", who=self.ann)
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before + 1)     # own car: logged too (Change 65)
        self.assertEqual(sorted(self.mailed("car_gone")), ["bob", "cat"])
        body = self.mails("car_gone")[0]["body"]
        self.assertIn("Peak walk", body)
        self.assertIn("Station", body)
        self.assertIn("07:00", body)       # 06:00Z in London
        self.assertEqual(self.ok("GET", f"{self.url}/cars")["cars"], [])

    def test_organiser_takes_car_away_and_is_logged(self):
        self.offer(self.ann)
        self.ride(1, self.bob)
        before = len(self.ok("GET", "/log")["log"])
        self.ok("DELETE", f"{self.url}/cars/1")
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before + 1)
        self.assertEqual(self.mailed("car_gone"), ["bob"])

    def test_driver_who_stops_going_takes_car(self):
        self.offer(self.ann)
        self.ride(1, self.bob)
        self.leave(self.walk, self.ann)
        self.ok("POST", f"{self.url}/kept/release", {"member_id": self.ann})
        self.assertEqual(self.ok("GET", f"{self.url}/cars")["cars"], [])
        self.assertEqual(self.mailed("car_gone"), ["bob"])

    def test_rider_who_stops_going_loses_seat(self):
        self.offer(self.ann)
        self.ride(1, self.bob)
        self.leave(self.walk, self.bob)
        self.ok("POST", f"{self.url}/kept/release", {"member_id": self.bob})
        self.assertEqual(self.car()["riders"], [])
        self.assertEqual(self.mailed("car_rider"), ["ann", "ann"])
        self.assertIn("no longer going", self.mails("car_rider")[1]["body"])

    def test_cancel_frees_cars_and_sends_nothing(self):
        self.offer(self.ann)
        self.ride(1, self.bob)
        self.ok("POST", f"{self.url}/cancel")
        self.assertEqual(self.mailed("car_gone"), [])
        self.assertEqual(self.ok("GET", f"{self.url}/cars")["cars"], [])
        self.assertEqual(self.ride(1, self.cat)[0], 404)
        self.assertEqual(self.offer(self.cat)[0], 409)
        self.ok("POST", f"{self.url}/restore")
        self.assertEqual(self.ok("GET", f"{self.url}/cars")["cars"], [])

    def test_started_trip_refuses(self):
        self.offer(self.ann)
        self.at("2027-05-01T08:00:00Z")
        self.assertEqual(self.ride(1, self.bob)[0], 409)
        self.assertEqual(self.offer(self.bob)[0], 409)

    def test_moving_the_start_moves_the_cars(self):
        self.offer(self.ann)
        self.ok("PATCH", self.url, {"starts_at": "2027-05-01T10:00:00Z"})
        self.assertEqual(self.car()["leaves_at"], "2027-05-01T08:00:00Z")
        self.assertEqual(self.mailed("car_gone"), [])
        self.assertEqual(sorted(self.mailed("changed")), ["ann", "bob", "cat", "dan"])
        self.ok("PATCH", self.url, {"starts_at": "2027-05-01T09:00:00Z"})
        self.assertEqual(self.car()["leaves_at"], "2027-05-01T07:00:00Z")

    def test_export_and_copy(self):
        self.offer(self.ann)
        self.ride(1, self.bob)
        exported = [t for t in self.ok("GET", "/export")["trips"] if t["id"] == self.walk][0]
        self.assertEqual(exported["cars"][0]["riders"], [{"member_id": self.bob, "seats": 1}])
        new = self.ok("POST", f"{self.url}/copy", {"starts_at": "2027-06-01T08:00:00Z", "with": ["arrangements"]})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{new}")["id"], new)
        from club.records import Trip
        old = {k: v for k, v in exported.items() if k not in ("cars", "cars_made")}
        self.assertEqual(Trip.from_dict(old).cars, [])
        self.assertEqual(Trip.from_dict(exported).cars[0].riders[0]["seats"], 1)
        # deleted car ids are not reused
        self.ok("DELETE", f"{self.url}/cars/1")
        self.assertEqual(self.offer(self.cat)[1], {"id": 2})
