"""A trip with a time zone of its own."""

import json
import unittest

from support import NOW, ClubTest

TRIP = "2027-05-03T03:00:00Z"
READ = "Monday 3 May 2027 at 09:00 (Asia/Bishkek)"


class TripZoneTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.cat = self.members("Ann Lee", "Cat Fox")
        self.ok("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, who=self.cat)
        self.walk = self.ok("POST", "/trips", {"title": "Kyrgyz", "starts_at": TRIP, "places": 5,
                                               "timezone": "Asia/Bishkek"})["id"]
        self.plain = self.trip(starts_at=TRIP, title="Plain")
        self.url = f"/trips/{self.walk}"

    def listed(self, trip, who=1):
        return next(t for t in self.ok("GET", "/trips", who=who)["trips"] if t["id"] == trip)

    def test_values_and_checks(self):
        for view in (self.ok("GET", self.url), self.listed(self.walk)):
            self.assertEqual((view["timezone"], view["local_start"], view["starts_at"]),
                             ("Asia/Bishkek", "2027-05-03 09:00", TRIP))
        plain = self.ok("GET", f"/trips/{self.plain}", who=self.cat)
        self.assertEqual((plain["timezone"], plain["local_start"]), (None, "2027-05-02 21:00"))
        self.assertEqual(self.listed(self.plain)["local_start"], "2027-05-03 04:00")
        for bad in ("Nowhere/Land", "", 5, ["x"], True):
            self.refused(400, "PATCH", self.url, {"timezone": bad})
            self.refused(400, "POST", "/trips", {"title": "T", "starts_at": TRIP, "places": 2, "timezone": bad})
        self.ok("PATCH", self.url, {"timezone": None})
        self.assertIsNone(self.ok("GET", self.url)["timezone"])
        self.ok("PATCH", self.url, {"timezone": "Asia/Bishkek"})
        self.assertEqual(self.mails(), [])

    def test_reminder_follows_the_trips_date(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.cat)
        going = {p["member_id"]: p["reminder_at"] for p in self.ok("GET", self.url)["going"]}
        self.assertEqual(going, {self.ann: "2027-05-01T08:00:00Z", self.cat: "2027-05-01T15:00:00Z"})
        self.at("2027-05-01T14:59:00Z")
        self.assertEqual(self.mailed("reminder"), ["ann"])
        self.at("2027-05-01T15:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["ann", "cat"])
        for mail in self.mails("reminder"):
            self.assertIn(READ, mail["body"])

    def test_mail_times_are_written_there(self):
        self.ok("POST", self.url + "/signups", {"people": [{"member_id": self.ann}, {"member_id": self.cat}]})
        for mail in self.mails("booked"):
            self.assertIn(READ, mail["body"])
        plain = self.mails("booked")
        self.ok("POST", f"/trips/{self.plain}/signups", {"people": [{"member_id": self.cat}]})
        last = self.mails("booked")[-1]["body"]
        self.assertIn("Sunday 2 May 2027 at 21:00 (America/Tegucigalpa)", last)
        self.assertNotIn("Bishkek", last)

    def test_car_leaving_is_written_there(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.cat)
        car = self.ok("POST", self.url + "/cars", {"seats": 2, "from": "Square", "leaves_at": "2027-05-03T01:00:00Z"},
                      who=self.ann)
        self.ok("POST", f"{self.url}/cars/{car['id']}/ride", {}, who=self.cat)
        note = self.ok("GET", self.url + "/note", who=self.cat)["text"]
        self.assertIn("Lift: Ann L. from Square at Monday 3 May 2027 at 07:00 (Asia/Bishkek)", note)
        self.assertIn(READ, note)

    def test_closing_day_before_stays_where_the_member_is(self):
        (self.data / "config.json").write_text(json.dumps({"signup_closes_day_before": True}))
        self.open()
        view = self.ok("GET", self.url, who=self.cat)
        # the day before is 2 May; its end is midnight in Tegucigalpa
        self.assertEqual(view["signup_closes_at"], "2027-05-03T06:00:00Z")

    def test_repeat_keeps_the_clock_there(self):
        ids = self.ok("POST", "/trips", {"title": "Weekly", "starts_at": "2027-05-03T03:00:00Z", "places": 3,
                                         "timezone": "Asia/Bishkek",
                                         "repeat": {"every_days": 7, "times": 3}})["ids"]
        starts = [self.ok("GET", f"/trips/{i}")["local_start"] for i in ids]
        self.assertEqual(starts, ["2027-05-03 09:00", "2027-05-10 09:00", "2027-05-17 09:00"])

    def test_copy_takes_it_along(self):
        copy = self.ok("POST", self.url + "/copy", {"starts_at": "2027-06-07T03:00:00Z"})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{copy}")["local_start"], "2027-06-07 09:00")

    def test_export_and_old_export(self):
        data = self.ok("GET", "/export")
        self.assertEqual(next(t for t in data["trips"] if t["id"] == self.walk)["timezone"], "Asia/Bishkek")
        data.pop("exported_at")
        for item in data["trips"]:
            item.pop("timezone")
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(source))
        self.assertIsNone(self.ok("GET", self.url)["timezone"])


if __name__ == "__main__":
    unittest.main()
