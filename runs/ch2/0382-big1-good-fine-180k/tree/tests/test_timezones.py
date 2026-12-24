"""Members' own time zones: the /me calls, mail wording, reminder days and the export."""

import json
import unittest

from support import BOSS, ClubTest

EARLY = "2027-05-01T03:00:00Z"


class MeTest(ClubTest):
    def test_default_is_none_and_get_me_shows_own_details(self):
        ann = self.member("Ann Lee", phone="0711")
        me = self.ok("GET", "/me", who=ann)
        self.assertEqual(me, {"id": ann, "name": "Ann Lee", "email": "ann@example.org", "phone": "0711",
                              "organiser": False, "timezone": None})

    def test_post_members_accepts_timezone(self):
        member_id = self.ok("POST", "/members", {"email": "kim@example.org", "name": "Kim", "organiser": False,
                                                 "timezone": "Asia/Bishkek"})["id"]
        self._emails[member_id] = "kim@example.org"
        self.assertEqual(self.ok("GET", "/me", who=member_id)["timezone"], "Asia/Bishkek")

    def test_post_members_refuses_bad_timezone(self):
        for bad in ("Mars/Base", 5, "", ["Asia/Bishkek"], "../etc"):
            self.refused(400, "POST", "/members", {"email": "x@example.org", "name": "X", "timezone": bad})
        self.assertEqual(len(self.ok("GET", "/export")["members"]), 1)

    def test_patch_me_sets_and_clears(self):
        ann = self.member("Ann Lee")
        self.assertEqual(self.ok("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, who=ann)["timezone"],
                         "America/Tegucigalpa")
        self.assertEqual(self.ok("GET", "/me", who=ann)["timezone"], "America/Tegucigalpa")
        self.assertIsNone(self.ok("PATCH", "/me", {"timezone": None}, who=ann)["timezone"])
        self.assertIsNone(self.ok("GET", "/me", who=ann)["timezone"])

    def test_patch_me_refuses_bad_values_and_changes_nothing(self):
        ann = self.member("Ann Lee")
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=ann)
        for bad in ("Nowhere/Land", 12, True, {}, ""):
            message = self.refused(400, "PATCH", "/me", {"timezone": bad}, who=ann)
            self.assertTrue(message)
        self.refused(400, "PATCH", "/me", {}, who=ann)
        self.assertEqual(self.ok("GET", "/me", who=ann)["timezone"], "Asia/Bishkek")

    def test_me_needs_login(self):
        self.refused(401, "GET", "/me", who=None)

    def test_patch_me_changes_only_the_caller(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=ann)
        self.assertIsNone(self.ok("GET", "/me", who=bob)["timezone"])


class MailTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Poe")
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.ann)
        self.ok("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, who=self.bob)

    def test_trip_time_is_in_each_members_zone(self):
        walk = self.trip(starts_at=EARLY)
        for member in (self.ann, self.bob, self.cat):
            self.ok("POST", f"/trips/{walk}/signup", {"member_id": member})
        by_name = {m["to"].split("@")[0]: m for m in self.mails("booked")}
        self.assertIn("Saturday 1 May 2027 at 09:00 (Asia/Bishkek)", by_name["ann"]["body"])
        self.assertIn("Friday 30 April 2027 at 21:00 (America/Tegucigalpa)", by_name["bob"]["body"])
        self.assertIn("Saturday 1 May 2027 at 04:00.", by_name["cat"]["body"])
        self.assertNotIn("04:00 (", by_name["cat"]["body"])

    def test_subject_is_in_members_zone_too(self):
        walk = self.trip(starts_at="2027-05-01T08:00:00Z")
        self.at("2027-04-29T15:00:00Z")
        subjects = {m["to"].split("@")[0]: m["subject"] for m in self.mails("reminder")}
        self.assertEqual(subjects, {})  # nobody is going yet
        self.join(walk, self.ann)
        self.assertEqual(self.mails("reminder")[0]["subject"],
                         "Reminder: Peak walk on Saturday 1 May 2027 at 14:00 (Asia/Bishkek)")

    def test_end_of_held_place_is_in_members_zone(self):
        walk = self.trip(places=1, starts_at="2027-05-20T08:00:00Z")
        first = self.member("Dan Fox")
        self.join(walk, first)
        self.join(walk, self.ann, guest="Gus")
        self.leave(walk, first)
        mail = self.mails("claim")[0]
        self.assertEqual(self.mailed("claim"), ["ann"])
        self.assertRegex(mail["body"], r"until \w+ \d+ \w+ 2027 at \d\d:\d\d \(Asia/Bishkek\)")
        self.assertIn("Thursday 20 May 2027 at 14:00 (Asia/Bishkek)", mail["body"])

    def test_contacts_get_their_own_zone(self):
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=1)
        walk = self.ok("POST", "/trips", {"title": "Peak walk", "starts_at": "2027-05-01T08:00:00Z",
                                          "places": 1})["id"]
        self.join(walk, self.cat)
        self.join(walk, self.bob, guest="Bo")
        self.leave(walk, self.cat)
        self.at("2027-05-01T02:30:00Z")
        alerts = self.mails("alert")
        self.assertEqual(len(alerts), 1)
        self.assertIn("Saturday 1 May 2027 at 14:00 (Asia/Bishkek)", alerts[0]["body"])

    def test_removed_zone_reverts_to_club_wording(self):
        self.ok("PATCH", "/me", {"timezone": None}, who=self.ann)
        walk = self.trip(starts_at=EARLY)
        self.ok("POST", f"/trips/{walk}/signup", {"member_id": self.ann})
        self.assertIn("Saturday 1 May 2027 at 04:00.", self.mails("booked")[0]["body"])


