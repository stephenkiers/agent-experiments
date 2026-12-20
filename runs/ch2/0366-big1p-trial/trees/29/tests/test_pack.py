"""Everything about my trip on one page."""

import unittest

from support import START, ClubTest


class PackTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)

    def pack(self, who):
        return self.ok("GET", f"/trips/{self.walk}/pack", who=who)

    def rooms(self):
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": [{"name": "Oak", "beds": 2}, {"name": "Elm", "beds": 2}]})

    def meal(self, **body):
        return self.ok("POST", f"/trips/{self.walk}/meals", {"name": "Stew", "kind": "dinner", **body})["id"]

    def cost(self, who, amount):
        self.ok("POST", f"/trips/{self.walk}/costs", {"amount": amount, "description": "Fuel"}, who=who)

    def test_an_empty_trip(self):
        self.assertEqual(self.pack(self.ann), {
            "title": "Peak walk", "starts_at": START, "meeting_point": "", "room": None, "mates": [],
            "meals": [], "owes_pence": 0, "paid_pence": 0, "balance_pence": 0, "pays": [], "gets": []})

    def test_room_meals_and_money_change_with_the_trip(self):
        self.rooms()
        undated = self.meal()
        dated = self.meal(name="Porridge", kind="breakfast", date="2027-05-01")
        self.ok("POST", f"/trips/{self.walk}/meals/{dated}/attendance", {"eating": False}, who=self.ann)
        self.cost(self.ann, "10.00")
        pack = self.pack(self.ann)
        self.assertEqual((pack["room"], pack["mates"]), ("Oak", [{"name": "Bob R."}]))
        self.assertEqual([(m["id"], m["eating"], m["cook_name"]) for m in pack["meals"]],
                         [(dated, False, None), (undated, True, None)])
        self.assertEqual([pack[k] for k in ("owes_pence", "paid_pence", "balance_pence")], [500, 1000, 500])
        self.assertEqual((pack["pays"], pack["gets"]), ([], [{"from_name": "Bob R.", "amount_pence": 500}]))
        self.assertEqual(self.pack(self.bob)["pays"], [{"to_name": "Ann L.", "amount_pence": 500}])

        self.ok("POST", f"/trips/{self.walk}/cabins/place", {"member_id": self.bob, "room": "Elm"})
        self.ok("POST", f"/trips/{self.walk}/meals/{undated}/volunteer", {"role": "cook"}, who=self.bob)
        self.cost(self.bob, "30.00")
        pack = self.pack(self.ann)
        self.assertEqual(pack["mates"], [])
        self.assertEqual(pack["meals"][1]["cook_name"], "Bob R.")
        self.assertEqual((pack["balance_pence"], pack["gets"]), (-1000, []))
        self.assertEqual(pack["pays"], [{"to_name": "Bob R.", "amount_pence": 1000}])

    def test_held_rooms_are_hidden(self):
        self.rooms()
        self.ok("POST", f"/trips/{self.walk}/cabins/hold")
        pack = self.pack(self.ann)
        self.assertEqual((pack["room"], pack["mates"]), (None, []))

    def test_an_organiser_going_sees_only_their_own_figures(self):
        self.rooms()
        self.join(self.walk, 1)
        self.cost(self.ann, "9.00")
        self.ok("POST", f"/trips/{self.walk}/cabins/hold")
        pack = self.pack(1)
        self.assertEqual((pack["room"], pack["mates"]), ("Elm", []))
        self.assertEqual((pack["owes_pence"], pack["gets"]), (300, []))
        self.assertEqual(pack["pays"], [{"to_name": "Ann Lee", "amount_pence": 300}])

    def test_only_people_going(self):
        self.refused(403, "GET", f"/trips/{self.walk}/pack", who=self.cat)
        self.refused(403, "GET", f"/trips/{self.walk}/pack", who=1)
        self.refused(404, "GET", "/trips/99/pack", who=self.ann)


if __name__ == "__main__":
    unittest.main()
