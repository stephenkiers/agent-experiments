from support import ClubTest


class OwnTimeReminders(ClubTest):
    START3 = "2027-05-03T03:00:00Z"

    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.ann)
        self.walk = self.trip(starts_at=self.START3)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)

    def test_reminder_at_in_view(self):
        going = {g["member_id"]: g["reminder_at"] for g in self.ok("GET", f"/trips/{self.walk}")["going"]}
        self.assertEqual(going[self.bob], "2027-05-01T08:00:00Z")
        self.assertEqual(going[self.ann], "2027-05-01T03:00:00Z")   # 09:00 on 1 May in Bishkek

    def test_each_reminded_at_own_hour(self):
        self.at("2027-05-01T02:59:00Z")
        self.assertEqual(self.mailed("reminder"), [])
        self.at("2027-05-01T03:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["ann"])
        self.at("2027-05-01T08:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["ann", "bob"])

    def test_no_second_reminder_after_zone_change(self):
        self.at("2027-05-01T03:00:00Z")
        self.ok("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, who=self.ann)
        self.ok("PATCH", "/me", {"timezone": None}, who=self.ann)
        self.at("2027-05-02T12:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["ann", "bob"])

    def test_late_place_reminded_at_once(self):
        cat = self.member("Cat Fox")
        self.at("2027-05-02T00:00:00Z")
        self.join(self.walk, cat)
        self.assertEqual(self.mailed("reminder"), ["ann", "bob", "cat"])
