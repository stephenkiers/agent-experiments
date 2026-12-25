from support import ClubTest


class Pack(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy, self.out = self.members("Mary O'Brien", "Bob Ray", "Cy Dee", "Out Sider")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"
        for m in (self.ann, self.bob, self.cy):
            self.join(self.walk, m)
        self.ok("PATCH", self.url, {"meeting_point": "Pier"})

    def pack(self, who):
        return self.ok("GET", f"{self.url}/pack", who=who)

    def test_access(self):
        self.refused(403, "GET", f"{self.url}/pack", who=self.out)
        self.refused(403, "GET", f"{self.url}/pack", who=1)
        self.refused(404, "GET", "/trips/99/pack", who=self.ann)
        self.join(self.walk, 1)
        self.pack(1)

    def test_header_and_defaults(self):
        p = self.pack(self.ann)
        self.assertEqual((p["title"], p["starts_at"], p["meeting_point"]), ("Peak walk", "2027-05-01T08:00:00Z", "Pier"))
        self.assertEqual((p["room"], p["mates"], p["meals"]), (None, [], []))
        self.assertEqual((p["owes_pence"], p["paid_pence"], p["balance_pence"], p["pays"], p["gets"]), (0, 0, 0, [], []))

    def test_room_meals_money_follow_changes(self):
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Oak", "beds": 2}, {"name": "Elm", "beds": 2}]})
        p = self.pack(self.ann)
        self.assertEqual(p["room"], self.ok("GET", f"{self.url}/cabins", who=self.ann)["room"])
        self.assertEqual(p["mates"], self.ok("GET", f"{self.url}/cabins", who=self.ann)["mates"])
        self.ok("POST", f"{self.url}/cabins/place", {"member_id": self.ann, "room": "Elm"})
        self.assertEqual(self.pack(self.ann)["room"], "Elm")
        m2 = self.ok("POST", f"{self.url}/meals", {"name": "Porridge", "kind": "breakfast", "date": "2027-05-02"})["id"]
        m1 = self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner", "date": "2027-05-01"})["id"]
        self.ok("POST", f"{self.url}/meals/{m1}/attendance", {"eating": False}, who=self.bob)
        self.ok("POST", f"{self.url}/meals/{m2}/volunteer", {"role": "cook"}, who=self.ann)
        meals = self.pack(self.bob)["meals"]
        self.assertEqual([(m["id"], m["name"], m["kind"], m["date"], m["eating"], m["cook_name"]) for m in meals],
                         [(m1, "Stew", "dinner", "2027-05-01", False, None),
                          (m2, "Porridge", "breakfast", "2027-05-02", True, "Mary O.")])
        self.assertEqual(self.pack(self.ann)["meals"][0]["eating"], True)
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "30", "paid_by": self.ann})
        a, b = self.pack(self.ann), self.pack(self.bob)
        self.assertEqual((a["owes_pence"], a["paid_pence"], a["balance_pence"]), (1000 - 0, 3000, 2000))
        self.assertEqual(sorted(x["amount_pence"] for x in a["gets"]), [1000, 1000])
        self.assertEqual(a["pays"], [])
        self.assertEqual(b["pays"], [{"to_name": "Mary O.", "amount_pence": 1000}])
        self.assertEqual(b["gets"], [])
        self.assertEqual({g["from_name"] for g in a["gets"]}, {"Bob R.", "Cy D."})
        self.assertEqual(self.pack(1 if False else self.ann)["meals"][1]["cook_name"], "Mary O.")
