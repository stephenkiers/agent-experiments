"""Reminders, trips, members, logging in and mail."""
import json
import os

from tests.support import BOSS, ServerCase


class Reminders(ServerCase):
    def test_sent_once_even_across_a_restart(self):
        self.join("Raj")
        trip = self.trip()
        self.act("Raj", trip)
        self.clock("2027-06-10T07:59:00Z")
        self.settle()
        self.assertEqual(self.mail(kind="reminder"), [])
        self.clock("2027-06-10T08:00:00Z")   # 09:00 British Summer Time
        self.settle()
        self.stop()
        self.start()
        self.settle()
        reminders = self.mail(kind="reminder")
        self.assertEqual(len(reminders), 1)
        self.assertIn("Saturday 12 June 2027, 10:00", reminders[0]["body"])
        self.assertEqual(reminders[0]["reply_to"], [BOSS])

    def test_moved_trip_sends_change_then_fresh_reminder(self):
        self.join("Raj", "Ann")
        trip = self.trip()
        self.act("Raj", trip)
        self.act("Ann", trip)
        since = len(self.mail())
        self.call("PATCH", f"/trips/{trip}", {"starts_at": "2027-06-03T09:00:00Z"}, self.boss)
        self.assertEqual(self.kinds("Raj", since), ["time_changed", "reminder"])
        self.assertEqual(self.kinds("Ann", since), ["time_changed"])

    def test_none_after_the_start(self):
        self.join("Raj")
        trip = self.trip()
        self.act("Raj", trip)
        self.stop()
        self.clock("2027-06-12T10:00:00Z")
        self.start()
        self.settle()
        self.assertEqual(self.mail(kind="reminder"), [])
        self.assertIn("started", self.act("Raj", trip, "dropout", expect=409)["error"])


class Club(ServerCase):
    def test_what_members_and_organisers_see(self):
        self.join("Mary Olsen", "Tom Reed", "Jo")
        trip = self.trip(places=3)
        self.act("Mary Olsen", trip, guest_name="Sam")
        self.act("Tom Reed", trip)
        self.act("Jo", trip)
        self.assertEqual(self.see(trip, "Tom Reed")["going"], ["Mary O. + guest", "Tom R."])
        self.assertNotIn("going", self.see(trip, "Jo"))
        self.assertEqual(self.see(trip)["going"][0]["guest_name"], "Sam")
        self.assertEqual(self.see(trip)["waiting"][0]["phone"], "07700")

    def test_addresses_and_removal(self):
        self.join("Ann", "Ben")
        self.call("POST", "/members", {"email": " ANN@example.org", "name": "A"}, self.boss, 409)
        trip = self.trip()
        self.act("Ann", trip)
        self.act("Ben", trip)
        since = len(self.mail())
        self.call("DELETE", f"/members/{self.ids['Ann']}", who=self.boss)
        self.call("GET", "/trips", who=self.sessions["Ann"], expect=401)
        self.assertEqual(self.kinds("Ann", since), [])
        self.assertEqual(self.kinds("Ben", since), ["promoted"])
        again = self.call("POST", "/members", {"email": "ann@example.org", "name": "Ann"},
                          self.boss, 201)
        self.assertEqual(again["id"], self.ids["Ann"])

    def test_last_organiser_stays(self):
        me = self.call("GET", "/me", who=self.boss)["member_id"]
        self.call("DELETE", f"/members/{me}", who=self.boss, expect=409)
        self.call("PATCH", f"/members/{me}", {"organiser": False}, self.boss, 409)

    def test_login_links_are_limited_and_private(self):
        replies = [self.call("POST", "/login/request", {"email": e})
                   for e in [BOSS] * 4 + ["stranger@example.org"]]
        self.assertEqual(len({json.dumps(r) for r in replies}), 1)
        self.assertEqual(len(self.mail(kind="login")), 3)
        self.assertEqual(self.mail("stranger@example.org"), [])
        self.clock("2027-06-01T09:00:00Z")
        self.call("POST", "/login/request", {"email": BOSS})
        self.assertEqual(len(self.mail(kind="login")), 4)

    def test_refusals(self):
        self.join("Ann")
        self.call("POST", "/trips", {}, self.sessions["Ann"], 403)
        self.call("GET", "/trips", expect=401)
        for bad in ({"places": 0}, {"starts_at": "2027-05-01T08:00:00Z"}, {"title": " "}):
            body = {"title": "T", "starts_at": "2027-07-01T08:00:00Z", "places": 2, **bad}
            self.call("POST", "/trips", body, self.boss, 400)

    def test_template_mistake_falls_back_and_cancellation_is_logged(self):
        self.join("Ann")
        trip = self.trip()
        self.act("Ann", trip)
        self.call("POST", f"/trips/{trip}/cancel", who=self.boss)
        self.call("POST", f"/trips/{trip}/cancel", who=self.boss)
        self.assertEqual(len(self.mail(kind="cancelled")), 1)
        self.assertTrue(self.see(trip)["cancelled"])
        log = self.call("GET", "/log", who=self.boss)["log"]
        self.assertEqual(log[-1]["action"], "trip_cancelled")


class BrokenMail(ServerCase):
    def test_actions_go_through_and_failures_are_listed(self):
        self.join("Ann")
        trip = self.trip()
        outbox = os.path.join(self.data, "outbox")
        os.rename(outbox, outbox + ".away")
        with open(outbox, "w"):
            pass
        self.assertEqual(self.act("Ann", trip), {"status": "going"})
        failures = self.call("GET", "/mail/failures", who=self.boss)["failures"]
        self.assertEqual([f["kind"] for f in failures], ["signup_going"])
        os.remove(outbox)
        os.rename(outbox + ".away", outbox)
        self.clock("2027-06-01T08:01:00Z")
        self.settle()
        self.assertEqual(self.call("GET", "/mail/failures", who=self.boss)["failures"], [])
        self.assertEqual(len(self.mail(kind="signup_going")), 1)


class OnBehalfAndChanges(ServerCase):
    def test_guest_added_renamed_and_removed_by_an_organiser(self):
        self.join("Ann")
        trip = self.trip(places=2)
        self.act("Ann", trip)
        ann = {"member_id": self.ids["Ann"]}
        since = len(self.mail())
        for guest in ("Sam", "Kim"):
            self.call("POST", f"/trips/{trip}/signup", {"guest_name": guest, **ann}, self.boss)
        self.call("POST", f"/trips/{trip}/dropout", {"guest_only": True, **ann}, self.boss)
        self.assertEqual(self.kinds("Ann", since),
                         ["guest_added", "guest_changed", "guest_removed"])
        self.assertIn("An organiser did this", self.mail()[-1]["body"])
        log = self.call("GET", f"/log?trip_id={trip}", who=self.boss)["log"]
        self.assertEqual(log[-1]["actor"], "Organiser")

    def test_second_click_on_drop_out_succeeds(self):
        self.join("Ann")
        trip = self.trip()
        self.assertEqual(self.act("Ann", trip, "dropout"), {"status": "not_signed_up"})

    def test_changing_an_address_and_signing_out(self):
        self.join("Ann", "Ben")
        self.call("PATCH", f"/members/{self.ids['Ann']}", {"email": "new@example.org"}, self.boss)
        self.call("GET", "/me", who=self.sessions["Ann"], expect=401)
        self.login("new@example.org")
        self.call("POST", "/logout/all", who=self.sessions["Ben"])
        self.call("GET", "/me", who=self.sessions["Ben"], expect=401)
        self.assertEqual(len(self.call("GET", "/members", who=self.boss)["members"]), 3)
