from support import START, ClubTest


class CopyDates(ClubTest):
    def make(self, **details):
        body = {"title": "Hut weekend", "starts_at": START, "places": 10, **details}
        return self.ok("POST", "/trips", body)["id"]

    def copy(self, trip, starts_at, **more):
        return self.call("POST", f"/trips/{trip}/copy", {"starts_at": starts_at, "with": ["arrangements"], **more})

    def shown(self, trip):
        return self.ok("GET", f"/trips/{trip}")

    def test_ticket_example(self):
        trip = self.make(deposit_pence=1000, deposit_by="2027-04-10")
        status, reply = self.copy(trip, "2028-04-29T08:00:00Z")
        self.assertIn(status, (200, 201))
        self.assertEqual(reply["dates"], {"deposit_by": "2028-04-08"})
        self.assertEqual(self.shown(reply["id"])["deposit_by"], "2028-04-08")

    def test_all_four_dates_move(self):
        trip = self.make(opens_on="2027-04-05", deposit_pence=1000, deposit_by="2027-04-10",
                         needs_at_least=3, decide_by="2027-04-20")
        _, reply = self.copy(trip, "2027-05-11T08:00:00Z")
        self.assertEqual(reply["dates"], {"opens_on": "2027-04-15", "deposit_by": "2027-04-20",
                                          "decide_by": "2027-04-30"})
        v = self.shown(reply["id"])
        self.assertEqual((v["opens_on"], v["deposit_by"], v["decide_by"]), ("2027-04-15", "2027-04-20", "2027-04-30"))
        self.assertEqual(self.shown(trip)["deposit_by"], "2027-04-10")

    def test_answers_by_moves(self):
        trip = self.make(questions=[{"id": None, "text": "Diet?"}], answers_by="2027-04-20")
        _, reply = self.copy(trip, "2027-05-08T08:00:00Z")
        self.assertEqual(reply["dates"], {"answers_by": "2027-04-27"})
        self.assertEqual(self.shown(reply["id"])["answers_by"], "2027-04-27")

    def test_earlier_copy_moves_back(self):
        trip = self.make(deposit_pence=1000, deposit_by="2027-04-28")
        _, reply = self.copy(trip, "2027-04-21T08:00:00Z")
        self.assertEqual(reply["dates"], {"deposit_by": "2027-04-18"})

    def test_past_dates_dropped_today_kept(self):
        trip = self.make(needs_at_least=3, decide_by="2027-04-12", opens_on="2027-04-11",
                         deposit_pence=1000, deposit_by="2027-04-20")
        _, reply = self.copy(trip, "2027-04-21T08:00:00Z")      # 10 days back
        self.assertEqual(reply["dates"], {"decide_by": "2027-04-02", "opens_on": "2027-04-01",
                                          "deposit_by": "2027-04-10"})
        _, reply = self.copy(trip, "2027-04-20T08:00:00Z")      # 11 days back
        self.assertEqual(reply["dates"], {"decide_by": "2027-04-01", "opens_on": None,
                                          "deposit_by": "2027-04-09"})
        v = self.shown(reply["id"])
        self.assertEqual((v["decide_by"], v["opens_on"]), ("2027-04-01", None))

    def test_past_one_is_null_in_reply_and_nothing_cancelled(self):
        trip = self.make(needs_at_least=3, decide_by="2027-04-12", cancel_if_short=True)
        _, reply = self.copy(trip, "2027-04-05T08:00:00Z")
        self.assertEqual(reply["dates"], {"decide_by": None})
        self.at("2027-04-02T12:00:00Z")
        v = self.shown(reply["id"])
        self.assertFalse(v["cancelled"])
        self.assertIsNone(v["decide_by"])

    def test_none_set_gives_empty(self):
        trip = self.make()
        _, reply = self.copy(trip, "2028-04-29T08:00:00Z")
        self.assertEqual(reply["dates"], {})

    def test_dates_false_leaves_them_out(self):
        trip = self.make(deposit_pence=1000, deposit_by="2027-04-10", opens_on="2027-04-05")
        _, reply = self.copy(trip, "2027-05-11T08:00:00Z", dates=False)
        self.assertEqual(reply["dates"], {})
        v = self.shown(reply["id"])
        self.assertEqual((v["deposit_by"], v["opens_on"]), (None, None))

    def test_dates_true_explicit(self):
        trip = self.make(deposit_pence=1000, deposit_by="2027-04-10")
        _, reply = self.copy(trip, "2027-05-11T08:00:00Z", dates=True)
        self.assertEqual(reply["dates"], {"deposit_by": "2027-04-20"})

    def test_bad_dates_value_refused_and_nothing_made(self):
        trip = self.make(deposit_pence=1000, deposit_by="2027-04-10")
        count = len(self.ok("GET", "/trips")["trips"])
        for bad in (None, 1, 0, "yes", "true", [], {}):
            status, reply = self.copy(trip, "2027-05-11T08:00:00Z", dates=bad)
            self.assertEqual(status, 400, bad)
            self.assertTrue(reply["message"])
        self.assertEqual(len(self.ok("GET", "/trips")["trips"]), count)

    def test_same_day_start_does_not_move(self):
        trip = self.make(deposit_pence=1000, deposit_by="2027-04-10")
        _, reply = self.copy(trip, "2027-05-01T10:00:00Z")
        self.assertEqual(reply["dates"], {"deposit_by": "2027-04-10"})

    def test_days_counted_in_club_zone(self):
        self.config = {}
        trip = self.make(deposit_pence=1000, deposit_by="2027-04-10")
        zone = self.office.settings.zone
        _, reply = self.copy(trip, "2027-05-02T00:30:00Z")
        local_a = self.office.record.trips[trip].starts_at.astimezone(zone).date()
        local_b = self.office.record.trips[reply["id"]].starts_at.astimezone(zone).date()
        days = (local_b - local_a).days
        self.assertEqual(self.shown(reply["id"])["deposit_by"],
                         __import__("datetime").date(2027, 4, 10 + days).isoformat())

    def test_copy_dates_in_export(self):
        trip = self.make(deposit_pence=1000, deposit_by="2027-04-10")
        _, reply = self.copy(trip, "2027-05-11T08:00:00Z")
        [t] = [t for t in self.ok("GET", "/export")["trips"] if t["id"] == reply["id"]]
        self.assertEqual(t["deposit_by"], "2027-04-20")
