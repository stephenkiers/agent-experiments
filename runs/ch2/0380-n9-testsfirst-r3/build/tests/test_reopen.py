"""Change 7: put a cancelled trip back on."""
from unittest import mock

from tests.support import ClubTest

START = "2027-05-01T08:00:00Z"


class Reopen(ClubTest):
    def setUp(self):
        super().setUp()
        self.mary = self.member("Mary Oakes")
        self.ann = self.member("Ann Ash")
        self.bob = self.member("Bob Birch")
        self.walk = self.trip(places=2)
        self.signup(self.walk, self.mary)
        self.signup(self.walk, self.ann)
        self.signup(self.walk, self.bob)

    def cancel(self):
        self.call("POST", f"/trips/{self.walk}/cancel", who=self.boss)

    def reopen(self, who=None, expect=200, trip=None):
        return self.call("POST", f"/trips/{trip or self.walk}/reopen",
                         who=who or self.boss, expect=expect)

    def remove(self, who):
        self.call("DELETE", f"/members/{who['member_id']}", who=self.boss)

    def names(self, key):
        return [p["name"] for p in self.view(self.walk)[key]]

    def test_everyone_is_booked_as_before_and_told_once(self):
        before = self.view(self.walk)
        self.cancel()
        self.reopen()
        self.assertEqual(self.view(self.walk), before)
        self.assertEqual(sorted(m["to"] for m in self.mail("reopened")),
                         sorted(w["email"] for w in (self.mary, self.ann, self.bob)))
        self.assertIn("Hill walk", self.mail("reopened")[0]["body"])

    def test_not_cancelled_changes_and_sends_nothing(self):
        before, sent = self.view(self.walk), len(self.mail())
        self.reopen()
        self.clock("2027-05-02T08:00:00Z")
        self.boss = self.login("boss@club.example")
        sent = len(self.mail())
        self.reopen()
        self.assertEqual(len(self.mail()), sent)
        self.assertEqual(self.view(self.walk)["places_taken"], before["places_taken"])

    def test_second_click_sends_nothing(self):
        self.cancel()
        self.reopen()
        sent = len(self.mail())
        self.reopen()
        self.assertEqual(len(self.mail()), sent)

    def test_started_cancelled_trip_is_refused(self):
        self.cancel()
        self.clock(START)
        self.boss = self.login("boss@club.example")
        self.assertTrue(self.reopen(expect=409)["message"])
        self.assertTrue(self.view(self.walk)["cancelled"])
        self.assertEqual(self.mail("reopened"), [])

    def test_organisers_only_and_no_such_trip(self):
        self.cancel()
        self.reopen(self.mary, 403)
        self.reopen(trip=999, expect=404)
        self.assertTrue(self.view(self.walk)["cancelled"])

    def test_logged(self):
        self.cancel()
        self.reopen()
        entry = self.call("GET", "/log", who=self.boss)["log"][-1]
        self.assertEqual((entry["action"], entry["trip_id"]), ("trip_reopened", self.walk))

    def test_reminder_due_while_cancelled_goes_on_reopening(self):
        self.cancel()
        self.at("2027-04-29T12:00:00Z")
        self.assertEqual(self.mail("reminder"), [])
        self.reopen()
        self.assertEqual(len(self.mail("reminder")), 2)

    def test_reminder_already_sent_is_not_sent_again(self):
        self.at("2027-04-29T12:00:00Z")
        self.cancel()
        self.reopen()
        self.assertEqual(len(self.mail("reminder")), 2)

    def test_reminder_not_yet_sent_when_cancelled_is_not_lost(self):
        with mock.patch.object(self.app.mailer, "send", side_effect=OSError("down")):
            self.at("2027-04-29T12:00:00Z")
            self.cancel()
        self.reopen()
        self.assertEqual(len(self.mail("reminder")), 2)

    def test_unsent_cancellation_does_not_arrive_afterwards(self):
        with mock.patch.object(self.app.mailer, "send", side_effect=OSError("down")):
            self.cancel()
        self.reopen()
        self.at("2027-04-01T09:00:00Z")
        self.assertEqual(self.mail("cancelled"), [])
        self.assertEqual(len(self.mail("reopened")), 3)

    def test_member_removed_while_cancelled_stays_off(self):
        self.cancel()
        self.remove(self.mary)
        # Adding them again does not give the place back.
        self.call("POST", "/members", {"email": self.mary["email"], "name": "Mary Oakes",
                                       "phone": ""}, self.boss, 201)
        self.reopen()
        self.assertEqual(self.names("going"), ["Ann Ash", "Bob Birch"])
        self.assertEqual(self.names("waiting"), [])
        self.assertEqual(self.mail("reopened", self.mary["email"]), [])
        self.assertEqual(len(self.mail("promoted", self.bob["email"])), 1)

    def test_in_the_last_hours_the_waiting_list_stays_in_order(self):
        self.cancel()
        self.clock("2027-04-30T20:00:00Z")
        self.reopen()
        self.assertEqual(self.names("waiting"), ["Bob Birch"])
