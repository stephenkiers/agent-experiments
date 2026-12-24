"""Members' own time zones: the profile, mail in their zone, their own calendar day, export/import."""

import json

from support import BOSS, ClubTest


class ImportHelper(ClubTest):
    def export(self):
        data = self.ok("GET", "/export")
        data.pop("exported_at")
        return data

    def import_into_fresh_folder(self, text):
        source = self.data / "export.json"
        source.write_text(text)
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))


class ProfileTest(ClubTest):
    def test_default_is_none_and_me_answers(self):
        ann = self.member("Ann Lee")
        me = self.ok("GET", "/me", who=ann)
        self.assertEqual(me, {"id": ann, "name": "Ann Lee", "email": "ann@example.org", "phone": "0700",
                              "organiser": False, "timezone": None})

    def test_post_members_accepts_timezone(self):
        ann = self.ok("POST", "/members", {"email": "ann@example.org", "name": "Ann", "organiser": False,
                                           "timezone": "Asia/Bishkek"})["id"]
        self._emails[ann] = "ann@example.org"
        self.assertEqual(self.ok("GET", "/me", who=ann)["timezone"], "Asia/Bishkek")

    def test_patch_sets_and_clears(self):
        ann = self.member("Ann Lee")
        self.assertEqual(self.ok("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, who=ann)["timezone"],
                         "America/Tegucigalpa")
        self.assertEqual(self.ok("GET", "/me", who=ann)["timezone"], "America/Tegucigalpa")
        self.ok("PATCH", "/me", {"timezone": None}, who=ann)
        self.assertIsNone(self.ok("GET", "/me", who=ann)["timezone"])

    def test_bad_values_are_refused(self):
        ann = self.member("Ann Lee")
        for bad in ("Mars/Base", "", " Asia/Bishkek", 5, True, ["UTC"], "../etc/passwd", "America"):
            self.assertTrue(self.refused(400, "PATCH", "/me", {"timezone": bad}, who=ann), bad)
        self.refused(400, "POST", "/members", {"email": "x@example.org", "name": "X", "timezone": "Nope"})
        self.assertIsNone(self.ok("GET", "/me", who=ann)["timezone"])

    def test_me_needs_a_member(self):
        self.refused(401, "GET", "/me", who=None)


class MailTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy = self.members("Ann Lee", "Bob Ray", "Cy Day")
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.ann)
        self.ok("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, who=self.bob)
        self.walk = self.trip(starts_at="2027-05-01T03:00:00Z")

    def test_mail_is_in_the_members_zone(self):
        self.ok("POST", f"/trips/{self.walk}/signup", {"member_id": self.ann}, who=1)
        self.ok("POST", f"/trips/{self.walk}/signup", {"member_id": self.bob}, who=1)
        self.ok("POST", f"/trips/{self.walk}/signup", {"member_id": self.cy}, who=1)
        self.ok("PATCH", f"/trips/{self.walk}", {"title": "Peak walk 2"})
        bodies = {m["to"].split("@")[0]: m["subject"] + m["body"] for m in self.mails("changed")}
        self.assertIn("Saturday 1 May 2027 at 09:00 (Asia/Bishkek)", bodies["ann"])
        self.assertIn("Friday 30 April 2027 at 21:00 (America/Tegucigalpa)", bodies["bob"])
        self.assertIn("Saturday 1 May 2027 at 04:00", bodies["cy"])
        self.assertNotIn("(", bodies["cy"].split("04:00")[1].split(".")[0])

    def test_reminder_is_on_each_members_own_day(self):
        walk = self.trip(starts_at="2027-05-01T03:00:00Z", title="Early")
        for who in (self.ann, self.bob, self.cy):
            self.join(walk, who)
        # Bishkek 1 May -> reminder 29 April 09:00 +06 = 03:00Z; Roatan 30 April -> 28 April 09:00 -06 = 15:00Z;
        # London 1 May 04:00 -> 29 April 09:00 BST = 08:00Z.
        self.at("2027-04-28T14:59:59Z")
        self.assertEqual(self.mailed("reminder"), [])
        self.at("2027-04-28T15:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["bob"])
        self.at("2027-04-29T03:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["bob", "ann"])
        self.at("2027-04-29T08:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["bob", "ann", "cy"])
        self.at("2027-04-30T08:00:00Z")
        self.assertEqual(len(self.mails("reminder")), 3)

    def test_reminder_at_in_organiser_view(self):
        walk = self.trip(starts_at="2027-05-03T03:00:00Z", title="Late")
        for who in (self.ann, self.bob, self.cy):
            self.join(walk, who)
        going = {g["member_id"]: g["reminder_at"] for g in self.ok("GET", f"/trips/{walk}")["going"]}
        self.assertEqual(going[self.cy], "2027-05-01T08:00:00Z")
        self.assertEqual(going[self.ann], "2027-05-01T03:00:00Z")
        self.assertEqual(going[self.bob], "2027-04-30T15:00:00Z")

    def test_zone_change_after_reminder_neither_repeats_nor_rewrites(self):
        walk = self.trip(starts_at="2027-05-03T03:00:00Z", title="Late")
        self.join(walk, self.cy)
        self.at("2027-05-01T08:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["cy"])
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.cy)
        self.at("2027-05-02T12:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["cy"])
        going = self.ok("GET", f"/trips/{walk}")["going"]
        self.assertEqual(going[0]["reminder_at"], "2027-05-01T08:00:00Z")

    def test_late_joiner_reminded_at_once(self):
        walk = self.trip(starts_at="2027-05-03T03:00:00Z", title="Late")
        self.at("2027-05-02T00:00:00Z")
        self.join(walk, self.ann)
        self.at("2027-05-02T00:00:01Z")
        self.assertEqual(self.mailed("reminder"), ["ann"])


class ExportTest(ImportHelper):
    def test_export_carries_zone_and_old_export_loads(self):
        ann = self.member("Ann Lee")
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=ann)
        export = self.ok("GET", "/export")
        zones = {m["email"]: m["timezone"] for m in export["members"]}
        self.assertEqual(zones, {BOSS: None, "ann@example.org": "Asia/Bishkek"})
        old = json.loads(json.dumps(export))
        for m in old["members"]:
            del m["timezone"]
        self.import_into_fresh_folder(json.dumps(old))
        self.assertEqual({m["email"]: m["timezone"] for m in self.export()["members"]},
                         {BOSS: None, "ann@example.org": None})
        self.assertEqual(self.ok("GET", "/me", who=1)["timezone"], None)
