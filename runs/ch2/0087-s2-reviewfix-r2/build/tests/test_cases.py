"""The awkward cases: outages, mistakes and changes of mind."""
from __future__ import annotations

import json
import sqlite3
import unittest

from tests.helpers import BOSS, ServiceTest

LATE = "2027-04-30T09:00:00Z"
REMINDING = "2027-04-29T08:00:00Z"


class StaleMailTest(ServiceTest):
    def test_outdated_mail_is_not_sent_after_an_outage(self) -> None:
        ann, bob = self.members("Ann", "Bob")
        trip = self.trip()
        self.act(trip, "signup", ann)
        self.act(trip, "signup", bob)
        self.break_mail()
        self.act(trip, "dropout", ann)  # Bob's "promoted" cannot be sent
        self.act(trip, "dropout", bob)
        self.mend_mail()
        self.clock("2027-04-01T09:00:00Z")
        self.run_timers()
        self.assertEqual(self.mail("promoted"), [])
        self.assertEqual(len(self.mail("dropped", bob.email)), 1)

    def test_removing_a_guest_that_promotes_sends_one_email(self) -> None:
        ann, bob = self.members("Ann", "Bob")
        trip = self.trip(places=2)
        self.act(trip, "signup", ann)
        self.act(trip, "signup", bob, guest_name="Gil")
        self.act(trip, "dropout", bob, guest_only=True)
        self.assertEqual(len(self.mail("promoted", bob.email)), 1)
        self.assertEqual(self.mail("booking_changed", bob.email), [])


class GuestTest(ServiceTest):
    def test_late_guest_cannot_take_an_offered_place(self) -> None:
        ann, bob, cat = self.members("Ann", "Bob", "Cat")
        trip = self.trip(places=2)
        for person in (ann, bob, cat):
            self.act(trip, "signup", person)
        self.clock(LATE)
        self.act(trip, "dropout", bob)
        self.assertEqual(self.act(trip, "signup", ann, guest_name="Gil")[0], 409)

    def test_only_parties_that_fit_are_offered_a_late_place(self) -> None:
        ann, bob, cat = self.members("Ann", "Bob", "Cat")
        trip = self.trip()
        self.act(trip, "signup", ann)
        self.act(trip, "signup", bob, guest_name="Gil")
        self.act(trip, "signup", cat)
        self.clock(LATE)
        self.act(trip, "dropout", ann)
        self.assertEqual([m["to"] for m in self.mail("offer")], [cat.email])

    def test_guest_can_be_replaced_on_a_full_trip(self) -> None:
        ann, bob = self.members("Ann", "Bob")
        trip = self.trip(places=2)
        self.act(trip, "signup", ann, guest_name="Gil")
        self.act(trip, "signup", bob)
        self.assertEqual(self.act(trip, "signup", ann, guest_name="Hal")[0], 409)
        reply = self.act(trip, "signup", ann, guest_name="Hal", replace_guest=True)
        self.assertEqual(reply[1], {"status": "going"})
        self.assertEqual(self.show(trip)["going"][0]["guests"], ["Hal"])
        self.assertEqual(self.show(trip)["waiting"][0]["member_id"], bob.id)


class ReminderTest(ServiceTest):
    def test_new_reminder_after_rejoining_or_moving_back(self) -> None:
        [ann] = self.members("Ann")
        trip = self.trip()
        self.act(trip, "signup", ann)
        self.clock(REMINDING)
        self.run_timers()
        self.act(trip, "dropout", ann)
        self.act(trip, "signup", ann)
        self.assertEqual(len(self.mail("reminder")), 2)
        self.change(trip, starts_at="2027-06-01T08:00:00Z")
        self.change(trip, starts_at="2027-05-01T08:00:00Z")
        self.run_timers()
        self.assertEqual(len(self.mail("reminder")), 3)

    def test_early_walk_on_the_morning_setting_is_reminded_the_day_before(self) -> None:
        (self.data / "config.json").write_text(json.dumps({"reminder_days": 0}))
        [ann] = self.members("Ann")
        self.act(self.trip(starts_at="2027-05-01T07:00:00Z"), "signup", ann)
        self.clock(LATE)
        self.run_timers()
        self.assertEqual(len(self.mail("reminder", ann.email)), 1)

    def test_changed_details_are_emailed(self) -> None:
        ann, bob = self.members("Ann", "Bob")
        trip = self.trip(details="Meet at the church")
        self.act(trip, "signup", ann)
        self.act(trip, "signup", bob)
        self.change(trip, details="Meet at the station")
        sent = self.mail("trip_changed")
        self.assertEqual({m["to"] for m in sent}, {ann.email, bob.email})
        self.assertIn("station", sent[0]["body"])


