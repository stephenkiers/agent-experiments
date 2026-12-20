import unittest

from helpers import ClubTest

from club import trips


class Reopen(ClubTest):
    def cancel(self, trip):
        self.call("POST", f"/trips/{trip}/cancel", self.boss, {"reason": "Storm"})

    def reopen(self, trip, expect=None, session=None):
        return self.call("POST", f"/trips/{trip}/reopen", session or self.boss, expect=expect)

    def ids(self, people):
        return [p["member_id"] for p in people]

    def people(self, *names):
        return [self.member(name) for name in names]

    def test_bookings_come_back_in_order_and_each_is_told_once(self):
        a, b, c, d = self.people("Ann A", "Bob B", "Cat C", "Dan D")
        trip = self.trip(places=2)
        self.signup(trip, a, guest_name="Gus")
        self.signup(trip, b)
        self.signup(trip, c)
        self.cancel(trip)
        shown = self.reopen(trip)
        self.assertEqual((shown["cancelled"], shown["cancel_reason"]), (False, ""))
        self.assertEqual(self.ids(shown["going"]), [a[0]])
        self.assertEqual(self.ids(shown["waiting"]), [b[0], c[0]])
        self.assertEqual(sorted(m["to"] for m in self.outbox("reopened")),
                         sorted([a[1], b[1], c[1]]))
        self.assertEqual(self.call("GET", "/log", self.boss)["log"][-1]["action"], "trip_reopen")
        self.signup(trip, d)

    def test_trip_not_cancelled_is_left_alone_even_after_it_starts(self):
        a = self.member("Ann A")
        trip = self.trip()
        self.signup(trip, a)
        for when in ("2027-04-01T12:00:00Z", "2027-05-02T00:00:00Z"):
            self.clock(when)
            self.app.tick()
            before = (self.outbox(), self.call("GET", "/log", self.boss))
            self.reopen(trip)
            self.assertEqual((self.outbox(), self.call("GET", "/log", self.boss)), before)

    def test_refusals(self):
        a = self.member("Ann A")
        trip = self.trip()
        self.cancel(trip)
        self.reopen(trip, expect=403, session=a[2])
        self.reopen(999, expect=404)
        self.clock("2027-05-01T08:00:00Z")
        self.assertTrue(self.reopen(trip, expect=409)["message"])
        self.assertTrue(self.call("GET", f"/trips/{trip}", self.boss)["cancelled"])
        self.assertEqual(self.outbox("reopened"), [])

    def test_removed_member_does_not_come_back(self):
        a, b = self.people("Ann A", "Bob B")
        trip = self.trip()
        self.signup(trip, a)
        self.signup(trip, b)
        self.cancel(trip)
        self.call("DELETE", f"/members/{a[0]}", self.boss)
        shown = self.reopen(trip)
        self.assertEqual(self.ids(shown["going"]), [b[0]])
        self.assertEqual(self.outbox("reopened", a[1]), [])
        self.assertEqual(self.outbox("late_dropout"), [])
        self.assertEqual(len(self.outbox("promoted", b[1])), 1)

    def test_reminder_missed_while_cancelled_is_sent_once_on_reopening(self):
        a = self.member("Ann A")
        trip = self.trip()
        self.signup(trip, a)
        self.cancel(trip)
        self.clock("2027-04-30T12:00:00Z")
        self.app.tick()
        self.assertEqual(self.outbox("reminder"), [])
        self.reopen(trip)
        self.forward(hours=1)
        self.assertEqual(len(self.outbox("reminder", a[1])), 1)

    def test_reminder_already_sent_is_not_repeated(self):
        a = self.member("Ann A")
        trip = self.trip()
        self.signup(trip, a)
        self.clock("2027-04-30T12:00:00Z")
        self.app.tick()
        self.app.mailer.flush()
        self.cancel(trip)
        self.reopen(trip)
        self.forward(hours=1)
        self.assertEqual(len(self.outbox("reminder", a[1])), 1)

    def test_unsent_mail_that_is_out_of_date_is_dropped(self):
        a = self.member("Ann A")
        trip = self.trip()
        self.signup(trip, a)
        self.app.mailer.flush()

        def unsent():
            return [r[0] for r in self.app.db.conn.execute(
                "SELECT kind FROM mail WHERE NOT done ORDER BY id")]

        # Straight to the trip code, so nothing is sent in between.
        def organiser(change, *args):
            with self.app.work() as work:
                work.actor = work.conn.execute("SELECT * FROM members WHERE organiser").fetchone()
                change(work, trip, *args)

        self.clock("2027-04-30T12:00:00Z")
        with self.app.work() as work:
            from club import booking
            booking.allocate(work, trip)
        self.assertEqual(unsent(), ["reminder"])
        organiser(trips.cancel, "")
        organiser(trips.reopen)
        self.assertEqual(unsent(), ["reopened", "reminder"])
        organiser(trips.cancel, "")
        self.assertEqual(unsent(), ["trip_cancelled"])


if __name__ == "__main__":
    unittest.main()
