"""Change 26: one page with a member's room, meals and money for a trip."""

from __future__ import annotations

from support import START, ClubTest


class TripPackTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Archer", "Bob Brown", "Cat Cole")
        self.peak = self.trip()
        self.join(self.peak, self.ann)
        self.join(self.peak, self.bob)

    def pack(self, who):
        return self.ok("GET", f"/trips/{self.peak}/pack", who=who)

    def rooms(self, *names):
        self.ok("PUT", f"/trips/{self.peak}/rooms", {"rooms": [{"name": n, "beds": 4} for n in names]})

    def meal(self, name, **extra):
        return self.ok("POST", f"/trips/{self.peak}/meals", {"name": name, "kind": "dinner", **extra})["id"]

    def cost(self, pence_text, who):
        self.ok("POST", f"/trips/{self.peak}/costs", {"description": "Fuel", "amount": pence_text}, who=who)

    def test_an_empty_trip(self):
        self.assertEqual(self.pack(self.ann), {
            "title": "Peak walk", "starts_at": START, "meeting_point": "", "room": None, "mates": [],
            "meals": [], "owes_pence": 0, "paid_pence": 0, "balance_pence": 0, "pays": [], "gets": []})

    def test_only_for_someone_going(self):
        for who in (self.cat, 1):   # an organiser who is not going is refused too
            self.assertTrue(self.refused(403, "GET", f"/trips/{self.peak}/pack", who=who))
        self.refused(404, "GET", "/trips/99/pack", who=self.ann)
        self.refused(401, "GET", f"/trips/{self.peak}/pack", who=None)
        self.leave(self.peak, self.bob)
        self.refused(403, "GET", f"/trips/{self.peak}/pack", who=self.bob)

    def test_room_and_mates_follow_the_plan(self):
        self.rooms("Oak", "Elm")
        self.assertEqual((self.pack(self.ann)["room"], self.pack(self.ann)["mates"]), ("Oak", [{"name": "Bob B."}]))
        self.ok("POST", f"/trips/{self.peak}/cabins/place", {"member_id": self.bob, "room": "Elm"})
        self.assertEqual((self.pack(self.bob)["room"], self.pack(self.bob)["mates"]), ("Elm", []))
        self.assertEqual(self.pack(self.ann)["mates"], [])

    def test_a_held_plan_is_hidden_from_members_only(self):
        self.join(self.peak, 1)
        self.ok("POST", f"/trips/{self.peak}/cabins/hold")
        self.rooms("Oak")
        self.assertEqual((self.pack(self.ann)["room"], self.pack(self.ann)["mates"]), (None, []))
        self.assertEqual(self.pack(1)["room"], "Oak")
        self.assertEqual(self.pack(1)["mates"], [{"name": "Ann Archer"}, {"name": "Bob Brown"}])

    def test_meals(self):
        late = self.meal("Stew", date="2027-05-02")
        early = self.meal("Soup", date="2027-05-01", cook=self.bob)
        self.ok("POST", f"/trips/{self.peak}/meals/{late}/attendance", {"eating": False}, who=self.ann)
        self.assertEqual(self.pack(self.ann)["meals"], [
            {"id": early, "name": "Soup", "kind": "dinner", "date": "2027-05-01", "eating": True,
             "cook_name": "Bob B."},
            {"id": late, "name": "Stew", "kind": "dinner", "date": "2027-05-02", "eating": False,
             "cook_name": None}])
        self.ok("PATCH", f"/trips/{self.peak}/meals/{early}", {"cook": self.ann})
        self.assertEqual(self.pack(self.ann)["meals"][0]["cook_name"], "Ann Archer")

    def test_money(self):
        self.cost("30.00", self.ann)
        ann, bob = self.pack(self.ann), self.pack(self.bob)
        self.assertEqual((ann["owes_pence"], ann["paid_pence"], ann["balance_pence"]), (1500, 3000, 1500))
        self.assertEqual((ann["pays"], ann["gets"]), ([], [{"from_name": "Bob B.", "amount_pence": 1500}]))
        self.assertEqual((bob["pays"], bob["gets"]), ([{"to_name": "Ann A.", "amount_pence": 1500}], []))
        self.cost("10.00", self.bob)
        self.assertEqual(self.pack(self.bob)["balance_pence"], -1000)

    def test_an_organiser_sees_only_their_own_money(self):
        self.join(self.peak, 1)
        self.cost("30.00", self.ann)
        boss = self.pack(1)
        self.assertEqual((boss["owes_pence"], boss["paid_pence"], boss["balance_pence"]), (1000, 0, -1000))
        self.assertEqual((boss["pays"], boss["gets"]), ([{"to_name": "Ann Archer", "amount_pence": 1000}], []))
