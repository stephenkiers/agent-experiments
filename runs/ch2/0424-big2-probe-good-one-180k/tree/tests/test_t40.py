from support import ClubTest

LEAVES = "2027-05-01T06:00:00Z"


class Petrol(ClubTest):
    config = {"mileage_rate": 0.45}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.trip(places=6)
        self.url = f"/trips/{self.walk}"
        for member in (self.ann, self.bob, self.cat, self.dan):
            self.join(self.walk, member)
        self.car = self.ok("POST", f"{self.url}/cars", {"seats": 3, "from": "Station", "leaves_at": LEAVES},
                           who=self.ann)["id"]
        self.ok("POST", f"{self.url}/cars/{self.car}/ride", {}, who=self.cat)
        self.ok("POST", f"{self.url}/cars/{self.car}/ride", {}, who=self.bob)

    def fuel(self, who=None, **body):
        return self.call("POST", f"{self.url}/cars/{self.car}/fuel", body, who=who or self.ann)

    def costs(self):
        return self.ok("GET", f"{self.url}/costs")["costs"]

    def test_amount_makes_a_shared_cost(self):
        status, reply = self.fuel(amount="20.00")
        self.assertEqual(status, 200)
        cost = [c for c in self.costs() if c["id"] == reply["cost_id"]][0]
        self.assertEqual((cost["description"], cost["amount_pence"], cost["category"], cost["paid_by"]),
                         ("Fuel", 2000, "travel", self.ann))
        self.assertEqual(cost["shared_by"], [self.ann, self.cat, self.bob])
        self.assertEqual(self.ok("GET", f"{self.url}/cars", who=self.ann)["cars"][0]["fuel_cost_id"], reply["cost_id"])

    def test_miles_use_the_rate(self):
        status, reply = self.fuel(miles=12.5)
        self.assertEqual(status, 200)
        self.assertEqual(self.costs()[0]["amount_pence"], 562)    # 562.5 pence: an exact half rounds down

    def test_organiser_records_for_the_driver_and_is_logged(self):
        before = len(self.ok("GET", "/log")["log"])
        status, reply = self.fuel(who=1, amount=10)
        self.assertEqual(status, 200)
        self.assertEqual(self.costs()[0]["paid_by"], self.ann)
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before + 1)
        before = len(self.ok("GET", "/log")["log"])
        self.fuel(amount=11)
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before + 1)   # logged too (Change 65)

    def test_who_may(self):
        self.assertEqual(self.fuel(who=self.bob, amount=5)[0], 403)
        self.assertEqual(self.call("POST", f"{self.url}/cars/9/fuel", {"amount": 5}, who=self.ann)[0], 404)
        self.assertEqual(self.call("POST", "/trips/99/cars/1/fuel", {"amount": 5}, who=self.ann)[0], 404)
        self.assertEqual(self.costs(), [])

    def test_bad_values(self):
        for body in ({}, {"amount": 5, "miles": 5}, {"amount": "abc"}, {"amount": 0}, {"amount": True},
                     {"miles": 0}, {"miles": -2}, {"miles": 1.25}, {"miles": "5"}, {"miles": True}):
            status, reply = self.fuel(**body)
            self.assertEqual(status, 400, body)
            self.assertTrue(reply["message"])
        self.assertEqual(self.costs(), [])

    def test_again_changes_the_same_cost(self):
        first = self.fuel(amount=20)[1]["cost_id"]
        self.ok("POST", f"{self.url}/cars/{self.car}/ride", {"ride": False}, who=self.bob)
        self.ok("POST", f"{self.url}/cars/{self.car}/ride", {}, who=self.dan)
        self.assertEqual(self.costs()[0]["shared_by"], [self.ann, self.cat, self.bob])   # nothing changed yet
        again = self.fuel(amount=30)[1]["cost_id"]
        self.assertEqual(again, first)
        self.assertEqual(len(self.costs()), 1)
        self.assertEqual((self.costs()[0]["amount_pence"], self.costs()[0]["shared_by"]),
                         (3000, [self.ann, self.cat, self.dan]))
        log = self.ok("GET", f"{self.url}/costs/log")
        self.assertEqual([entry["action"] for entry in log["log"]], ["added", "changed"])

    def test_deleted_cost_is_made_again_and_car_away_keeps_cost(self):
        first = self.fuel(amount=20)[1]["cost_id"]
        self.ok("DELETE", f"{self.url}/costs/{first}")
        self.assertIsNone(self.ok("GET", f"{self.url}/cars", who=self.ann)["cars"][0]["fuel_cost_id"])
        second = self.fuel(amount=20)[1]["cost_id"]
        self.assertNotEqual(first, second)
        self.ok("DELETE", f"{self.url}/cars/{self.car}", who=self.ann)
        self.assertEqual(len(self.costs()), 1)

    def test_settled_accounts_refuse(self):
        self.at("2027-05-02T00:00:00Z")
        self.assertEqual(self.fuel(amount=20)[0], 200)      # after the trip is fine
        self.ok("POST", f"{self.url}/settle", {})
        status, reply = self.fuel(amount=25)
        self.assertEqual(status, 409)
        self.assertTrue(reply["message"])
        self.assertEqual(self.costs()[0]["amount_pence"], 2000)

    def test_rate_change_leaves_recorded_cost(self):
        self.fuel(miles=10)
        self.assertEqual(self.costs()[0]["amount_pence"], 450)

    def test_export_carries_fuel_cost_id(self):
        cost = self.fuel(amount=20)[1]["cost_id"]
        exported = [t for t in self.ok("GET", "/export")["trips"] if t["id"] == self.walk][0]
        self.assertEqual(exported["cars"][0]["fuel_cost_id"], cost)
        from club.cars import Car
        old = {k: v for k, v in exported["cars"][0].items() if k != "fuel_cost_id"}
        self.assertIsNone(Car.from_dict(old).fuel_cost_id)


