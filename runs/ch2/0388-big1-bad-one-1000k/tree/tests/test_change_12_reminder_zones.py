"""Change 12: reminders at a sensible hour where the member is."""

from support import ClubTest

TRIP_AT = "2027-05-03T03:00:00Z"


class ReminderZoneTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.bob)
        self.ok("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, who=self.cat)
        self.walk = self.trip(starts_at=TRIP_AT)
        for member in (self.ann, self.bob, self.cat):
            self.join(self.walk, member)

    def test_each_is_reminded_at_the_set_hour_in_their_own_zone(self):
        self.at("2027-04-30T14:59:59Z")
        self.assertEqual(self.mailed("reminder"), [])
        self.at("2027-04-30T15:00:00Z")          # 09:00 in Roatan, two days before 2 May
        self.assertEqual(self.mailed("reminder"), ["cat"])
        self.at("2027-05-01T02:59:59Z")
        self.assertEqual(self.mailed("reminder"), ["cat"])
        self.at("2027-05-01T03:00:00Z")          # 09:00 in Bishkek, two days before 3 May
        self.assertEqual(self.mailed("reminder"), ["cat", "bob"])
        self.at("2027-05-01T07:59:59Z")
        self.assertEqual(self.mailed("reminder"), ["cat", "bob"])
        self.at("2027-05-01T08:00:00Z")          # 09:00 in London for those with no zone
        self.assertEqual(self.mailed("reminder"), ["cat", "bob", "ann"])

    def test_the_mail_gives_the_time_in_their_zone(self):
        self.at("2027-05-01T03:00:00Z")
        [mail] = [m for m in self.mails("reminder") if m["to"] == "bob@example.org"]
        self.assertIn("Monday 3 May 2027 at 09:00 (Asia/Bishkek)", mail["body"])

    def test_nobody_is_reminded_twice_even_if_their_zone_changes(self):
        self.at("2027-05-01T03:00:00Z")
        self.ok("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, who=self.bob)
        self.at("2027-05-01T20:00:00Z")
        self.ok("PATCH", "/me", {"timezone": None}, who=self.cat)
        self.at("2027-05-02T02:00:00Z")
        self.assertEqual(sorted(self.mailed("reminder")), ["ann", "bob", "cat"])

    def test_someone_given_a_place_after_their_time_is_reminded_at_once(self):
        dan = self.member("Dan Poe")
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=dan)
        other = self.trip(places=1, starts_at=TRIP_AT)
        self.join(other, self.ann)
        self.join(other, dan)
        self.at("2027-05-01T04:00:00Z")
        self.assertEqual(self.mailed("reminder").count("dan"), 0)
        self.leave(other, self.ann)
        self.assertEqual(self.mailed("reminder").count("dan"), 1)

    def test_a_zone_set_before_the_hour_moves_the_reminder(self):
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.ann)
        self.at("2027-05-01T03:00:00Z")
        self.assertEqual(sorted(self.mailed("reminder")), ["ann", "bob", "cat"])

    def test_organisers_see_when_each_reminder_is_due(self):
        going = self.ok("GET", f"/trips/{self.walk}")["going"]
        self.assertEqual({line["member_id"]: line["reminder_at"] for line in going},
                         {self.ann: "2027-05-01T08:00:00Z", self.bob: "2027-05-01T03:00:00Z",
                          self.cat: "2027-04-30T15:00:00Z"})
        self.assertNotIn("reminder_at", self.ok("GET", f"/trips/{self.walk}", who=self.ann)["going"][0])
        self.ok("PATCH", f"/trips/{self.walk}", {"starts_at": "2027-05-10T03:00:00Z"})
        going = self.ok("GET", f"/trips/{self.walk}")["going"]
        self.assertEqual(going[0]["reminder_at"], "2027-05-08T08:00:00Z")
