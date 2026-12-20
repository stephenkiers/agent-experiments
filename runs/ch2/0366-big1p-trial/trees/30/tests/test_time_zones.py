"""Members' own time zones: their details, their mail, their dates, export and import."""

import json
import unittest

from support import BOSS, ClubTest

BISHKEK = "Asia/Bishkek"          # UTC+6
ROATAN = "America/Tegucigalpa"    # UTC-6
EARLY = "2027-05-01T03:00:00Z"    # 1 May in Bishkek and London, 30 April in Roatan


class TimeZoneTest(ClubTest):
    def zoned(self, name, zone, organiser=False):
        email = name.lower() + "@example.org"
        member_id = self.ok("POST", "/members", {"email": email, "name": name, "organiser": organiser,
                                                 "timezone": zone})["id"]
        self._emails[member_id] = email
        return member_id

    def body_for(self, kind, name):
        return next(m for m in self.mails(kind) if m["to"].startswith(name))["body"]

    def test_own_details_set_and_clear(self):
        ann = self.member("Ann Lee")
        expected = {"id": ann, "name": "Ann Lee", "email": "ann@example.org", "phone": "0700",
                    "organiser": False, "timezone": None}
        self.assertEqual(self.ok("GET", "/me", who=ann), expected)
        self.ok("PATCH", "/me", {"timezone": BISHKEK}, who=ann)
        self.assertEqual(self.ok("GET", "/me", who=ann), {**expected, "timezone": BISHKEK})
        self.ok("PATCH", "/me", {"timezone": None}, who=ann)
        self.assertEqual(self.ok("GET", "/me", who=ann), expected)
        self.refused(401, "GET", "/me", who=None)

    def test_bad_zones_are_refused_and_change_nothing(self):
        for bad in ("Mars/Olympus", "asia/bishkek", "", "../etc/passwd", "localtime", 6, True, ["UTC"]):
            self.assertTrue(self.refused(400, "PATCH", "/me", {"timezone": bad}), bad)
            self.refused(400, "POST", "/members",
                         {"email": "x@example.org", "name": "X", "timezone": bad})
        self.assertIsNone(self.ok("GET", "/me")["timezone"])
        self.assertEqual(len(self.ok("GET", "/export")["members"]), 1)

    def test_mail_times_are_in_each_members_zone(self):
        kim = self.zoned("Kim", BISHKEK)
        roy = self.zoned("Roy", ROATAN)
        ann = self.member("Ann Lee")
        walk = self.trip(starts_at=EARLY)
        for member in (kim, roy, ann):
            self.ok("POST", f"/trips/{walk}/signup", {"member_id": member})
        self.assertIn("Saturday 1 May 2027 at 09:00 (Asia/Bishkek).", self.body_for("booked", "kim"))
        self.assertIn("Friday 30 April 2027 at 21:00 (America/Tegucigalpa).", self.body_for("booked", "roy"))
        self.assertIn("Saturday 1 May 2027 at 04:00.", self.body_for("booked", "ann"))

    def test_held_place_end_and_contact_alert(self):
        self.ok("PATCH", "/me", {"timezone": BISHKEK})
        ann = self.member("Ann Lee")
        kim = self.zoned("Kim", ROATAN)
        walk = self.trip(places=1)
        self.join(walk, ann)
        self.join(walk, kim, guest="Pat")
        self.leave(walk, ann)
        self.assertIn("until Friday 2 April 2027 at 06:00 (America/Tegucigalpa)", self.body_for("claim", "kim"))
        self.at("2027-05-01T03:00:00Z")
        boss = next(m for m in self.mails("alert") if m["to"] == BOSS)
        self.assertIn("Saturday 1 May 2027 at 14:00 (Asia/Bishkek)", boss["body"])

    def test_reminder_follows_each_members_calendar(self):
        kim = self.zoned("Kim", BISHKEK)
        roy = self.zoned("Roy", ROATAN)
        ann = self.member("Ann Lee")
        walk = self.trip(starts_at=EARLY)
        for member in (kim, roy, ann):
            self.join(walk, member)
        # 09:00 two days before the trip's date where each one is
        for just_before, due, so_far in (
                ("2027-04-28T14:59:59Z", "2027-04-28T15:00:00Z", ["roy"]),                # 28 April, Roatan
                ("2027-04-29T02:59:59Z", "2027-04-29T03:00:00Z", ["roy", "kim"]),         # 29 April, Bishkek
                ("2027-04-29T07:59:59Z", "2027-04-29T08:00:00Z", ["roy", "kim", "ann"])):  # 29 April, London
            self.at(just_before)
            self.assertEqual(self.mailed("reminder"), so_far[:-1])
            self.at(due)
            self.assertEqual(self.mailed("reminder"), so_far)

    def test_club_zone_from_config_applies_to_members_without_one(self):
        (self.data / "config.json").write_text(json.dumps({"timezone": BISHKEK}))
        self.open()
        walk = self.trip(starts_at=EARLY)
        self.join(walk, 1)
        self.at("2027-04-29T02:59:59Z")
        self.assertEqual(self.mails("reminder"), [])
        self.at("2027-04-29T03:00:00Z")
        self.assertIn("Saturday 1 May 2027 at 09:00.", self.mails("reminder")[0]["body"])

    def test_export_carries_zones_and_old_exports_load(self):
        self.zoned("Kim", BISHKEK)
        data = self.ok("GET", "/export")
        self.assertEqual([m["timezone"] for m in data["members"]], [None, BISHKEK])
        for number, strip in enumerate((False, True)):
            if strip:
                for member in data["members"]:
                    del member["timezone"]
            folder = self.data.parent / self.data.name / f"fresh{number}"
            folder.mkdir()
            source = folder / "export.json"
            source.write_text(json.dumps(data))
            original, self.data = self.data, folder
            self.set_time("2027-04-01T12:00:00Z")
            self.open(IMPORT_FILE=str(source))
            zones = [m["timezone"] for m in self.ok("GET", "/export")["members"]]
            self.assertEqual(zones, [None, None] if strip else [None, BISHKEK])
            self.data = original


if __name__ == "__main__":
    unittest.main()
