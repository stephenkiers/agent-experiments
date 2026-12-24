"""Ticket 27: my trips by date, with my room."""

import unittest

from support import ClubTest


class MyTripsDateRoomTest(ClubTest):
    def listing(self, who, query=""):
        return self.ok("GET", "/me/trips" + query, who=who)["trips"]

    def test_entries_have_date_and_room(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        walk = self.trip(starts_at="2027-05-01T08:00:00Z")
        self.ok("PUT", f"/trips/{walk}/rooms", {"rooms": [{"name": "Oak", "beds": 1}]})
        self.join(walk, ann)
        self.join(walk, bob)               # no bed left
        mine, his = self.listing(ann)[0], self.listing(bob)[0]
        self.assertEqual((mine["date"], mine["room"]), ("2027-05-01", "Oak"))
        self.assertEqual((his["date"], his["room"]), ("2027-05-01", None))
        self.assertEqual(mine["room"], self.ok("GET", f"/trips/{walk}/cabins", who=ann)["room"])

    def test_waiting_member_has_no_room_and_held_rooms_hidden(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        walk = self.trip(places=1)
        self.ok("PUT", f"/trips/{walk}/rooms", {"rooms": [{"name": "Oak", "beds": 2}]})
        self.join(walk, ann)
        self.join(walk, bob)
        self.assertEqual(self.listing(bob)[0]["room"], None)
        self.assertEqual(self.listing(ann)[0]["room"], "Oak")
        self.ok("POST", f"/trips/{walk}/cabins/hold", {"held": True})
        self.assertIsNone(self.listing(ann)[0]["room"])
        self.assertEqual(self.ok("GET", f"/trips/{walk}/cabins", who=ann)["room"], None)

    def test_date_is_the_day_where_the_member_is(self):
        ann = self.member("Ann Lee")
        nz = self.member("Nell Zed", timezone="Pacific/Auckland")
        walk = self.trip(starts_at="2027-05-01T20:00:00Z")      # 21:00 London, 08:00 next day in Auckland
        self.join(walk, ann)
        self.join(walk, nz)
        self.assertEqual(self.listing(ann)[0]["date"], "2027-05-01")
        self.assertEqual(self.listing(nz)[0]["date"], "2027-05-02")
        self.assertEqual(len(self.listing(nz, "?date=2027-05-02")), 1)
        self.assertEqual(self.listing(nz, "?date=2027-05-01"), [])

    def test_filter_by_date_keeps_order_and_fields(self):
        ann = self.member("Ann Lee")
        a = self.trip(starts_at="2027-05-01T08:00:00Z", title="A")
        b = self.trip(starts_at="2027-05-01T14:00:00Z", title="B")
        c = self.trip(starts_at="2027-05-03T08:00:00Z", title="C")
        for t in (c, b, a):
            self.join(t, ann)
        self.assertEqual([t["id"] for t in self.listing(ann)], [a, b, c])
        both = self.listing(ann, "?date=2027-05-01")
        self.assertEqual([t["id"] for t in both], [a, b])
        self.assertEqual(both, self.listing(ann)[:2])
        self.assertEqual(self.listing(ann, "?date=2027-06-01"), [])

    def test_bad_date_is_refused(self):
        ann = self.member("Ann Lee")
        for bad in ("tomorrow", "2027-13-01", "2027-02-30", "2027-5-1", "20270501", "2027-05-01T08:00"):
            with self.subTest(bad=bad):
                status, reply = self.call("GET", f"/me/trips?date={bad}", who=ann)
                self.assertEqual(status, 400)
                self.assertTrue(reply["message"])

    def test_still_the_same_trips_and_standing(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        walk = self.trip(places=1)
        self.join(walk, ann)
        self.join(walk, bob)
        entry = self.listing(bob)[0]
        self.assertEqual((entry["status"], entry["position"]), ("waiting", 1))


if __name__ == "__main__":
    unittest.main()
