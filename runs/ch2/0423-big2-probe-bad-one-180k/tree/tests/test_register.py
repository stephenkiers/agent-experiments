"""The register of who turned up."""

import json
import unittest

from support import AFTER, NOW, START, ClubTest

DAY = "2027-05-01T07:00:00Z"   # an hour before the start


class RegisterTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.trip(places=10)
        self.url = f"/trips/{self.walk}/register"
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat, guest="Cy")
        self.join(self.walk, self.dan)
        self.ok("POST", f"/trips/{self.walk}/leader", {"member_id": self.bob}) if False else None
        self.set_time(DAY)

    def put(self, who=1, **body):
        return self.ok("PUT", self.url, body, who=who)

    def rows(self):
        return {p["member_id"]: (p["present"], p["guest_present"]) for p in self.ok("GET", self.url)["people"]}

    def test_marking_and_guests(self):
        self.assertEqual(self.rows(), {self.ann: (None, None), self.bob: (None, None), self.cat: (None, None), self.dan: (None, None)}
                         | {self.ann: (None, None)})
        self.put(present=[self.ann, self.bob, self.cat], absent=[self.dan], guests_absent=[self.cat])
        self.assertEqual(self.rows(), {self.ann: (True, True), self.bob: (True, None), self.cat: (True, False),
                                       self.dan: (False, None)})
        got = self.ok("GET", self.url)
        self.assertEqual((got["present"], got["absent"], got["unmarked"]), (4, 2, 0))
        self.assertEqual(got["people"][0]["guest_name"], "Gus")
        self.assertIsNone(got["people"][1]["guest_name"])
        self.put(present=[self.cat])  # settled afresh: guest is there again
        self.assertEqual(self.rows()[self.cat], (True, True))
        self.put(absent=[self.ann])
        self.assertEqual(self.rows()[self.ann], (False, False))
        self.put()
        self.assertEqual(self.rows()[self.bob], (True, None))

    def test_counts_with_unmarked(self):
        self.put(present=[self.ann])
        got = self.ok("GET", self.url)
        self.assertEqual((got["present"], got["absent"], got["unmarked"]), (2, 0, 4))

    def test_who_may(self):
        self.refused(403, "PUT", self.url, {"present": [self.ann]}, who=self.ann)
        self.refused(403, "GET", self.url, who=self.ann)
        self.ok("PUT", f"/trips/{self.walk}/leader", {"member_id": self.bob})
        self.put(who=self.bob, present=[self.ann])
        self.assertEqual(self.ok("GET", self.url, who=self.bob)["present"], 2)
        other = self.trip()
        self.refused(403, "PUT", f"/trips/{other}/register", {"present": []}, who=self.bob)
        self.refused(404, "PUT", "/trips/99/register", {"present": []})
        self.refused(404, "GET", "/trips/99/register")

    def test_bad_requests_mark_nothing(self):
        eve = self.members("Eve Day")[0]
        for body in [{"present": [eve]}, {"absent": [99]}, {"present": [self.ann], "absent": [self.ann]},
                     {"present": [self.bob], "guests_absent": [self.bob]},          # no guest
                     {"present": [self.ann], "guests_absent": [self.cat]},          # not present in this call
                     {"guests_absent": [self.ann]}, {"present": "1"}, {"present": [True]}, {"absent": [None]},
                     {"present": {"1": 2}}, {"present": [self.ann, "x"]}]:
            with self.subTest(body=body):
                self.refused(400, "PUT", self.url, {"absent": [self.dan], **body} if "absent" not in body else body)
        self.assertEqual(self.ok("GET", self.url)["unmarked"], 6)

    def test_waiting_not_allowed(self):
        small = self.trip(places=1)
        self.join(small, self.ann)
        self.join(small, self.bob)
        self.refused(400, "PUT", f"/trips/{small}/register", {"present": [self.bob]})

    def test_time_window_and_cancelled(self):
        self.set_time("2027-05-01T05:59:00Z")
        self.refused(409, "PUT", self.url, {"present": [self.ann]})
        self.assertEqual(self.ok("GET", self.url)["unmarked"], 6)  # reading is always fine
        self.set_time("2027-05-01T06:00:00Z")
        self.put(present=[self.ann])
        self.set_time(AFTER)
        self.put(absent=[self.ann])  # no last day
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.refused(409, "PUT", self.url, {"present": [self.bob]})

    def test_drop_out_loses_mark(self):
        self.put(present=[self.bob])
        self.leave(self.walk, self.bob)
        self.assertNotIn(self.bob, self.rows())
        self.join(self.walk, self.bob)
        self.assertEqual(self.rows()[self.bob], (None, None))

    def test_money_unchanged(self):
        self.ok("POST", f"/trips/{self.walk}/costs", {"description": "Hut", "amount": "60"})
        before = self.ok("GET", f"/trips/{self.walk}/settlement")
        self.put(absent=[self.ann, self.bob])
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}/settlement"), before)

    def test_stats_no_shows(self):
        self.assertEqual(self.ok("GET", "/stats")["no_shows"], 0)
        self.put(absent=[self.ann, self.dan], present=[self.cat], guests_absent=[self.cat])
        self.assertEqual(self.ok("GET", "/stats")["no_shows"], 0)  # not started yet
        self.set_time(AFTER)
        self.assertEqual(self.ok("GET", "/stats")["no_shows"], 4)  # ann, gus, dan, cy
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.assertEqual(self.ok("GET", "/stats")["no_shows"], 0)

    def test_copy_and_export(self):
        self.put(present=[self.ann], absent=[self.bob])
        new = self.ok("POST", f"/trips/{self.walk}/copy", {"starts_at": "2027-06-01T08:00:00Z"})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{new}/register")["people"], [])
        data = self.ok("GET", "/export")
        saved = [t for t in data["trips"] if t["id"] == self.walk][0]
        self.assertEqual(saved["register"][str(self.bob)], {"present": False, "guest": None})
        for t in data["trips"]:
            t.pop("register", None)
        path = self.data / "old.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(DAY)
        self.open(IMPORT_FILE=str(path))
        self.assertEqual(self.ok("GET", self.url)["unmarked"], 6)

    def test_leader_and_organiser_are_both_logged(self):
        self.ok("PUT", f"/trips/{self.walk}/leader", {"member_id": self.bob})
        before = len(self.ok("GET", "/log")["log"])
        self.put(who=self.bob, present=[self.ann])
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before + 1)
        self.put(present=[self.cat])
        self.put(present=[self.cat])  # nothing changes
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before + 2)


if __name__ == "__main__":
    unittest.main()
