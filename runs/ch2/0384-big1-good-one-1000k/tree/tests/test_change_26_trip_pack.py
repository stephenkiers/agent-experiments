"""Change 26: everything about my trip on one page."""

from support import ClubTest


class PackTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann O'Brien", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=4, title="Ridge")
        self.url = f"/trips/{self.walk}"
        self.ok("PATCH", self.url, {"meeting_point": "Gate"})
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Oak", "beds": 2}, {"name": "Elm", "beds": 2}]})
        for member in (self.ann, self.bob):
            self.join(self.walk, member)

    def pack(self, who):
        return self.ok("GET", f"{self.url}/pack", who=who)

    def test_the_whole_pack(self):
        late = self.ok("POST", f"{self.url}/meals", {"name": "Supper", "kind": "dinner", "date": "2027-05-02"})["id"]
        early = self.ok("POST", f"{self.url}/meals", {"name": "Lunch", "kind": "lunch", "date": "2027-05-01"})["id"]
        plain = self.ok("POST", f"{self.url}/meals", {"name": "Snack", "kind": "snack"})["id"]
        self.ok("PATCH", f"{self.url}/meals/{early}", {"cook": self.ann})
        self.ok("POST", f"{self.url}/meals/{late}/attendance", {"eating": False}, who=self.bob)
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "30", "paid_by": self.ann})
        self.assertEqual(self.pack(self.bob), {
            "title": "Ridge", "starts_at": "2027-05-01T08:00:00Z", "meeting_point": "Gate",
            "room": "Oak", "mates": [{"name": "Ann O."}],
            "meals": [
                {"id": early, "name": "Lunch", "kind": "lunch", "date": "2027-05-01", "eating": True,
                 "cook_name": "Ann O."},
                {"id": late, "name": "Supper", "kind": "dinner", "date": "2027-05-02", "eating": False,
                 "cook_name": None},
                {"id": plain, "name": "Snack", "kind": "snack", "date": None, "eating": True, "cook_name": None}],
            "owes_pence": 1500, "paid_pence": 0, "balance_pence": -1500,
            "pays": [{"to_name": "Ann O.", "amount_pence": 1500}], "gets": []})
        ann = self.pack(self.ann)
        self.assertEqual((ann["owes_pence"], ann["paid_pence"], ann["balance_pence"]), (1500, 3000, 1500))
        self.assertEqual((ann["pays"], ann["gets"]), ([], [{"from_name": "Bob R.", "amount_pence": 1500}]))
        self.assertEqual(ann["meals"][0]["cook_name"], "Ann O'Brien")

    def test_zeroes_when_there_are_no_costs(self):
        pack = self.pack(self.bob)
        self.assertEqual((pack["owes_pence"], pack["paid_pence"], pack["balance_pence"], pack["pays"], pack["gets"]),
                         (0, 0, 0, [], []))
        self.assertEqual(pack["meals"], [])

    def test_it_changes_as_the_trip_does(self):
        self.ok("POST", f"{self.url}/cabins/place", {"member_id": self.bob, "room": "Elm"})
        self.assertEqual((self.pack(self.bob)["room"], self.pack(self.bob)["mates"]), ("Elm", []))
        meal = self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner"})["id"]
        self.ok("POST", f"{self.url}/meals/{meal}/volunteer", {"role": "cook"}, who=self.bob)
        self.assertEqual(self.pack(self.ann)["meals"][0]["cook_name"], "Bob R.")
        self.ok("POST", f"{self.url}/costs", {"description": "Fuel", "amount": "10"}, who=self.bob)
        self.assertEqual(self.pack(self.bob)["paid_pence"], 1000)

    def test_a_held_plan_shows_no_room(self):
        self.ok("POST", f"{self.url}/cabins/hold")
        pack = self.pack(self.bob)
        self.assertEqual((pack["room"], pack["mates"]), (None, []))

    def test_only_people_going_may_see_it(self):
        self.assertTrue(self.refused(403, "GET", f"{self.url}/pack", who=self.cat))
        self.assertTrue(self.refused(403, "GET", f"{self.url}/pack"))   # an organiser who is not going
        self.refused(404, "GET", "/trips/99/pack", who=self.bob)
        self.refused(401, "GET", f"{self.url}/pack", who=None)
        self.join(self.walk, 1)
        self.assertEqual(self.pack(1)["title"], "Ridge")

    def test_waiting_people_are_refused(self):
        walk = self.trip(places=1)
        self.join(walk, self.ann)
        self.join(walk, self.bob)
        self.refused(403, "GET", f"/trips/{walk}/pack", who=self.bob)
