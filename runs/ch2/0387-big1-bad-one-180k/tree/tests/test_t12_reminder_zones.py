"""Ticket 12: reminders at the reminder hour where the member is."""

import unittest

from support import ClubTest

STARTS = "2027-05-03T03:00:00Z"


class ReminderZoneTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.plain = self.member("Pia Plain")
        self.bish = self.member("Bea Bishkek", timezone="Asia/Bishkek")     # UTC+6
        self.roat = self.member("Rob Roatan", timezone="America/Tegucigalpa")  # UTC-6
        self.walk = self.trip(starts_at=STARTS)
        for who in (self.plain, self.bish, self.roat):
            self.join(self.walk, who)

    def reminded(self):
        return self.mailed("reminder")

    def test_each_is_reminded_at_nine_where_they_are(self):
        # the trip is on 2 May in Honduras (21:00), so 9am two days before is 30 April there
        self.at("2027-04-30T14:59:00Z")
        self.assertEqual(self.reminded(), [])
        self.at("2027-04-30T15:00:00Z")
        self.assertEqual(self.reminded(), ["rob"])
        self.at("2027-05-01T02:59:00Z")
        self.assertEqual(self.reminded(), ["rob"])
        self.at("2027-05-01T03:00:00Z")           # 09:00 in Bishkek
        self.assertEqual(self.reminded(), ["rob", "bea"])
        self.at("2027-05-01T07:59:00Z")
        self.assertEqual(self.reminded(), ["rob", "bea"])
        self.at("2027-05-01T08:00:00Z")           # 09:00 London (BST), the ticket's example
        self.assertEqual(self.reminded(), ["rob", "bea", "pia"])

    def test_trip_date_is_the_date_where_the_member_is(self):
        # 2027-05-03T03:00Z is already 3 May in London and Bishkek, but 2 May at 21:00 in Honduras
        view = self.ok("GET", f"/trips/{self.walk}")
        due = {line["member_id"]: line["reminder_at"] for line in view["going"]}
        self.assertEqual(due[self.plain], "2027-05-01T08:00:00Z")
        self.assertEqual(due[self.bish], "2027-05-01T03:00:00Z")
        self.assertEqual(due[self.roat], "2027-04-30T15:00:00Z")

    def test_a_late_place_is_reminded_at_once(self):
        late = self.member("Lee Late", timezone="Asia/Bishkek")
        self.at("2027-05-02T00:00:00Z")
        self.join(self.walk, late)
        self.assertIn("lee", self.reminded())

    def test_changing_zone_never_reminds_twice(self):
        self.at("2027-05-01T08:00:00Z")
        self.assertEqual(self.reminded().count("pia"), 1)
        self.ok("PATCH", "/me", {"timezone": "Pacific/Auckland"}, who=self.plain)
        self.at("2027-05-02T12:00:00Z")
        self.assertEqual(self.reminded().count("pia"), 1)

    def test_changing_zone_moves_a_reminder_not_yet_sent(self):
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.plain)
        self.at("2027-05-01T03:00:00Z")
        self.assertEqual(sorted(self.reminded()), ["bea", "pia", "rob"])

    def test_members_cannot_see_reminder_times_of_others(self):
        view = self.ok("GET", f"/trips/{self.walk}", who=self.plain)
        self.assertNotIn("reminder_at", str(view))


if __name__ == "__main__":
    unittest.main()
