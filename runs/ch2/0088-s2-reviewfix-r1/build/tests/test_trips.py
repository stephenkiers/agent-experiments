"""Reminders, cancelling, reopening, members and the log."""
from __future__ import annotations

from support import BOSS, ServiceTestCase


class Reminders(ServiceTestCase):
    def test_sent_once_across_restarts_and_again_for_a_new_time(self) -> None:
        trip, ann = self.trip(), self.member("Ann Archer")
        self.act(trip, "signup", ann)
        self.stop()
        self.clock("2027-05-18T08:00:00Z")  # 09:00 in London
        self.start()
        self.wait_for(lambda: len(self.mails("reminder")) == 1)

        later, bob = self.trip(starts="2027-05-25T08:00:00Z"), self.member("Bob Bell")
        self.act(later, "signup", bob)
        self.stop()
        self.start()
        # Bob's reminder shows the timed work has run since the restart.
        self.clock("2027-05-23T08:00:00Z")
        self.wait_for(lambda: len(self.mails("reminder", bob.email)) == 1)
        self.assertEqual(len(self.mails("reminder", ann.email)), 1)

        self.clock("2027-05-18T09:00:00Z")
        self.ok("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-19T08:00:00Z"})
        self.assertEqual(len(self.mails("reminder", ann.email)), 2)
        self.assertEqual(len(self.mails("trip_changed", ann.email)), 1)

    def test_late_signup_is_reminded_straight_away(self) -> None:
        trip, ann = self.trip(), self.member("Ann Archer")
        self.clock("2027-05-19T08:00:00Z")
        self.act(trip, "signup", ann)
        self.assertEqual(len(self.mails("reminder", ann.email)), 1)


class Cancelling(ServiceTestCase):
    def test_trip_stays_listed_and_members_are_told(self) -> None:
        trip, ann = self.trip(), self.member("Ann Archer")
        self.act(trip, "signup", ann)
        self.ok("POST", f"/trips/{trip}/cancel")
        self.assertTrue(self.ok("GET", "/trips", session=ann.session)["trips"][0]["cancelled"])
        self.assertEqual(len(self.mails("cancelled", ann.email)), 1)
        self.assertEqual(self.act(trip, "dropout", ann)[0], 409)

    def test_reopening_keeps_the_queue(self) -> None:
        trip = self.trip()
        ann, bob = self.members("Ann Archer", "Bob Bell")
        self.act(trip, "signup", ann)
        self.act(trip, "signup", bob)
        self.ok("POST", f"/trips/{trip}/cancel")
        self.ok("POST", f"/trips/{trip}/reopen")
        self.assertEqual((self.going(trip), self.waiting(trip)), ([ann.id], [bob.id]))
        self.assertEqual({m["to"] for m in self.mails("reopened")}, {ann.email, bob.email})


class Membership(ServiceTestCase):
    def test_removal_frees_the_place_without_emailing_them(self) -> None:
        trip = self.trip()
        ann, bob = self.members("Ann Archer", "Bob Bell")
        self.act(trip, "signup", ann)
        self.act(trip, "signup", bob)
        before = len(self.mails(to=ann.email))
        self.ok("DELETE", f"/members/{ann.id}")
        self.assertEqual(self.going(trip), [bob.id])
        self.assertEqual(len(self.mails(to=ann.email)), before)
        self.assertEqual(self.call("GET", "/trips", session=ann.session)[0], 401)

    def test_only_organisers_create_trips(self) -> None:
        ann = self.member("Ann Archer")
        self.assertEqual(self.call("POST", "/trips", {}, ann.session)[0], 403)

    def test_the_last_organiser_cannot_be_removed(self) -> None:
        self.assertEqual(self.call("DELETE", "/members/1", session=self.boss)[0], 409)

    def test_organiser_email_recovers_a_locked_out_club(self) -> None:
        self.ok("PATCH", "/members/1", {"email": "typo@example.org"})
        self.stop()
        self.start()
        self.boss = self.login(BOSS)
        self.assertTrue(self.ok("GET", "/me")["organiser"])

    def test_replies_go_to_a_current_organiser_after_the_first_leaves(self) -> None:
        trip = self.trip()
        dee = self.member("Dee Day", organiser=True)
        ann = self.member("Ann Archer")
        self.ok("DELETE", "/members/1", session=dee.session)
        self.ok("POST", f"/trips/{trip}/signup", {"member_id": ann.id}, dee.session)
        self.assertEqual(self.mails("added_going")[0]["reply_to"], [dee.email])


class Log(ServiceTestCase):
    def test_records_signups_and_cancellations(self) -> None:
        trip, ann = self.trip(), self.member("Ann Archer")
        self.act(trip, "signup", ann)
        self.ok("POST", f"/trips/{trip}/cancel")
        actions = [entry["action"] for entry in self.ok("GET", "/log")["log"]]
        self.assertEqual(actions[-2:], ["signup", "trip.cancel"])
