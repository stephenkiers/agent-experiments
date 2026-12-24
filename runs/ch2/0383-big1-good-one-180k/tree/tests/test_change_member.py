"""Correcting a member's details."""

from support import BOSS, ClubTest


class ChangeMemberTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")

    def test_details_change(self):
        self.ok("PATCH", f"/members/{self.ann}", {"name": " Anne Lee ", "phone": "0711", "timezone": "Asia/Bishkek"})
        self._emails[self.ann] = "anne@example.org"
        self.ok("PATCH", f"/members/{self.ann}", {"email": " Anne@Example.org "})
        me = self.ok("GET", "/me", who=self.ann)
        self.assertEqual((me["name"], me["phone"], me["email"], me["timezone"]),
                         ("Anne Lee", "0711", "Anne@Example.org", "Asia/Bishkek"))
        self.ok("PATCH", f"/members/{self.ann}", {"timezone": None})
        self.assertIsNone(self.ok("GET", "/me", who=self.ann)["timezone"])

    def test_checks_and_nothing_changes_on_refusal(self):
        url = f"/members/{self.ann}"
        self.refused(409, "PATCH", url, {"name": "New", "email": " BOB@example.org "})
        self.refused(400, "PATCH", url, {"name": "New", "email": "nope"})
        self.refused(400, "PATCH", url, {"name": "  "})
        self.refused(400, "PATCH", url, {"name": "New", "timezone": "Mars/Base"})
        self.refused(400, "PATCH", url, {"phone": 5})
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["name"], "Ann Lee")

    def test_may_keep_own_address_written_differently(self):
        self.ok("PATCH", f"/members/{self.ann}", {"email": "ANN@example.org"})

    def test_who_may_and_missing_members(self):
        self.refused(403, "PATCH", f"/members/{self.ann}", {"phone": "1"}, who=self.bob)
        self.refused(404, "PATCH", "/members/99", {"phone": "1"})
        self.ok("DELETE", f"/members/{self.bob}")
        self.refused(404, "PATCH", f"/members/{self.bob}", {"phone": "1"})

    def test_bookings_stay(self):
        walk = self.trip()
        self.join(walk, self.ann)
        self.ok("PATCH", f"/members/{self.ann}", {"email": "new@example.org"})
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["places_taken"], 1)


class ChangeAddressLoginTest(ClubTest):
    environ = {}

    def token(self):
        return self.mails("login")[-1]["body"].split("token=")[1].split()[0]

    def test_links_follow_the_new_address(self):
        self.ok("POST", "/login/request", {"email": BOSS}, who=None)
        session = self.ok("POST", "/login", {"token": self.token()}, who=None)["session"]
        boss = {"Authorization": f"Bearer {session}"}
        ann = self.ok("POST", "/members", {"email": "ann@example.org", "name": "Ann Lee"},
                      who=None, headers=boss)["id"]
        self.ok("POST", "/login/request", {"email": "ann@example.org"}, who=None)
        old_token = self.token()
        self.ok("PATCH", f"/members/{ann}", {"email": "ann.new@example.org"}, who=None, headers=boss)
        self.refused(401, "POST", "/login", {"token": old_token}, who=None)
        before = len(self.mails("login"))
        self.ok("POST", "/login/request", {"email": "ann@example.org"}, who=None)
        self.assertEqual(len(self.mails("login")), before)
        self.ok("POST", "/login/request", {"email": "ann.new@example.org"}, who=None)
        self.assertEqual(self.mails("login")[-1]["to"], "ann.new@example.org")
        self.ok("POST", "/login", {"token": self.token()}, who=None)
