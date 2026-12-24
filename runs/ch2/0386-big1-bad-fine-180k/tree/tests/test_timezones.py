"""Members' own time zones: the field, the mail, dates on the member's calendar, export and import."""

import json
import unittest
from datetime import date, datetime, timezone

from club.records import ClubRecord, Member, end_of_date, date_for
from club.settings import ClubSettings
from support import BOSS, ClubTest

ALERT = "2027-05-01T03:00:00Z"  # the trip starts at this time in the examples below
BISHKEK = "Asia/Bishkek"
ROATAN = "America/Tegucigalpa"


class MemberZoneFieldTest(ClubTest):
    def test_default_is_none(self):
        ann = self.member("Ann Lee")
        me = self.ok("GET", "/me", who=ann)
        self.assertEqual(me, {"id": ann, "name": "Ann Lee", "email": "ann@example.org", "phone": "0700",
                              "organiser": False, "timezone": None})

    def test_post_members_accepts_a_zone(self):
        got = self.ok("POST", "/members", {"email": "kim@example.org", "name": "Kim", "organiser": False,
                                           "timezone": BISHKEK})
        self._emails[got["id"]] = "kim@example.org"
        self.assertEqual(self.ok("GET", "/me", who=got["id"])["timezone"], BISHKEK)

    def test_post_members_refuses_a_bad_zone(self):
        for bad in ("Mars/Olympus", 5, "", ["Europe/London"], True):
            message = self.refused(400, "POST", "/members", {"email": "x@example.org", "name": "X",
                                                              "organiser": False, "timezone": bad})
            self.assertTrue(message)
        self.assertEqual(len(self.ok("GET", "/export")["members"]), 1)

    def test_patch_me_sets_and_clears(self):
        ann = self.member("Ann Lee")
        got = self.ok("PATCH", "/me", {"timezone": ROATAN}, who=ann)
        self.assertEqual(got["timezone"], ROATAN)
        self.assertEqual(self.ok("GET", "/me", who=ann)["timezone"], ROATAN)
        self.ok("PATCH", "/me", {"timezone": None}, who=ann)
        self.assertIsNone(self.ok("GET", "/me", who=ann)["timezone"])

    def test_patch_me_refuses_bad_values_and_changes_nothing(self):
        ann = self.member("Ann Lee")
        self.ok("PATCH", "/me", {"timezone": BISHKEK}, who=ann)
        for bad in ("Nowhere/Land", 3, {"a": 1}, "../etc/passwd", "europe/london"):
            self.refused(400, "PATCH", "/me", {"timezone": bad}, who=ann)
        self.refused(400, "PATCH", "/me", {}, who=ann)
        self.assertEqual(self.ok("GET", "/me", who=ann)["timezone"], BISHKEK)

    def test_me_needs_a_login(self):
        self.refused(401, "GET", "/me", who=None)
        self.refused(401, "PATCH", "/me", {"timezone": None}, who=None)

    def test_patch_me_only_touches_the_caller(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        self.ok("PATCH", "/me", {"timezone": BISHKEK}, who=ann)
        self.assertIsNone(self.ok("GET", "/me", who=bob)["timezone"])


class MailZoneTest(ClubTest):
    def test_trip_time_in_each_members_zone(self):
        ann, bob, cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.ok("PATCH", "/me", {"timezone": BISHKEK}, who=ann)
        self.ok("PATCH", "/me", {"timezone": ROATAN}, who=bob)
        walk = self.trip(starts_at=ALERT)
        for who in (ann, bob, cat):
            self.join(walk, who)
        self.at("2027-04-30T12:00:00Z")
        by = {m["to"].split("@")[0]: m for m in self.mails("reminder")}
        self.assertIn("on Saturday 1 May 2027 at 09:00 (Asia/Bishkek)", by["ann"]["subject"])
        self.assertIn("Saturday 1 May 2027 at 09:00 (Asia/Bishkek).", by["ann"]["body"])
        self.assertIn("Friday 30 April 2027 at 21:00 (America/Tegucigalpa)", by["bob"]["body"])
        self.assertIn("on Saturday 1 May 2027 at 04:00", by["cat"]["subject"])
        self.assertNotIn("(", by["cat"]["subject"])
        self.assertNotIn("(", by["cat"]["body"])

    def test_changed_trip_mail_and_digest(self):
        ann = self.member("Ann Lee")
        self.ok("PATCH", "/me", {"timezone": BISHKEK}, who=ann)
        walk = self.trip(starts_at=ALERT)
        self.join(walk, ann)
        self.ok("PATCH", f"/trips/{walk}", {"starts_at": "2027-05-01T04:00:00Z"})
        mail = self.mails("changed")[0]
        self.assertIn("Saturday 1 May 2027 at 10:00 (Asia/Bishkek)", mail["body"])

    def test_held_place_end_is_in_the_members_zone(self):
        ann, bob, cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.ok("PATCH", "/me", {"timezone": BISHKEK}, who=bob)
        walk = self.trip(places=1)
        self.join(walk, ann)
        self.join(walk, bob, guest="Gus")
        self.join(walk, cat, guest="Cy")
        self.leave(walk, ann)
        claim = self.mails("claim")[0]
        self.assertEqual(claim["to"], "bob@example.org")
        self.assertRegex(claim["body"], r"until \w+ \d+ \w+ 2027 at \d\d:\d\d \(Asia/Bishkek\)")

    def test_contacts_get_the_alert_in_their_own_zone(self):
        ann, bob, cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.ok("PATCH", "/me", {"timezone": BISHKEK}, who=1)
        walk = self.trip(places=1, starts_at=ALERT)
        self.ok("PATCH", f"/trips/{walk}", {"contacts": [1]})
        for who in (ann, bob, cat):
            self.join(walk, who)
        self.at("2027-04-30T09:00:00Z")
        self.leave(walk, ann)
        self.at("2027-05-01T02:00:00Z")
        alerts = [m for m in self.mails("alert") if m["to"] == BOSS]
        self.assertTrue(alerts)
        text = alerts[0]["subject"] + alerts[0]["body"]
        self.assertIn("Saturday 1 May 2027 at 09:00 (Asia/Bishkek)", text)


class ReminderDayTest(ClubTest):
    """The reminder goes at 09:00 two days before, on the calendar where the member is."""

    def test_each_member_is_reminded_on_their_own_dates(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        self.ok("PATCH", "/me", {"timezone": "Pacific/Kiritimati"}, who=ann)  # UTC+14
        walk = self.trip(starts_at="2027-05-01T08:00:00Z")
        self.join(walk, ann)
        self.join(walk, bob)
        # Kiritimati: trip is 2027-05-01 22:00, reminder 2027-04-29 09:00 local = 04-28 19:00Z
        self.at("2027-04-28T18:59:00Z")
        self.assertEqual(self.mailed("reminder"), [])
        self.at("2027-04-28T19:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["ann"])
        # London: 2027-04-29 09:00 BST = 08:00Z
        self.at("2027-04-29T07:59:00Z")
        self.assertEqual(self.mailed("reminder"), ["ann"])
        self.at("2027-04-29T08:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["ann", "bob"])
        self.at("2027-04-30T08:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["ann", "bob"])

    def test_the_date_changes_for_a_member_west_of_the_club(self):
        ann = self.member("Ann Lee")
        self.ok("PATCH", "/me", {"timezone": "Pacific/Pago_Pago"}, who=ann)  # UTC-11
        walk = self.trip(starts_at="2027-05-01T08:00:00Z")  # 2027-04-30 21:00 there
        self.join(walk, ann)
        # reminder 2027-04-28 09:00 local = 20:00Z
        self.at("2027-04-28T19:59:00Z")
        self.assertEqual(self.mailed("reminder"), [])
        self.at("2027-04-28T20:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["ann"])


class DateHelperTest(unittest.TestCase):
    def setUp(self):
        from zoneinfo import ZoneInfo
        self.club = ZoneInfo("Europe/London")
        self.kim = Member(1, "k@example.org", "Kim", "", False, True, "Asia/Bishkek")
        self.sam = Member(2, "s@example.org", "Sam", "", False)

    def test_date_is_where_the_member_is(self):
        moment = datetime(2027, 5, 1, 20, 30, tzinfo=timezone.utc)
        self.assertEqual(date_for(moment, self.kim, self.club), date(2027, 5, 2))
        self.assertEqual(date_for(moment, self.sam, self.club), date(2027, 5, 1))

    def test_a_date_deadline_lasts_to_midnight_at_the_end_of_it(self):
        day = date(2027, 5, 1)
        self.assertEqual(end_of_date(day, self.kim, self.club), datetime(2027, 5, 1, 18, 0, tzinfo=timezone.utc))
        self.assertEqual(end_of_date(day, self.sam, self.club), datetime(2027, 5, 1, 23, 0, tzinfo=timezone.utc))


class ExportImportZoneTest(ClubTest):
    def import_into_fresh_folder(self, text):
        source = self.data / "export.json"
        source.write_text(text)
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))

    def test_export_carries_zones_and_round_trips(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        self.ok("PATCH", "/me", {"timezone": BISHKEK}, who=ann)
        data = self.ok("GET", "/export")
        zones = {m["email"]: m["timezone"] for m in data["members"]}
        self.assertEqual(zones["ann@example.org"], BISHKEK)
        self.assertIsNone(zones["bob@example.org"])
        data.pop("exported_at")
        self.import_into_fresh_folder(json.dumps(data))
        self.assertEqual(self.ok("GET", "/me", who="ann@example.org")["timezone"], BISHKEK)

    def test_an_export_from_before_still_loads(self):
        old = {"members": [{"id": 1, "email": BOSS, "name": "Boss", "phone": "", "organiser": True,
                            "active": True},
                           {"id": 2, "email": "ann@example.org", "name": "Ann", "phone": "1",
                            "organiser": False, "active": True}],
               "trips": []}
        self.import_into_fresh_folder(json.dumps(old))
        self.assertIsNone(self.ok("GET", "/me", who="ann@example.org")["timezone"])

    def test_merging_an_import_keeps_the_zone(self):
        other = ClubRecord.from_dict({"members": [{"id": 5, "email": "z@example.org", "name": "Zed",
                                                   "organiser": False, "timezone": ROATAN}]})
        mine = ClubRecord.from_dict({"members": []})
        mine.merge_import(other)
        self.assertEqual(next(iter(mine.members.values())).timezone, ROATAN)


if __name__ == "__main__":
    unittest.main()