class NoRate(ClubTest):
    def test_miles_refused_without_a_rate(self):
        ann, = self.members("Ann Lee")
        walk = self.trip()
        self.join(walk, ann)
        car = self.ok("POST", f"/trips/{walk}/cars", {"seats": 1, "from": "X", "leaves_at": "2027-05-01T06:00:00Z"}, who=ann)["id"]
        status, reply = self.call("POST", f"/trips/{walk}/cars/{car}/fuel", {"miles": 5}, who=ann)
        self.assertEqual(status, 400)
        self.assertTrue(reply["message"])
        self.assertEqual(self.call("POST", f"/trips/{walk}/cars/{car}/fuel", {"amount": 5}, who=ann)[0], 200)


class TinyRate(ClubTest):
    config = {"mileage_rate": 0.05}

    def test_less_than_a_penny_refused(self):
        ann, = self.members("Ann Lee")
        walk = self.trip()
        self.join(walk, ann)
        car = self.ok("POST", f"/trips/{walk}/cars", {"seats": 1, "from": "X", "leaves_at": "2027-05-01T06:00:00Z"}, who=ann)["id"]
        status, reply = self.call("POST", f"/trips/{walk}/cars/{car}/fuel", {"miles": 0.1}, who=ann)
        self.assertEqual(status, 400)
        self.assertTrue(reply["message"])
        self.assertEqual(self.ok("GET", f"/trips/{walk}/costs", who=ann)["costs"], [])
        self.assertEqual(self.call("POST", f"/trips/{walk}/cars/{car}/fuel", {"miles": 0.2}, who=ann)[0], 200)


class BadRate(ClubTest):
    def test_bad_rates_stop_startup(self):
        import json
        from club.settings import StartupProblem
        for bad in (0, -1, "0.45", True, [], float("inf")):
            (self.data / "config.json").write_text(json.dumps({"mileage_rate": bad}))
            with self.assertRaises(StartupProblem) as caught:
                self.open()
            self.assertEqual(len(str(caught.exception).splitlines()), 1)
