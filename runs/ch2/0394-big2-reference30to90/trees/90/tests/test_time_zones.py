"""Members' own time zones: their details, their mail, their reminder day and the export."""

import json
import unittest

from support import ClubTest

BISHKEK = "Asia/Bishkek"
ROATAN = "America/Tegucigalpa"
EARLY_START = "2027-05-01T03:00:00Z"


class TimeZoneTest(ClubTest):
    def zoned(self, name, zone):
        email = name.lower() + "@example.org"
        member_id = self.ok("POST", "/members", {"email": email, "name": name, "timezone": zone})["id"]
        self._emails[member_id] = email
        return member_id

    def body_to(self, kind, name):
        return [m for m in self.mails(kind) if m["to"].startswith(name)][-1]["body"]

    def test_own_details_can_be_read_set_and_cleared(self):
        ann = self.member("Ann Lee")
        self.assertEqual(self.ok("GET", "/me", who=ann), {
            "id": ann, "name": "Ann Lee", "email": "ann@example.org", "phone": "0700",
            "organiser": False, "timezone": None, "known_as": None, "second_email": None,
        "emergency": None, "away": [], "own_copies": True})
        self.assertEqual(self.ok("PATCH", "/me", {"timezone": BISHKEK}, who=ann)["timezone"], BISHKEK)
        for bad in ["Mars/Base", "asia/bishkek", "America", "../etc", "", 6, ["UTC"]]:
            with self.subTest(bad=bad):
                self.refused(400, "PATCH", "/me", {"timezone": bad}, who=ann)
        self.refused(400, "PATCH", "/me", {}, who=ann)
        self.refused(400, "POST", "/members", {"email": "x@example.org", "name": "X", "timezone": "Mars/Base"})
        self.assertEqual(self.ok("GET", "/me", who=ann)["timezone"], BISHKEK)
        self.assertIsNone(self.ok("PATCH", "/me", {"timezone": None}, who=ann)["timezone"])
        self.refused(401, "GET", "/me", who=None)

    def test_mail_is_written_in_each_readers_zone(self):
        ann, bob = self.zoned("Ann", BISHKEK), self.zoned("Bob", ROATAN)
        cat = self.member("Cat Fox")
        walk = self.trip(starts_at=EARLY_START)
        for who in (ann, bob, cat):
            self.join(walk, who)
        self.ok("POST", f"/trips/{walk}/cancel")
        self.assertIn("Saturday 1 May 2027 at 09:00 (Asia/Bishkek)", self.body_to("cancelled", "ann"))
        self.assertIn("Friday 30 April 2027 at 21:00 (America/Tegucigalpa)", self.body_to("cancelled", "bob"))
        self.assertIn("Saturday 1 May 2027 at 04:00, has", self.body_to("cancelled", "cat"))

    def test_held_place_and_contact_alert_use_the_readers_zone(self):
        self.ok("PATCH", "/me", {"timezone": BISHKEK})
        ann, bob = self.member("Ann Lee"), self.zoned("Bob", ROATAN)
        walk = self.trip(places=1)
        self.join(walk, ann)
        self.join(walk, bob, guest="Gus")
        self.leave(walk, ann)
        self.assertIn("held for you until Friday 2 April 2027 at 06:00 (America/Tegucigalpa)",
                      self.body_to("claim", "bob"))
        self.at("2027-05-01T03:00:00Z")
        self.assertIn("Saturday 1 May 2027 at 14:00 (Asia/Bishkek)", self.body_to("alert", "boss"))

    def test_reminder_goes_on_the_day_where_the_member_is(self):
        ann, bob = self.zoned("Ann", BISHKEK), self.zoned("Bob", ROATAN)
        walk = self.trip(starts_at=EARLY_START)  # 1 May in Bishkek, 30 April in Roatan
        self.join(walk, ann)
        self.join(walk, bob)
        self.at("2027-04-28T14:59:00Z")          # Roatan: 08:59 on 28 April
        self.assertEqual(self.mailed("reminder"), [])
        self.at("2027-04-28T15:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["bob"])
        self.at("2027-04-29T03:00:00Z")          # Bishkek: 09:00 on 29 April
        self.assertEqual(self.mailed("reminder"), ["bob", "ann"])

    def reminder_times(self, walk):
        going = self.ok("GET", f"/trips/{walk}")["going"]
        return {line["member_id"]: line["reminder_at"] for line in going}

    def test_organiser_sees_when_each_reminder_is_due(self):
        ann, cat = self.zoned("Ann", BISHKEK), self.member("Cat Fox")
        walk = self.trip(starts_at="2027-05-03T03:00:00Z")
        self.join(walk, ann)
        self.join(walk, cat)
        self.assertEqual(self.reminder_times(walk),
                         {ann: "2027-05-01T03:00:00Z", cat: "2027-05-01T08:00:00Z"})
        self.assertNotIn("reminder_at", self.ok("GET", f"/trips/{walk}", who=ann)["going"][0])

    def test_sent_reminder_keeps_its_time_and_is_not_sent_again(self):
        ann = self.zoned("Ann", BISHKEK)
        walk = self.trip(starts_at="2027-05-03T03:00:00Z")
        self.join(walk, ann)
        self.at("2027-05-01T03:00:00Z")
        self.ok("PATCH", "/me", {"timezone": ROATAN}, who=ann)
        self.open()
        self.at("2027-05-02T00:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["ann"])
        self.assertEqual(self.reminder_times(walk), {ann: "2027-05-01T03:00:00Z"})

    def test_late_joiner_is_reminded_at_once_and_shows_the_time_it_was_due(self):
        walk = self.trip(starts_at="2027-05-03T03:00:00Z")
        self.at("2027-05-02T00:00:00Z")
        ann = self.zoned("Ann", BISHKEK)
        self.join(walk, ann)
        self.assertEqual(self.mailed("reminder"), ["ann"])
        self.assertEqual(self.reminder_times(walk), {ann: "2027-05-01T03:00:00Z"})

    def test_export_keeps_zones_and_an_older_export_loads(self):
        ann = self.zoned("Ann", BISHKEK)
        export = self.ok("GET", "/export")
        source = self.data / "export.json"
        source.write_text(json.dumps(export))
        self.open(DATA_DIR=str(self.data / "new"), IMPORT_FILE=str(source))
        self.assertEqual(self.office.record.member(ann).timezone, BISHKEK)
        for member in export["members"]:
            del member["timezone"]
        source.write_text(json.dumps(export))
        self.open(DATA_DIR=str(self.data / "old"), IMPORT_FILE=str(source))
        self.assertIsNone(self.office.record.member(ann).timezone)


if __name__ == "__main__":
    unittest.main()
