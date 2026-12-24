"""Change 1: members' own time zones."""

import json

from support import ClubTest

TRIP_START = "2027-05-01T03:00:00Z"


class TimeZoneTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee")
        self.bob = self.member("Bob Ray")

    def test_me_shows_own_details_and_default_zone_is_none(self):
        me = self.ok("GET", "/me", who=self.ann)
        self.assertEqual(me, {"id": self.ann, "name": "Ann Lee", "email": "ann@example.org",
                              "phone": "0700", "organiser": False, "timezone": None})

    def test_member_sets_and_clears_own_zone(self):
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.ann)
        self.assertEqual(self.ok("GET", "/me", who=self.ann)["timezone"], "Asia/Bishkek")
        self.assertIsNone(self.ok("GET", "/me", who=self.bob)["timezone"])
        self.ok("PATCH", "/me", {"timezone": None}, who=self.ann)
        self.assertIsNone(self.ok("GET", "/me", who=self.ann)["timezone"])

    def test_bad_zones_are_refused(self):
        for bad in ["Mars/Base", 5, "", True, ["Asia/Bishkek"]]:
            with self.subTest(bad=bad):
                self.assertTrue(self.refused(400, "PATCH", "/me", {"timezone": bad}, who=self.ann))
        self.refused(400, "POST", "/members", {"email": "z@example.org", "name": "Zed", "timezone": "Nope/Zone"})
        self.assertIsNone(self.ok("GET", "/me", who=self.ann)["timezone"])

    def test_zone_can_be_given_when_adding_a_member(self):
        zed = self.ok("POST", "/members", {"email": "zed@example.org", "name": "Zed", "timezone": "Asia/Bishkek"})["id"]
        self._emails[zed] = "zed@example.org"
        self.assertEqual(self.ok("GET", "/me", who=zed)["timezone"], "Asia/Bishkek")

    def test_mail_is_written_in_the_members_zone(self):
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.ann)
        roatan = self.member("Cat Fox")
        self.ok("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, who=roatan)
        walk = self.trip(starts_at=TRIP_START)
        for member in (self.ann, self.bob, roatan):
            self.ok("POST", f"/trips/{walk}/signup", {"member_id": member})
        bodies = {m["to"].split("@")[0]: m for m in self.mails("booked")}
        self.assertIn("Saturday 1 May 2027 at 09:00 (Asia/Bishkek)", bodies["ann"]["body"])
        self.assertIn("Friday 30 April 2027 at 21:00 (America/Tegucigalpa)", bodies["cat"]["body"])
        self.assertIn("Saturday 1 May 2027 at 04:00.", bodies["bob"]["body"])
        self.assertNotIn("(", bodies["bob"]["body"].split("Hello Bob Ray,")[1].split("\n\n")[1])

    def test_mail_to_contacts_uses_their_zone(self):
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=1)
        walk = self.trip(places=3, starts_at=TRIP_START)
        self.join(walk, self.ann, guest="Gus")
        self.join(walk, self.bob, guest="Hal")
        self.at("2027-05-01T00:00:00Z")
        alert = self.mails("alert")[0]
        self.assertIn("(Asia/Bishkek)", alert["body"])
        self.assertIn("Saturday 1 May 2027 at 09:00", alert["body"])

    def test_held_place_end_is_written_in_the_members_zone(self):
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.bob)
        walk = self.trip(places=1, starts_at=TRIP_START)
        self.set_time("2027-04-20T12:00:00Z")
        carl = self.member("Carl Dee")
        self.join(walk, carl)
        self.join(walk, self.ann, guest="Gus")
        self.join(walk, self.bob, guest="Hal")
        self.leave(walk, carl)
        self.assertEqual(self.mailed("claim"), ["ann"])
        self.leave(walk, self.ann)
        claim = self.mails("claim")[-1]
        self.assertEqual(claim["to"], "bob@example.org")
        self.assertIn("until Wednesday 21 April 2027 at 18:00 (Asia/Bishkek)", claim["body"])

    def test_export_carries_zones_and_old_exports_load(self):
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.ann)
        data = self.ok("GET", "/export")
        zones = {m["id"]: m["timezone"] for m in data["members"]}
        self.assertEqual(zones[self.ann], "Asia/Bishkek")
        self.assertIsNone(zones[self.bob])
        old = json.loads(json.dumps(data))
        for member in old["members"]:
            del member["timezone"]
        source = self.data / "old.json"
        source.write_text(json.dumps(old))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertTrue(all(m.timezone is None for m in self.office.record.members.values()))
