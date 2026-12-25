"""`GET /me/history` and `GET /members/{id}/history`: the walks a member has done."""

import unittest

from support import AFTER, START, ClubTest


class HistoryTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")

    def walk(self, distance=None, starts_at=START, people=(), **extra):
        trip = self.trip(starts_at=starts_at)
        body = dict(extra)
        if distance is not None:
            body["distance_km"] = distance
        if body:
            self.ok("PATCH", f"/trips/{trip}", body)
        for member in people:
            self.join(trip, member)
        return trip

    def mark(self, trip, **lists):
        self.ok("PUT", f"/trips/{trip}/register", lists)

    def history(self, member=None, query=""):
        return self.ok("GET", "/me/history" + query, who=member or self.ann)

    def test_the_example(self):
        a = self.walk(12.5, people=[self.ann])
        b = self.walk(8, people=[self.ann])
        c = self.walk(20, people=[self.ann])
        self.set_time(START)
        self.mark(a, present=[self.ann])
        self.mark(c, absent=[self.ann])
        reply = self.history()
        self.assertEqual(sorted(t["id"] for t in reply["trips"]), [a, b, c])
        self.assertEqual((reply["count"], reply["distance_km"]), (2, 20.5))
        present = {t["id"]: t["present"] for t in reply["trips"]}
        self.assertEqual(present, {a: True, b: None, c: False})

    def test_empty_and_unstarted(self):
        self.walk(5, people=[self.ann])
        self.assertEqual(self.history(), {"trips": [], "count": 0, "distance_km": 0})

    def test_entry_shape_order_and_names(self):
        early = self.walk(5, people=[self.ann], grade="easy")
        later = self.walk(None, starts_at="2027-06-01T08:00:00Z", people=[self.ann])
        self.join(later, self.bob)
        self.ok("POST", f"/trips/{later}/dropout", {}, who=self.ann)
        self.join(later, self.ann, guest="Gus")
        self.ok("PUT", f"/trips/{later}/leader", {"member_id": self.bob})
        self.set_time("2027-06-02T08:00:00Z")
        reply = self.history()
        self.assertEqual([t["id"] for t in reply["trips"]], [later, early])
        self.assertEqual(reply["trips"][0], {
            "id": later, "title": "Peak walk", "starts_at": "2027-06-01T08:00:00Z", "date": "2027-06-01",
            "grade": None, "distance_km": None, "leader_name": "Bob R.", "guest_name": "Gus", "guests": ["Gus"], "present": None,
            "stars": None})
        self.assertEqual(reply["trips"][1]["leader_name"], None)
        self.assertEqual(reply["trips"][1]["guest_name"], None)
        self.assertEqual(reply["distance_km"], 5)

    def test_waiting_cancelled_and_dropped_are_not_listed(self):
        full = self.trip(places=1)
        self.join(full, self.bob)
        self.join(full, self.ann)
        gone = self.walk(people=[self.ann])
        self.ok("POST", f"/trips/{gone}/cancel", {})
        dropped = self.walk(people=[self.ann])
        self.leave(dropped, self.ann)
        self.set_time(AFTER)
        self.assertEqual(self.history()["trips"], [])
        self.assertEqual([t["id"] for t in self.history(self.bob)["trips"]], [full])

    def test_total_has_one_figure(self):
        for distance in (0.1, 0.2, 0.7):
            self.walk(distance, people=[self.ann])
        self.set_time(AFTER)
        self.assertEqual(self.history()["distance_km"], 1.0)

    def test_year_filter_uses_the_members_calendar(self):
        new_year = self.walk(3, starts_at="2027-12-31T23:30:00Z", people=[self.ann, self.bob])
        old = self.walk(4, starts_at="2027-05-01T08:00:00Z", people=[self.ann])
        self.ok("PATCH", "/me", {"timezone": "Pacific/Auckland"}, who=self.ann)
        self.set_time("2028-02-01T08:00:00Z")
        in_2028 = self.history(query="?year=2028")
        self.assertEqual([t["id"] for t in in_2028["trips"]], [new_year])
        self.assertEqual((in_2028["count"], in_2028["distance_km"]), (1, 3))
        in_2027 = self.history(query="?year=2027")
        self.assertEqual([t["id"] for t in in_2027["trips"]], [old])
        self.assertEqual(in_2027["distance_km"], 4)
        self.assertEqual([t["id"] for t in self.history(self.bob, "?year=2027")["trips"]], [new_year])
        self.assertEqual(self.history(self.bob, "?year=2028")["trips"], [])
        self.assertEqual(self.history(query="?year=1999")["trips"], [])

    def test_bad_years_are_refused(self):
        for value in ("", "27", "20277", "abc", "2027-01", "2027&year=2028", "+202"):
            with self.subTest(value=value):
                self.assertTrue(self.refused(400, "GET", f"/me/history?year={value}", who=self.ann))
        self.refused(401, "GET", "/me/history?year=x", who=None)

    def test_organiser_reads_another_members_history(self):
        trip = self.walk(6, people=[self.ann, self.bob])
        self.ok("PUT", f"/trips/{trip}/leader", {"member_id": self.bob})
        self.set_time(AFTER)
        reply = self.ok("GET", f"/members/{self.ann}/history")
        self.assertEqual(reply["trips"][0]["leader_name"], "Bob Ray")
        self.assertEqual((reply["count"], reply["distance_km"]), (1, 6))
        self.assertEqual(self.history()["trips"][0]["leader_name"], "Bob R.")
        self.assertEqual(self.ok("GET", f"/members/{self.ann}/history?year=2020")["count"], 0)
        self.refused(400, "GET", f"/members/{self.ann}/history?year=20")

    def test_member_history_uses_that_members_dates(self):
        self.walk(2, starts_at="2027-05-01T23:30:00Z", people=[self.ann])
        self.set_time(AFTER)
        self.assertEqual(self.ok("GET", f"/members/{self.ann}/history")["trips"][0]["date"], "2027-05-02")
        self.ok("PATCH", "/me", {"timezone": "America/New_York"}, who=self.ann)
        self.assertEqual(self.ok("GET", f"/members/{self.ann}/history")["trips"][0]["date"], "2027-05-01")

    def test_members_are_refused_and_unknown_or_removed_are_not_found(self):
        self.refused(403, "GET", f"/members/{self.ann}/history", who=self.bob)
        self.refused(404, "GET", "/members/999/history")
        self.ok("DELETE", f"/members/{self.bob}")
        self.refused(404, "GET", f"/members/{self.bob}/history")

    def test_a_guests_walk_is_only_the_members(self):
        self.walk(9, people=[self.ann])
        trip = self.trip()
        self.join(trip, self.ann, guest="Gus")
        self.set_time(AFTER)
        self.assertEqual(self.history(self.bob)["trips"], [])

    def test_my_trips_is_unchanged(self):
        trip = self.walk(people=[self.ann])
        self.assertEqual([t["id"] for t in self.ok("GET", "/me/trips", who=self.ann)["trips"]], [trip])
        self.set_time(AFTER)
        self.assertEqual(self.ok("GET", "/me/trips", who=self.ann)["trips"], [])


if __name__ == "__main__":
    unittest.main()
