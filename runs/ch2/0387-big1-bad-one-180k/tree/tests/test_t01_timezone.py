"""Members' own time zones: /me, mail times, and the export."""

import json
import unittest

from support import ClubTest

TRIP_START = "2027-05-01T03:00:00Z"


class TimeZoneTest(ClubTest):
    def test_member_can_be_given_a_zone_and_sees_it_on_me(self):
        ann = self.member("Ann Lee", timezone="Asia/Bishkek")
        bob = self.member("Bob Ray")
        me = self.ok("GET", "/me", who=ann)
        self.assertEqual(me, {"id": ann, "name": "Ann Lee", "email": "ann@example.org", "phone": "0700",
                              "organiser": False, "timezone": "Asia/Bishkek"})
        self.assertIsNone(self.ok("GET", "/me", who=bob)["timezone"])

    def test_patch_me_sets_and_clears_and_refuses_bad_values(self):
        ann = self.member("Ann Lee")
        self.ok("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, who=ann)
        self.assertEqual(self.ok("GET", "/me", who=ann)["timezone"], "America/Tegucigalpa")
        for bad in ["Mars/Base", "", 5, ["Asia/Bishkek"], True]:
            with self.subTest(bad=bad):
                self.assertTrue(self.refused(400, "PATCH", "/me", {"timezone": bad}, who=ann))
        self.assertEqual(self.ok("GET", "/me", who=ann)["timezone"], "America/Tegucigalpa")
        self.ok("PATCH", "/me", {"timezone": None}, who=ann)
        self.assertIsNone(self.ok("GET", "/me", who=ann)["timezone"])
        self.refused(400, "POST", "/members", {"email": "x@example.org", "name": "X", "organiser": False,
                                               "timezone": "Nowhere/Land"})

    def test_mail_times_are_in_the_members_zone(self):
        ann = self.member("Ann Lee", timezone="Asia/Bishkek")
        bob = self.member("Bob Ray", timezone="America/Tegucigalpa")
        cat = self.member("Cat Fox")
        walk = self.trip(places=1, starts_at=TRIP_START)
        for who in (ann, bob, cat):
            self.ok("POST", f"/trips/{walk}/signup", {"member_id": who})
        self.ok("PATCH", f"/trips/{walk}", {"starts_at": "2027-05-01T04:00:00Z"})
        said = {m["to"].split("@")[0]: m["subject"] + m["body"] for m in self.mails("changed")}
        self.assertIn("Saturday 1 May 2027 at 10:00 (Asia/Bishkek)", said["ann"])
        self.assertIn("Friday 30 April 2027 at 22:00 (America/Tegucigalpa)", said["bob"])
        self.assertIn("Saturday 1 May 2027 at 05:00.", said["cat"])
        self.assertNotIn("(", said["cat"].split("on ")[1])

    def test_example_from_the_ticket(self):
        ann = self.member("Ann Lee", timezone="Asia/Bishkek")
        bob = self.member("Bob Ray", timezone="America/Tegucigalpa")
        walk = self.trip(places=1, starts_at=TRIP_START)
        self.join(walk, ann)
        self.join(walk, bob)
        self.ok("POST", f"/trips/{walk}/cancel")
        said = {m["to"].split("@")[0]: m["body"] for m in self.mails("cancelled")}
        self.assertIn("Saturday 1 May 2027 at 09:00 (Asia/Bishkek)", said["ann"])
        self.assertIn("Friday 30 April 2027 at 21:00 (America/Tegucigalpa)", said["bob"])

    def pair_is_held_a_place(self, starts_at):
        ann, bob, dee = self.members("Ann Lee", "Bob Ray", "Dee Fox")
        self.ok("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, who=bob)
        walk = self.trip(places=2, starts_at=starts_at)
        self.join(walk, ann)
        self.join(walk, dee)
        self.join(walk, bob, guest="Gus")
        self.leave(walk, dee)          # one place free, and only a pair waiting: held for the pair
        return walk

    def test_the_end_of_a_held_place_is_in_the_members_zone(self):
        self.pair_is_held_a_place("2027-06-01T08:00:00Z")
        held = self.mails("claim")
        self.assertEqual(len(held), 1)
        # the clock is at 2027-04-01T12:00Z and the place is held for 24 hours: 06:00 in UTC-6
        self.assertIn("2027 at 06:00 (America/Tegucigalpa)", held[0]["body"])

    def test_empty_place_alert_reads_in_each_contacts_zone(self):
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"})
        self.pair_is_held_a_place(TRIP_START)
        self.at("2027-05-01T00:00:00Z")
        alerts = self.mails("alert")
        self.assertEqual(len(alerts), 1)
        self.assertIn("Saturday 1 May 2027 at 09:00 (Asia/Bishkek)", alerts[0]["body"])

    def test_export_carries_zones_and_an_old_export_still_loads(self):
        ann = self.member("Ann Lee", timezone="Asia/Bishkek")
        export = self.ok("GET", "/export")
        zones = {m["id"]: m["timezone"] for m in export["members"]}
        self.assertEqual(zones[ann], "Asia/Bishkek")
        self.assertIsNone(zones[1])
        for member in export["members"]:
            del member["timezone"]
        path = self.data / "old.json"
        path.write_text(json.dumps(export))
        from tempfile import TemporaryDirectory
        from club.startup import open_club
        from support import HOME
        with TemporaryDirectory() as folder:
            office, _ = open_club({"DATA_DIR": folder, "IMPORT_FILE": str(path)}, HOME)
            self.assertTrue(all(m.timezone is None for m in office.record.members.values()))
            self.assertEqual(len(office.record.members), 2)


if __name__ == "__main__":
    unittest.main()
