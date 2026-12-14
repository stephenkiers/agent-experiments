"""End-to-end rules, run without a network: python3 -m unittest discover tests"""
import json
import os
import shutil
import sys
import tempfile
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from club import api  # noqa: E402
from club.app import App  # noqa: E402

START = "2027-05-10T08:00:00Z"


class ServiceTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        self.at("2027-05-01T12:00:00Z")
        self.start()
        self.org = self.login("boss@example.com")

    def start(self, sender=None):
        self.app = App(self.dir, "boss@example.com", sender)
        self.addCleanup(self.app.db.close)

    def at(self, when):
        with open(os.path.join(self.dir, "now.txt"), "w") as handle:
            handle.write(when)

    def call(self, method, path, session=None, body=None, expect=None):
        status, reply = api.handle(self.app, method, path, session and f"Bearer {session}",
                                   json.dumps(body or {}).encode())
        if expect is None:
            self.assertLess(status, 300, reply)
        else:
            self.assertEqual(status, expect, reply)
        return reply

    def mail(self, kind=None, to=None):
        folder = os.path.join(self.dir, "outbox")
        found = []
        for name in sorted(os.listdir(folder)):
            with open(os.path.join(folder, name)) as handle:
                message = json.load(handle)
            if kind in (None, message["kind"]) and to in (None, message["to"]):
                found.append(message)
        return found

    def login(self, email):
        self.call("POST", "/login/request", body={"email": email})
        token = self.mail("login", email)[-1]["body"].split("token=")[1].split()[0]
        return self.call("POST", "/login", body={"token": token})["session"]

    def member(self, first):
        email = f"{first}@example.com"
        made = self.call("POST", "/members", self.org,
                         {"email": email, "name": f"{first.title()} Smith", "phone": "1"})
        return types.SimpleNamespace(id=made["id"], email=email, session=self.login(email))

    def trip(self, places=1, starts_at=START):
        return self.call("POST", "/trips", self.org,
                         {"title": "Hills", "starts_at": starts_at, "places": places})["id"]

    def signup(self, who, trip, **body):
        return self.call("POST", f"/trips/{trip}/signup", who.session, body)

    def dropout(self, who, trip, **body):
        return self.call("POST", f"/trips/{trip}/dropout", who.session, body)

    def view(self, who, trip):
        return self.call("GET", f"/trips/{trip}", who.session)

    def test_waiting_list_moves_up_and_dropout_can_repeat(self):
        ann, bob = self.member("ann"), self.member("bob")
        trip = self.trip()
        self.assertEqual(self.signup(ann, trip), {"status": "going"})
        self.assertEqual(self.signup(bob, trip), {"status": "waiting", "position": 1})
        self.dropout(ann, trip)
        self.assertEqual(self.dropout(ann, trip), {"status": "not_going"})
        self.assertEqual(self.view(bob, trip)["me"], {"status": "going"})
        self.assertEqual(len(self.mail("promoted", bob.email)), 1)

    def test_pair_is_passed_over_but_stays_first(self):
        ann, bob, cat, dan = (self.member(n) for n in ("ann", "bob", "cat", "dan"))
        trip = self.trip(places=2)
        self.signup(ann, trip)
        self.signup(bob, trip)
        self.signup(cat, trip, guest_name="Guest")
        self.signup(dan, trip)
        self.dropout(ann, trip)
        self.assertEqual(self.view(cat, trip)["me"], {"status": "waiting", "position": 1})
        self.assertEqual(self.view(dan, trip)["me"], {"status": "going"})
        self.assertEqual(self.view(dan, trip)["going"], [{"name": "Bob S."}])

    def test_late_place_is_offered_then_first_to_accept_takes_it(self):
        ann, bob, cat = (self.member(n) for n in ("ann", "bob", "cat"))
        trip = self.trip()
        for person in (ann, bob, cat):
            self.signup(person, trip)
        self.at("2027-05-09T12:00:00Z")
        self.dropout(ann, trip)
        self.assertEqual(self.view(bob, trip)["me"], {"status": "offered"})
        self.assertEqual(len(self.mail("place_offered")), 2)
        self.call("POST", f"/trips/{trip}/accept", cat.session)
        self.assertEqual(len(self.mail("place_taken", bob.email)), 1)
        refused = self.call("POST", f"/trips/{trip}/accept", bob.session, expect=409)
        self.assertEqual(refused["error"], "place_gone")

    def test_empty_place_alert_is_sent_once(self):
        ann, bob = self.member("ann"), self.member("bob")
        trip = self.trip()
        self.signup(ann, trip)
        self.signup(bob, trip)
        self.at("2027-05-09T12:00:00Z")
        self.dropout(ann, trip)
        self.assertEqual(self.mail("empty_place"), [])
        self.at("2027-05-10T02:00:00Z")
        self.app.run_timed_work()
        self.app.run_timed_work()
        self.app.deliver_soon()
        self.assertEqual(len(self.mail("empty_place")), 1)

    def test_reminder_at_nine_club_time_once_even_after_restart(self):
        ann = self.member("ann")
        self.signup(ann, self.trip())
        for when, expected in (("2027-05-08T07:59:00Z", 0), ("2027-05-08T08:00:00Z", 1)):
            self.at(when)  # 09:00 in London is 08:00 UTC in May
            self.app.run_timed_work()
            self.app.deliver_soon()
            self.assertEqual(len(self.mail("reminder")), expected)
        self.start()
        self.app.run_timed_work()
        self.app.deliver_soon()
        self.assertEqual(len(self.mail("reminder")), 1)

    def test_failed_mail_is_listed_retried_and_does_not_stop_a_signup(self):
        ann = self.member("ann")
        trip = self.trip()
        sent = []

        def send(message):
            if not sent:
                sent.append(None)
                raise OSError("mail service down")
            sent.append(message)

        sys.modules["flaky_sender"] = types.SimpleNamespace(send=send)
        self.addCleanup(sys.modules.pop, "flaky_sender")
        self.start("flaky_sender")
        self.assertEqual(self.signup(ann, trip), {"status": "going"})
        self.app.mailer.deliver_due(self.app.context)
        failed = self.call("GET", "/mail/failures", self.org)["failures"]
        self.assertEqual([(f["kind"], f["retrying"]) for f in failed], [("going", True)])
        self.at("2027-05-01T12:01:00Z")
        self.app.mailer.deliver_due(self.app.context)
        self.assertEqual(sent[-1]["to"], ann.email)
        self.assertEqual(self.call("GET", "/mail/failures", self.org)["failures"], [])

    def test_removal_passes_place_on_and_erasing_keeps_history(self):
        ann, bob = self.member("ann"), self.member("bob")
        trip = self.trip()
        self.signup(ann, trip)
        self.signup(bob, trip)
        self.call("POST", f"/members/{ann.id}/erase", self.org)
        self.call("GET", "/me", ann.session, expect=401)
        self.assertEqual(self.view(bob, trip)["me"], {"status": "going"})
        log = self.call("GET", "/log", self.org)["log"]
        self.assertNotIn(ann.email, json.dumps(log))
        self.assertIn("Former member", json.dumps(log))

    def test_last_organiser_and_login_limit(self):
        self.call("DELETE", "/members/1", self.org, expect=409)
        for _ in range(5):
            self.call("POST", "/login/request", body={"email": " Boss@Example.com "})
        self.assertEqual(len(self.mail("login")), 3)


if __name__ == "__main__":
    unittest.main()
