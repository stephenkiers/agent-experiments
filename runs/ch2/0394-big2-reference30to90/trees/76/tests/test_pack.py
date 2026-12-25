"""`GET /trips/{id}/pack`: a member's room, meals and money for a trip."""

import unittest

from support import AFTER, START, ClubTest


class PackTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.ok("PATCH", f"/trips/{self.walk}", {"meeting_point": "Station"})
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)

    def pack(self, who):
        return self.ok("GET", f"/trips/{self.walk}/pack", who=who)

    def rooms(self):
        self.ok("PUT", f"/trips/{self.walk}/rooms",
                {"rooms": [{"name": "Oak", "beds": 4}, {"name": "Elm", "beds": 4}]})

    def meal(self, name, **more):
        return self.ok("POST", f"/trips/{self.walk}/meals", {"name": name, "kind": "dinner", **more})["id"]

    def cost(self, amount, who):
        self.ok("POST", f"/trips/{self.walk}/costs", {"description": "Fuel", "amount": amount}, who=who)

    def test_an_empty_pack(self):
        self.assertEqual(self.pack(self.ann), {
            "title": "Peak walk", "starts_at": START, "meeting_point": "Station", "room": None,
            "mates": [], "meals": [], "owes_pence": 0, "paid_pence": 0, "balance_pence": 0,
            "pays": [], "gets": []})

    def test_only_for_someone_going(self):
        for who in (self.cat, 1):
            self.assertTrue(self.refused(403, "GET", f"/trips/{self.walk}/pack", who=who))
        self.refused(404, "GET", "/trips/999/pack", who=self.ann)
        self.refused(401, "GET", f"/trips/{self.walk}/pack", who=None)

    def test_room_and_mates_follow_a_move_and_a_hold(self):
        self.rooms()
        self.assertEqual((self.pack(self.ann)["room"], self.pack(self.ann)["mates"]),
                         ("Oak", [{"name": "Bob R."}]))
        self.ok("POST", f"/trips/{self.walk}/cabins/place", {"member_id": self.ann, "room": "Elm"})
        self.assertEqual((self.pack(self.ann)["room"], self.pack(self.ann)["mates"]), ("Elm", []))
        self.ok("POST", f"/trips/{self.walk}/cabins/hold", {})
        self.assertEqual((self.pack(self.ann)["room"], self.pack(self.ann)["mates"]), (None, []))

    def test_an_organiser_going_sees_a_held_room_and_full_names(self):
        self.join(self.walk, 1)
        self.rooms()
        self.ok("POST", f"/trips/{self.walk}/cabins/hold", {})
        pack = self.pack(1)
        self.assertEqual(pack["room"], "Oak")
        self.assertEqual(pack["mates"], [{"name": "Ann Lee"}, {"name": "Bob Ray"}])

    def test_meals_in_order_with_cook_and_eating(self):
        later = self.meal("Stew")
        first = self.meal("Curry", date="2027-05-01", cook=self.bob)
        self.ok("POST", f"/trips/{self.walk}/meals/{first}/attendance", {"eating": False}, who=self.ann)
        self.assertEqual(self.pack(self.ann)["meals"], [
            {"id": first, "name": "Curry", "kind": "dinner", "date": "2027-05-01", "eating": False,
             "cook_name": "Bob R."},
            {"id": later, "name": "Stew", "kind": "dinner", "date": None, "eating": True,
             "cook_name": None}])
        self.ok("PATCH", f"/trips/{self.walk}/meals/{later}", {"cook": self.ann})
        self.assertEqual(self.pack(self.ann)["meals"][1]["cook_name"], "Ann Lee")  # their own name, as on the meals

    def test_own_money_before_and_after_settling(self):
        self.join(self.walk, 1)
        self.cost("30.00", self.ann)
        ann = self.pack(self.ann)
        self.assertEqual((ann["owes_pence"], ann["paid_pence"], ann["balance_pence"]), (1000, 3000, 2000))
        self.assertEqual(sorted(p["from_name"] for p in ann["gets"])[0], "Bob R.")
        self.assertEqual(len(ann["gets"]), 2)
        self.assertEqual(ann["pays"], [])
        boss = self.pack(1)  # an organiser still sees only their own lines
        self.assertEqual((boss["owes_pence"], boss["paid_pence"], boss["gets"]), (1000, 0, []))
        self.assertEqual(boss["pays"], [{"to_name": "Ann Lee", "amount_pence": 1000}])
        self.at(AFTER)
        self.ok("POST", f"/trips/{self.walk}/settle", {})
        self.assertEqual(self.pack(self.bob)["pays"], [{"to_name": "Ann L.", "amount_pence": 1000}])


if __name__ == "__main__":
    unittest.main()
