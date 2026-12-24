"""Change 1: members' own time zones."""

import json
import unittest

from support import ClubTest

EARLY = "2027-05-01T03:00:00Z"


class TimeZoneTest(ClubTest):
    def booked_mail(self, member, trip):
        """An organiser signs the member up, so the member gets a `booked` mail."""
        self.ok("POST", f"/trips/{trip}/signup", {"member_id": member})
        return self.mails("booked")[-1]["body"]

    def test_new_members_have_no_zone(self):
        ann = self.member("Ann Lee")
        self.assertIsNone(self.ok("GET", "/me", who=ann)["timezone"])

    def test_add_a_member_with_a_zone(self):
        reply = self.ok("POST", "/members", {"email": "kim@example.org", "name": "Kim Ode",
                                              "timezone": "Asia/Bishkek"})
        self._emails[reply["id"]] = "kim@example.org"
        me = self.ok("GET", "/me", who=reply["id"])
        self.assertEqual(me, {"id": reply["id"], "name": "Kim Ode", "email": "kim@example.org",
                              "phone": "", "organiser": False, "timezone": "Asia/Bishkek"})

    def test_bad_zone_when_adding_is_refused_and_adds_nobody(self):
        for bad in ["Mars/Base", "", 5, ["Asia/Bishkek"], "asia/bishkek"]:
            with self.subTest(bad=bad):
                self.refused(400, "POST", "/members", {"email": "x@example.org", "name": "X Y", "timezone": bad})
        self.assertEqual(len(self.office.record.members), 1)

    def test_member_sets_and_clears_their_own_zone(self):
        ann = self.member("Ann Lee")
        self.ok("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, who=ann)
        self.assertEqual(self.ok("GET", "/me", who=ann)["timezone"], "America/Tegucigalpa")
        self.ok("PATCH", "/me", {"timezone": None}, who=ann)
        self.assertIsNone(self.ok("GET", "/me", who=ann)["timezone"])

    def test_bad_zone_on_me_is_refused_and_keeps_the_old_one(self):
        ann = self.member("Ann Lee")
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=ann)
        for bad in ["Nowhere/Land", 3, "", True]:
            with self.subTest(bad=bad):
                self.assertTrue(self.refused(400, "PATCH", "/me", {"timezone": bad}, who=ann))
        self.assertEqual(self.ok("GET", "/me", who=ann)["timezone"], "Asia/Bishkek")

    def test_me_needs_a_login(self):
        self.refused(401, "GET", "/me", who=None)

    def test_mail_is_written_in_the_members_zone(self):
        ann, bob, cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=ann)
        self.ok("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, who=bob)
        walk = self.trip(starts_at=EARLY)
        self.assertIn("Saturday 1 May 2027 at 09:00 (Asia/Bishkek)", self.booked_mail(ann, walk))
        self.assertIn("Friday 30 April 2027 at 21:00 (America/Tegucigalpa)", self.booked_mail(bob, walk))
        club = self.booked_mail(cat, walk)
        self.assertIn("Saturday 1 May 2027 at 04:00.", club)
        self.assertNotIn("(", club)

    def test_the_end_of_a_held_place_is_in_the_members_zone(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=bob)
        walk = self.trip(places=1)
        self.join(walk, ann)
        self.join(walk, bob, guest="Pat")
        self.leave(walk, ann)   # one place free, only a pair waiting: held for Bob
        body = self.mails("claim")[-1]["body"]
        self.assertIn("(Asia/Bishkek)", body)
        self.assertRegex(body, r"until \w+ \d+ \w+ 2027 at \d\d:\d\d \(Asia/Bishkek\)")

    def test_alert_to_a_contact_with_a_zone(self):
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"})
        walk = self.trip(places=2, starts_at=EARLY)
        ann, bob = self.members("Ann Lee", "Bob Ray")
        self.join(walk, ann)
        self.join(walk, bob, guest="Pat")      # waits: needs two places, one free
        self.at("2027-05-01T00:30:00Z")        # within six hours of the start
        alerts = self.mails("alert")
        self.assertEqual(len(alerts), 1)
        self.assertIn("(Asia/Bishkek)", alerts[0]["body"])
        self.assertIn("Saturday 1 May 2027 at 09:00", alerts[0]["body"])

    def test_export_carries_zones_and_old_exports_still_load(self):
        ann = self.member("Ann Lee")
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=ann)
        data = self.ok("GET", "/export")
        self.assertEqual([m["timezone"] for m in data["members"]], [None, "Asia/Bishkek"])
        for member in data["members"]:
            del member["timezone"]
        data.pop("exported_at")
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertEqual([m["timezone"] for m in self.ok("GET", "/export")["members"]], [None, None])


class LocalDatesTest(unittest.TestCase):
    def test_a_date_is_the_date_where_the_member_is(self):
        from datetime import datetime, timezone
        from club import dates
        from club.records import Member
        from club.settings import read_club_settings
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            settings = read_club_settings(Path(folder))
        moment = datetime(2027, 5, 1, 23, 30, tzinfo=timezone.utc)
        london = Member(1, "a@x", "A", "", False)
        bishkek = Member(2, "b@x", "B", "", False, True, "Asia/Bishkek")
        self.assertEqual(str(dates.local_date(moment, london, settings)), "2027-05-02")   # BST
        self.assertEqual(str(dates.local_date(moment, bishkek, settings)), "2027-05-02")
        roatan = Member(3, "c@x", "C", "", False, True, "America/Tegucigalpa")
        self.assertEqual(str(dates.local_date(moment, roatan, settings)), "2027-05-01")
        end = dates.end_of_day(dates.local_date(moment, roatan, settings), roatan, settings)
        self.assertEqual(end.astimezone(timezone.utc).isoformat(), "2027-05-02T06:00:00+00:00")


if __name__ == "__main__":
    unittest.main()
