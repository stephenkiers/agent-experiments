"""The walks I have done."""

import unittest

from support import ClubTest


class HistoryTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.t1 = self.make("2027-04-10T08:00:00Z", "One", distance_km=12.5, grade="easy")
        self.t2 = self.make("2027-04-12T08:00:00Z", "Two", distance_km=8)
        self.t3 = self.make("2027-04-14T08:00:00Z", "Three", distance_km=20)
        self.t4 = self.make("2027-04-16T08:00:00Z", "Four")
        for walk in (self.t1, self.t2, self.t3, self.t4):
            self.join(walk, self.ann)

    def make(self, start, title, **extra):
        return self.ok("POST", "/trips", {"title": title, "starts_at": start, "places": 5, **extra})["id"]

    def history(self, who=1, path="/me/history", **query):
        text = "&".join(f"{k}={v}" for k, v in query.items())
        return self.ok("GET", path + ("?" + text if text else ""), who=who)

    def test_example_with_marks_and_order(self):
        self.set_time("2027-05-01T09:00:00Z")
        self.ok("PUT", f"/trips/{self.t3}/register", {"absent": [self.ann]})
        self.ok("PUT", f"/trips/{self.t1}/register", {"present": [self.ann]})
        got = self.history(self.ann)
        self.assertEqual([t["title"] for t in got["trips"]], ["Four", "Three", "Two", "One"])
        self.assertEqual(got["count"], 3)
        self.assertEqual(got["distance_km"], 20.5)  # 12.5 + 8; Three absent; Four has none
        first = got["trips"][-1]
        self.assertEqual(first, {"id": self.t1, "title": "One", "starts_at": "2027-04-10T08:00:00Z",
                                 "date": "2027-04-10", "grade": "easy", "distance_km": 12.5, "leader_name": None,
                                 "guest_name": None, "guests": [], "present": True, "stars": None})
        self.assertEqual([t["present"] for t in got["trips"]], [None, False, None, True])

    def test_empty_and_not_started_and_waiting_and_cancelled(self):
        self.assertEqual(self.history(self.bob), {"trips": [], "count": 0, "distance_km": 0})
        self.assertEqual(self.history(self.ann)["trips"], [])  # nothing has started
        small = self.make("2027-04-20T08:00:00Z", "Small", distance_km=5)
        self.ok("PATCH", f"/trips/{small}", {"places": 1})
        self.join(small, self.ann)
        self.join(small, self.bob)  # waiting
        gone = self.make("2027-04-22T08:00:00Z", "Gone", distance_km=9)
        self.join(gone, self.bob)
        self.ok("POST", f"/trips/{gone}/cancel")
        self.set_time("2027-05-01T09:00:00Z")
        self.assertEqual(self.history(self.bob), {"trips": [], "count": 0, "distance_km": 0})
        self.assertEqual(len(self.history(self.ann)["trips"]), 5)

    def test_year(self):
        late = self.make("2028-01-02T08:00:00Z", "Next year", distance_km=3.3)
        self.join(late, self.ann)
        self.set_time("2028-02-01T09:00:00Z")
        both = self.history(self.ann)
        self.assertEqual((both["count"], both["distance_km"]), (5, 43.8))
        got = self.history(self.ann, year=2028)
        self.assertEqual(([t["title"] for t in got["trips"]], got["count"], got["distance_km"]),
                         (["Next year"], 1, 3.3))
        self.assertEqual(self.history(self.ann, year=2027)["count"], 4)
        self.assertEqual(self.history(self.ann, year=1999), {"trips": [], "count": 0, "distance_km": 0})
        for bad in ["27", "20277", "abc", "2027-01"]:
            self.refused(400, "GET", f"/me/history?year={bad}", who=self.ann)

    def test_date_and_year_are_the_members(self):
        self.ok("PATCH", "/me", {"timezone": "Pacific/Auckland"}, who=self.ann)
        edge = self.make("2027-12-31T20:00:00Z", "New year", distance_km=1)  # already 2028 in Auckland
        self.join(edge, self.ann)
        self.set_time("2028-02-01T09:00:00Z")
        got = self.history(self.ann, year=2028)
        self.assertEqual([(t["title"], t["date"]) for t in got["trips"]], [("New year", "2028-01-01")])
        self.assertEqual(self.history(1, "/members/%d/history" % self.ann, year=2028)["count"], 1)
        self.assertEqual(self.history(self.bob)["count"], 0)

    def test_leader_and_guest(self):
        self.ok("PUT", f"/trips/{self.t1}/leader", {"member_id": self.ann})
        guest = self.make("2027-04-18T08:00:00Z", "Guesty")
        self.join(guest, self.bob)
        self.join(guest, self.ann, guest="Gus")
        self.ok("PUT", f"/trips/{guest}/leader", {"member_id": self.bob})
        self.set_time("2027-05-01T09:00:00Z")
        mine = {t["title"]: t for t in self.history(self.ann)["trips"]}
        self.assertEqual((mine["One"]["leader_name"], mine["Guesty"]["leader_name"], mine["Guesty"]["guest_name"]),
                         ("Ann Lee", "Bob R.", "Gus"))
        self.assertEqual(self.history(self.bob)["trips"][0]["guest_name"], None)
        self.assertEqual(self.history(self.bob)["count"], 1)  # Gus is nobody's history
        seen = {t["title"]: t for t in self.history(1, f"/members/{self.ann}/history")["trips"]}
        self.assertEqual(seen["Guesty"]["leader_name"], "Bob Ray")  # as an organiser sees names

    def test_other_members_history(self):
        self.set_time("2027-05-01T09:00:00Z")
        self.assertEqual(self.history(1, f"/members/{self.ann}/history")["count"], 4)
        self.assertEqual(self.history(1, f"/members/{self.ann}/history", year=2027)["count"], 4)
        self.refused(403, "GET", f"/members/{self.ann}/history", who=self.bob)
        self.refused(403, "GET", f"/members/{self.ann}/history", who=self.ann)
        self.refused(404, "GET", "/members/99/history")
        self.refused(400, "GET", f"/members/{self.ann}/history?year=x")
        self.ok("DELETE", f"/members/{self.bob}")
        self.refused(404, "GET", f"/members/{self.bob}/history")

    def test_me_trips_unchanged(self):
        later = self.make("2027-06-01T08:00:00Z", "Later")
        self.join(later, self.ann)
        self.set_time("2027-05-01T09:00:00Z")
        self.assertEqual([t["id"] for t in self.ok("GET", "/me/trips", who=self.ann)["trips"]], [later])


if __name__ == "__main__":
    unittest.main()
