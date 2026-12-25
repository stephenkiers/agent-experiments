from support import ClubTest, BOSS


class EditMember(ClubTest):
    def test_patch_fields(self):
        a = self.member("Ann Lee")
        self.ok("PATCH", f"/members/{a}", {"name": "Ann Leigh", "phone": "999", "timezone": "Asia/Bishkek"})
        me = self.ok("GET", "/me", who=a)
        self.assertEqual((me["name"], me["phone"], me["timezone"], me["email"]),
                         ("Ann Leigh", "999", "Asia/Bishkek", "ann@example.org"))
        self.ok("PATCH", f"/members/{a}", {"email": " ANN@example.org ", "timezone": None})
        self.assertEqual(self.ok("GET", "/me", who=a)["timezone"], None)

    def test_refusals(self):
        a, b = self.members("Ann Lee", "Bob Ray")
        self.refused(403, "PATCH", f"/members/{a}", {"phone": "1"}, who=a)
        self.refused(409, "PATCH", f"/members/{a}", {"email": " BOB@example.org"})
        self.refused(400, "PATCH", f"/members/{a}", {"email": "nope"})
        self.refused(400, "PATCH", f"/members/{a}", {"name": " "})
        self.refused(400, "PATCH", f"/members/{a}", {"phone": 5})
        self.refused(400, "PATCH", f"/members/{a}", {"timezone": "Mars/Base"})
        self.assertEqual(self.ok("GET", "/me", who=a)["name"], "Ann Lee")
        self.refused(404, "PATCH", "/members/99", {"phone": "1"})
        self.ok("DELETE", f"/members/{b}")
        self.refused(404, "PATCH", f"/members/{b}", {"phone": "1"})

    def test_bookings_stay(self):
        a = self.member("Ann Lee")
        t = self.trip()
        self.join(t, a)
        self.ok("PATCH", f"/members/{a}", {"email": "ann2@example.org"})
        self.assertEqual(self.ok("GET", f"/trips/{t}", who=1)["going"][0]["member_id"], a)


class EditMemberLogin(ClubTest):
    environ = {}

    def test_login_moves_to_new_address(self):
        self.open(AUTH="header")
        a = self.member("Ann Lee")
        self.ok("PATCH", f"/members/{a}", {"email": "new@example.org"})
        self.open(AUTH="")
        self.ok("POST", "/login/request", {"email": "ann@example.org"}, who=None)
        self.assertEqual(self.mails("login"), [])
        self.ok("POST", "/login/request", {"email": "new@example.org"}, who=None)
        self.assertEqual([m["to"] for m in self.mails("login")], ["new@example.org"])
