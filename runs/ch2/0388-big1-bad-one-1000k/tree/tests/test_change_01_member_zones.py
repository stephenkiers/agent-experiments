"""Change 1: members' own time zones."""

import json

from support import ClubTest

TRIP_AT = "2027-05-01T03:00:00Z"


class MemberZoneTest(ClubTest):
    def test_default_is_none_and_me_shows_own_details(self):
        ann = self.member("Ann Lee", phone="0711")
        me = self.ok("GET", "/me", who=ann)
        self.assertEqual(me, {"id": ann, "name": "Ann Lee", "email": "ann@example.org", "phone": "0711",
                              "organiser": False, "timezone": None})

    def test_added_with_a_zone_and_changed_by_the_member(self):
        ann = self.ok("POST", "/members", {"email": "ann@example.org", "name": "Ann Lee",
                                           "timezone": "Asia/Bishkek"})["id"]
        self._emails[ann] = "ann@example.org"
        self.assertEqual(self.ok("GET", "/me", who=ann)["timezone"], "Asia/Bishkek")
        self.ok("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, who=ann)
        self.assertEqual(self.ok("GET", "/me", who=ann)["timezone"], "America/Tegucigalpa")
        self.ok("PATCH", "/me", {"timezone": None}, who=ann)
        self.assertIsNone(self.ok("GET", "/me", who=ann)["timezone"])

    def test_bad_zones_are_refused_and_change_nothing(self):
        ann = self.member("Ann Lee")
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=ann)
        for bad in ["Mars/Base", "", 5, True, ["UTC"]]:
            with self.subTest(bad=bad):
                self.refused(400, "PATCH", "/me", {"timezone": bad}, who=ann)
                self.refused(400, "POST", "/members", {"email": "x@example.org", "name": "X", "timezone": bad})
        self.assertEqual(self.ok("GET", "/me", who=ann)["timezone"], "Asia/Bishkek")
        self.assertNotIn("x@example.org", [m.email for m in self.office.record.members.values()])

    def test_me_needs_a_login(self):
        self.refused(401, "GET", "/me", who=None)

    def test_mail_gives_times_in_the_members_zone(self):
        bishkek = self.member("Ann Lee")
        roatan = self.member("Bob Ray")
        plain = self.member("Cat Fox")
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=bishkek)
        self.ok("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, who=roatan)
        walk = self.trip(starts_at=TRIP_AT)
        for member in (bishkek, roatan, plain):
            self.ok("POST", f"/trips/{walk}/signup", {"member_id": member})
        said = {m["to"].split("@")[0]: m["body"] for m in self.mails("booked")}
        self.assertIn("Saturday 1 May 2027 at 09:00 (Asia/Bishkek)", said["ann"])
        self.assertIn("Friday 30 April 2027 at 21:00 (America/Tegucigalpa)", said["bob"])
        self.assertIn("Saturday 1 May 2027 at 04:00.", said["cat"])  # London, as before, no zone named

    def test_end_of_a_held_place_is_in_the_members_zone(self):
        ann, bob, cat, dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=cat)
        walk = self.trip(places=3)
        self.join(walk, ann)
        self.join(walk, bob, guest="Gus")
        self.join(walk, cat, guest="Cy")
        self.join(walk, dan, guest="Di")
        self.leave(walk, ann)
        claim = self.mails("claim")[0]
        self.assertEqual(claim["to"], "cat@example.org")
        self.assertRegex(claim["body"], r"until \w+ \d+ \w+ 2027 at \d\d:\d\d \(Asia/Bishkek\)")

    def test_contacts_with_a_zone_read_their_mail_in_it(self):
        boss = self.office.record.members[1]
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=1)
        ann, bob = self.members("Ann Lee", "Bob Ray")
        walk = self.trip(places=3, starts_at=TRIP_AT)
        self.join(walk, ann, guest="Gus")
        self.join(walk, bob, guest="Bea")
        self.at("2027-05-01T00:00:00Z")
        alert = self.mails("alert")[0]
        self.assertIn("Saturday 1 May 2027 at 09:00 (Asia/Bishkek)", alert["body"])
        self.assertEqual(boss.timezone, "Asia/Bishkek")

    def test_export_carries_zones_and_old_exports_still_load(self):
        ann = self.member("Ann Lee")
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=ann)
        data = self.ok("GET", "/export")
        self.assertEqual({m["id"]: m["timezone"] for m in data["members"]}, {1: None, ann: "Asia/Bishkek"})
        old = dict(data)
        old["members"] = [{k: v for k, v in m.items() if k != "timezone"} for m in data["members"]]
        source = self.data / "old.json"
        source.write_text(json.dumps(old))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertEqual({m["timezone"] for m in self.ok("GET", "/export")["members"]}, {None})

    def test_a_merged_member_keeps_their_zone(self):
        from club.records import ClubRecord, Member
        here = ClubRecord()
        old = ClubRecord(members={4: Member(4, "bob@example.org", "Bob Ray", "", False, True, "Asia/Bishkek")})
        here.merge_import(old)
        self.assertEqual(here.members[1].timezone, "Asia/Bishkek")