class FailedMailTest(ServiceTest):
    def give_up(self) -> None:
        for day in ("02", "06"):
            self.clock(f"2027-04-{day}T08:00:00Z")
            self.run_timers()

    def test_given_up_mail_alerts_and_can_be_retried_or_dismissed(self) -> None:
        [ann] = self.members("Ann")
        trip = self.trip()
        self.break_mail()
        self.act(trip, "signup", ann)
        self.give_up()
        lost = self.failures()
        self.assertTrue(lost[0]["gave_up"])
        self.mend_mail()
        self.clock("2027-04-06T10:00:00Z")
        self.run_timers()
        self.assertTrue(self.mail("alert", BOSS))
        self.ok("POST", f"/mail/failures/{lost[0]['id']}/retry", {}, self.boss)
        self.assertEqual(len(self.mail("going", ann.email)), 1)
        for failure in self.failures():
            self.ok("POST", f"/mail/failures/{failure['id']}/dismiss", {}, self.boss)
        self.assertEqual(self.failures(), [])

    def test_correcting_an_address_sends_the_lost_mail(self) -> None:
        [ann] = self.members("Ann")
        trip = self.trip()
        self.break_mail()
        self.act(trip, "signup", ann)
        self.give_up()
        self.mend_mail()
        self.ok("PATCH", f"/members/{ann.id}", {"email": "right@example.org"}, self.boss)
        self.assertEqual(len(self.mail("going", "right@example.org")), 1)

    def test_broken_template_holds_the_mail_until_fixed(self) -> None:
        from club import templates
        [ann] = self.members("Ann")
        trip = self.trip()
        real = templates.FOLDER
        broken = self.data / "templates"
        broken.mkdir()
        (broken / "going.txt").write_text("Subject: hello\n\n$nmae\n")
        templates.FOLDER = broken
        self.addCleanup(setattr, templates, "FOLDER", real)
        self.assertEqual(self.act(trip, "signup", ann)[0], 200)
        self.assertIn("$nmae", self.failures()[0]["error"])
        templates.FOLDER = real
        self.clock("2027-04-01T09:00:00Z")
        self.run_timers()
        self.assertEqual(len(self.mail("going", ann.email)), 1)


class MembershipTest(ServiceTest):
    def test_removal_can_be_previewed_and_undone_with_queue_order(self) -> None:
        ann, bob, cat = self.members("Ann", "Bob", "Cat")
        trip = self.trip()
        for person in (ann, bob, cat):
            self.act(trip, "signup", person)
        preview = self.ok("GET", f"/members/{bob.id}/removal", who=self.boss)["bookings"]
        self.assertEqual((preview[0]["status"], preview[0]["position"]), ("waiting", 1))
        self.ok("DELETE", f"/members/{bob.id}", who=self.boss)
        self.ok("POST", "/members", {"email": bob.email, "name": "Bob Smith"}, self.boss)
        reply = self.ok("POST", f"/trips/{trip}/signup",
                        {"member_id": bob.id, "restore": True}, self.boss)
        self.assertEqual(reply, {"status": "waiting", "position": 1})

    def test_hidden_choice_survives_removal(self) -> None:
        [ann] = self.members("Ann")
        self.ok("PATCH", f"/members/{ann.id}", {"hidden": True}, ann.key)
        self.ok("DELETE", f"/members/{ann.id}", who=self.boss)
        self.ok("POST", "/members", {"email": ann.email, "name": "Ann Smith"}, self.boss)
        listed = self.ok("GET", "/members", who=self.boss)["members"]
        self.assertTrue(next(m for m in listed if m["id"] == ann.id)["hidden"])

    def test_restart_recovers_from_a_mistyped_organiser_address(self) -> None:
        self.ok("PATCH", "/members/1", {"email": "tpyo@example.org"}, self.boss)
        self.restart()
        self.assertTrue(self.ok("GET", "/members", who=self.login(BOSS))["total"])

    def test_restart_does_not_bring_back_a_removed_first_organiser(self) -> None:
        second = self.ok("POST", "/members", {
            "email": "two@example.org", "name": "Two", "organiser": True}, self.boss)
        key = self.login("two@example.org")
        self.ok("DELETE", "/members/1", who=key)
        trip = self.ok("POST", "/trips", {
            "title": "t", "starts_at": "2027-05-01T08:00:00Z", "places": 1,
            "contacts": []}, key)["id"]
        self.restart()
        self.ok("POST", f"/trips/{trip}/signup", {"member_id": second["id"]}, key)
        self.assertEqual(self.mail("going")[0]["reply_to"], ["two@example.org"])
        self.assertEqual(self.call("GET", "/trips", who=self.boss)[0], 401)


class SettingsAndSafetyTest(ServiceTest):
    def test_bad_settings_keep_the_last_good_ones_and_alert(self) -> None:
        config = self.data / "config.json"
        config.write_text(json.dumps({"late_window_hours": 48}))
        self.run_timers()
        config.write_text('{"late_window_hour": 1}')
        self.run_timers()
        self.run_timers()
        self.assertEqual(len(self.mail("alert", BOSS)), 1)
        self.restart()
        self.assertEqual(self.app.config.load().late_window_hours, 48)

    def test_no_login_token_is_kept_in_the_database(self) -> None:
        token = self.token(BOSS)
        conn = sqlite3.connect(self.data / "club.db")
        self.addCleanup(conn.close)
        self.assertNotIn(token, "\n".join(conn.iterdump()))

    def test_unreadable_clock_is_refused_not_guessed(self) -> None:
        self.clock("half past nine")
        status, reply = self.call("GET", "/trips", who=self.boss)
        self.assertEqual(status, 503)
        self.assertIn("request_id", reply)

    def test_bad_input_is_refused(self) -> None:
        good = {"title": "x", "starts_at": "2027-05-01T08:00:00Z", "places": 1}
        for body in ({**good, "starts_at": "soon"}, {**good, "places": True},
                     {**good, "title": ""}, {**good, "plcaes": 2},
                     {**good, "title": "\ud800"}, [1]):
            self.assertEqual(self.call("POST", "/trips", body, self.boss)[0], 400, body)
        self.assertEqual(self.call("GET", "/log?limit=0", who=self.boss)[0], 400)
        self.assertEqual(self.call("GET", "/trips", who="x" * 5000)[0], 401)

    def test_log_pages_backwards_from_the_newest(self) -> None:
        self.members("Ann", "Bob", "Cat")
        newest = self.ok("GET", "/log?limit=2", who=self.boss)
        older = self.ok(
            "GET", f"/log?limit=2&before={newest['next_before']}", who=self.boss)
        self.assertLess(older["entries"][-1]["id"], newest["entries"][0]["id"])


if __name__ == "__main__":
    unittest.main()
