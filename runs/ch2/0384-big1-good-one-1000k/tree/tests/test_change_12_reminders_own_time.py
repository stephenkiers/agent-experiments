"""Change 12: reminders at a sensible hour where the member is."""

from support import ClubTest

TRIP = "2027-05-03T03:00:00Z"


class OwnTimeReminderTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.ann)
        self.ok("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, who=self.cat)
        self.walk = self.trip(starts_at=TRIP)
        for member in (self.ann, self.bob, self.cat):
            self.join(self.walk, member)

    def reminder_ats(self):
        going = self.ok("GET", f"/trips/{self.walk}")["going"]
        return {line["member_id"]: line["reminder_at"] for line in going}

    def test_reminder_at_is_shown_to_organisers(self):
        self.assertEqual(self.reminder_ats(), {
            self.ann: "2027-05-01T03:00:00Z",   # 09:00 Bishkek, two days before 3 May (Bishkek date 3 May)
            self.bob: "2027-05-01T08:00:00Z",   # 09:00 London on 1 May
            self.cat: "2027-04-30T15:00:00Z"})  # the trip is on 2 May in Roatan: 09:00 on 30 April

    def test_each_is_reminded_at_their_own_hour(self):
        times = self.reminder_ats()
        self.at("2027-04-30T14:59:59Z")
        self.assertEqual(self.mails("reminder"), [])
        self.at(times[self.cat])
        self.assertEqual(self.mailed("reminder"), ["cat"])
        self.at("2027-05-01T02:59:59Z")
        self.assertEqual(self.mailed("reminder"), ["cat"])
        self.at(times[self.ann])
        self.assertEqual(self.mailed("reminder"), ["cat", "ann"])
        self.at("2027-05-01T07:59:59Z")
        self.assertEqual(self.mailed("reminder"), ["cat", "ann"])
        self.at(times[self.bob])
        self.assertEqual(self.mailed("reminder"), ["cat", "ann", "bob"])
        self.at("2027-05-02T12:00:00Z")
        self.assertEqual(len(self.mails("reminder")), 3)

    def test_someone_given_a_place_late_is_reminded_at_once(self):
        walk = self.trip(places=1, starts_at=TRIP)
        self.join(walk, self.ann)
        self.join(walk, self.bob)
        self.at("2027-05-01T12:00:00Z")
        self.assertEqual(self.mailed("reminder").count("bob"), 1)
        before = len(self.mails("reminder"))
        self.leave(walk, self.ann)
        self.assertEqual(self.mailed("reminder")[before:], ["bob"])

    def test_changing_zone_never_reminds_twice(self):
        self.at(self.reminder_ats()[self.ann])
        self.ok("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, who=self.ann)
        self.at("2027-05-02T00:00:00Z")
        self.assertEqual(self.mailed("reminder").count("ann"), 1)
        self.ok("PATCH", "/me", {"timezone": None}, who=self.ann)
        self.at("2027-05-02T06:00:00Z")
        self.assertEqual(self.mailed("reminder").count("ann"), 1)

    def test_a_member_without_a_zone_keeps_the_club_rule(self):
        walk = self.trip(starts_at=TRIP)
        self.join(walk, self.bob)
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["going"][0]["reminder_at"], "2027-05-01T08:00:00Z")
