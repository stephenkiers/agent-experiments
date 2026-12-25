"""How was it: stars and a comment after a trip."""

import json
import unittest

from support import AFTER, NOW, START, ClubTest


class FeedbackTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan, self.eve = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe", "Eve Day")
        self.walk = self.trip(places=10)
        self.url = f"/trips/{self.walk}/feedback"
        for one in (self.ann, self.bob, self.cat, self.dan):
            self.join(self.walk, one)
        self.ok("PUT", f"/trips/{self.walk}/leader", {"member_id": self.ann})
        self.set_time(AFTER)

    def put(self, who, stars, **more):
        return self.ok("PUT", self.url, {"stars": stars, **more}, who=who)

    def test_put_and_replace(self):
        self.put(self.bob, 4, comment="Nice")
        self.put(self.bob, 5)
        self.assertEqual(self.ok("GET", self.url, who=self.bob)["mine"], {"stars": 5, "comment": ""})

    def test_bad_values(self):
        for stars in (0, 6, "3", 2.5, True, None):
            self.refused(400, "PUT", self.url, {"stars": stars}, who=self.bob)
        self.refused(400, "PUT", self.url, {"stars": 3, "comment": 5}, who=self.bob)
        self.refused(400, "PUT", self.url, {"stars": 3, "comment": "x" * 1001}, who=self.bob)
        self.put(self.bob, 3, comment="x" * 1000)

    def test_who_may(self):
        self.refused(403, "PUT", self.url, {"stars": 3}, who=self.eve)
        self.refused(403, "GET", self.url, who=self.eve)
        self.refused(404, "PUT", "/trips/99/feedback", {"stars": 3}, who=self.bob)

    def test_timing(self):
        self.set_time(NOW)
        self.refused(409, "PUT", self.url, {"stars": 3}, who=self.bob)
        self.set_time("2027-05-15T08:00:00Z")
        self.put(self.bob, 3)
        self.set_time("2027-05-16T08:00:00Z")
        self.refused(409, "PUT", self.url, {"stars": 3}, who=self.cat)

    def test_cancelled(self):
        self.ok("POST", f"/trips/{self.walk}/cancel", {})
        self.refused(409, "PUT", self.url, {"stars": 3}, who=self.bob)

    def test_views(self):
        self.put(self.bob, 3, comment="b")
        self.put(self.cat, 5, comment="z")
        org = self.ok("GET", self.url)
        self.assertEqual((org["count"], org["average"]), (2, 4.0))
        self.assertEqual([e["member_id"] for e in org["entries"]], [self.bob, self.cat])
        self.assertEqual(set(org["entries"][0]), {"member_id", "name", "stars", "comment", "at"})
        lead = self.ok("GET", self.url, who=self.ann)
        self.assertIsNone(lead["average"])
        self.assertEqual(lead["entries"], [])
        self.assertIsNone(lead["mine"])
        self.put(self.dan, 5, comment="a")
        lead = self.ok("GET", self.url, who=self.ann)
        self.assertEqual(lead["average"], 4.3)
        self.assertEqual(lead["entries"], [{"stars": 5, "comment": "a"}, {"stars": 5, "comment": "z"},
                                           {"stars": 3, "comment": "b"}])
        other = self.ok("GET", self.url, who=self.dan)
        self.assertNotIn("entries", other)
        self.assertEqual(other["mine"], {"stars": 5, "comment": "a"})
        self.put(self.bob, 3, comment="b2")
        self.assertEqual([e["member_id"] for e in self.ok("GET", self.url)["entries"]], [self.cat, self.dan, self.bob])

    def test_empty_average(self):
        self.assertEqual(self.ok("GET", self.url)["average"], None)

    def test_absent_hides(self):
        self.put(self.bob, 2)
        self.set_time("2027-05-01T07:00:00Z")
        self.ok("PUT", f"/trips/{self.walk}/register", {"absent": [self.bob]})
        self.set_time(AFTER)
        self.assertEqual(self.ok("GET", self.url)["count"], 0)
        self.refused(403, "PUT", self.url, {"stars": 3}, who=self.bob)
        self.set_time("2027-05-01T07:00:00Z")
        self.ok("PUT", f"/trips/{self.walk}/register", {"present": [self.bob]})
        self.set_time(AFTER)
        self.assertEqual(self.ok("GET", self.url)["count"], 1)

    def test_low_mail(self):
        self.put(self.bob, 1, comment="Wet")
        self.assertEqual(len(self.mails("low_stars")), 1)
        body = self.mails("low_stars")[0]["body"]
        self.assertIn("Stars: 1", body)
        self.assertIn("Wet", body)
        self.assertNotIn("Bob", body)
        self.put(self.bob, 2)
        self.assertEqual(len(self.mails("low_stars")), 1)
        self.put(self.bob, 4)
        self.put(self.bob, 2)
        self.assertEqual(len(self.mails("low_stars")), 2)
        self.put(self.cat, 3)
        self.assertEqual(len(self.mails("low_stars")), 2)

    def test_leaving_clears(self):
        self.put(self.bob, 4)
        self.set_time(NOW)
        self.leave(self.walk, self.bob)
        self.set_time(AFTER)
        self.assertEqual(self.ok("GET", self.url)["count"], 0)
        self.assertEqual(self.office.record.trips[self.walk].feedback, [])

    def test_history(self):
        self.put(self.bob, 4)
        rows = self.ok("GET", "/me/history", who=self.bob)["trips"]
        self.assertEqual(rows[0]["stars"], 4)
        self.assertIsNone(self.ok("GET", "/me/history", who=self.cat)["trips"][0]["stars"])

    def test_export_import(self):
        self.put(self.bob, 4, comment="ok")
        data = self.ok("GET", "/export")
        self.assertEqual(data["trips"][0]["feedback"][0]["stars"], 4)
        for one in data["trips"]:
            one.pop("feedback")
        path = self.data / "old.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        self.set_time(AFTER)
        self.assertEqual(self.ok("GET", self.url)["count"], 0)


if __name__ == "__main__":
    unittest.main()
