import json
from support import ClubTest, START
from club.settings import StartupProblem
from club.startup import open_club
from support import HOME


class SignupClosesTest(ClubTest):
    config = {"signup_closes_hours": 24}

    def test_closed_window(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        t = self.trip()
        self.join(t, ann)
        self.set_time("2027-04-30T08:00:00Z")
        self.refused(409, "POST", f"/trips/{t}/signup", {}, who=bob)
        self.set_time("2027-04-30T20:00:00Z")
        self.refused(409, "POST", f"/trips/{t}/signup", {}, who=bob)
        self.set_time("2027-04-30T07:59:00Z")
        self.ok("POST", f"/trips/{t}/signup", {}, who=bob)
        self.set_time("2027-04-30T09:00:00Z")
        self.leave(t, ann)

    def test_accept_still_works(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        t = self.trip(places=1)
        self.join(t, ann)
        self.join(t, bob)
        self.at("2027-04-30T10:00:00Z")
        self.leave(t, ann)
        self.assertEqual(self.standing(t, bob)["status"], "offered")
        self.ok("POST", f"/trips/{t}/accept", {}, who=bob)


class DefaultOpen(ClubTest):
    def test_default_zero(self):
        ann = self.member("Ann Lee")
        t = self.trip()
        self.set_time("2027-05-01T07:59:00Z")
        self.join(t, ann)


class BadSetting(ClubTest):
    def test_bad_values(self):
        for bad in ("soon", -1, True, None):
            (self.data / "config.json").write_text(json.dumps({"signup_closes_hours": bad}))
            with self.assertRaises(StartupProblem):
                open_club({"DATA_DIR": str(self.data)}, HOME)