class DatesTest(ClubTest):
    """A reminder is `reminder_days` before the trip's date on the member's own calendar, at 09:00 there."""

    def test_reminder_day_follows_the_members_calendar(self):
        ann, bob, cat = self.members("Ann Lee", "Bob Ray", "Cat Poe")
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=ann)
        self.ok("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, who=bob)
        walk = self.trip(starts_at=EARLY)
        for member in (ann, bob, cat):
            self.join(walk, member)
        # Roatan: the trip is on 30 April, so 28 April 09:00 there = 15:00Z
        self.at("2027-04-28T14:59:59Z")
        self.assertEqual(self.mailed("reminder"), [])
        self.at("2027-04-28T15:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["bob"])
        # Bishkek: 1 May, so 29 April 09:00 there = 03:00Z
        self.at("2027-04-29T02:59:59Z")
        self.assertEqual(self.mailed("reminder"), ["bob"])
        self.at("2027-04-29T03:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["bob", "ann"])
        # London: 29 April 09:00 BST = 08:00Z
        self.at("2027-04-29T08:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["bob", "ann", "cat"])
        self.at("2027-05-01T00:00:00Z")
        self.assertEqual(len(self.mails("reminder")), 3)


class ExportTest(ClubTest):
    def test_export_carries_zone_and_round_trips(self):
        ann = self.member("Ann Lee")
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=ann)
        export = self.ok("GET", "/export")
        zones = {m["email"]: m["timezone"] for m in export["members"]}
        self.assertEqual(zones, {BOSS: None, "ann@example.org": "Asia/Bishkek"})
        self.open()
        self.assertEqual(self.ok("GET", "/me", who=ann)["timezone"], "Asia/Bishkek")

    def test_old_export_loads_without_zones(self):
        old = {"members": [{"id": 1, "email": BOSS, "name": "Boss", "phone": "", "organiser": True,
                            "active": True},
                           {"id": 2, "email": "ann@example.org", "name": "Ann Lee", "phone": "",
                            "organiser": False}],
               "trips": []}
        path = self.data / "old.json"
        path.write_text(json.dumps(old))
        for name in ("state.json",):
            (self.data / name).unlink(missing_ok=True)
        self.open(IMPORT_FILE=str(path))
        self._emails[2] = "ann@example.org"
        self.assertIsNone(self.ok("GET", "/me", who=2)["timezone"])
        self.assertEqual([m["timezone"] for m in self.ok("GET", "/export")["members"]], [None, None])


if __name__ == "__main__":
    unittest.main()


class ReminderAtTest(ClubTest):
    def test_going_lines_show_when_each_reminder_is_due(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=ann)
        walk = self.trip(starts_at="2027-05-03T03:00:00Z")
        self.join(walk, ann)
        self.join(walk, bob)
        going = {line["member_id"]: line for line in self.ok("GET", f"/trips/{walk}")["going"]}
        self.assertEqual(going[bob]["reminder_at"], "2027-05-01T08:00:00Z")
        # Bishkek is UTC+6: trip on 3 May 09:00 there, so 1 May 09:00 there = 03:00Z
        self.assertEqual(going[ann]["reminder_at"], "2027-05-01T03:00:00Z")

    def test_changing_zone_later_does_not_remind_twice(self):
        ann = self.member("Ann Lee")
        walk = self.trip(starts_at=EARLY)
        self.join(walk, ann)
        self.at("2027-04-29T08:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["ann"])
        self.ok("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, who=ann)
        self.at("2027-04-30T00:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["ann"])

    def test_members_do_not_see_reminder_at(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        walk = self.trip(starts_at=EARLY)
        self.join(walk, ann)
        self.join(walk, bob)
        for line in self.ok("GET", f"/trips/{walk}", who=ann)["going"]:
            self.assertNotIn("reminder_at", line)
