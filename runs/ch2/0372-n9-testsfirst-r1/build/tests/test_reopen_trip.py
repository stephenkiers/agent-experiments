import unittest

from tests.support import ClubTest, ORGANISER, TRIP, LATE, REMINDER_DUE

AFTER = "2027-05-02T08:00:00Z"


class ReopenTrip(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = [self.member(n) for n in ("Ann", "Bob", "Cat")]
        self.id = self.trip(places=1)
        for p in (self.ann, self.bob, self.cat):
            self.signup(self.id, p)

    def cancel(self):
        self.ok("POST", f"/trips/{self.id}/cancel", {"reason": "Storm"}, self.org)
        self.clear_mail()

    def reopen(self, **kwargs):
        return self.ok("POST", f"/trips/{self.id}/reopen", session=self.org, **kwargs)

    def test_back_on_with_the_same_bookings_and_one_email_each(self):
        before = self.view(self.id)
        self.cancel()
        self.assertEqual(self.reopen(), before)
        self.assertEqual(self.view(self.id), before)
        self.assertEqual(sorted((m["to"], m["kind"]) for m in self.mail()),
                         [(p.email, "reopened") for p in (self.ann, self.bob, self.cat)])
        self.assertIn("back on", self.mail(self.ann.email)[0]["body"])
        self.dropout(self.id, self.ann)
        self.assertEqual(self.me(self.id, self.bob)["status"], "going")

    def test_not_cancelled_changes_nothing(self):
        self.clear_mail()
        before = self.view(self.id)
        log = self.ok("GET", "/log", session=self.org)
        self.assertEqual(self.reopen(), before)
        self.at(AFTER)
        self.clear_mail()
        self.reopen()
        self.assertEqual(self.mail(), [])
        self.assertEqual(self.ok("GET", "/log", session=self.org), log)

    def test_twice_sends_once(self):
        self.cancel()
        self.reopen()
        self.reopen()
        self.assertEqual(len(self.mail(kind="reopened")), 3)

    def test_started_cannot_be_reopened(self):
        self.cancel()
        for when in (TRIP, AFTER):
            self.at(when)
            self.refused(409, "POST", f"/trips/{self.id}/reopen", session=self.org)
        self.assertTrue(self.view(self.id)["cancelled"])
        self.assertEqual(self.mail(kind="reopened"), [])

    def test_who_and_which(self):
        self.cancel()
        path = f"/trips/{self.id}/reopen"
        self.refused(403, "POST", path, session=self.ann.session)
        self.refused(401, "POST", path)
        self.refused(404, "POST", "/trips/999/reopen", session=self.org)

    def test_logged(self):
        self.cancel()
        self.reopen()
        last = self.ok("GET", "/log", session=self.org)["log"][-1]
        self.assertEqual((last["action"], last["by"], last["trip_id"]),
                         ("trip_reopen", ORGANISER, self.id))

    def test_removed_member_stays_off_and_their_place_passes_on(self):
        self.cancel()
        self.ok("DELETE", f"/members/{self.ann.id}", session=self.org)
        self.reopen()
        self.assertEqual(self.me(self.id, self.bob)["status"], "going")
        self.assertEqual(self.me(self.id, self.cat)["position"], 1)
        self.assertEqual(self.mail(self.ann.email), [])

    def test_reminder_that_fell_due_while_cancelled_is_sent(self):
        self.cancel()
        self.at(REMINDER_DUE)
        self.assertEqual(self.mail(), [])
        self.reopen()
        self.assertEqual([m["to"] for m in self.mail(kind="reminder")], [self.ann.email])

    def test_late_free_place_is_announced_again(self):
        self.at(LATE)
        self.dropout(self.id, self.ann)
        self.cancel()
        self.reopen()
        self.assertEqual(len(self.mail(kind="place_free")), 2)

    def test_offer_is_made_again(self):
        trip = self.trip(places=1)
        self.signup(trip, self.ann)
        self.signup(trip, self.bob, guest="Gus")
        self.dropout(trip, self.ann)
        self.id = trip
        self.cancel()
        self.reopen()
        self.assertEqual(self.me(trip, self.bob)["status"], "offered")
        self.assertEqual(len(self.mail(self.bob.email, "offer")), 1)

    def test_unsent_news_that_is_out_of_date_never_goes(self):
        sent, working = [], self.app.mailer.send

        def down(message):
            raise OSError("mail is down")

        def up(message):
            sent.append(message["kind"])

        self.app.mailer.send = down
        self.cancel()                  # cancellations stuck
        self.reopen()
        self.cancel()                  # "back on" stuck
        self.app.mailer.send = up
        self.at("2027-04-01T14:00:00Z")
        self.assertEqual(sent, ["trip_cancelled"] * 3)


if __name__ == "__main__":
    unittest.main()
