"""Everything about my trip on one page."""

import unittest

from support import ClubTest


class PackTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=2)
        self.url = f"/trips/{self.walk}"
        self.ok("PUT", self.url + "/rooms", {"rooms": [{"name": "Dorm", "beds": 4}]})
        for who in (self.ann, self.bob):
            self.join(self.walk, who)
        self.join(self.walk, self.cat)   # waiting

    def pack(self, who):
        return self.ok("GET", self.url + "/pack", who=who)

    def test_whole_page(self):
        self.ok("PATCH", self.url, {"meeting_point": "Station"})
        meal = self.ok("POST", self.url + "/meals", {"name": "Stew", "kind": "dinner", "date": "2027-05-01",
                                                      "cook": self.bob})["id"]
        self.ok("POST", self.url + "/meals", {"name": "Eggs", "kind": "breakfast"})
        self.ok("POST", f"{self.url}/meals/{meal}/attendance", {"eating": False}, who=self.ann)
        self.ok("POST", self.url + "/costs", {"description": "Hut", "amount": "30", "paid_by": self.ann})
        got = self.pack(self.ann)
        self.assertEqual((got["title"], got["meeting_point"], got["starts_at"]),
                         ("Peak walk", "Station", "2027-05-01T08:00:00Z"))
        self.assertEqual((got["room"], got["mates"]), ("Dorm", [{"name": "Bob R."}]))
        self.assertEqual([(m["name"], m["eating"], m["cook_name"], m["date"]) for m in got["meals"]],
                         [("Stew", False, "Bob R.", "2027-05-01"), ("Eggs", True, None, None)])
        self.assertEqual((got["owes_pence"], got["paid_pence"], got["balance_pence"]), (1500, 3000, 1500))
        self.assertEqual(got["pays"], [])
        self.assertEqual(got["gets"], [{"from_name": "Bob R.", "amount_pence": 1500}])
        bob = self.pack(self.bob)
        self.assertEqual(bob["pays"], [{"to_name": "Ann L.", "amount_pence": 1500}])
        self.assertEqual(bob["owes_pence"], 1500)
        self.assertEqual(bob["meals"][0]["eating"], True)

    def test_changes_show_at_once(self):
        self.assertEqual(self.pack(self.ann)["room"], "Dorm")
        self.ok("PUT", self.url + "/rooms", {"rooms": [{"name": "Loft", "beds": 4}]})
        self.assertEqual(self.pack(self.ann)["room"], "Loft")
        self.assertEqual((self.pack(self.ann)["owes_pence"], self.pack(self.ann)["pays"]), (0, []))

    def test_organiser_going_sees_their_own(self):
        other = self.trip()
        self.ok("PUT", f"/trips/{other}/rooms", {"rooms": [{"name": "Hut", "beds": 4}]})
        self.join(other, 1)
        self.join(other, self.bob)
        got = self.ok("GET", f"/trips/{other}/pack")
        self.assertEqual((got["room"], got["mates"], got["meals"]), ("Hut", [{"name": "Bob R."}], []))

    def test_not_going_and_missing(self):
        self.refused(403, "GET", self.url + "/pack", who=self.cat)
        self.refused(403, "GET", self.url + "/pack")
        self.refused(404, "GET", "/trips/99/pack", who=self.ann)


if __name__ == "__main__":
    unittest.main()
