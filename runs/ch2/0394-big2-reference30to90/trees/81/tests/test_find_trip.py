"""GET /trips: from, to, q, leader, free, limit and after."""

import unittest

from support import START, ClubTest


class FindTripTest(ClubTest):
    def ids(self, query, who=1):
        return [t["id"] for t in self.ok("GET", "/trips?" + query, who=who)["trips"]]

    def setUp(self):
        super().setUp()
        # START is Saturday 1 May 2027
        self.long = self.ok("POST", "/trips", {"title": "Ridge Weekend", "starts_at": "2027-04-30T08:00:00Z",
                                               "places": 5, "days": 3, "meeting_point": "Old Station car park"})["id"]
        self.b = self.trip(title="Lake walk", starts_at="2027-05-10T08:00:00Z")
        self.c = self.trip(title="Hill walk", starts_at="2027-05-20T08:00:00Z")

    def test_dates_example(self):
        for q in ("from=2027-05-02", "to=2027-04-30", "from=2027-05-01&to=2027-05-01"):
            self.assertIn(self.long, self.ids(q), q)
        self.assertNotIn(self.long, self.ids("from=2027-05-03"))
        self.assertEqual(self.ids("from=2027-05-03&to=2027-05-10"), [self.b])
        self.assertEqual(self.ids("to=2027-05-09"), [self.long])

    def test_bad_dates(self):
        for q in ("from=x", "to=2027-13-01", "from=", "from=2027-05-02&to=2027-05-01"):
            self.refused(400, "GET", "/trips?" + q)

    def test_text(self):
        self.assertEqual(self.ids("q=WALK"), [self.b, self.c])
        self.assertEqual(self.ids("q=lake+walk"), [self.b])
        self.assertEqual(self.ids("q=station+ridge"), [self.long])
        self.assertEqual(self.ids("q=lak+ill"), [])
        self.assertEqual(self.ids("q=%20"), [self.long, self.b, self.c])

    def test_leader(self):
        (m,) = self.members("Mia Hart")
        self.join(self.b, m)
        self.ok("PUT", f"/trips/{self.b}/leader", {"member_id": m})
        self.assertEqual(self.ids(f"leader={m}"), [self.b])
        self.assertEqual(self.ids("leader=99"), [])
        self.refused(400, "GET", "/trips?leader=abc")
        self.refused(400, "GET", "/trips?leader=")

    def test_free(self):
        (m, n) = self.members("Mia Hart", "Ned Park")
        self.assertEqual(self.ids("free=1", who=m), [self.long, self.b, self.c])
        self.join(self.b, m)
        self.assertEqual(self.ids("free=1", who=m), [self.long, self.c])
        full = self.trip(places=1, title="Tiny", starts_at="2027-06-01T08:00:00Z")
        self.join(full, n)
        self.assertNotIn(full, self.ids("free=1", who=m))
        self.assertEqual(self.ids("free=1&q=walk", who=n), [self.b, self.c])
        self.refused(400, "GET", "/trips?free=0")
        self.refused(400, "GET", "/trips?free=")

    def test_limit_and_after(self):
        everything = self.ids("")
        reply = self.ok("GET", "/trips?limit=2")
        self.assertEqual([t["id"] for t in reply["trips"]], everything[:2])
        self.assertTrue(reply["more"])
        reply = self.ok("GET", "/trips?limit=3")
        self.assertFalse(reply["more"])
        self.assertNotIn("more", self.ok("GET", "/trips"))
        self.assertEqual(self.ids(f"after={self.long}"), [self.b, self.c])
        reply = self.ok("GET", f"/trips?after={self.long}&limit=1")
        self.assertEqual([t["id"] for t in reply["trips"]], [self.b])
        self.assertTrue(reply["more"])
        # a trip that the other filters leave out can still be the mark
        self.assertEqual(self.ids(f"after={self.b}&q=ridge"), [])
        self.assertEqual(self.ids(f"after={self.long}&q=walk&limit=5"), [self.b, self.c])
        for q in ("limit=0", "limit=101", "limit=x", "after=x", "after=999", "after="):
            self.refused(400, "GET", "/trips?" + q)

    def test_asking_changes_nothing(self):
        before = self.ok("GET", "/trips")
        self.ids("free=1&from=2027-01-01")
        self.assertEqual(self.ok("GET", "/trips"), before)


if __name__ == "__main__":
    unittest.main()
