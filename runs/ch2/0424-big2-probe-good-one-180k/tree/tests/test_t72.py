import json

from support import ClubTest


class TripZone(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bea = self.members("Ann Lee", "Bea Ray")

    def make(self, starts_at="2027-05-03T03:00:00Z", **more):
        return self.ok("POST", "/trips", {"title": "Kyrgyz trip", "starts_at": starts_at, "places": 5, **more})["id"]

    def shown(self, trip, who=None):
        return self.ok("GET", f"/trips/{trip}", who=who or 1)

    def test_default_none_and_local_start_where_reader_is(self):
        trip = self.make()
        v = self.shown(trip)
        self.assertIsNone(v["timezone"])
        self.assertEqual(v["local_start"], "2027-05-03 04:00")         # the club's clock (London)
        self.ok("PATCH", "/me", {"timezone": "Asia/Tokyo"}, who=self.ann)
        self.assertEqual(self.shown(trip, self.ann)["local_start"], "2027-05-03 12:00")
        row = [t for t in self.ok("GET", "/trips", who=self.ann)["trips"] if t["id"] == trip][0]
        self.assertEqual((row["timezone"], row["local_start"]), (None, "2027-05-03 12:00"))

    def test_trip_clock_for_every_reader(self):
        trip = self.make(timezone="Asia/Bishkek")
        for who in (1, self.ann):
            v = self.shown(trip, who)
            self.assertEqual((v["timezone"], v["local_start"], v["starts_at"]),
                             ("Asia/Bishkek", "2027-05-03 09:00", "2027-05-03T03:00:00Z"))
        self.ok("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, who=self.ann)
        self.assertEqual(self.shown(trip, self.ann)["local_start"], "2027-05-03 09:00")
        row = [t for t in self.ok("GET", "/trips")["trips"] if t["id"] == trip][0]
        self.assertEqual((row["timezone"], row["local_start"]), ("Asia/Bishkek", "2027-05-03 09:00"))

    def test_set_clear_and_bad_values_send_no_mail(self):
        trip = self.make()
        self.join(trip, self.ann)
        before = len(self.mails())
        self.ok("PATCH", f"/trips/{trip}", {"timezone": " Asia/Bishkek "})
        self.assertEqual(self.shown(trip)["timezone"], "Asia/Bishkek")
        self.ok("PATCH", f"/trips/{trip}", {"timezone": None})
        self.assertIsNone(self.shown(trip)["timezone"])
        for bad in ("Mars/Base", "", 5, True, ["Asia/Bishkek"]):
            status, reply = self.call("PATCH", f"/trips/{trip}", {"timezone": bad})
            self.assertEqual(status, 400, bad)
            self.assertTrue(reply["message"])
            status, reply = self.call("POST", "/trips", {"title": "x", "starts_at": "2027-05-03T03:00:00Z",
                                                          "places": 3, "timezone": bad})
            self.assertEqual(status, 400, bad)
        self.assertEqual(len(self.mails()), before)

    def test_date_is_the_date_there_for_everybody(self):
        trip = self.make(starts_at="2027-05-02T20:00:00Z", days=2, timezone="Asia/Bishkek")   # 3 May 02:00 there
        plain = self.make(starts_at="2027-05-02T20:00:00Z", days=2)
        self.ok("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, who=self.ann)       # 2 May 14:00 there
        self.assertEqual(self.shown(trip, self.ann)["last_day"], "2027-05-04")
        self.assertEqual(self.shown(plain, self.ann)["last_day"], "2027-05-03")
        self.assertEqual(self.shown(trip)["last_day"], "2027-05-04")
        found = lambda q: [t["id"] for t in self.ok("GET", "/trips" + q, who=self.ann)["trips"]]
        self.assertIn(trip, found("?from=2027-05-04&to=2027-05-04"))
        self.assertNotIn(plain, found("?from=2027-05-04&to=2027-05-04"))
        self.assertIn(plain, found("?from=2027-05-02&to=2027-05-02"))
        self.assertNotIn(trip, found("?from=2027-05-02&to=2027-05-02"))

    def test_example_reminder_and_wording(self):
        trip = self.make(timezone="Asia/Bishkek")
        self.ok("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, who=self.ann)
        self.ok("POST", f"/trips/{trip}/signup", {}, who=self.ann)
        self.at("2027-05-01T14:59:00Z")
        self.assertEqual(self.mailed("reminder"), [])
        self.at("2027-05-01T15:00:00Z")
        self.assertEqual(self.mailed("reminder"), ["ann"])
        [mail] = self.mails("reminder")
        self.assertIn("Monday 3 May 2027 at 09:00 (Asia/Bishkek)", mail["body"])

    def test_same_trip_without_zone_is_as_before(self):
        trip = self.make()
        self.ok("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, who=self.ann)
        self.ok("POST", f"/trips/{trip}/signup", {}, who=self.ann)
        self.at("2027-04-30T15:00:00Z")
        [mail] = self.mails("reminder")
        self.assertIn("Sunday 2 May 2027 at 21:00 (America/Tegucigalpa)", mail["body"])

    def test_mail_time_has_zone_even_for_members_without_one(self):
        trip = self.make(timezone="Asia/Bishkek")
        self.ok("POST", f"/trips/{trip}/signup", {"member_id": self.bea})
        [mail] = self.mails("booked")
        self.assertIn("Monday 3 May 2027 at 09:00 (Asia/Bishkek)", mail["body"])

    def test_cancel_mail_uses_trip_clock(self):
        trip = self.make(timezone="Asia/Bishkek")
        self.ok("POST", f"/trips/{trip}/signup", {"member_id": self.bea})
        self.ok("POST", f"/trips/{trip}/cancel", {})
        [mail] = self.mails("cancelled")
        self.assertIn("Monday 3 May 2027 at 09:00 (Asia/Bishkek)", mail["body"])

    def test_repeat_keeps_the_clock_there(self):
        first = self.make(starts_at="2027-10-30T13:00:00Z", timezone="America/New_York",
                          repeat={"every_days": 7, "times": 3})
        ids = [first, first + 1, first + 2]
        starts = [self.shown(i)["starts_at"] for i in ids]
        self.assertEqual(starts, ["2027-10-30T13:00:00Z", "2027-11-06T13:00:00Z", "2027-11-13T14:00:00Z"])
        self.assertEqual({self.shown(i)["local_start"] for i in ids},
                         {"2027-10-30 09:00", "2027-11-06 09:00", "2027-11-13 09:00"})

    def test_copy_and_export_and_old_export(self):
        trip = self.make(timezone="Asia/Bishkek")
        copy = self.ok("POST", f"/trips/{trip}/copy", {"starts_at": "2027-06-01T03:00:00Z", "with": ["arrangements"]})["id"]
        self.assertEqual(self.shown(copy)["timezone"], "Asia/Bishkek")
        export = self.ok("GET", "/export")
        self.assertEqual({t["id"]: t["timezone"] for t in export["trips"]}[trip], "Asia/Bishkek")
        for t in export["trips"]:
            t.pop("timezone")
        source = self.data / "old.json"
        source.write_text(json.dumps(export))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertIsNone(self.office.record.trips[trip].timezone)

    def test_trip_sheet_and_joining_note_have_the_zone(self):
        trip = self.make(timezone="Asia/Bishkek")
        self.ok("POST", f"/trips/{trip}/signup", {"member_id": self.bea})
        sheet = self.ok("GET", f"/trips/{trip}/sheet")
        text = sheet["text"] if isinstance(sheet, dict) and "text" in sheet else json.dumps(sheet)
        self.assertIn("Monday 3 May 2027 at 09:00 (Asia/Bishkek)", text)
