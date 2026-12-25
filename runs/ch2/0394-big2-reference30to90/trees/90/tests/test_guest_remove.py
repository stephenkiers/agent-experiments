"""Taking a guest off a booking: standing, places passed on, kit, costs, mail, refusals."""

from support import AFTER, LATE, ClubTest


class GuestRemoveTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.trip(places=4)
        self.url = f"/trips/{self.walk}"

    def remove(self, who, **body):
        return self.call("POST", f"{self.url}/guest/remove", body, who=who)

    def going(self):
        return [e["member_id"] for e in self.ok("GET", self.url)["going"]]

    def test_going_member_keeps_place_and_order(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.join(self.walk, self.cat)
        self.assertEqual(self.ok("POST", f"{self.url}/guest/remove", {}, who=self.bob), {"status": "going"})
        self.assertEqual(self.going(), [self.ann, self.bob, self.cat])
        entry = self.ok("GET", self.url)["going"][1]
        self.assertIsNone(entry["guest_name"])
        self.assertEqual(self.mailed("guest_off"), ["bob"])  # their own doing: a copy (Change 87)

    def test_the_place_goes_to_the_first_waiting_that_fits(self):
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob, guest="Bea")
        self.join(self.walk, self.cat, guest="Cy")  # waiting
        self.join(self.walk, self.dan)              # waiting
        self.ok("POST", f"{self.url}/guest/remove", {}, who=self.ann)
        self.assertEqual(self.going(), [self.ann, self.bob, self.dan])
        self.assertEqual(self.standing(self.walk, self.cat), {"status": "waiting", "position": 1})
        self.assertEqual(self.mailed("moved"), ["dan"])

    def test_waiting_member_keeps_position(self):
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob, guest="Bea")
        self.join(self.walk, self.cat, guest="Cy")
        self.join(self.walk, self.dan)
        self.assertEqual(self.standing(self.walk, self.cat), {"status": "waiting", "position": 1})
        reply = self.ok("POST", f"{self.url}/guest/remove", {}, who=self.cat)
        self.assertEqual(self.standing(self.walk, self.dan), {"status": "waiting", "position": 2})
        self.assertEqual(reply, {"status": "waiting", "position": 1})

    def test_waiting_member_goes_up_when_a_place_now_fits(self):
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob, guest="Bea")
        self.join(self.walk, self.cat, guest="Cy")
        self.ok("POST", f"{self.url}/guest/remove", {}, who=self.bob)  # one place free, cat needs two
        self.assertEqual(self.ok("POST", f"{self.url}/guest/remove", {}, who=self.cat), {"status": "going"})
        self.assertEqual(self.going(), [self.ann, self.bob, self.cat])

    def test_organiser_does_it_for_someone_and_they_are_mailed(self):
        self.join(self.walk, self.bob, guest="Gus")
        self.ok("POST", f"{self.url}/guest/remove", {"member_id": self.bob}, who=1)
        mails = self.mails("guest_off")
        self.assertEqual([m["to"] for m in mails], ["bob@example.org"])
        self.assertIn("Gus", mails[0]["body"])
        self.assertIn("Peak walk", mails[0]["body"])
        self.assertEqual(self.mails("dropout_alert"), [])

    def test_organiser_may_name_themselves_and_has_a_copy(self):
        self.join(self.walk, 1, guest="Gus")
        self.ok("POST", f"{self.url}/guest/remove", {"member_id": 1}, who=1)
        self.assertEqual([m["to"] for m in self.mails("guest_off")], ["boss@example.org"])

    def test_member_naming_someone_else_is_refused(self):
        self.join(self.walk, self.bob, guest="Gus")
        self.assertEqual(self.remove(self.ann, member_id=self.bob)[0], 403)
        self.assertEqual(self.going(), [self.bob])
        self.assertEqual(self.ok("GET", self.url)["going"][0]["guest_name"], "Gus")

    def test_refusals(self):
        self.assertEqual(self.remove(self.ann)[0], 409)  # no booking
        self.join(self.walk, self.ann)
        status, reply = self.remove(self.ann)  # no guest
        self.assertEqual(status, 409)
        self.assertTrue(reply["message"])
        self.assertEqual(self.call("POST", "/trips/99/guest/remove", {}, who=self.ann)[0], 404)
        self.assertEqual(self.remove(1, member_id=99)[0], 404)

    def test_cancelled_and_started_trips_refuse(self):
        self.join(self.walk, self.ann, guest="Gus")
        self.ok("POST", f"{self.url}/cancel")
        self.assertEqual(self.remove(self.ann)[0], 409)
        self.ok("POST", f"{self.url}/restore")
        self.at(AFTER)
        self.assertEqual(self.remove(self.ann)[0], 409)

    def test_restored_trip_does_not_bring_the_guest_back(self):
        self.join(self.walk, self.ann, guest="Gus")
        self.ok("POST", f"{self.url}/guest/remove", {}, who=self.ann)
        self.ok("POST", f"{self.url}/cancel")
        self.ok("POST", f"{self.url}/restore")
        self.assertIsNone(self.ok("GET", self.url)["going"][0]["guest_name"])

    def test_works_after_signups_close_and_in_the_late_window(self):
        self.config = {}
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob, guest="Bea")
        self.join(self.walk, self.cat)
        self.at(LATE)
        self.ok("POST", f"{self.url}/guest/remove", {}, who=self.ann)
        rows = self.ok("GET", f"{self.url}/waiting")["waiting"]
        self.assertEqual([(r["member_id"], r["offered"]) for r in rows], [(self.cat, True)])

    def test_costs_are_shared_without_the_guest(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.ok("POST", f"{self.url}/guest/remove", {}, who=self.bob)
        self.ok("POST", f"{self.url}/costs", {"description": "Fuel", "amount": "20"}, who=self.ann)
        shares = {s["member_id"]: s["balance_pence"] for s in self.ok("GET", f"{self.url}/settlement")["shares"]}
        self.assertEqual(shares, {self.ann: 1000, self.bob: -1000})

    def test_recorded_deposit_stays(self):
        self.ok("PATCH", self.url, {"deposit": "10.00"})
        self.join(self.walk, self.bob, guest="Gus")
        self.ok("POST", f"{self.url}/deposits", {"member_id": self.bob, "paid": "20.00", "held_by": 1})
        before = self.ok("GET", f"{self.url}/deposits")["deposits"]
        self.assertEqual(before[0]["due_pence"], 2000)
        self.ok("POST", f"{self.url}/guest/remove", {}, who=self.bob)
        after = self.ok("GET", f"{self.url}/deposits")["deposits"]
        self.assertEqual(after[0]["paid_pence"], 2000)
        self.assertEqual(after[0]["due_pence"], 1000)

    def test_kit_and_car_seats_shrink_to_one(self):
        self.ok("PATCH", self.url, {"kit": [{"name": "Helmet", "count": 3}]})
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.ok("POST", f"{self.url}/kit/take", {"name": "Helmet", "count": 2}, who=self.bob)
        car = self.ok("POST", f"{self.url}/cars", {"seats": 3, "from": "Pub", "leaves_at": "2027-05-01T06:00:00Z"},
                      who=self.ann)["id"]
        self.ok("POST", f"{self.url}/cars/{car}/ride", {}, who=self.bob)
        self.ok("POST", f"{self.url}/guest/remove", {}, who=self.bob)
        self.assertEqual([k["free"] for k in self.ok("GET", self.url)["kit"]], [2])
        self.assertEqual(self.ok("GET", f"{self.url}/cars")["cars"][0]["free"], 2)

    def test_a_second_guest_is_a_fresh_one(self):
        self.join(self.walk, self.ann)
        self.ok("POST", f"{self.url}/signup", {"guest_name": "Gus", "guest_diet": "vegan",
                                               "guest_allergies": ["nuts"]}, who=self.bob)
        self.ok("POST", f"{self.url}/guest/remove", {}, who=self.bob)
        self.join(self.walk, self.bob, guest="Hal")
        entry = self.ok("GET", self.url)["going"][1]
        self.assertEqual((entry["guest_name"], entry["guest_diet"], entry["guest_allergies"]), ("Hal", "none", []))
