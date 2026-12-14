import json
import os
import subprocess
import sys
import time
import unittest

from club import scheduler

from .harness import ROOT, ServiceTest


class LoginAndMembers(ServiceTest):
    def test_links_are_reusable_and_expire_after_seven_days(self):
        self.call("POST", "/login/request", {"email": "BOSS@example.org"})
        token = self.mail()[0]["body"].split("token=")[1].split()[0]
        self.later(days=6)
        for _ in range(2):
            self.call("POST", "/login", {"token": token})
        self.later(days=2)
        self.call("POST", "/login", {"token": token}, expect=401)

    def test_sessions_last_ninety_days(self):
        self.later(days=89)
        self.call("GET", "/trips", session=self.boss)
        self.later(days=2)
        self.call("GET", "/trips", session=self.boss, expect=401)

    def test_strangers_get_no_mail_and_the_same_answer(self):
        self.call("POST", "/login/request", {"email": "who@example.org"})
        self.assertEqual(self.mail(), [])

    def test_permissions(self):
        ann, bob = self.member("ann"), self.member("bob")
        trip = self.trip()
        self.call("GET", "/trips", expect=401)
        self.call("POST", "/trips", {}, ann.s, expect=403)
        self.call("GET", "/members", session=ann.s, expect=403)
        self.call("POST", f"/trips/{trip}/signup", {"member_id": bob.id}, ann.s, expect=403)

    def test_removal_logs_out_frees_places_and_can_be_undone(self):
        ann, bob = self.member("ann"), self.member("bob")
        trip = self.trip()
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.mail()
        self.call("DELETE", f"/members/{ann.id}", session=self.boss)
        self.assertEqual(self.kinds(), [("bob", "promoted")])
        self.call("GET", "/trips", session=ann.s, expect=401)
        again = self.call("POST", "/members", {"email": ann.email, "name": "Ann", "phone": ""},
                          self.boss, expect=201)
        self.assertEqual(again["id"], ann.id)

    def test_last_organiser_cannot_be_removed(self):
        self.call("DELETE", "/members/1", session=self.boss, expect=409)

    def test_bad_input_is_refused_with_json(self):
        for path, body in [("/members", {"email": "a b@x", "name": "A"}),
                           ("/members", {"email": "a@x.org", "name": "A\r\nBcc: y"}),
                           ("/trips", {"title": "T", "starts_at": "soon", "places": 1}),
                           ("/trips", {"title": "T", "starts_at": "2027-06-01T10:00:00Z",
                                       "places": True}),
                           ("/trips", {"title": "\ud800", "starts_at": "2027-06-01T10:00:00Z",
                                       "places": 1})]:
            self.assertIn("error", self.call("POST", path, body, self.boss, expect=400))
        self.assertEqual(self.raw(b"POST /login HTTP/1.1\r\nContent-Length: 3\r\n\r\n[1]")[0], 400)
        self.assertEqual(self.raw(b"HEADX / HTTP/1.1\r\n\r\n")[0], 501)
        self.call("GET", "/nothing", expect=404)


