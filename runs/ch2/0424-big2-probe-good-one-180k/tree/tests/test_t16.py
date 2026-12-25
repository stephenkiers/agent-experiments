import json
from support import ClubTest, HOME
from club.settings import StartupProblem
from club.startup import open_club


class DayBefore(ClubTest):
    config = {"signup_closes_day_before": True}

    def test_closes_at_local_midnight(self):
        ann, bob, cy = self.members("Ann Lee", "Bob Ray", "Cy Dee")
        t = self.trip(places=1)
        self.join(t, ann)
        self.join(t, cy)
        # trip is 09:00 on 1 May in London (BST), so sign-ups close at 23:00Z on 30 April
        self.assertEqual(self.ok("GET", f"/trips/{t}", who=bob)["signup_closes_at"], "2027-04-30T23:00:00Z")
        self.assertEqual(self.ok("GET", "/trips", who=bob)["trips"][0]["signup_closes_at"], "2027-04-30T23:00:00Z")
        self.set_time("2027-04-30T22:59:00Z")
        self.ok("POST", f"/trips/{t}/signup", {}, who=bob)
        self.set_time("2027-04-30T23:00:00Z")
        d = self.member("Dee Eve")
        self.refused(409, "POST", f"/trips/{t}/signup", {}, who=d)
        self.leave(t, ann)
        self.assertEqual(self.standing(t, cy)["status"], "offered")
        self.ok("POST", f"/trips/{t}/accept", {}, who=cy)

    def test_member_zone(self):
        ann = self.member("Ann Lee")
        self.ok("PATCH", "/me", {"timezone": "Pacific/Auckland"}, who=ann)
        t = self.trip()
        # 20:00 on 1 May in Auckland (NZST, +12): closes 2027-04-30T12:00:00Z
        self.assertEqual(self.ok("GET", f"/trips/{t}", who=ann)["signup_closes_at"], "2027-04-30T12:00:00Z")
        self.set_time("2027-04-30T12:00:00Z")
        self.refused(409, "POST", f"/trips/{t}/signup", {}, who=ann)


class Hours(ClubTest):
    config = {"signup_closes_day_before": True, "signup_closes_hours": 30}

    def test_hours_earlier(self):
        t = self.trip()
        self.assertEqual(self.ok("GET", f"/trips/{t}")["signup_closes_at"], "2027-04-30T02:00:00Z")


class Off(ClubTest):
    def test_default_null(self):
        t = self.trip()
        self.assertIsNone(self.ok("GET", f"/trips/{t}")["signup_closes_at"])
        self.set_time("2027-05-01T07:00:00Z")
        self.ok("POST", f"/trips/{t}/signup", {}, who=self.member("Ann Lee"))

    def test_bad_values(self):
        for bad in ("yes", 1, None):
            (self.data / "config.json").write_text(json.dumps({"signup_closes_day_before": bad}))
            with self.assertRaises(StartupProblem):
                open_club({"DATA_DIR": str(self.data)}, HOME)


class HoursOnlyReports(ClubTest):
    config = {"signup_closes_hours": 24}

    def test_reported(self):
        t = self.trip()
        self.assertEqual(self.ok("GET", f"/trips/{t}")["signup_closes_at"], "2027-04-30T08:00:00Z")
