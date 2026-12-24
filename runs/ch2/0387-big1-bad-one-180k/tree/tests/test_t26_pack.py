"""Ticket 26: everything about my trip on one page."""

import unittest

from support import AFTER, START, ClubTest


class PackTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee")
        self.bob = self.member("Bob Ray")
        self.cat = self.member("Cat Fox")
        self.walk = self.trip(places=2)
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)          # waiting
        self.ok("PATCH", self.url, {"meeting_point": "Car park"})

    def pack(self, who):
        return self.ok("GET", f"{self.url}/pack", who=who)

    def test_only_people_going_see_it(self):
        status, reply = self.call("GET", f"{self.url}/pack", who=self.cat)
        self.assertEqual(status, 403)
        self.assertTrue(reply["message"])
        self.assertEqual(self.call("GET", f"{self.url}/pack", who=None)[0], 401)
        self.assertEqual(self.call("GET", "/trips/999/pack", who=self.ann)[0], 404)

    def test_basics_with_nothing_else_planned(self):
        self.assertEqual(self.pack(self.ann), {
            "title": "Peak walk", "starts_at": START, "meeting_point": "Car park", "room": None, "mates": [],
            "meals": [], "owes_pence": 0, "paid_pence": 0, "balance_pence": 0, "pays": [], "gets": []})

    def test_room_and_mates_as_the_cabins_page_shows_them(self):
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Oak", "beds": 2}]})
        pack = self.pack(self.ann)
        cabins = self.ok("GET", f"{self.url}/cabins", who=self.ann)
        self.assertEqual((pack["room"], pack["mates"]), (cabins["room"], cabins["mates"]))
        self.assertEqual((pack["room"], pack["mates"]), ("Oak", [{"name": "Bob R."}]))

    def test_held_rooms_stay_hidden(self):
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Oak", "beds": 2}]})
        self.ok("POST", f"{self.url}/cabins/hold", {"held": True})
        pack = self.pack(self.ann)
        cabins = self.ok("GET", f"{self.url}/cabins", who=self.ann)
        self.assertEqual((pack["room"], pack["mates"]), (cabins["room"], cabins["mates"]))

    def test_meals_in_meals_order_with_my_own_eating(self):
        late = self.ok("POST", f"{self.url}/meals", {"name": "Supper", "kind": "dinner", "date": "2027-05-02"})["id"]
        undated = self.ok("POST", f"{self.url}/meals", {"name": "Snack", "kind": "lunch"})["id"]
        first = self.ok("POST", f"{self.url}/meals", {"name": "Chilli", "kind": "dinner", "date": "2027-05-01",
                                                      "cook": self.bob})["id"]
        self.ok("POST", f"{self.url}/meals/{first}/attendance", {"eating": False}, who=self.ann)
        listed = self.ok("GET", f"{self.url}/meals", who=self.ann)["meals"]
        pack = self.pack(self.ann)["meals"]
        self.assertEqual([m["id"] for m in pack], [m["id"] for m in listed])
        self.assertEqual([m["id"] for m in pack], [first, late, undated])
        self.assertEqual(pack[0], {"id": first, "name": "Chilli", "kind": "dinner", "date": "2027-05-01",
                                   "eating": False, "cook_name": "Bob R."})
        self.assertTrue(pack[1]["eating"])
        self.assertIsNone(pack[1]["cook_name"])
        self.assertTrue(self.pack(self.bob)["meals"][0]["eating"])
        self.assertEqual(self.pack(self.bob)["meals"][0]["cook_name"], "Bob R.")

    def test_money_and_who_pays_whom_and_it_changes_at_once(self):
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "30.00", "paid_by": self.ann})
        ann, bob = self.pack(self.ann), self.pack(self.bob)
        self.assertEqual((ann["owes_pence"], ann["paid_pence"], ann["balance_pence"]), (1500, 3000, 1500))
        self.assertEqual(ann["gets"], [{"from_name": "Bob R.", "amount_pence": 1500}])
        self.assertEqual(ann["pays"], [])
        self.assertEqual((bob["owes_pence"], bob["paid_pence"], bob["balance_pence"]), (1500, 0, -1500))
        self.assertEqual(bob["pays"], [{"to_name": "Ann L.", "amount_pence": 1500}])
        self.ok("POST", f"{self.url}/costs", {"description": "Fuel", "amount": "10.00", "paid_by": self.bob})
        self.assertEqual(self.pack(self.bob)["pays"], [{"to_name": "Ann L.", "amount_pence": 1000}])

    def test_room_move_and_new_cook_show_at_once(self):
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Oak", "beds": 2}, {"name": "Elm", "beds": 2}]})
        self.assertEqual(self.pack(self.bob)["room"], "Oak")
        self.ok("POST", f"{self.url}/cabins/place", {"member_id": self.bob, "room": "Elm"})
        self.assertEqual(self.pack(self.bob)["room"], "Elm")
        meal = self.ok("POST", f"{self.url}/meals", {"name": "Chilli", "kind": "dinner"})["id"]
        self.ok("PATCH", f"{self.url}/meals/{meal}", {"cook": self.ann})
        self.assertEqual(self.pack(self.bob)["meals"][0]["cook_name"], "Ann L.")

    def test_organiser_going_sees_full_names(self):
        walk = self.trip(places=5)
        self.join(walk, 1)
        self.join(walk, self.ann)
        meal = self.ok("POST", f"/trips/{walk}/meals", {"name": "Chilli", "kind": "dinner"})["id"]
        self.ok("PATCH", f"/trips/{walk}/meals/{meal}", {"cook": self.ann})
        pack = self.ok("GET", f"/trips/{walk}/pack")
        self.assertEqual(pack["meals"][0]["cook_name"], "Ann Lee")


if __name__ == "__main__":
    unittest.main()
