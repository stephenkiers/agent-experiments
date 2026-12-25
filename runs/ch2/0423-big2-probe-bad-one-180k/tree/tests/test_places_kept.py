"""Places kept back."""

import unittest

from support import NOW, START, ClubTest


class PlacesKeptTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.ok("POST", "/trips", {"title": "Peak", "starts_at": START, "places": 4,
                                               "places_kept": 2})["id"]
        self.url = f"/trips/{self.walk}"

    def view(self):
        return self.ok("GET", self.url)

    def test_shown_and_not_free(self):
        v = self.view()
        self.assertEqual((v["places"], v["places_taken"], v["places_kept"], v["places_free"]), (4, 0, 2, 2))
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)
        v = self.view()
        self.assertEqual((v["places_taken"], v["places_free"]), (2, 0))
        self.assertEqual(self.standing(self.walk, self.cat)["status"], "waiting")

    def test_default_and_validation(self):
        plain = self.ok("POST", "/trips", {"title": "x", "starts_at": START, "places": 1})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{plain}")["places_kept"], 0)
        for bad in [-1, 1.5, "1", True, 5]:
            self.refused(400, "POST", "/trips", {"title": "x", "starts_at": START, "places": 4, "places_kept": bad})
        for bad in [-1, "a", 5]:
            self.refused(400, "PATCH", self.url, {"places_kept": bad})
        self.refused(400, "PATCH", self.url, {"places": 1})
        self.assertEqual(self.view()["places"], 4)
        self.ok("PATCH", self.url, {"places": 2})
        self.refused(400, "PATCH", self.url, {"places_kept": 3})

    def test_lowering_passes_places_on(self):
        for who in (self.ann, self.bob, self.cat, self.dan):
            self.join(self.walk, who)
        self.ok("PATCH", self.url, {"places_kept": 1})
        v = self.view()
        self.assertEqual(v["places_taken"], 3)
        self.assertEqual(self.standing(self.walk, self.cat)["status"], "going")
        self.assertEqual(self.standing(self.walk, self.dan)["status"], "waiting")

    def test_raising_takes_nobody_away(self):
        self.ok("PATCH", self.url, {"places_kept": 0})
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.ok("PATCH", self.url, {"places_kept": 4})
        v = self.view()
        self.assertEqual((v["places_taken"], v["places_free"]), (2, 0))

    def test_use_kept(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)  # waiting
        self.ok("POST", self.url + "/signup", {"member_id": self.cat, "use_kept": True})
        self.assertEqual(self.standing(self.walk, self.cat)["status"], "going")
        v = self.view()
        self.assertEqual((v["places_kept"], v["places_taken"], v["places_free"]), (1, 3, 0))
        self.ok("POST", self.url + "/signup", {"member_id": self.dan, "use_kept": True})
        self.assertEqual(self.view()["places_kept"], 0)
        self.assertEqual(self.mailed("booked"), ["cat", "dan"])

    def test_use_kept_with_guest_and_too_few(self):
        self.ok("POST", self.url + "/signup", {"member_id": self.ann, "guest_name": "Gus", "use_kept": True})
        self.assertEqual(self.view()["places_kept"], 0)
        self.refused(409, "POST", self.url + "/signup", {"member_id": self.bob, "use_kept": True})
        self.assertEqual(self.standing(self.walk, self.bob)["status"], "none")
        self.ok("PATCH", self.url, {"places_kept": 1})
        self.refused(409, "POST", self.url + "/signup", {"member_id": self.bob, "guest_name": "Bo", "use_kept": True})
        self.assertEqual(self.standing(self.walk, self.bob)["status"], "none")
        self.assertEqual(self.view()["places_kept"], 1)

    def test_waiting_guest_goes_with_them(self):
        self.ok("PATCH", self.url, {"places_kept": 2})
        for who in (self.ann, self.bob):
            self.join(self.walk, who)
        self.join(self.walk, self.cat, guest="Cy")
        self.ok("POST", self.url + "/signup", {"member_id": self.cat, "use_kept": True})
        v = self.view()
        self.assertEqual((v["places_taken"], v["places_kept"]), (4, 0))

    def test_going_changes_nothing_and_rights(self):
        self.join(self.walk, self.ann)
        self.ok("POST", self.url + "/signup", {"member_id": self.ann, "use_kept": True})
        self.assertEqual(self.view()["places_kept"], 2)
        self.refused(403, "POST", self.url + "/signup", {"use_kept": True}, who=self.bob)
        self.refused(400, "POST", self.url + "/signup", {"member_id": self.bob, "use_kept": "yes"})
        self.assertEqual(self.standing(self.walk, self.bob)["status"], "none")

    def test_dropping_frees_an_ordinary_place(self):
        self.ok("POST", self.url + "/signup", {"member_id": self.ann, "use_kept": True})
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)
        self.join(self.walk, self.dan)  # waiting
        self.leave(self.walk, self.ann)
        self.assertEqual(self.standing(self.walk, self.dan)["status"], "going")
        self.assertEqual(self.view()["places_kept"], 1)

    def test_copy_and_export(self):
        copy = self.ok("POST", self.url + "/copy", {"starts_at": "2027-06-01T08:00:00Z", "with": ["arrangements"]})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{copy}")["places_kept"], 2)
        data = self.ok("GET", "/export")
        self.assertTrue(all("places_kept" in t for t in data["trips"]))


if __name__ == "__main__":
    unittest.main()