class Places(ServiceTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = (self.member(n) for n in
                                                  ("ann", "bob", "cat", "dan"))

    def test_waiting_list_moves_up_and_rejoiners_go_to_the_back(self):
        trip = self.trip()
        self.assertEqual(self.signup(trip, self.ann), {"status": "going"})
        self.assertEqual(self.signup(trip, self.bob), {"status": "waiting", "position": 1})
        self.signup(trip, self.cat)
        self.mail()
        self.dropout(trip, self.ann)
        self.assertIn(("bob", "promoted"), self.kinds())
        self.assertEqual(self.signup(trip, self.ann), {"status": "waiting", "position": 2})

    def test_late_window_offers_and_first_to_accept_wins(self):
        trip = self.trip()
        for person in (self.ann, self.bob, self.cat):
            self.signup(trip, person)
        self.clock("2027-05-19T12:00:00Z")
        self.tick()
        self.mail()
        self.dropout(trip, self.ann)
        self.assertEqual(self.kinds(), [("ann", "dropout"), ("bob", "offer"), ("cat", "offer")])
        self.tick()
        self.assertEqual(self.kinds(), [])
        # A newcomer joins the queue rather than jumping it.
        self.assertEqual(self.signup(trip, self.dan)["status"], "waiting")
        self.call("POST", f"/trips/{trip}/accept", {}, self.cat.s)
        self.call("POST", f"/trips/{trip}/accept", {}, self.bob.s, expect=409)

    def test_a_pair_is_passed_over_but_stays_first(self):
        trip = self.trip(places=2)
        self.signup(trip, self.ann)
        self.signup(trip, self.bob)
        self.signup(trip, self.cat, guest_name="Gus Bell")
        self.signup(trip, self.dan)
        self.dropout(trip, self.ann)
        view = self.view(trip)
        self.assertEqual([p["member_id"] for p in view["going"]], [self.bob.id, self.dan.id])
        self.assertEqual([p["member_id"] for p in view["waiting"]], [self.cat.id])
        self.dropout(trip, self.bob)
        self.dropout(trip, self.dan)
        self.assertEqual(self.view(trip)["places_taken"], 2)

    def test_guest_refused_when_full_leaves_booking_alone(self):
        trip = self.trip(places=2)
        self.signup(trip, self.ann)
        self.signup(trip, self.bob)
        self.call("POST", f"/trips/{trip}/signup", {"guest_name": "Gus"}, self.ann.s, expect=409)
        self.assertEqual(self.view(trip)["places_taken"], 2)
        self.dropout(trip, self.bob)
        self.signup(trip, self.ann, guest_name="Gus")
        self.assertEqual(self.view(trip)["places_taken"], 2)
        self.signup(trip, self.ann)  # not mentioning the guest keeps them
        self.assertEqual(self.view(trip)["places_taken"], 2)
        self.signup(trip, self.ann, guest_name=None)
        self.assertEqual(self.view(trip)["places_taken"], 1)

    def test_fewer_places_removes_nobody_and_more_places_move_people_up(self):
        trip = self.trip(places=2)
        for person in (self.ann, self.bob, self.cat):
            self.signup(trip, person)
        self.call("PATCH", f"/trips/{trip}", {"places": 1}, self.boss)
        self.assertEqual(self.view(trip)["places_taken"], 2)
        self.call("PATCH", f"/trips/{trip}", {"places": 3}, self.boss)
        self.assertEqual(self.view(trip)["places_taken"], 3)

    def test_moving_a_trip_out_of_the_late_window_moves_people_up(self):
        trip = self.trip()
        self.signup(trip, self.ann)
        self.signup(trip, self.bob)
        self.clock("2027-05-19T12:00:00Z")
        self.dropout(trip, self.ann)
        self.assertEqual(self.view(trip)["places_taken"], 0)
        self.call("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-30T10:00:00Z"}, self.boss)
        self.assertEqual(self.view(trip)["places_taken"], 1)

    def test_what_each_person_sees(self):
        mary = self.member("mary", "Mary O'Brien")
        trip = self.trip(places=3)
        self.signup(trip, mary, guest_name="Tom Brown")
        self.signup(trip, self.ann)
        seen = self.view(trip, self.ann)
        self.assertEqual(seen["going"], [{"name": "Mary O."}, {"name": "Tom B."}])
        self.assertNotIn("07700", json.dumps(seen))
        outsider = self.view(trip, self.bob)
        self.assertNotIn("going", outsider)
        self.assertEqual(outsider["places_taken"], 3)

    def test_organiser_can_act_for_a_member(self):
        trip = self.trip()
        self.mail()
        self.call("POST", f"/trips/{trip}/signup", {"member_id": self.ann.id}, self.boss)
        self.assertEqual(self.kinds(), [("ann", "signup")])
        self.call("POST", f"/trips/{trip}/dropout", {"member_id": self.ann.id}, self.boss)
        self.assertEqual(self.kinds(), [("ann", "dropout")])


