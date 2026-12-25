"""Members' own time zones."""

import json
import unittest

from support import ClubTest

EARLY = "2027-05-01T03:00:00Z"


class TimeZoneTest(ClubTest):
    def test_me_and_patch_me(self):
        ann = self.member("Ann Lee")
        self.assertEqual(self.ok("GET", "/me", who=ann), {
            "id": ann, "name": "Ann Lee", "email": "ann@example.org", "phone": "0700",
            "organiser": False, "timezone": None, "known_as": None, "emergency": None,
        "second_email": None, "away": [], "own_copies": True})
        self.assertEqual(self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=ann)["timezone"], "Asia/Bishkek")
        self.assertEqual(self.ok("GET", "/me", who=ann)["timezone"], "Asia/Bishkek")
        self.ok("PATCH", "/me", {"timezone": None}, who=ann)
        self.assertIsNone(self.ok("GET", "/me", who=ann)["timezone"])

    def test_bad_zones_are_refused(self):
        ann = self.member("Ann Lee")
        for value in ["Nowhere/City", "", 5, ["Asia/Bishkek"], "/etc/passwd", "Europe"]:
            with self.subTest(value=value):
                self.refused(400, "PATCH", "/me", {"timezone": value}, who=ann)
                self.refused(400, "POST", "/members", {"email": "z@example.org", "name": "Zed", "timezone": value})
        self.assertIsNone(self.ok("GET", "/me", who=ann)["timezone"])

    def test_add_member_with_a_zone(self):
        who = self.ok("POST", "/members", {"email": "kim@example.org", "name": "Kim", "timezone": "America/Tegucigalpa"})["id"]
        self._emails[who] = "kim@example.org"
        self.assertEqual(self.ok("GET", "/me", who=who)["timezone"], "America/Tegucigalpa")

    def test_mail_is_written_in_the_members_zone(self):
        ann, bob, cat = self.members("Ann Lee", "Bob Ray", "Cat Moss")
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=bob)
        self.ok("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, who=cat)
        walk = self.trip(starts_at=EARLY)
        for person in (ann, bob, cat):
            self.join(walk, person)
        self.at("2027-05-01T02:00:00Z")
        bodies = {m["to"]: m["body"] for m in self.mails("reminder")}
        self.assertIn("Saturday 1 May 2027 at 04:00.", bodies["ann@example.org"])
        self.assertIn("Saturday 1 May 2027 at 09:00 (Asia/Bishkek)", bodies["bob@example.org"])
        self.assertIn("Friday 30 April 2027 at 21:00 (America/Tegucigalpa)", bodies["cat@example.org"])

    def test_contacts_are_mailed_in_their_zone(self):
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"})
        ann, bob = self.members("Ann Lee", "Bob Ray")
        walk = self.trip(places=1, starts_at=EARLY)
        self.join(walk, ann)
        self.join(walk, bob)
        self.at("2027-04-30T10:00:00Z")
        self.leave(walk, ann)
        self.at("2027-05-01T00:00:00Z")
        alert = self.mails("alert")
        self.assertEqual([m["to"] for m in alert], ["boss@example.org"])
        self.assertIn("Saturday 1 May 2027 at 09:00 (Asia/Bishkek)", alert[0]["body"])

    def test_export_carries_the_zone_and_old_exports_load(self):
        ann = self.member("Ann Lee")
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=ann)
        data = self.ok("GET", "/export")
        self.assertEqual([m["timezone"] for m in data["members"]], [None, "Asia/Bishkek"])
        for member in data["members"]:
            del member["timezone"]
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertEqual([m["timezone"] for m in self.ok("GET", "/export")["members"]], [None, None])


if __name__ == "__main__":
    unittest.main()
