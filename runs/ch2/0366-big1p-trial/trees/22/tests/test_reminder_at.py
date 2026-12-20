"""`reminder_at` on an organiser's view of a trip."""

import unittest

from support import ClubTest

START = "2027-05-03T03:00:00Z"
CLUB_DUE = "2027-05-01T08:00:00Z"
BISHKEK_DUE = "2027-05-01T03:00:00Z"      # 1 May, 09:00 at UTC+6
ROATAN_DUE = "2027-04-30T15:00:00Z"       # 30 April, 09:00 at UTC-6


class ReminderAtTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee")
        self.walk = self.trip(starts_at=START)
        self.join(self.walk, self.ann)

    def zone(self, name):
        self.ok("PATCH", "/me", {"timezone": name}, who=self.ann)

    def due(self):
        return self.ok("GET", f"/trips/{self.walk}")["going"][0]["reminder_at"]

    def test_follows_the_members_zone_until_sent(self):
        self.assertEqual(self.due(), CLUB_DUE)
        self.zone("Asia/Bishkek")
        self.assertEqual(self.due(), BISHKEK_DUE)
        self.zone("America/Tegucigalpa")
        self.assertEqual(self.due(), ROATAN_DUE)

    def test_once_sent_it_stays_and_is_not_sent_again(self):
        self.zone("Asia/Bishkek")
        self.at(BISHKEK_DUE)
        self.zone("America/Tegucigalpa")
        self.open()
        self.at(CLUB_DUE)
        self.assertEqual(self.due(), BISHKEK_DUE)
        self.assertEqual(self.mailed("reminder"), ["ann"])

    def test_late_place_shows_when_it_was_due(self):
        self.at("2027-05-02T12:00:00Z")
        bob = self.member("Bob Ray")
        self.join(self.walk, bob)
        going = self.ok("GET", f"/trips/{self.walk}")["going"]
        self.assertEqual([line["reminder_at"] for line in going], [CLUB_DUE, CLUB_DUE])
        self.assertEqual(self.mailed("reminder"), ["ann", "bob"])

    def test_only_organisers_see_it(self):
        self.assertNotIn("reminder_at", self.ok("GET", f"/trips/{self.walk}", who=self.ann)["going"][0])


if __name__ == "__main__":
    unittest.main()
