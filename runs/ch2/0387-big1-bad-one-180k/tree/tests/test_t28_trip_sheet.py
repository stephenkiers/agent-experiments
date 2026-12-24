"""Ticket 28: the trip sheet the evening before."""

import json
import unittest

from club.settings import StartupProblem
from support import START, ClubTest

DUE = "2027-04-30T17:00:00Z"        # 18:00 London on the day before START (09:00 London on 1 May)


class TripSheetTest(ClubTest):
    config = {"trip_sheet_hour": 18}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=6)
        self.ok("PATCH", f"/trips/{self.walk}", {"meeting_point": "Car park"})
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": [{"name": "Oak", "beds": 3}, {"name": "Elm", "beds": 1}]})
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)
        self.ok("PUT", "/diet", {"diet": "vegan", "allergies": ["Nuts"]}, who=self.bob)

    def test_nothing_before_the_hour_one_mail_at_it_and_never_again(self):
        self.at("2027-04-30T16:59:00Z")
        self.assertEqual(self.mails("trip_sheet"), [])
        self.at(DUE)
        self.assertEqual(self.mailed("trip_sheet"), ["boss"])
        self.at("2027-04-30T23:00:00Z")
        self.at("2027-05-01T07:00:00Z")
        self.assertEqual(len(self.mails("trip_sheet")), 1)

    def test_the_body(self):
        self.at(DUE)
        mail = self.mails("trip_sheet")[0]
        text = self.ok("GET", f"/trips/{self.walk}/sheet")["text"]
        self.assertIn(text, mail["body"])
        self.assertEqual(text.splitlines(), [
            "Peak walk", "Saturday 1 May 2027 at 09:00", "Meeting point: Car park", "", "Going: 3",
            "Ann Lee + Gus: Oak", "Bob Ray: Oak", "Cat Fox: Elm", "",
            "Diets: none 3, vegan 1", "Allergies: nuts"])
        for other in ("bob@example.org", "0700"):
            self.assertNotIn(other, mail["body"])

    def test_no_room_and_no_allergies(self):
        walk = self.trip(places=4, starts_at="2027-06-01T08:00:00Z")
        self.join(walk, self.cat)
        text = self.ok("GET", f"/trips/{walk}/sheet")["text"]
        self.assertTrue(text.endswith("Cat Fox: no room\n\nDiets: none 1\nAllergies: none"), text)

    def test_sign_up_order_is_kept(self):
        walk = self.trip(places=4, starts_at="2027-06-01T08:00:00Z")
        for who in (self.cat, self.ann, self.bob):
            self.join(walk, who)
        lines = self.ok("GET", f"/trips/{walk}/sheet")["text"].splitlines()
        self.assertEqual([l.split(":")[0] for l in lines[5:8]], ["Cat Fox", "Ann Lee", "Bob Ray"])

    def test_every_contact_gets_it(self):
        two = self.member("Dee Hall", organiser=True)
        self.ok("PATCH", f"/trips/{self.walk}", {"contacts": [1, two]})
        self.at(DUE)
        self.assertEqual(sorted(self.mailed("trip_sheet")), ["boss", "dee"])

    def test_not_for_a_cancelled_trip(self):
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.at(DUE)
        self.assertEqual(self.mails("trip_sheet"), [])

    def test_not_for_a_trip_made_after_its_sheet_time(self):
        self.at("2027-04-30T18:00:00Z")
        self.assertEqual(len(self.mails("trip_sheet")), 1)         # the first walk, due at 17:00
        self.trip(starts_at="2027-05-01T08:00:00Z", title="Late")
        self.ok("POST", f"/trips/{self.walk}/copy", {"starts_at": "2027-05-01T10:00:00Z"})
        self.at("2027-04-30T20:00:00Z")
        self.assertEqual(len(self.mails("trip_sheet")), 1)

    def test_not_for_a_trip_moved_after_its_sheet_time_but_a_move_before_it_still_sends(self):
        other = self.trip(starts_at="2027-05-10T08:00:00Z", title="Other")
        third = self.trip(starts_at="2027-05-20T08:00:00Z", title="Third")
        self.at("2027-04-30T18:00:00Z")
        self.ok("PATCH", f"/trips/{other}", {"starts_at": "2027-05-01T12:00:00Z"})      # sheet time has passed
        self.ok("PATCH", f"/trips/{third}", {"starts_at": "2027-05-03T12:00:00Z"})      # sheet time is ahead
        self.at("2027-05-02T17:00:00Z")
        titles = [m["subject"] for m in self.mails("trip_sheet")]
        self.assertEqual(sorted(titles), ["Trip sheet for Peak walk", "Trip sheet for Third"])

    def test_day_and_hour_are_the_clubs_whoever_reads(self):
        nz = self.member("Nell Zed", timezone="Pacific/Auckland", organiser=True)
        self.ok("PATCH", f"/trips/{self.walk}", {"contacts": [nz]})
        self.at("2027-04-30T16:59:00Z")
        self.assertEqual(self.mails("trip_sheet"), [])
        self.at(DUE)
        self.assertEqual(self.mailed("trip_sheet"), ["nell"])

    def test_sheet_view_is_for_organisers(self):
        self.assertEqual(self.call("GET", f"/trips/{self.walk}/sheet", who=self.ann)[0], 403)
        self.assertEqual(self.call("GET", "/trips/999/sheet")[0], 404)

    def test_old_export_without_the_mark_loads(self):
        export = self.ok("GET", "/export")
        trips = export["trips"]
        for trip in (trips.values() if isinstance(trips, dict) else trips):
            self.assertIn("sheet_sent", trip)
            del trip["sheet_sent"]


class SheetOffTest(ClubTest):
    def test_default_sends_nothing(self):
        walk = self.trip()
        self.at("2027-04-30T17:00:00Z")
        self.assertEqual(self.mails("trip_sheet"), [])
        self.assertEqual(self.call("GET", f"/trips/{walk}/sheet")[0], 200)

    def test_bad_values_stop_the_start(self):
        for bad in (24, -1, "18", 18.5, True, [18], "x"):
            with self.subTest(bad=bad):
                (self.data / "config.json").write_text(json.dumps({"trip_sheet_hour": bad}))
                with self.assertRaises(StartupProblem) as caught:
                    self.open()
                self.assertNotIn("\n", str(caught.exception))

    def test_null_and_edges_are_fine(self):
        for good in (None, 0, 23):
            (self.data / "config.json").write_text(json.dumps({"trip_sheet_hour": good}))
            self.open()


if __name__ == "__main__":
    unittest.main()
