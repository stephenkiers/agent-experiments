"""Everything about my trip on one page."""

import unittest

from support import ClubTest


class PackTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)

    def pack(self, who):
        return self.ok("GET", f"{self.url}/pack", who=who)

    def test_only_people_going_see_a_pack(self):
        self.refused(403, "GET", f"{self.url}/pack", who=self.cat)
        self.refused(403, "GET", f"{self.url}/pack", who=1)  # an organiser who is not going
        self.refused(404, "GET", "/trips/999/pack", who=self.ann)

    def test_trip_details_and_empty_figures(self):
        pack = self.pack(self.ann)
        self.assertEqual(pack["title"], "Peak walk")
        self.assertEqual(pack["starts_at"], "2027-05-01T08:00:00Z")
        self.assertEqual((pack["room"], pack["mates"], pack["meals"]), (None, [], []))
        self.assertEqual((pack["owes_pence"], pack["paid_pence"], pack["balance_pence"]), (0, 0, 0))
        self.assertEqual((pack["pays"], pack["gets"]), ([], []))

    def test_room_and_mates_match_the_cabins_view(self):
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Oak", "beds": 2}]})
        pack = self.pack(self.ann)
        self.assertEqual((pack["room"], pack["mates"]), ("Oak", [{"name": "Bob R."}]))
        self.ok("POST", f"{self.url}/cabins/hold")
        pack = self.pack(self.ann)
        self.assertEqual((pack["room"], pack["mates"]), (None, []))
        self.ok("POST", f"{self.url}/cabins/release")
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Elm", "beds": 1}, {"name": "Oak", "beds": 2}]})
        self.assertEqual(self.pack(self.bob)["room"], "Oak")

    def test_meals_in_meal_order_with_my_choice_and_cook(self):
        late = self.ok("POST", f"{self.url}/meals", {"name": "Supper", "kind": "dinner", "date": "2027-05-02"})["id"]
        early = self.ok("POST", f"{self.url}/meals", {"name": "Porridge", "kind": "breakfast",
                                                      "date": "2027-05-01", "cook": self.bob})["id"]
        self.ok("POST", f"{self.url}/meals/{early}/attendance", {"eating": False}, who=self.ann)
        listed = self.ok("GET", f"{self.url}/meals", who=self.ann)["meals"]
        pack = self.pack(self.ann)["meals"]
        self.assertEqual([m["id"] for m in pack], [early, late])
        self.assertEqual(pack[0], {"id": early, "name": "Porridge", "kind": "breakfast", "date": "2027-05-01",
                                   "eating": False, "cook_name": "Bob R."})
        self.assertEqual(pack, [{k: m[k] for k in pack[0]} for m in listed])
        self.assertTrue(self.pack(self.bob)["meals"][0]["eating"])
        self.ok("PATCH", f"{self.url}/meals/{early}", {"cook": self.ann})
        self.assertEqual(self.pack(self.bob)["meals"][0]["cook_name"], "Ann L.")

    def test_figures_and_payments_follow_the_costs(self):
        self.ok("POST", f"{self.url}/costs", {"description": "Fuel", "amount": 30}, who=self.ann)
        pack = self.pack(self.ann)
        mine = self.ok("GET", f"{self.url}/settlement", who=self.ann)["shares"][0]
        self.assertEqual((pack["owes_pence"], pack["paid_pence"], pack["balance_pence"]),
                         (mine["owes_pence"], mine["paid_pence"], mine["balance_pence"]))
        self.assertEqual(pack["paid_pence"], 3000)
        self.assertEqual((pack["pays"], pack["gets"]), ([], [{"from_name": "Bob R.", "amount_pence": 1500}]))
        pack = self.pack(self.bob)
        self.assertEqual((pack["owes_pence"], pack["paid_pence"], pack["balance_pence"]), (1500, 0, -1500))
        self.assertEqual((pack["pays"], pack["gets"]), ([{"to_name": "Ann L.", "amount_pence": 1500}], []))
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": 10}, who=self.bob)
        self.assertEqual(self.pack(self.bob)["pays"][0]["amount_pence"], 1000)


if __name__ == "__main__":
    unittest.main()
