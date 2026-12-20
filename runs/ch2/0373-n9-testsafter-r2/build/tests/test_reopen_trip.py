import unittest

from support import ServerTest


class ReopenTrip(ServerTest):
    def reopen(self, trip):
        return self.ok("POST", f"/trips/{trip}/reopen", session=self.boss)

    def cancel(self, trip):
        self.ok("POST", f"/trips/{trip}/cancel", {"reason": "Storm"}, self.boss)

    def names(self, trip, status):
        return [p["name"] for p in self.show(trip, self.boss)[status]]

    def booked_trip(self, places=1, *names):
        trip = self.trip(places=places)
        people = [self.member(name) for name in names]
        for _, session in people:
            self.signup(trip, session)
        return trip, people

    def test_bookings_come_back_in_order_with_one_email_each(self):
        trip, _ = self.booked_trip(1, "Ann A", "Bob B", "Cat C")
        self.cancel(trip)
        self.reopen(trip)
        shown = self.show(trip, self.boss)
        self.assertEqual((shown["cancelled"], shown["cancel_reason"]), (False, None))
        self.assertEqual(self.names(trip, "going"), ["Ann A"])
        self.assertEqual(self.names(trip, "waiting"), ["Bob B", "Cat C"])
        self.assertEqual(sorted(m["to"] for m in self.mail("reopened")),
                         ["ann@example.org", "bob@example.org", "cat@example.org"])
        self.assertIn("back on", self.mail("reopened")[0]["body"])
        log = self.ok("GET", "/log", session=self.boss)["log"]
        self.assertEqual(log[-1]["action"], "trip_reopened")

    def test_reopening_a_trip_that_is_on_changes_and_sends_nothing(self):
        trip, _ = self.booked_trip(1, "Ann A")
        for when in ("2027-05-01T08:00:00Z", "2027-05-11T08:00:00Z"):  # before and after the start
            self.clock(when)
            sent = len(self.mail())
            self.reopen(trip)
            self.assertEqual(len(self.mail()), sent)

    def test_refused_once_the_start_has_passed(self):
        trip, _ = self.booked_trip(1, "Ann A")
        self.cancel(trip)
        self.clock("2027-05-10T08:00:00Z")
        status, reply = self.call("POST", f"/trips/{trip}/reopen", session=self.boss)
        self.assertEqual(status, 409)
        self.assertTrue(reply["message"])
        self.assertTrue(self.show(trip, self.boss)["cancelled"])
        self.assertEqual(self.mail("reopened"), [])

    def test_organisers_only(self):
        trip, [(_, ann)] = self.booked_trip(1, "Ann A")
        self.cancel(trip)
        self.refused("not_allowed", "POST", f"/trips/{trip}/reopen", session=ann)

    def test_a_member_removed_while_cancelled_stays_off(self):
        trip, [(ann, _), _] = self.booked_trip(1, "Ann A", "Bob B")
        self.cancel(trip)
        self.ok("DELETE", f"/members/{ann}", session=self.boss)
        self.ok("POST", "/members", {"email": "ann@example.org", "name": "Ann A"}, self.boss)
        self.reopen(trip)
        self.assertEqual(self.names(trip, "going"), ["Bob B"])
        self.assertEqual(self.names(trip, "waiting"), [])
        self.assertEqual([m["to"] for m in self.mail("reopened")], ["bob@example.org"])

    def test_reminder_that_fell_due_while_cancelled_is_sent(self):
        trip, _ = self.booked_trip(1, "Ann A")
        self.cancel(trip)
        self.clock("2027-05-09T12:00:00Z")
        self.reopen(trip)
        self.assertEqual(len(self.mail("reminder")), 1)

    def test_an_unsent_cancellation_does_not_arrive_after_the_trip_is_back_on(self):
        trip, _ = self.booked_trip(1, "Ann A")

        def down(message):
            raise OSError("mail is down")

        self.app.mailer._write_to_outbox = down
        self.cancel(trip)
        self.reopen(trip)
        del self.app.mailer._write_to_outbox
        self.clock("2027-05-01T09:00:00Z")
        self.assertEqual(self.mail("cancelled"), [])
        self.assertEqual(len(self.mail("reopened")), 1)

    def test_a_late_offer_is_made_again(self):
        trip, [(_, ann), (_, bob)] = self.booked_trip(1, "Ann A", "Bob B")
        self.clock("2027-05-09T12:00:00Z")
        self.dropout(trip, ann)
        self.cancel(trip)
        self.reopen(trip)
        self.assertEqual(self.show(trip, bob)["me"], {"status": "offered"})


if __name__ == "__main__":
    unittest.main()
