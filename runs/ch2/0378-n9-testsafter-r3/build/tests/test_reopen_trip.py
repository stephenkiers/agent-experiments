import unittest

from support import ClubTest

START = "2027-05-01T08:00:00Z"
LATE = "2027-04-30T12:00:00Z"


class ReopenTripTest(ClubTest):
    def cancel(self, trip):
        self.ok("POST", f"/trips/{trip}/cancel", self.boss)

    def reopen(self, trip, session=None):
        return self.call("POST", f"/trips/{trip}/reopen", session or self.boss)

    def names(self, trip, key):
        return [p["name"].split()[0] for p in self.show(trip, self.boss)[key]]

    def test_bookings_come_back_in_order_and_each_hears_once(self):
        trip = self.trip(places=2)
        people = [self.member(n) for n in ("Ann", "Bob", "Cat", "Dan")]
        self.signup(trip, people[0], guest="Gus")
        for person in people[1:]:
            self.signup(trip, person)
        before = self.show(trip, self.boss)
        self.cancel(trip)

        self.assertEqual(self.reopen(trip)[0], 200)

        self.assertEqual(self.show(trip, self.boss), before)
        self.assertFalse(before["cancelled"])
        self.assertEqual(sorted(m["to"] for m in self.mail("reopened")),
                         [f"{n}@example.org" for n in ("ann", "bob", "cat", "dan")])
        self.assertIn("back on", self.mail("reopened")[0]["body"])
        entry = self.ok("GET", "/log", self.boss)["log"][-1]
        self.assertEqual((entry["action"], entry["trip_id"]), ("trip_reopened", trip))

    def test_reopening_a_trip_that_is_not_cancelled_does_nothing(self):
        trip = self.trip()
        self.signup(trip, self.member("Ann"))
        sent = len(self.mail())
        log = self.ok("GET", "/log", self.boss)["log"]

        self.assertEqual(self.reopen(trip)[0], 200)
        self.clock("2027-05-02T00:00:00Z")
        self.assertEqual(self.reopen(trip)[0], 200)  # started, but never cancelled

        self.assertEqual(self.ok("GET", "/log", self.boss)["log"], log)
        self.assertEqual(self.mail("reopened"), [])
        self.assertEqual(len([m for m in self.mail() if m["kind"] != "reminder"]), sent)

    def test_refusals(self):
        trip = self.trip()
        ann = self.member("Ann")
        self.signup(trip, ann)
        self.cancel(trip)
        self.assertEqual(self.reopen(trip, ann[1])[0], 403)
        self.assertEqual(self.reopen(999)[0], 404)
        self.clock(START)
        self.assertEqual(self.reopen(trip), (409, {"error": "trip_started"}))
        self.assertTrue(self.show(trip, self.boss)["cancelled"])
        self.assertEqual(self.mail("reopened"), [])

    def test_member_removed_while_cancelled_is_not_put_back(self):
        trip = self.trip(places=1)
        ann, bob = self.member("Ann"), self.member("Bob")
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.cancel(trip)
        self.ok("DELETE", f"/members/{ann[0]}", self.boss)

        self.reopen(trip)

        self.assertEqual(self.names(trip, "going"), ["Bob"])
        self.assertEqual(self.names(trip, "waiting"), [])
        self.assertEqual([m["to"] for m in self.mail("reopened")], ["bob@example.org"])
        self.assertEqual(len(self.mail("promoted", "bob@example.org")), 1)

    def test_reopened_late_offers_the_free_place_again(self):
        trip = self.trip(places=2)
        ann, bob, cat = (self.member(n) for n in ("Ann", "Bob", "Cat"))
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.signup(trip, cat)
        self.tick(LATE)
        self.dropout(trip, ann)
        self.assertEqual(len(self.mail("offer")), 1)
        self.cancel(trip)

        self.reopen(trip)

        self.assertEqual(self.names(trip, "waiting"), ["Cat"])
        self.assertEqual(len(self.mail("offer", "cat@example.org")), 2)

    def test_reminder_follows_if_it_fell_due_while_cancelled(self):
        trip = self.trip()
        self.signup(trip, self.member("Ann"))
        self.cancel(trip)
        self.tick(LATE)
        self.assertEqual(self.mail("reminder"), [])

        self.reopen(trip)

        self.assertEqual(len(self.mail("reminder", "ann@example.org")), 1)


if __name__ == "__main__":
    unittest.main()
