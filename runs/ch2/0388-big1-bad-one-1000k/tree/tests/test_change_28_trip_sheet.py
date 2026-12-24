"""Change 28: the trip sheet the evening before."""

import json

from club.settings import StartupProblem
from support import BOSS, ClubTest

DUE = "2027-04-30T17:00:00Z"        # 18:00 London on the Friday before Saturday 1 May


class TripSheetTest(ClubTest):
    config = {"trip_sheet_hour": 18}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(title="Ridge")
        self.url = f"/trips/{self.walk}"
        self.ok("PATCH", self.url, {"meeting_point": "Church car park"})
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Oak", "beds": 2}]})
        self.ok("PUT", "/diet", {"diet": "vegan", "allergies": ["peanut"]}, who=self.ann)
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)

    def test_sent_once_to_the_contacts_at_the_hour_the_day_before(self):
        self.at("2027-04-30T16:59:59Z")
        self.assertEqual(self.mails("trip_sheet"), [])
        self.at(DUE)
        self.at("2027-04-30T20:00:00Z")
        [mail] = self.mails("trip_sheet")
        self.assertEqual(mail["to"], BOSS)
        self.assertIn("Ridge", mail["subject"])
        self.at("2027-05-01T06:00:00Z")
        self.assertEqual(len(self.mails("trip_sheet")), 1)

    def test_the_body(self):
        self.ok("PUT", "/diet", {"allergies": ["soy"]}, who=self.bob)
        self.at(DUE)
        body = self.mails("trip_sheet")[0]["body"]
        lines = body.split("\n")
        self.assertEqual(lines[0], "Ridge")
        self.assertIn("Saturday 1 May 2027 at 09:00", body)
        self.assertIn("Meeting point: Church car park", body)
        going = [line for line in lines if line.startswith(("Ann", "Bob", "Cat"))]
        self.assertEqual(going, ["Ann Lee + Gus: Oak", "Bob Ray: no room", "Cat Fox: no room"])
        self.assertIn("Diets: none 3, vegan 1", lines)
        self.assertIn("Allergies: peanut, soy", lines)

    def test_no_allergies_says_none(self):
        self.ok("PUT", "/diet", {"allergies": []}, who=self.ann)
        self.assertIn("Allergies: none", self.ok("GET", f"{self.url}/sheet")["text"].split("\n"))

    def test_the_sheet_on_request_is_the_body_of_the_mail(self):
        self.refused(403, "GET", f"{self.url}/sheet", who=self.ann)
        self.refused(404, "GET", "/trips/99/sheet")
        before = self.ok("GET", f"{self.url}/sheet")["text"]
        self.assertEqual(self.mails("trip_sheet"), [])
        self.at(DUE)
        self.assertEqual(self.mails("trip_sheet")[0]["body"], before)
        self.leave(self.walk, self.cat)
        self.assertNotIn("Cat Fox", self.ok("GET", f"{self.url}/sheet")["text"])

    def test_the_time_is_club_time_whoever_reads_it(self):
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=1)
        text = self.ok("GET", f"{self.url}/sheet")["text"]
        self.assertIn("Saturday 1 May 2027 at 09:00", text)
        self.assertNotIn("Bishkek", text)

    def test_the_day_is_the_clubs_day(self):
        walk = self.trip(starts_at="2027-05-01T23:30:00Z")          # 00:30 London on 2 May: its sheet is on the 1st
        self.at(DUE)
        self.assertEqual(len(self.mails("trip_sheet")), 1)
        self.at("2027-05-01T17:00:00Z")
        self.assertEqual(len(self.mails("trip_sheet")), 2)

    def test_not_for_a_cancelled_trip(self):
        self.ok("POST", f"{self.url}/cancel")
        self.at("2027-04-30T20:00:00Z")
        self.assertEqual(self.mails("trip_sheet"), [])

    def test_not_for_a_trip_made_after_its_sheet_time(self):
        self.set_time("2027-04-30T20:00:00Z")
        late = self.trip(title="Late")
        self.at("2027-05-01T06:00:00Z")
        self.assertEqual([m["subject"] for m in self.mails("trip_sheet")], ["Sheet for Ridge"])   # not for Late
        self.assertIn(late, [t["id"] for t in self.ok("GET", "/trips")["trips"]])

    def test_not_for_a_trip_moved_after_its_sheet_time(self):
        other = self.trip(title="Moved", starts_at="2027-05-20T08:00:00Z")
        self.at("2027-04-30T20:00:00Z")
        self.ok("PATCH", f"/trips/{other}", {"starts_at": "2027-05-01T08:00:00Z"})     # sheet time already gone
        self.at("2027-05-01T06:00:00Z")
        self.assertNotIn("Sheet for Moved", [m["subject"] for m in self.mails("trip_sheet")])
        later = self.trip(title="Later", starts_at="2027-05-20T08:00:00Z")
        self.ok("PATCH", f"/trips/{later}", {"starts_at": "2027-05-04T08:00:00Z"})     # still to come
        self.at("2027-05-03T17:00:00Z")
        self.assertIn("Sheet for Later", [m["subject"] for m in self.mails("trip_sheet")])

    def test_a_started_trip_gets_none(self):
        self.at("2027-05-01T09:00:00Z")
        self.assertEqual(self.mails("trip_sheet"), [])

    def test_contacts_who_are_no_longer_organisers_are_skipped(self):
        zed = self.member("Zed Poe", organiser=True)
        self.ok("PATCH", self.url, {"contacts": [1, zed]})
        self.ok("DELETE", f"/members/{zed}")
        self.at(DUE)
        self.assertEqual([m["to"] for m in self.mails("trip_sheet")], [BOSS])

    def test_the_flag_survives_a_restart_and_exports(self):
        self.at(DUE)
        self.open()
        self.at("2027-04-30T20:00:00Z")
        self.assertEqual(len(self.mails("trip_sheet")), 1)
        data = self.ok("GET", "/export")
        self.assertTrue(data["trips"][0]["sheet_sent"])


class TripSheetOffTest(ClubTest):
    def test_default_sends_nothing(self):
        self.member("Ann Lee")
        walk = self.trip()
        self.at("2027-04-30T20:00:00Z")
        self.assertEqual(self.mails("trip_sheet"), [])
        self.assertTrue(self.ok("GET", f"/trips/{walk}/sheet")["text"])        # but organisers can ask

    def test_settings(self):
        for bad in [24, -1, "9", 9.5, True, [], {}]:
            with self.subTest(bad=bad):
                (self.data / "config.json").write_text(json.dumps({"trip_sheet_hour": bad}))
                with self.assertRaises(StartupProblem) as caught:
                    self.open()
                self.assertEqual(len(str(caught.exception).splitlines()), 1)
        for good in [0, 23, None]:
            (self.data / "config.json").write_text(json.dumps({"trip_sheet_hour": good}))
            self.open()
            self.assertEqual(self.office.settings.trip_sheet_hour, good)
