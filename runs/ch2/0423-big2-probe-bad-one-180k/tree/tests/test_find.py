"""Finding a trip with GET /trips."""

import unittest

from support import AFTER, NOW, START, ClubTest


class FindTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.a = self.ok("POST", "/trips", {"title": "Peak Walk", "starts_at": "2027-05-01T08:00:00Z", "places": 5,
                                            "meeting_point": "Car park by the Mill", "days": 3, "grade": "hard"})["id"]
        self.b = self.ok("POST", "/trips", {"title": "River stroll", "starts_at": "2027-05-10T08:00:00Z", "places": 1,
                                            "meeting_point": "Station"})["id"]
        self.c = self.ok("POST", "/trips", {"title": "Hill walk", "starts_at": "2027-05-20T08:00:00Z", "places": 5,
                                            "meeting_point": "Mill lane"})["id"]

    def ids(self, query="", who=1):
        return [t["id"] for t in self.ok("GET", "/trips" + query, who=who)["trips"]]

    def test_plain_is_as_before(self):
        reply = self.ok("GET", "/trips")
        self.assertEqual([t["id"] for t in reply["trips"]], [self.a, self.b, self.c])
        self.assertNotIn("more", reply)

    def test_dates(self):
        # a three-day trip from Saturday 1 May 2027 to Monday 3 May
        self.assertEqual(self.ids("?from=2027-05-03"), [self.a, self.b, self.c])
        self.assertEqual(self.ids("?from=2027-05-04"), [self.b, self.c])
        self.assertEqual(self.ids("?to=2027-05-01"), [self.a])
        self.assertEqual(self.ids("?to=2027-04-30"), [])
        self.assertEqual(self.ids("?from=2027-05-02&to=2027-05-02"), [self.a])
        self.assertEqual(self.ids("?from=2027-05-10&to=2027-05-10"), [self.b])
        for bad in ("?from=tomorrow", "?to=2027-13-01", "?from=2027-05-02&to=2027-05-01", "?from=2027-5-1"):
            self.refused(400, "GET", "/trips" + bad)

    def test_dates_by_callers_calendar(self):
        self.ok("PATCH", f"/members/{self.ann}", {"timezone": "Pacific/Auckland"})
        self.ok("PATCH", f"/trips/{self.b}", {"starts_at": "2027-05-10T20:00:00Z", "days": 1})
        self.assertEqual(self.ids("?from=2027-05-11&to=2027-05-11", who=self.ann), [self.b])
        self.assertEqual(self.ids("?from=2027-05-11&to=2027-05-11", who=self.bob), [])

    def test_words(self):
        self.assertEqual(self.ids("?q=walk"), [self.a, self.c])
        self.assertEqual(self.ids("?q=WALK+mill"), [self.a, self.c])
        self.assertEqual(self.ids("?q=eak"), [self.a])
        self.assertEqual(self.ids("?q=walk+station"), [])
        self.assertEqual(self.ids("?q=%20%20"), [self.a, self.b, self.c])
        self.assertEqual(self.ids("?q="), [self.a, self.b, self.c])

    def test_leader(self):
        self.join(self.a, self.ann)
        self.ok("PUT", f"/trips/{self.a}/leader", {"member_id": self.ann})
        self.assertEqual(self.ids(f"?leader={self.ann}"), [self.a])
        self.assertEqual(self.ids("?leader=99"), [])
        for bad in ("x", "-1", "1.5"):
            self.refused(400, "GET", f"/trips?leader={bad}")

    def test_free(self):
        self.join(self.b, self.ann)          # b is full for bob
        self.join(self.c, self.bob)          # bob already booked on c
        self.assertEqual(self.ids("?free=1", who=self.bob), [self.a])
        self.assertEqual(self.ids("?free=1", who=self.ann), [self.a, self.c])
        for bad in ("0", "true", "yes", "2"):
            self.refused(400, "GET", f"/trips?free={bad}")
        # asking changed nothing
        self.assertEqual(self.standing(self.a, self.bob)["status"], "none")
        self.assertEqual(self.mails("booked"), [])

    def test_free_leaves_out_refused_trips(self):
        self.ok("PATCH", f"/trips/{self.a}", {"needs_trips": 3})
        self.assertNotIn(self.a, self.ids("?free=1", who=self.bob))
        self.assertIn(self.a, self.ids("?free=1", who=1))
        self.ok("POST", f"/trips/{self.c}/cancel", {})
        self.assertNotIn(self.c, self.ids("?free=1", who=self.bob))

    def test_free_with_waiting_list_not_free(self):
        self.join(self.b, self.ann)
        self.join(self.b, self.bob)
        cat = self.member("Cat Fox")
        self.assertNotIn(self.b, self.ids("?free=1", who=cat))

    def test_limit_after_more(self):
        reply = self.ok("GET", "/trips?limit=2")
        self.assertEqual(([t["id"] for t in reply["trips"]], reply["more"]), ([self.a, self.b], True))
        reply = self.ok("GET", f"/trips?limit=2&after={self.b}")
        self.assertEqual(([t["id"] for t in reply["trips"]], reply["more"]), ([self.c], False))
        reply = self.ok("GET", "/trips?limit=3")
        self.assertEqual(([t["id"] for t in reply["trips"]], reply["more"]), ([self.a, self.b, self.c], False))
        self.assertEqual(self.ids(f"?after={self.a}"), [self.b, self.c])
        for bad in ("0", "101", "x", "-1", "2.5"):
            self.refused(400, "GET", f"/trips?limit={bad}")
        for bad in ("99", "x", "0"):
            self.refused(400, "GET", f"/trips?after={bad}")

    def test_after_a_trip_not_in_the_list(self):
        self.assertEqual(self.ids(f"?q=walk&after={self.b}"), [self.c])
        self.set_time("2027-05-15T08:00:00Z")
        self.assertEqual(self.ids(f"?after={self.a}"), [self.c])
        self.assertEqual(self.ids(f"?after={self.a}&past=1"), [self.b, self.c])

    def test_together(self):
        self.assertEqual(self.ids(f"?q=walk&grade=hard&from=2027-05-01&limit=5&free=1"), [self.a])
        self.assertEqual(self.ids("?q=walk&grade=easy"), [])
        reply = self.ok("GET", "/trips?q=walk&limit=1")
        self.assertEqual(([t["id"] for t in reply["trips"]], reply["more"]), ([self.a], True))

    def test_past_still_needed(self):
        self.set_time("2027-05-12T08:00:00Z")
        self.assertEqual(self.ids("?from=2027-05-01"), [self.c])
        self.assertEqual(self.ids("?from=2027-05-01&past=1"), [self.a, self.b, self.c])


if __name__ == "__main__":
    unittest.main()
