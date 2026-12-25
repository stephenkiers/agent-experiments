"""My trips by date, with my room."""

import unittest

from support import ClubTest


class MyTripsDaysTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.a = self.trip(starts_at="2027-05-01T08:00:00Z")
        self.b = self.trip(starts_at="2027-05-01T23:30:00Z")      # the 2nd in London
        self.c = self.trip(starts_at="2027-06-01T08:00:00Z")
        self.ok("PUT", f"/trips/{self.a}/rooms", {"rooms": [{"name": "Dorm", "beds": 4}]})
        for trip in (self.a, self.b, self.c):
            self.join(trip, self.ann)

    def mine(self, query="", who=None):
        return self.ok("GET", "/me/trips" + query, who=who or self.ann)["trips"]

    def test_date_and_room(self):
        got = self.mine()
        self.assertEqual([(t["id"], t["date"], t["room"]) for t in got],
                         [(self.a, "2027-05-01", "Dorm"), (self.b, "2027-05-02", None),
                          (self.c, "2027-06-01", None)])

    def test_date_in_own_timezone(self):
        self.ok("PATCH", "/me", {"timezone": "America/Tegucigalpa"}, who=self.ann)
        self.assertEqual([t["date"] for t in self.mine()], ["2027-05-01", "2027-05-01", "2027-06-01"])

    def test_filter(self):
        self.assertEqual([t["id"] for t in self.mine("?date=2027-05-02")], [self.b])
        self.assertEqual(self.mine("?date=2027-05-09"), [])
        self.assertEqual(len(self.mine("?date=")), 3)
        self.assertEqual([t["status"] for t in self.mine("?date=2027-05-01")], ["going"])

    def test_bad_dates(self):
        for bad in ("tomorrow", "2027-02-30", "2027-5-1"):
            self.refused(400, "GET", "/me/trips?date=" + bad, who=self.ann)

    def test_waiting_has_no_room(self):
        small = self.trip(places=1, starts_at="2027-07-01T08:00:00Z")
        self.join(small, self.ann)
        self.join(small, self.bob)
        got = self.mine(who=self.bob)
        self.assertEqual((got[0]["status"], got[0]["room"], got[0]["position"]), ("waiting", None, 1))


if __name__ == "__main__":
    unittest.main()
