"""The dates of a trip come along when it is copied."""

import unittest

from support import NOW, START, ClubTest

DATES = {"opens_on": "2027-04-10", "answers_by": "2027-04-20", "deposit_by": "2027-04-15", "decide_by": "2027-04-25"}


class CopyDatesTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.walk = self.ok("POST", "/trips", {"title": "Hut weekend", "starts_at": START, "places": 5,
                                               "deposit": "10", "needs_at_least": 2, **DATES})["id"]
        self.url = f"/trips/{self.walk}/copy"

    def copy(self, starts_at, **body):
        return self.ok("POST", self.url, {"starts_at": starts_at, "with": ["arrangements"], **body})

    def view(self, trip):
        return self.ok("GET", f"/trips/{trip}")

    def test_moved_by_the_days_between(self):
        reply = self.copy("2027-06-01T08:00:00Z")
        self.assertEqual(reply["dates"], {"opens_on": "2027-05-11", "answers_by": "2027-05-21",
                                          "deposit_by": "2027-05-16", "decide_by": "2027-05-26"})
        view = self.view(reply["id"])
        for key, value in reply["dates"].items():
            self.assertEqual(view[key], value)
        self.assertEqual(self.view(self.walk)["deposit_by"], "2027-04-15")   # the original is untouched

    def test_a_year_on(self):
        self.ok("PATCH", f"/trips/{self.walk}", {"deposit_by": "2027-04-10"})
        reply = self.copy("2028-04-29T08:00:00Z")
        self.assertEqual(reply["dates"]["deposit_by"], "2028-04-08")

    def test_earlier_copy_moves_back_and_past_dates_are_dropped(self):
        reply = self.copy("2027-04-20T08:00:00Z")   # 11 days earlier
        self.assertEqual(reply["dates"]["decide_by"], "2027-04-14")
        self.assertEqual(reply["dates"]["opens_on"], None)    # 30 March: already over
        self.assertEqual(self.view(reply["id"])["opens_on"], None)

    def test_today_is_taken_over_and_yesterday_is_not(self):
        self.ok("PATCH", f"/trips/{self.walk}", {"decide_by": "2027-04-10", "deposit_by": "2027-04-10"})
        reply = self.copy("2027-05-01T08:00:00Z")
        self.assertEqual(reply["dates"]["decide_by"], "2027-04-10")
        self.assertEqual(reply["dates"]["deposit_by"], "2027-04-10")
        self.ok("PATCH", f"/trips/{self.walk}", {"decide_by": "2027-03-31"})
        reply = self.copy("2027-05-01T08:00:00Z")   # yesterday
        self.assertIsNone(reply["dates"]["decide_by"])
        self.set_time("2027-04-26T09:00:00Z")
        self.ok("PATCH", f"/trips/{self.walk}", {"decide_by": "2027-04-26"})
        reply = self.copy("2027-05-10T08:00:00Z")
        self.assertEqual(reply["dates"]["decide_by"], "2027-05-05")

    def test_nobody_mailed_for_a_dropped_date(self):
        self.copy("2027-04-20T08:00:00Z")
        self.assertEqual(self.mails("too_few"), [])
        self.assertEqual(self.mails("deposit_late"), [])

    def test_dates_false_and_bad(self):
        reply = self.copy("2027-06-01T08:00:00Z", dates=False)
        self.assertEqual(reply["dates"], {})
        view = self.view(reply["id"])
        for key in DATES:
            self.assertIsNone(view[key])
        before = len(self.ok("GET", "/trips")["trips"])
        for bad in ("yes", 1, None, [], {}):
            self.refused(400, "POST", self.url, {"starts_at": "2027-06-01T08:00:00Z", "dates": bad})
        self.assertEqual(len(self.ok("GET", "/trips")["trips"]), before)

    def test_only_what_is_set(self):
        plain = self.trip()
        reply = self.ok("POST", f"/trips/{plain}/copy", {"starts_at": "2027-06-01T08:00:00Z", "with": ["arrangements"]})
        self.assertEqual(reply["dates"], {})
        self.ok("PATCH", f"/trips/{plain}", {"decide_by": "2027-04-20", "needs_at_least": 2})
        reply = self.ok("POST", f"/trips/{plain}/copy", {"starts_at": "2027-06-01T08:00:00Z", "with": ["arrangements"]})
        self.assertEqual(reply["dates"], {"decide_by": "2027-05-21"})


if __name__ == "__main__":
    unittest.main()