class TimedWork(ServiceTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.member("ann"), self.member("bob")

    def test_reminder_at_nine_club_time_once(self):
        trip = self.trip(places=2)  # 20 May; British Summer Time
        self.signup(trip, self.ann)
        self.mail()
        self.clock("2027-05-18T07:59:59Z")
        self.tick()
        self.assertEqual(self.kinds(), [])
        self.clock("2027-05-18T08:00:00Z")
        self.tick()
        (reminder,) = self.mail()
        self.assertEqual(reminder["kind"], "reminder")
        self.assertIn("Thursday 20 May 2027 at 11:00", reminder["body"])
        # Late joiners are reminded at once; rejoining does not repeat it.
        self.signup(trip, self.bob)
        self.assertIn(("bob", "reminder"), self.kinds())
        self.dropout(trip, self.bob)
        self.signup(trip, self.bob)
        self.assertNotIn(("bob", "reminder"), self.kinds())

    def test_new_start_time_gets_a_new_reminder(self):
        trip = self.trip()
        self.signup(trip, self.ann)
        self.clock("2027-05-18T09:00:00Z")
        self.tick()
        self.mail()
        self.call("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-27T10:00:00Z"}, self.boss)
        self.assertEqual(self.kinds(), [("ann", "time_changed")])
        self.clock("2027-05-25T08:00:00Z")
        self.tick()
        self.assertEqual(self.kinds(), [("ann", "reminder")])

    def test_empty_place_alert_once_to_contacts(self):
        lee = self.member("lee", organiser=True)
        trip = self.trip()
        self.call("PATCH", f"/trips/{trip}", {"contacts": [lee.id]}, self.boss)
        self.signup(trip, self.ann)
        self.clock("2027-05-20T05:00:00Z")
        self.tick()
        self.mail()
        self.dropout(trip, self.ann)  # empties after the alert time: tell them at once
        self.assertIn(("lee", "empty_place"), self.kinds())
        self.tick()
        self.assertEqual(self.kinds(), [])

    def test_alert_with_no_contacts_goes_to_the_club(self):
        trip = self.trip()
        self.call("PATCH", f"/trips/{trip}", {"contacts": []}, self.boss)
        self.mail()
        self.clock("2027-05-20T04:00:00Z")
        self.tick()
        self.assertIn(("boss", "empty_place"), self.kinds())

    def test_cancelled_and_past_trips(self):
        cancelled, past = self.trip(), self.trip(starts_at="2027-05-02T10:00:00Z")
        self.signup(cancelled, self.ann)
        self.signup(cancelled, self.bob)
        self.mail()
        self.call("POST", f"/trips/{cancelled}/cancel", session=self.boss)
        self.assertEqual(self.kinds(), [("ann", "cancelled"), ("bob", "cancelled")])
        self.later(days=3)
        listed = self.call("GET", "/trips", session=self.ann.s)["trips"]
        self.assertEqual([(t["id"], t["cancelled"]) for t in listed], [(cancelled, True)])
        everything = self.call("GET", "/trips?past=true", session=self.ann.s)["trips"]
        self.assertEqual(len(everything), 2)
        self.call("POST", f"/trips/{past}/signup", {}, self.ann.s, expect=409)

    def test_the_scheduler_thread_needs_no_request(self):
        trip = self.trip()
        self.signup(trip, self.ann)
        self.mail()
        scheduler.start(self.app)
        self.clock("2027-05-18T08:00:00Z")
        time.sleep(1)
        self.assertEqual(self.kinds(), [("ann", "reminder")])
        # Leave the thread idle before the temporary folder goes.
        self.addCleanup(self.app._lock.acquire)


class Import(ServiceTest):
    def test_bulk_import_skips_known_and_reports_bad_rows(self):
        source = self.data / "members.csv"
        source.write_text("email,name,phone\nann@example.org,Ann,1\nboss@example.org,B,\nbad,X,\n")
        for added in (1, 0):
            done = subprocess.run(
                [sys.executable, str(ROOT / "import_members.py"), str(source)],
                env={**os.environ, "DATA_DIR": str(self.data)}, capture_output=True, text=True)
            self.assertIn(f"Added {added}", done.stdout, done.stderr)
            self.assertIn("Line 4", done.stderr)


if __name__ == "__main__":
    unittest.main()
