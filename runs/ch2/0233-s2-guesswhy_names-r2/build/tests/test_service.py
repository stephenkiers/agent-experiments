"""Tests drive the application in-process through the same `dispatch` the HTTP handler uses
(no sockets, so they also run where local ports are blocked).  Run: python3 -m unittest discover tests"""

import glob
import json
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from club import api, app  # noqa: E402

BOSS = "boss@club.test"


class Service(unittest.TestCase):
    def setUp(self):
        self.data = tempfile.mkdtemp()
        self.set_clock("2027-05-01T08:00:00Z")
        self.ctx = app.build(self.data, BOSS)
        self.boss = self.login(BOSS)

    def tearDown(self):
        shutil.rmtree(self.data, ignore_errors=True)

    def restart(self):
        self.ctx = app.build(self.data, BOSS)

    def tick(self):
        """What the scheduler thread does every half second."""
        with self.ctx.transaction():
            pass

    def set_clock(self, iso):
        with open(os.path.join(self.data, "now.txt"), "w") as f:
            f.write(iso)

    def call(self, method, path, body=None, session=None):
        raw = json.dumps(body if body is not None else {})
        return api.dispatch(self.ctx, method, path, "Bearer " + session if session else None, raw)

    def mails(self, kind=None, to=None):
        out = []
        for p in sorted(glob.glob(os.path.join(self.data, "outbox", "*.json"))):
            with open(p) as f:
                m = json.load(f)
            if (kind is None or m["kind"] == kind) and (to is None or m["to"] == to):
                out.append(m)
        return out

    def login(self, email):
        before = len(self.mails("login", email))
        self.assertEqual(self.call("POST", "/login/request", {"email": email})[0], 200)
        mail = self.mails("login", email)[before]
        token = mail["body"].split("token=")[1].split()[0]
        status, body = self.call("POST", "/login", {"token": token})
        self.assertEqual(status, 200)
        return body["session"]

    def member(self, name, email=None, organiser=False):
        email = email or name.lower().replace(" ", ".") + "@club.test"
        status, body = self.call("POST", "/members", {"email": email, "name": name, "phone": "07" + name,
                                                       "organiser": organiser}, self.boss)
        self.assertEqual(status, 201, body)
        return body["id"], self.login(email)

    def trip(self, places=2, starts="2027-05-10T10:00:00Z", **extra):
        status, body = self.call("POST", "/trips", dict(title="Ridge walk", starts_at=starts, places=places, **extra),
                                 self.boss)
        self.assertEqual(status, 201, body)
        return body["id"]

    def wait_for(self, fn):
        self.tick()
        return fn()

    # ---- tests ----
    def test_login_and_privacy(self):
        self.assertEqual(self.call("POST", "/login/request", {"email": "nobody@x.test"}), (200, {}))
        self.assertEqual(self.mails("login", "nobody@x.test"), [])
        self.assertEqual(self.call("GET", "/trips")[0], 401)
        self.assertEqual(self.call("POST", "/login", {"token": "nope"})[0], 401)
        for _ in range(4):
            self.call("POST", "/login/request", {"email": "  BOSS@club.test "})
        self.assertEqual(len(self.mails("login", BOSS)), 3)  # one at setUp login + 2 more allowed this hour

    def test_members_rules(self):
        mid, _ = self.member("Mary O'Brien", "mary@club.test")
        self.assertEqual(self.call("POST", "/members", {"email": " MARY@club.test", "name": "x", "phone": "1"}, self.boss)[0], 409)
        _, s = self.member("Bob")
        self.assertEqual(self.call("POST", "/trips", {}, s)[0], 403)
        # last organiser protected
        status, body = self.call("PATCH", "/members/1", {"organiser": False}, self.boss)
        self.assertEqual(status, 409)
        self.assertTrue(body["message"].endswith("."))
        self.assertEqual(self.call("DELETE", "/members/1", None, self.boss)[0], 409)
        # remove and restore keeps id
        self.assertEqual(self.call("DELETE", "/members/%d" % mid, None, self.boss)[0], 200)
        self.assertEqual(self.call("POST", "/members", {"email": "mary@club.test", "name": "Mary", "phone": "1"}, self.boss),
                         (201, {"id": mid}))

    def test_signup_waiting_promotion(self):
        t = self.trip(places=2)
        a, sa = self.member("Ann Able")
        b, sb = self.member("Bob Baker")
        c, sc = self.member("Cy Day")
        self.assertEqual(self.call("POST", "/trips/%d/signup" % t, {}, sa), (200, {"status": "going"}))
        self.assertEqual(self.call("POST", "/trips/%d/signup" % t, {"guest_name": "Guy"}, sb),
                         (200, {"status": "waiting", "position": 1}))
        self.assertEqual(self.call("POST", "/trips/%d/signup" % t, {}, sc), (200, {"status": "going"}))
        # guest on full trip refused, booking unchanged
        self.assertEqual(self.call("POST", "/trips/%d/signup" % t, {"guest_name": "G"}, sc)[0], 409)
        _, view = self.call("GET", "/trips/%d" % t, None, sc)
        self.assertEqual(view["going"], [{"name": "Ann A."}, {"name": "Cy D."}])
        self.assertEqual(view["places_taken"], 2)
        _, view = self.call("GET", "/trips/%d" % t, None, sb)
        self.assertNotIn("going", view)
        self.assertEqual(view["me"], {"status": "waiting", "position": 1})
        _, view = self.call("GET", "/trips/%d" % t, None, self.boss)
        self.assertEqual([w["guest_name"] for w in view["waiting"]], ["Guy"])
        # one place frees: Bob needs two so is passed over; a later single would take it
        self.call("POST", "/trips/%d/dropout" % t, {}, sa)
        self.assertEqual(self.call("GET", "/trips/%d" % t, None, sb)[1]["me"]["status"], "waiting")
        self.call("POST", "/trips/%d/dropout" % t, {}, sc)
        self.assertEqual(self.call("GET", "/trips/%d" % t, None, sb)[1]["me"], {"status": "going"})
        self.assertEqual(len(self.mails("promotion", "bob.baker@club.test")), 1)
        # organiser acting for someone
        status, body = self.call("POST", "/trips/%d/signup" % t, {"member_id": a}, sa)
        self.assertEqual(status, 200)
        self.assertEqual(self.call("POST", "/trips/%d/signup" % t, {"member_id": c}, sa)[0], 403)
        self.assertEqual(self.call("POST", "/trips/%d/signup" % t, {"member_id": c}, self.boss)[1]["status"], "waiting")
        self.assertEqual(len(self.mails("organiser_action", "cy.day@club.test")), 1)
        log = self.call("GET", "/log", None, self.boss)[1]["log"]
        self.assertTrue(any(e["action"] == "promotion" and e["by"] == "system" for e in log))

    def test_places_reduced_keeps_everyone(self):
        t = self.trip(places=2)
        _, sa = self.member("Ann Able")
        _, sb = self.member("Bob Baker")
        self.call("POST", "/trips/%d/signup" % t, {}, sa)
        self.call("POST", "/trips/%d/signup" % t, {}, sb)
        self.assertEqual(self.call("PATCH", "/trips/%d" % t, {"places": 1}, self.boss)[0], 200)
        view = self.call("GET", "/trips/%d" % t, None, self.boss)[1]
        self.assertEqual((view["places"], view["places_taken"]), (1, 2))
        self.assertEqual(len(self.mails("trip_changed")), 2)
        self.assertEqual(self.call("PATCH", "/trips/%d" % t, {"places": 0}, self.boss)[0], 400)
        self.assertEqual(self.call("PATCH", "/trips/%d" % t, {"starts_at": "2020-01-01T00:00:00Z"}, self.boss)[0], 400)

    def test_late_window(self):
        t = self.trip(places=1, starts="2027-05-02T10:00:00Z")  # 26h away
        a, sa = self.member("Ann Able")
        _, sb = self.member("Bob Baker")
        _, sc = self.member("Cy Day")
        self.call("POST", "/trips/%d/signup" % t, {}, sa)
        self.call("POST", "/trips/%d/signup" % t, {}, sb)
        self.call("POST", "/trips/%d/signup" % t, {}, sc)
        self.set_clock("2027-05-01T11:00:00Z")  # inside 24h
        self.call("POST", "/trips/%d/dropout" % t, {}, sa)
        self.assertEqual(self.call("GET", "/trips/%d" % t, None, sb)[1]["me"], {"status": "offered", "position": 1})
        self.assertEqual(len(self.mails("late_place")), 2)
        self.assertTrue(self.mails("contact_notice", BOSS))
        _, sd = self.member("Di Eve")
        self.assertEqual(self.call("POST", "/trips/%d/signup" % t, {}, sd)[0], 409)
        self.assertEqual(self.call("POST", "/trips/%d/accept" % t, {}, sc)[1], {"status": "going"})
        self.assertEqual(self.call("POST", "/trips/%d/accept" % t, {}, sb)[0], 409)
        self.assertEqual(self.call("GET", "/trips/%d" % t, None, sb)[1]["me"]["status"], "waiting")

    def test_reminder_timing_and_once(self):
        t = self.trip(places=2, starts="2027-07-10T10:00:00Z")  # BST: reminder 2027-07-08 09:00 local = 08:00Z
        _, sa = self.member("Ann Able")
        self.call("POST", "/trips/%d/signup" % t, {}, sa)
        self.set_clock("2027-07-08T07:59:00Z")
        self.tick()
        self.assertEqual(self.mails("reminder"), [])
        self.set_clock("2027-07-08T08:00:00Z")
        self.assertTrue(self.wait_for(lambda: len(self.mails("reminder")) == 1))
        m = self.mails("reminder")[0]
        self.assertIn("drop out", m["body"])
        self.assertIn("2027-07-10 11:00", m["body"])
        self.assertIn(BOSS, m["reply_to"])
        # late sign-up gets reminder at once; nobody twice
        _, sb = self.member("Bob Baker")
        self.call("POST", "/trips/%d/signup" % t, {}, sb)
        self.assertTrue(self.wait_for(lambda: len(self.mails("reminder")) == 2))
        self.tick()
        self.assertEqual(len(self.mails("reminder")), 2)
        # restart: no duplicates
        self.restart()
        self.tick()
        self.assertEqual(len(self.mails("reminder")), 2)
        # moving the start sends a fresh one
        self.call("PATCH", "/trips/%d" % t, {"starts_at": "2027-07-10T12:00:00Z"}, self.boss)
        self.assertTrue(self.wait_for(lambda: len(self.mails("reminder")) == 4))

    def test_cancel_removal_and_failures(self):
        t = self.trip(places=1)
        a, sa = self.member("Ann Able")
        _, sb = self.member("Bob Baker")
        self.call("POST", "/trips/%d/signup" % t, {}, sa)
        self.call("POST", "/trips/%d/signup" % t, {}, sb)
        self.call("DELETE", "/members/%d" % a, None, self.boss)
        self.assertEqual(self.call("GET", "/trips", None, sa)[0], 401)
        self.assertEqual(self.call("GET", "/trips/%d" % t, None, sb)[1]["me"], {"status": "going"})
        self.assertEqual(self.call("POST", "/trips/%d/cancel" % t, {"reason": "Storm"}, self.boss)[0], 200)
        self.assertIn("Storm", self.mails("trip_cancelled")[0]["body"])
        trips = self.call("GET", "/trips", None, sb)[1]["trips"]
        self.assertTrue(trips[0]["cancelled"])
        self.assertEqual(self.call("POST", "/trips/%d/signup" % t, {}, sb)[0], 409)
        self.assertEqual(self.call("GET", "/mail/failures", None, self.boss), (200, {"failures": []}))
        self.set_clock("2027-05-11T00:00:00Z")
        self.assertEqual(self.call("GET", "/trips", None, sb)[1]["trips"], [])
        self.assertEqual(len(self.call("GET", "/trips?include_past=true", None, sb)[1]["trips"]), 1)

    def test_swappable_sender_retries_then_records_failure(self):
        calls = []
        module = type(sys)("flaky_sender")
        module.send = lambda message: (calls.append(message), 1 / 0)
        sys.modules["flaky_sender"] = module
        self.addCleanup(sys.modules.pop, "flaky_sender")
        self.ctx = app.build(self.data, BOSS, "flaky_sender")
        self.call("POST", "/login/request", {"email": BOSS})
        self.assertEqual(len(calls), 1)
        for minutes in (5, 10, 15):
            self.set_clock("2027-05-01T08:%02d:00Z" % minutes)
            self.tick()
        self.assertEqual(len(calls), 4)
        failures = self.call("GET", "/mail/failures", None, self.boss)[1]["failures"]
        self.assertEqual([(f["to"], f["kind"], f["attempts"]) for f in failures], [(BOSS, "login", 4)])
        self.assertEqual(set(calls[0]), {"to", "subject", "body", "kind", "reply_to"})

    def test_bad_config_stops_start(self):
        with open(os.path.join(self.data, "config.json"), "w") as f:
            json.dump({"reminder_hour": 30}, f)
        from club.config import ConfigError
        with self.assertRaises(ConfigError):
            app.build(self.data, BOSS)


if __name__ == "__main__":
    unittest.main()
