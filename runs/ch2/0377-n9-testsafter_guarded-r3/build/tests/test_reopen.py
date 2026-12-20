import unittest

from helpers import LATE, START, ClubTest


class Reopen(ClubTest):
    def cancel(self, trip):
        self.call("POST", f"/trips/{trip}/cancel", self.boss)

    def reopen(self, trip):
        return self.call("POST", f"/trips/{trip}/reopen", self.boss)

    def show(self, trip):
        return self.call("GET", f"/trips/{trip}", self.boss)

    def names(self, trip, status):
        return [p["name"] for p in self.show(trip)[status]]

    def booked(self, places=1):
        """A trip with Ann going (if one place), Bea and Cal waiting."""
        trip = self.trip(places)
        people = [self.member(n) for n in ("Ann Ash", "Bea Birch", "Cal Cole")]
        for who in people:
            self.signup(who, trip)
        return trip, people

    def test_bookings_return_in_order_and_each_is_told_once(self):
        trip, people = self.booked()
        self.cancel(trip)
        self.reopen(trip)
        self.assertFalse(self.show(trip)["cancelled"])
        self.assertEqual(self.names(trip, "going"), ["Ann Ash"])
        self.assertEqual(self.names(trip, "waiting"), ["Bea Birch", "Cal Cole"])
        self.assertEqual(sorted(m["to"] for m in self.mail("reopened")),
                         sorted(p["email"] for p in people))
        self.assertIn("back on", self.mail("reopened")[0]["body"])

    def test_not_cancelled_changes_nothing_even_after_the_start(self):
        trip, _ = self.booked()
        before = len(self.mail())
        self.reopen(trip)
        self.at(START)
        self.reopen(trip)
        self.assertEqual(self.mail("reopened"), [])
        self.assertEqual(len(self.mail()), before)

    def test_refused_once_started(self):
        trip, _ = self.booked()
        self.cancel(trip)
        self.at(START)
        self.refused("trip_started", "POST", f"/trips/{trip}/reopen", self.boss)
        self.assertTrue(self.show(trip)["cancelled"])
        self.assertEqual(self.mail("reopened"), [])

    def test_organisers_only(self):
        trip, people = self.booked()
        self.cancel(trip)
        self.refused("not_allowed", "POST", f"/trips/{trip}/reopen", people[0]["session"])

    def test_removed_member_does_not_come_back(self):
        trip, (ann, _, _) = self.booked()
        self.cancel(trip)
        self.call("DELETE", f"/members/{ann['id']}", self.boss)
        self.reopen(trip)
        self.assertEqual(self.names(trip, "going"), ["Bea Birch"])
        self.assertEqual(self.mail("reopened", ann["email"]), [])

    def test_free_place_is_offered_again_in_the_late_window(self):
        trip, (ann, bea, _) = self.booked()
        self.at(LATE)
        self.dropout(ann, trip)
        self.cancel(trip)
        self.reopen(trip)
        self.assertEqual(len(self.mail("offer", bea["email"])), 2)
        self.assertEqual(self.names(trip, "waiting"), ["Bea Birch", "Cal Cole"])

    def test_failed_cancellation_is_not_sent_after_reopening(self):
        trip, _ = self.booked()
        working, sent = self.app.mailer.send, []

        def broken(message):
            raise OSError("mail is down")

        self.app.mailer.send = broken
        self.cancel(trip)
        self.reopen(trip)
        self.app.mailer.send = lambda message: sent.append(message["kind"])
        self.at("2027-05-01T13:00:00Z")
        self.tick()
        self.app.mailer.send = working
        self.assertEqual(sent, ["reopened"] * 3)


if __name__ == "__main__":
    unittest.main()
