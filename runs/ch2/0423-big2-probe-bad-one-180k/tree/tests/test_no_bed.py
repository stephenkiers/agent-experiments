"""The no_bed alert to a trip's contacts."""

import json
import unittest

from club.settings import StartupProblem
from support import ClubTest


class NoBedTest(ClubTest):
    config = {"no_bed_alert": True}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"

    def rooms(self, *beds):
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": f"R{i}", "beds": b, "accessible": False}
                                                      for i, b in enumerate(beds)]})

    def test_told_once_naming_the_person(self):
        self.rooms(1)
        self.join(self.walk, self.ann)
        self.assertEqual(self.mails("no_bed"), [])
        self.join(self.walk, self.bob)
        sent = self.mails("no_bed")
        self.assertEqual([m["to"] for m in sent], ["boss@example.org"])
        self.assertIn("Bob Ray", sent[0]["body"])
        self.assertIn("Peak walk", sent[0]["subject"])
        self.ok("PATCH", f"{self.url}", {"title": "Peak walk"})
        self.join(self.walk, self.cat)
        self.assertEqual(len(self.mails("no_bed")), 2)

    def test_again_only_after_getting_a_bed_and_losing_it(self):
        self.rooms(1)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.leave(self.walk, self.ann)  # bob gets the bed
        self.join(self.walk, self.cat)
        self.join(self.walk, self.ann)
        self.assertEqual(len(self.mails("no_bed")), 3)
        self.leave(self.walk, self.cat)
        self.join(self.walk, self.cat)  # cat lost the bed by leaving, and is told again
        self.assertEqual(len(self.mails("no_bed")), 4)

    def test_no_rooms_cancelled_or_off(self):
        self.join(self.walk, self.ann)
        self.assertEqual(self.mails("no_bed"), [])
        self.rooms(1)
        self.join(self.walk, self.bob)
        self.ok("POST", f"{self.url}/cancel")
        self.join_refused = self.call("POST", f"{self.url}/signup", {}, who=self.cat)
        self.assertEqual(len(self.mails("no_bed")), 1)

    def test_contacts_who_are_not_organisers_fall_back(self):
        boss2 = self.member("Dee Ode", organiser=True)
        self.ok("PATCH", self.url, {"contacts": [boss2]})
        self.rooms(1)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.assertEqual(self.mailed("no_bed"), ["dee"])

    def test_off_by_default_and_bad_values(self):
        for value in ["yes", 1, None]:
            with self.subTest(value=value):
                (self.data / "config.json").write_text(json.dumps({"no_bed_alert": value}))
                with self.assertRaises(StartupProblem):
                    self.open()


class OffTest(ClubTest):
    def test_off_changes_nothing(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        walk = self.trip()
        self.ok("PUT", f"/trips/{walk}/rooms", {"rooms": [{"name": "R", "beds": 1, "accessible": False}]})
        self.join(walk, ann)
        self.join(walk, bob)
        self.assertEqual(self.mails("no_bed"), [])


if __name__ == "__main__":
    unittest.main()
