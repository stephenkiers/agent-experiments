"""Change 26: everything about my trip on one page."""

from support import ClubTest


class PackTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(title="Ridge")
        self.url = f"/trips/{self.walk}"
        self.ok("PATCH", self.url, {"meeting_point": "Church"})
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)

    def pack(self, who):
        return self.ok("GET", f"{self.url}/pack", who=who)

    def test_the_basics_and_an_empty_trip(self):
        pack = self.pack(self.ann)
        self.assertEqual({k: pack[k] for k in ("title", "starts_at", "meeting_point", "room", "mates", "meals",
                                               "owes_pence", "paid_pence", "balance_pence", "pays", "gets")},
                         {"title": "Ridge", "starts_at": "2027-05-01T08:00:00Z", "meeting_point": "Church",
                          "room": None, "mates": [], "meals": [], "owes_pence": 0, "paid_pence": 0,
                          "balance_pence": 0, "pays": [], "gets": []})

    def test_only_people_going(self):
        self.refused(403, "GET", f"{self.url}/pack", who=self.cat)
        self.refused(403, "GET", f"{self.url}/pack", who=1)            # an organiser who is not going
        self.refused(404, "GET", "/trips/99/pack", who=self.ann)
        self.refused(401, "GET", f"{self.url}/pack", who=None)
        self.join(self.walk, self.cat)
        self.assertEqual(self.pack(self.cat)["title"], "Ridge")

    def test_room_and_mates_as_the_cabins_page_shows_them(self):
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Oak", "beds": 2}]})
        pack = self.pack(self.ann)
        cabins = self.ok("GET", f"{self.url}/cabins", who=self.ann)
        self.assertEqual((pack["room"], pack["mates"]), (cabins["room"], cabins["mates"]))
        self.assertEqual((pack["room"], pack["mates"]), ("Oak", [{"name": "Bob R."}]))
        self.ok("POST", f"{self.url}/cabins/hold")
        held = self.pack(self.ann)
        self.assertEqual((held["room"], held["mates"]), (None, []))
        self.ok("POST", f"{self.url}/cabins/release")
        self.ok("POST", f"{self.url}/cabins/place", {"member_id": self.ann, "room": "Oak"})
        self.assertEqual(self.pack(self.bob)["mates"], [{"name": "Ann L."}])

    def test_meals_in_the_order_of_the_meal_list(self):
        late = self.ok("POST", f"{self.url}/meals", {"name": "Late", "kind": "dinner", "date": "2027-05-02"})["id"]
        undated = self.ok("POST", f"{self.url}/meals", {"name": "Any", "kind": "lunch"})["id"]
        early = self.ok("POST", f"{self.url}/meals", {"name": "Early", "kind": "breakfast", "date": "2027-05-01"})["id"]
        self.ok("PATCH", f"{self.url}/meals/{early}", {"cook": self.bob})
        self.ok("POST", f"{self.url}/meals/{late}/attendance", {"eating": False}, who=self.ann)
        pack = self.pack(self.ann)
        listing = self.ok("GET", f"{self.url}/meals", who=self.ann)["meals"]
        self.assertEqual([m["id"] for m in pack["meals"]], [m["id"] for m in listing])
        self.assertEqual(pack["meals"], [
            {"id": early, "name": "Early", "kind": "breakfast", "date": "2027-05-01", "eating": True,
             "cook_name": "Bob R."},
            {"id": late, "name": "Late", "kind": "dinner", "date": "2027-05-02", "eating": False,
             "cook_name": None},
            {"id": undated, "name": "Any", "kind": "lunch", "date": None, "eating": True, "cook_name": None}])
        self.assertTrue(self.pack(self.bob)["meals"][1]["eating"])

    def test_it_follows_the_trip_at_once(self):
        meal = self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner"})["id"]
        self.assertIsNone(self.pack(self.ann)["meals"][0]["cook_name"])
        self.ok("POST", f"{self.url}/meals/{meal}/volunteer", {"role": "cook"}, who=self.bob)
        self.assertEqual(self.pack(self.ann)["meals"][0]["cook_name"], "Bob R.")
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "10", "paid_by": self.ann})
        self.assertEqual(self.pack(self.ann)["paid_pence"], 1000)
        self.ok("POST", f"{self.url}/costs", {"description": "Fuel", "amount": "4"})
        self.assertEqual(self.pack(self.ann)["owes_pence"], 700)

    def test_money_and_who_pays_whom(self):
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "30", "paid_by": self.ann})
        ann, bob = self.pack(self.ann), self.pack(self.bob)
        self.assertEqual((ann["owes_pence"], ann["paid_pence"], ann["balance_pence"]), (1500, 3000, 1500))
        self.assertEqual((ann["pays"], ann["gets"]), ([], [{"from_name": "Bob R.", "amount_pence": 1500}]))
        self.assertEqual((bob["owes_pence"], bob["paid_pence"], bob["balance_pence"]), (1500, 0, -1500))
        self.assertEqual((bob["pays"], bob["gets"]), ([{"to_name": "Ann L.", "amount_pence": 1500}], []))
        self.set_time("2027-05-02T08:00:00Z")
        self.ok("POST", f"{self.url}/settle")
        self.assertEqual(self.pack(self.bob)["pays"], [{"to_name": "Ann L.", "amount_pence": 1500}])

    def test_the_pack_gives_nothing_private(self):
        text = str(self.pack(self.ann))
        for secret in ("@example.org", "0700", "Bob Ray"):
            self.assertNotIn(secret, text)
