"""The main things the service does."""
from __future__ import annotations

import unittest

from tests.helpers import BOSS, ServiceTest


class CoreTest(ServiceTest):
    def test_freed_place_goes_to_first_waiting(self) -> None:
        ann, bob, cat = self.members("Ann", "Bob", "Cat")
        trip = self.trip()
        self.assertEqual(self.act(trip, "signup", ann)[1], {"status": "going"})
        self.assertEqual(self.act(trip, "signup", bob)[1], {"status": "waiting", "position": 1})
        self.assertEqual(self.act(trip, "signup", cat)[1], {"status": "waiting", "position": 2})
        self.act(trip, "dropout", ann)
        self.assertEqual([p["member_id"] for p in self.show(trip)["going"]], [bob.id])
        self.assertEqual(len(self.mail("promoted", bob.email)), 1)

    def test_party_that_does_not_fit_is_passed_over_but_stays_first(self) -> None:
        ann, bob, cat, dan = self.members("Ann", "Bob", "Cat", "Dan")
        trip = self.trip(places=2)
        self.act(trip, "signup", ann)
        self.act(trip, "signup", dan)
        self.act(trip, "signup", bob, guest_name="Gil")
        self.act(trip, "signup", cat)
        self.act(trip, "dropout", ann)
        self.assertEqual([p["member_id"] for p in self.show(trip)["going"]], [dan.id, cat.id])
        self.assertEqual(self.show(trip)["waiting"][0]["member_id"], bob.id)

    def test_late_place_is_offered_and_first_to_accept_gets_it(self) -> None:
        ann, bob, cat = self.members("Ann", "Bob", "Cat")
        trip = self.trip()
        for person in (ann, bob, cat):
            self.act(trip, "signup", person)
        self.clock("2027-04-30T09:00:00Z")
        self.act(trip, "dropout", ann)
        self.assertEqual(self.show(trip)["places_taken"], 0)
        self.assertEqual({m["to"] for m in self.mail("offer")}, {bob.email, cat.email})
        self.assertEqual(len(self.mail("late_place", BOSS)), 1)
        self.assertEqual(self.act(trip, "accept", cat)[1], {"status": "going"})
        self.assertEqual(self.act(trip, "accept", bob)[0], 409)

    def test_nothing_changes_after_the_start(self) -> None:
        [ann] = self.members("Ann")
        trip = self.trip()
        self.act(trip, "signup", ann)
        self.clock("2027-05-01T08:00:00Z")
        status, reply = self.act(trip, "dropout", ann)
        self.assertEqual(status, 409)
        self.assertIn("started", reply["error"])
        self.assertEqual(self.ok("GET", "/trips", who=self.boss)["trips"], [])
        self.assertEqual(len(self.ok("GET", "/trips?past=true", who=self.boss)["trips"]), 1)

    def test_reminder_at_nine_club_time_exactly_once(self) -> None:
        ann, bob = self.members("Ann", "Bob")
        trip = self.trip()
        self.act(trip, "signup", ann)
        self.act(trip, "signup", bob)
        self.clock("2027-04-29T07:59:00Z")  # 08:59 in London
        self.run_timers()
        self.assertEqual(self.mail("reminder"), [])
        self.clock("2027-04-29T08:00:00Z")
        self.run_timers()
        self.restart()
        self.run_timers()
        self.assertEqual([m["to"] for m in self.mail("reminder")], [ann.email])
        self.assertIn("09:00", self.mail("reminder")[0]["body"])
        self.act(trip, "dropout", ann)  # Bob is promoted after the reminder time
        self.assertEqual(len(self.mail("reminder", bob.email)), 1)

    def test_timer_threads_send_reminders_unprompted(self) -> None:
        [ann] = self.members("Ann")
        self.act(self.trip(), "signup", ann)
        self.app.start_timers()
        self.clock("2027-04-29T08:00:00Z")
        self.assertTrue(self.app.wait_for_tick(2))
        self.app.stop()  # waits for the mail thread to finish its pass
        self.restart()
        self.app.postman.deliver_due()
        self.assertEqual(len(self.mail("reminder", ann.email)), 1)

    def test_what_members_may_see(self) -> None:
        ann, mary, bob = (self.member(n) for n in ("Ann A", "Mary Olsen", "Bob B"))
        trip = self.trip(places=2)
        for person in (ann, mary, bob):
            self.act(trip, "signup", person)
        self.assertEqual(self.show(trip, ann.key)["going"], [{"name": "Mary O."}])
        outsider = self.show(trip, bob.key)
        self.assertNotIn("going", outsider)
        self.assertNotIn("waiting", outsider)
        self.assertEqual(self.call("GET", "/log", who=ann.key)[0], 403)

    def test_cancelling_tells_everyone_and_keeps_the_trip(self) -> None:
        ann, bob = self.members("Ann", "Bob")
        trip = self.trip()
        self.act(trip, "signup", ann)
        self.act(trip, "signup", bob)
        self.ok("POST", f"/trips/{trip}/cancel", {}, self.boss)
        self.assertEqual({m["to"] for m in self.mail("cancelled")}, {ann.email, bob.email})
        self.assertTrue(self.ok("GET", "/trips", who=ann.key)["trips"][0]["cancelled"])

    def test_removed_member_loses_access_and_place_without_mail(self) -> None:
        ann, bob = self.members("Ann", "Bob")
        trip = self.trip()
        self.act(trip, "signup", ann)
        self.act(trip, "signup", bob)
        before = len(self.mail(to=ann.email))
        self.ok("DELETE", f"/members/{ann.id}", who=self.boss)
        self.assertEqual(self.call("GET", "/trips", who=ann.key)[0], 401)
        self.assertEqual(self.show(trip)["going"][0]["member_id"], bob.id)
        self.assertEqual(len(self.mail(to=ann.email)), before)
        actions = [e["action"] for e in self.ok("GET", "/log", who=self.boss)["entries"]]
        self.assertIn("removed member", actions)

    def test_last_organiser_and_duplicate_addresses(self) -> None:
        self.assertEqual(self.call("DELETE", "/members/1", who=self.boss)[0], 409)
        self.assertEqual(self.call("POST", "/members", {
            "email": " BOSS@example.org ", "name": "Again"}, self.boss)[0], 409)

    def test_login_links_are_limited_and_reveal_nothing(self) -> None:
        for _ in range(5):
            self.assertEqual(self.call("POST", "/login/request", {"email": BOSS}), (200, {}))
        self.assertEqual(self.call("POST", "/login/request", {"email": "x@y.org"}), (200, {}))
        self.assertEqual(len(self.mail("login")), 3)  # one was used by setUp


if __name__ == "__main__":
    unittest.main()
