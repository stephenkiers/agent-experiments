"""Reminders at the member's own reminder hour."""

from support import ClubTest

START = "2027-05-03T03:00:00Z"


class ReminderZoneTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip(starts_at=START)

    def at_reminder(self, member):
        view = self.ok("GET", f"/trips/{self.walk}")
        return [line["reminder_at"] for line in view["going"] if line["member_id"] == member][0]

    def test_member_without_a_zone_is_reminded_in_club_time(self):
        self.join(self.walk, self.ann)
        self.assertEqual(self.at_reminder(self.ann), "2027-05-01T08:00:00Z")
        self.at("2027-05-01T07:59:00Z")
        self.assertEqual(self.mails("reminder"), [])
        self.at("2027-05-01T08:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["ann"])

    def test_member_with_a_zone_is_reminded_at_nine_there(self):
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.bob)   # UTC+6
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        # the trip is on 3 May at 09:00 in Bishkek, so 1 May 09:00 there is 03:00 UTC
        self.assertEqual(self.at_reminder(self.bob), "2027-05-01T03:00:00Z")
        self.at("2027-05-01T03:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["bob"])
        self.at("2027-05-01T08:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["bob", "ann"])

    def test_the_trips_date_is_the_date_where_the_member_is(self):
        self.ok("PATCH", "/me", {"timezone": "Pacific/Honolulu"}, who=self.bob)   # UTC-10: 2 May 17:00
        self.join(self.walk, self.bob)
        self.assertEqual(self.at_reminder(self.bob), "2027-04-30T19:00:00Z")

    def test_late_joiner_is_reminded_at_once_and_only_once(self):
        self.at("2027-05-02T00:00:00Z")
        self.join(self.walk, self.ann)
        self.assertEqual(self.mailed("reminder"), ["ann"])
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.ann)
        self.at("2027-05-02T12:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["ann"])

    def test_changing_zone_before_the_reminder_does_not_remind_twice(self):
        self.join(self.walk, self.ann)
        self.at("2027-05-01T08:00:00Z")
        self.ok("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, who=self.ann)
        self.at("2027-05-02T00:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["ann"])
