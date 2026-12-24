"""`reminder_at` on an organiser's view of a trip, and reminders staying single."""

import unittest

from support import ClubTest

BISHKEK = "Asia/Bishkek"


class ReminderAtTest(ClubTest):
    def going(self, walk):
        return {line["name"]: line for line in self.ok("GET", f"/trips/{walk}")["going"]}

    def test_club_member_and_zoned_member(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        self.ok("PATCH", "/me", {"timezone": BISHKEK}, who=bob)  # UTC+6
        walk = self.trip(starts_at="2027-05-03T03:00:00Z")
        self.join(walk, ann)
        self.join(walk, bob)
        going = self.going(walk)
        self.assertEqual(going["Ann Lee"]["reminder_at"], "2027-05-01T08:00:00Z")
        # Bishkek: trip is 2027-05-03 09:00 there; reminder 2027-05-01 09:00 = 03:00Z
        self.assertEqual(going["Bob Ray"]["reminder_at"], "2027-05-01T03:00:00Z")

    def test_zoned_member_is_reminded_at_their_own_hour(self):
        bob = self.member("Bob Ray")
        self.ok("PATCH", "/me", {"timezone": BISHKEK}, who=bob)
        walk = self.trip(starts_at="2027-05-03T03:00:00Z")
        self.join(walk, bob)
        self.at("2027-05-01T02:59:00Z")
        self.assertEqual(self.mailed("reminder"), [])
        self.at("2027-05-01T03:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["bob"])

    def test_changing_zone_afterwards_does_not_remind_again_or_move_reminder_at(self):
        bob = self.member("Bob Ray")
        walk = self.trip(starts_at="2027-05-03T03:00:00Z")
        self.join(walk, bob)
        self.at("2027-05-01T08:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["bob"])
        self.ok("PATCH", "/me", {"timezone": BISHKEK}, who=bob)
        self.at("2027-05-02T08:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["bob"])
        self.assertEqual(self.going(walk)["Bob Ray"]["reminder_at"], "2027-05-01T08:00:00Z")

    def test_late_place_is_reminded_at_once_with_due_time_in_the_past(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        walk = self.trip(places=1, starts_at="2027-05-03T03:00:00Z")
        self.join(walk, ann)
        self.join(walk, bob)
        self.at("2027-05-01T09:00:00Z")
        self.leave(walk, ann)
        self.assertEqual(self.mailed("reminder"), ["ann", "bob"])
        self.assertEqual(self.going(walk)["Bob Ray"]["reminder_at"], "2027-05-01T08:00:00Z")


if __name__ == "__main__":
    unittest.main()
