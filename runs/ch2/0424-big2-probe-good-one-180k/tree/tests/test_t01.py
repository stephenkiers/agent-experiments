import json
from support import ClubTest, BOSS, START


class MemberTimeZones(ClubTest):
    def test_me_and_patch(self):
        a = self.member("Ann Lee")
        me = self.ok("GET", "/me", who=a)
        self.assertEqual(me, {"id": a, "name": "Ann Lee", "known_as": None, "email": "ann@example.org", "phone": "0700", "emergency": None,
                              "organiser": False, "timezone": None, "second_email": None, "away": [], "own_copies": True})
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=a)
        self.assertEqual(self.ok("GET", "/me", who=a)["timezone"], "Asia/Bishkek")
        self.ok("PATCH", "/me", {"timezone": None}, who=a)
        self.assertIsNone(self.ok("GET", "/me", who=a)["timezone"])
        for bad in ("Mars/Base", 5, ["x"], ""):
            self.refused(400, "PATCH", "/me", {"timezone": bad}, who=a)

    def test_post_members_timezone(self):
        r = self.ok("POST", "/members", {"email": "z@example.org", "name": "Zed", "timezone": "America/Tegucigalpa"})
        self._emails[r["id"]] = "z@example.org"
        self.assertEqual(self.ok("GET", "/me", who=r["id"])["timezone"], "America/Tegucigalpa")
        self.refused(400, "POST", "/members", {"email": "y@example.org", "name": "Y", "timezone": "Nope"})

    def test_mail_in_member_zone(self):
        a, b, c = self.members("Ann Lee", "Bob Ray", "Cy Dee")
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=a)
        self.ok("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, who=b)
        t = self.trip(starts_at="2027-05-01T03:00:00Z")
        for m in (a, b, c):
            self.join(t, m)
        self.ok("PATCH", f"/trips/{t}", {"title": "New"})
        bodies = {m["to"]: m["body"] for m in self.mails("changed")}
        self.assertIn("Saturday 1 May 2027 at 09:00 (Asia/Bishkek)", bodies["ann@example.org"])
        self.assertIn("Friday 30 April 2027 at 21:00 (America/Tegucigalpa)", bodies["bob@example.org"])
        self.assertIn("Saturday 1 May 2027 at 04:00.", bodies["cy@example.org"])

    def test_export_roundtrip_and_old_export(self):
        a = self.member("Ann Lee")
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=a)
        export = self.ok("GET", "/export")
        self.assertEqual([m["timezone"] for m in export["members"]], [None, "Asia/Bishkek"])
        for m in export["members"]:
            del m["timezone"]
        path = self.data / "old.json"
        path.write_text(json.dumps(export))
        (self.data / "state.json").unlink()
        self.open(IMPORT_FILE=str(path))
        self.assertIsNone(self.ok("GET", "/me", who=a)["timezone"])
