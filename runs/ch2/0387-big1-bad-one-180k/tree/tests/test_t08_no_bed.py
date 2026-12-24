"""Ticket 8: tell the trip's contacts when someone going has no bed."""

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
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": [{"name": "Oak", "beds": 2}]})

    def test_the_person_without_a_bed_is_named_once(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.assertEqual(self.mails("no_bed"), [])
        self.join(self.walk, self.cat)
        mails = self.mails("no_bed")
        self.assertEqual([m["to"] for m in mails], ["boss@example.org"])
        self.assertIn("Cat Fox", mails[0]["body"] + mails[0]["subject"])
        self.assertIn("Peak walk", mails[0]["subject"] + mails[0]["body"])
        self.ok("GET", f"/trips/{self.walk}")
        self.assertEqual(len(self.mails("no_bed")), 1)

    def test_told_again_only_after_a_bed_is_given_and_lost(self):
        for who in (self.ann, self.bob, self.cat):
            self.join(self.walk, who)
        self.leave(self.walk, self.ann)            # Cat gets Ann's bed
        self.assertEqual(len(self.mails("no_bed")), 1)
        self.join(self.walk, self.ann)             # Ann is last in line, with no bed
        self.assertEqual(len(self.mails("no_bed")), 2)
        self.leave(self.walk, self.bob)            # Ann gets a bed
        self.join(self.walk, self.bob)             # Bob has none
        self.assertEqual(len(self.mails("no_bed")), 3)
        self.assertIn("Bob Ray", self.mails("no_bed")[2]["body"] + self.mails("no_bed")[2]["subject"])

    def test_no_rooms_cancelled_or_started_send_nothing(self):
        bare = self.trip()
        self.join(bare, self.ann)
        self.assertEqual(self.mails("no_bed"), [])
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.assertEqual(self.mails("no_bed"), [])

    def test_goes_to_each_contact_who_is_still_an_organiser_else_the_fallbacks(self):
        deb = self.member("Deb Organiser", organiser=True)
        self.ok("PATCH", f"/trips/{self.walk}", {"contacts": [1, deb]})
        for who in (self.ann, self.bob, self.cat):
            self.join(self.walk, who)
        self.assertEqual(sorted(self.mailed("no_bed")), ["boss", "deb"])
        self.ok("DELETE", f"/members/{deb}")
        self.leave(self.walk, self.ann)
        self.join(self.walk, self.ann)
        self.assertEqual(sorted(self.mailed("no_bed")), ["boss", "boss", "deb"])


class FallbackTest(ClubTest):
    config = {"no_bed_alert": True, "club_contact": "club@example.org"}

    def test_club_contact_when_no_contact_is_left(self):
        deb = self.member("Deb Organiser", organiser=True)
        ann, bob = self.members("Ann Lee", "Bob Ray")
        walk = self.trip()
        self.ok("PATCH", f"/trips/{walk}", {"contacts": [deb]})
        self.ok("PUT", f"/trips/{walk}/rooms", {"rooms": [{"name": "Oak", "beds": 1}]})
        self.ok("DELETE", f"/members/{deb}")
        self.join(walk, ann)
        self.join(walk, bob)
        self.assertEqual(self.mailed("no_bed"), ["club"])


class DefaultAndBadSettingTest(ClubTest):
    def test_default_is_off(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        walk = self.trip()
        self.ok("PUT", f"/trips/{walk}/rooms", {"rooms": [{"name": "Oak", "beds": 1}]})
        self.join(walk, ann)
        self.join(walk, bob)
        self.assertEqual(self.mails("no_bed"), [])

    def test_other_values_stop_the_start(self):
        for bad in ("yes", 1, 0, None, "true"):
            with self.subTest(bad=bad):
                (self.data / "config.json").write_text(json.dumps({"no_bed_alert": bad}))
                with self.assertRaises(StartupProblem) as caught:
                    self.open()
                self.assertNotIn("\n", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
