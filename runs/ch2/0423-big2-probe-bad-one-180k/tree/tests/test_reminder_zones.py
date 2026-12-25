"""Reminders at the member's own reminder hour."""

import unittest

from support import ClubTest

TRIP = "2027-05-03T03:00:00Z"


class ReminderZoneTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.bob)
        self.ok("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, who=self.cat)
        self.walk = self.trip(starts_at=TRIP)
        for who in (self.ann, self.bob, self.cat):
            self.join(self.walk, who)

    def due(self):
        going = self.ok("GET", f"/trips/{self.walk}")["going"]
        return {p["member_id"]: p["reminder_at"] for p in going}

    def test_reminder_at_shows_each_persons_time(self):
        self.assertEqual(self.due(), {self.ann: "2027-05-01T08:00:00Z", self.bob: "2027-05-01T03:00:00Z",
                                      self.cat: "2027-04-30T15:00:00Z"})

    def test_each_is_reminded_at_their_own_hour_and_once(self):
        self.at("2027-04-30T14:59:00Z")
        self.assertEqual(self.mailed("reminder"), [])
        self.at("2027-04-30T15:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["cat"])
        self.at("2027-05-01T03:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["cat", "bob"])
        self.ok("PATCH", "/me", {"timezone": "Europe/London"}, who=self.cat)
        self.at("2027-05-01T07:59:00Z")
        self.assertEqual(self.mailed("reminder"), ["cat", "bob"])
        self.at("2027-05-01T08:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["cat", "bob", "ann"])
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.ann)
        self.at("2027-05-02T00:00:00Z")
        self.assertEqual(len(self.mails("reminder")), 3)

    def test_late_joiner_is_reminded_at_once(self):
        dan = self.member("Dan Poe")
        self.at("2027-05-01T10:00:00Z")
        self.join(self.walk, dan)
        self.assertIn("dan", self.mailed("reminder"))

    def test_organiser_view_only(self):
        going = self.ok("GET", f"/trips/{self.walk}", who=self.ann)["going"]
        self.assertTrue(all("reminder_at" not in p for p in going))


if __name__ == "__main__":
    unittest.main()
