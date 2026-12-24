"""Committee numbers, and the pack for someone going."""

from support import ClubTest


class StatsTest(ClubTest):
    def test_stats(self):
        ann, bob, cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        first = self.trip(places=3)
        second = self.trip(places=2, title="Ridge")
        self.trip(places=5, title="Later", starts_at="2027-06-10T08:00:00Z")
        gone = self.trip(places=7, title="Off")
        self.join(first, ann, guest="Gus")
        self.join(first, bob)
        self.join(first, cat)          # waiting
        self.join(second, cat)
        self.join(gone, ann)
        self.ok("POST", f"/trips/{gone}/cancel")
        self.assertEqual(self.ok("GET", "/stats"),
                         {"members": 4, "upcoming_trips": 3, "places": 10, "places_taken": 4, "waiting": 1})
        self.at("2027-05-02T00:00:00Z")      # the first two have started now
        self.assertEqual(self.ok("GET", "/stats"),
                         {"members": 4, "upcoming_trips": 1, "places": 5, "places_taken": 0, "waiting": 0})
        self.refused(403, "GET", "/stats", who=ann)

    def test_removed_members_not_counted(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        self.ok("DELETE", f"/members/{bob}")
        self.assertEqual(self.ok("GET", "/stats")["members"], 2)

    def test_empty_club(self):
        self.assertEqual(self.ok("GET", "/stats"),
                         {"members": 1, "upcoming_trips": 0, "places": 0, "places_taken": 0, "waiting": 0})


class PackTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.out = self.members("Ann Lee", "Bob Ray", "Eve Out")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)

    def pack(self, who):
        return self.ok("GET", f"{self.url}/pack", who=who)

    def test_access(self):
        self.refused(403, "GET", f"{self.url}/pack", who=self.out)
        self.refused(404, "GET", "/trips/99/pack", who=self.ann)

    def test_basics_and_empty_extras(self):
        pack = self.pack(self.ann)
        self.assertEqual((pack["title"], pack["starts_at"], pack["meeting_point"]),
                         ("Peak walk", "2027-05-01T08:00:00Z", ""))
        self.assertEqual((pack["room"], pack["mates"], pack["meals"]), (None, [], []))
        self.assertEqual([pack[k] for k in ("owes_pence", "paid_pence", "balance_pence")], [0, 0, 0])
        self.assertEqual((pack["pays"], pack["gets"]), ([], []))

    def test_room_meals_and_money_follow_changes(self):
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Oak", "beds": 2}, {"name": "Elm", "beds": 4}]})
        self.assertEqual((self.pack(self.bob)["room"], self.pack(self.bob)["mates"]), ("Oak", [{"name": "Ann L."}]))
        self.ok("POST", f"{self.url}/cabins/place", {"member_id": self.bob, "room": "Elm"})
        self.assertEqual(self.pack(self.bob)["room"], "Elm")
        self.assertEqual(self.pack(self.ann)["mates"], [])
        cabins = self.ok("GET", f"{self.url}/cabins", who=self.bob)
        self.assertEqual((self.pack(self.bob)["room"], self.pack(self.bob)["mates"]),
                         (cabins["room"], cabins["mates"]))

        first = self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner"})["id"]
        self.ok("POST", f"{self.url}/meals", {"name": "Toast", "kind": "breakfast", "date": "2027-05-02"})
        self.ok("POST", f"{self.url}/meals/{first}/volunteer", {"role": "cook"}, who=self.ann)
        self.ok("POST", f"{self.url}/meals/{first}/attendance", {"eating": False}, who=self.bob)
        listed = self.ok("GET", f"{self.url}/meals", who=self.bob)["meals"]
        meals = self.pack(self.bob)["meals"]
        self.assertEqual([m["id"] for m in meals], [m["id"] for m in listed])
        self.assertEqual(meals[0], {"id": meals[0]["id"], "name": "Toast", "kind": "breakfast",
                                    "date": "2027-05-02", "eating": True, "cook_name": None})
        self.assertEqual((meals[1]["eating"], meals[1]["cook_name"]), (False, "Ann L."))

        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "20", "paid_by": self.ann})
        bob = self.pack(self.bob)
        self.assertEqual((bob["owes_pence"], bob["paid_pence"], bob["balance_pence"]), (1000, 0, -1000))
        self.assertEqual(bob["pays"][0]["to_name"], "Ann L.")
        self.assertEqual([p["amount_pence"] for p in bob["pays"]], [1000])
        self.assertEqual(bob["gets"], [])
        ann = self.pack(self.ann)
        self.assertEqual((ann["paid_pence"], ann["balance_pence"]), (2000, 2000 - ann["owes_pence"]))
        self.assertEqual([p["amount_pence"] for p in ann["gets"]], [1000])
        self.assertEqual(ann["pays"], [])
