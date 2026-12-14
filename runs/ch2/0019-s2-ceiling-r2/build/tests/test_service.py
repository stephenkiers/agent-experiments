"""Behaviour tests. They call the request handler directly, so need no network.

Run with:  python3 -m unittest discover tests
"""

import glob
import json
import os
import re
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from club.app import App  # noqa: E402
from club.errors import SetupError  # noqa: E402
from club.web import handle  # noqa: E402

BOSS = "boss@club.example"
START = datetime(2027, 5, 1, 8, 0, tzinfo=timezone.utc)


class Base(unittest.TestCase):
    config = None
    options = {}

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = os.path.join(folder.name, "data")
        os.makedirs(self.data)
        if self.config is not None:
            self.write("config.json", json.dumps(self.config))
        self.clock(START - timedelta(days=20))
        self.app = App(self.data, ROOT, BOSS, **self.options)
        self.app.mail.start()
        self.ids = {}
        self.sessions = {}
        self.boss = self.login(BOSS)

    def write(self, name, text):
        with open(os.path.join(self.data, name), "w") as handle_:
            handle_.write(text)

    def clock(self, moment):
        self.write("now.txt", moment.strftime("%Y-%m-%dT%H:%M:%SZ"))

    def tick(self, moment):
        self.clock(moment)
        self.app.perform(lambda now: None)

    def call(self, method, path, body=None, who=None, expect=None, headers=None):
        headers = dict(headers or {})
        if who:
            headers["authorization"] = f"Bearer {who}"
        raw = json.dumps(body).encode() if body is not None else b""
        status, reply = handle(self.app, method, path, headers, raw)
        if expect:
            self.assertEqual(status, expect, reply)
        if 400 <= status < 500:
            self.assertGreaterEqual(len(reply["message"].split()), 4)
            self.assertTrue(reply["message"].endswith("."))
            self.assertIsNone(re.search(r"\w_\w", reply["message"]))
        return reply

    def mails(self, to=None, kind=None):
        found = []
        for path in sorted(glob.glob(os.path.join(self.data, "outbox", "*.json"))):
            with open(path) as handle_:
                mail = json.load(handle_)
            if (to is None or mail["to"].startswith(to + "@")) and kind in (None, mail["kind"]):
                found.append(mail)
        return found

    def login(self, email):
        self.call("POST", "/login/request", {"email": email}, expect=200)
        token = re.search(r"token=([\w-]+)", self.mails(kind="login")[-1]["body"]).group(1)
        return self.call("POST", "/login", {"token": token}, expect=200)["session"]

    def add(self, *names, organiser=False):
        for name in names:
            reply = self.call("POST", "/members", {
                "email": f"{name}@x.com", "name": f"{name.title()} Van Oak", "phone": "1",
                "organiser": organiser}, self.boss, 201)
            self.ids[name] = reply["id"]
            self.sessions[name] = self.login(f"{name}@x.com")

    def trip(self, places, starts=START):
        return self.call("POST", "/trips", {
            "title": "Ridge walk", "starts_at": starts.isoformat(), "places": places},
            self.boss, 201)["id"]

    def post(self, trip, action, name, body=None, expect=200):
        return self.call("POST", f"/trips/{trip}/{action}", body or {}, self.sessions[name], expect)

    def view(self, trip, name=None):
        who = self.sessions[name] if name else self.boss
        return self.call("GET", f"/trips/{trip}", who=who, expect=200)

    def status(self, trip, name):
        return self.view(trip, name)["me"]["status"]


class Booking(Base):
    def test_waiting_list_singles_pass_pairs(self):
        self.add("a", "b", "c", "d")
        trip = self.trip(2)
        self.post(trip, "signup", "a")
        self.post(trip, "signup", "b")
        self.assertEqual(self.post(trip, "signup", "c", {"guest_name": "Gil"}),
                         {"status": "waiting", "position": 1})
        self.assertEqual(self.post(trip, "signup", "d"), {"status": "waiting", "position": 2})
        self.assertEqual(self.post(trip, "signup", "d"), {"status": "waiting", "position": 2})
        self.post(trip, "dropout", "a")
        self.assertEqual(self.status(trip, "d"), "going")
        self.assertEqual(self.view(trip, "c")["me"], {"status": "waiting", "position": 1})
        self.assertEqual(len(self.mails("d", "moved_up")), 1)

    def test_held_offer_passes_on_and_drops_guest(self):
        self.add("a", "b", "c", "d")
        trip = self.trip(1)
        self.post(trip, "signup", "a")
        self.post(trip, "signup", "b", {"guest_name": "Gil"})
        self.post(trip, "signup", "c", {"guest_name": "Hal"})
        self.post(trip, "dropout", "a")
        self.assertEqual((len(self.mails("b", "offer_held")), len(self.mails("c", "offer_held"))),
                         (1, 0))
        self.post(trip, "accept", "c", expect=409)
        self.assertEqual(self.post(trip, "signup", "d")["status"], "waiting")
        self.tick(START - timedelta(days=18))
        # d is a single, so takes the place ahead of the next pair.
        self.assertEqual(self.status(trip, "d"), "going")
        self.post(trip, "dropout", "d")
        # A new vacancy: the offer starts again at the front, then passes on.
        self.assertEqual(len(self.mails("b", "offer_held")), 2)
        self.assertEqual(len(self.mails("c", "offer_held")), 0)
        self.tick(START - timedelta(days=16))
        self.assertEqual(len(self.mails("c", "offer_held")), 1)
        self.post(trip, "accept", "c")
        self.post(trip, "accept", "c")
        self.assertEqual(self.view(trip)["places_taken"], 1)
        self.assertNotIn("guest_name", self.view(trip)["going"][0])

    def test_late_window_first_to_accept(self):
        self.add("a", "b", "c")
        trip = self.trip(1)
        for name in "abc":
            self.post(trip, "signup", name)
        self.clock(START - timedelta(hours=24))
        self.post(trip, "dropout", "a")
        self.assertEqual(len(self.mails(kind="offer_open")), 2)
        self.assertEqual(self.status(trip, "b"), "offered")
        self.assertEqual(self.post(trip, "accept", "c"), {"status": "going"})
        self.assertIn("gone", self.post(trip, "accept", "b", expect=409)["message"])
        self.assertEqual([m["to"] for m in self.mails(kind="place_gone")], ["b@x.com"])

    def test_cut_raise_and_guest_rules(self):
        self.add("a", "b", "c", "d")
        trip = self.trip(3)
        for name in "abc":
            self.post(trip, "signup", name)
        self.post(trip, "signup", "a", {"guest_name": "Gil"}, expect=409)
        self.call("PATCH", f"/trips/{trip}", {"places": 1}, self.boss, 200)
        self.assertEqual(self.view(trip)["places_taken"], 3)
        self.assertEqual(self.post(trip, "signup", "d"), {"status": "waiting", "position": 1})
        self.post(trip, "dropout", "a")
        self.assertEqual(self.status(trip, "d"), "waiting")
        self.call("PATCH", f"/trips/{trip}", {"places": 4}, self.boss, 200)
        self.assertEqual(self.status(trip, "d"), "going")
        self.post(trip, "signup", "b", {"guest_name": "Gil"})
        self.post(trip, "signup", "b", {"guest_name": "Ida"}, expect=409)
        self.assertEqual(self.view(trip)["places_taken"], 4)

    def test_views_and_closed_trips(self):
        self.add("a", "b")
        trip = self.trip(1)
        self.post(trip, "signup", "a")
        self.post(trip, "signup", "b")
        self.assertEqual(self.view(trip, "a")["going"], [{"name": "A O."}])
        waiting_view = self.view(trip, "b")
        self.assertNotIn("going", waiting_view)
        self.assertNotIn("waiting", waiting_view)
        self.assertTrue(self.view(trip)["starts_at"].endswith("09:00:00+01:00"))
        self.clock(START)
        self.post(trip, "dropout", "a", expect=409)
        self.post(trip, "signup", "a", expect=409)
        self.assertEqual(self.call("GET", "/trips", who=self.boss)["trips"], [])

    def test_behalf_removal_and_log(self):
        self.add("a", "b")
        trip = self.trip(1)
        path = f"/trips/{trip}/signup"
        self.call("POST", path, {"member_id": self.ids["a"]}, self.sessions["b"], 403)
        self.call("POST", path, {"member_id": self.ids["a"]}, self.boss, 200)
        self.assertEqual(len(self.mails("a", "signed_up_for_you")), 1)
        self.post(trip, "signup", "b")
        self.call("DELETE", f"/members/{self.ids['a']}", who=self.boss, expect=200)
        self.assertEqual(self.status(trip, "b"), "going")
        self.call("GET", "/trips", who=self.sessions["a"], expect=401)
        log = self.call("GET", "/log", who=self.boss)["log"]
        self.assertIn(("signed up", BOSS, "a@x.com"),
                      [(e["action"], e["by"], e["member"]) for e in log])


class Timed(Base):
    def test_reminders_once_including_late_joiners(self):
        self.add("a", "b")
        trip = self.trip(1)
        self.post(trip, "signup", "a")
        self.post(trip, "signup", "b")
        self.tick(datetime(2027, 4, 29, 7, 59, tzinfo=timezone.utc))
        self.assertEqual(self.mails(kind="reminder"), [])
        self.tick(datetime(2027, 4, 29, 8, 0, tzinfo=timezone.utc))
        self.tick(datetime(2027, 4, 29, 12, 0, tzinfo=timezone.utc))
        self.assertEqual([m["to"] for m in self.mails(kind="reminder")], ["a@x.com"])
        self.assertIn("drop out", self.mails(kind="reminder")[0]["body"])
        self.post(trip, "dropout", "a")
        self.post(trip, "signup", "a")
        self.assertEqual([m["to"] for m in self.mails(kind="reminder")], ["a@x.com", "b@x.com"])

    def test_empty_place_alert_and_contacts(self):
        self.add("o", organiser=True)
        trip = self.trip(2)
        self.call("PATCH", f"/trips/{trip}", {"contacts": [self.ids["o"]]}, self.boss, 200)
        self.tick(START - timedelta(hours=6))
        self.tick(START - timedelta(hours=5))
        alerts = self.mails(kind="empty_place")
        self.assertEqual([(m["to"], m["reply_to"]) for m in alerts], [("o@x.com", ["o@x.com"])])


class Access(Base):
    def test_links(self):
        stranger = self.call("POST", "/login/request", {"email": "no@x.com"}, expect=200)
        self.assertEqual(len(self.mails("no")), 0)
        self.add("a")  # one link used already
        for _ in range(4):
            reply = self.call("POST", "/login/request", {"email": " A@X.com "}, expect=200)
        self.assertEqual(reply, stranger)
        self.assertEqual(len(self.mails("a", "login")), 3)
        token = re.search(r"token=([\w-]+)", self.mails("a")[0]["body"]).group(1)
        self.clock(START - timedelta(days=14))
        self.call("POST", "/login", {"token": token}, expect=200)
        self.clock(START - timedelta(days=12))
        self.call("POST", "/login", {"token": token}, expect=401)

    def test_duplicate_address(self):
        self.add("a")
        self.call("POST", "/members", {"email": "A@x.com", "name": "Other"}, self.boss, 409)

    def test_failed_mail_is_kept(self):
        def broken(message, name):
            raise OSError("mail is down")

        self.add("a")
        self.app.mail._send = broken
        trip = self.trip(1)
        self.call("POST", f"/trips/{trip}/signup", {"member_id": self.ids["a"]}, self.boss, 200)
        failures = self.call("GET", "/mail/failures", who=self.boss)["failures"]
        self.assertEqual([f["kind"] for f in failures], ["signed_up_for_you"])
        self.assertEqual(self.status(trip, "a"), "going")


class Moving(Base):
    def test_export_then_import(self):
        self.add("a", "b")
        trip = self.trip(1)
        self.post(trip, "signup", "a")
        self.post(trip, "signup", "b")
        before = self.call("GET", "/export", who=self.boss, expect=200)
        self.write("export.json", json.dumps(before))
        other = os.path.join(self.data, "copy")
        path = os.path.join(self.data, "export.json")
        self.app = App(other, ROOT, BOSS, import_file=path)
        self.data_before, self.data = self.data, other
        self.write("now.txt", "2027-04-11T08:00:00Z")
        self.app.mail.start()
        self.assertEqual(self.call("GET", "/export", who=self.login(BOSS)), before)

    def test_bad_starts_are_refused(self):
        for name, text in [("config.json", "{"), ("config.json", '{"timezone": "Mars/Base"}'),
                           ("config.json", '{"claim_hour": 1}')]:
            self.write(name, text)
            with self.assertRaises(SetupError):
                App(self.data, ROOT, BOSS)
        os.remove(os.path.join(self.data, "config.json"))
        self.write("bad.json", '{"format": "walking-club-export", "version": 1}')
        with self.assertRaises(SetupError):
            App(os.path.join(self.data, "new"), ROOT, BOSS,
                import_file=os.path.join(self.data, "bad.json"))


class HeaderLogin(Base):
    options = {"auth_method": "header"}

    def login(self, email):
        return None

    def test_header(self):
        self.call("GET", "/trips", headers={"x-member-email": BOSS.upper()}, expect=200)
        self.call("GET", "/trips", headers={"x-member-email": "no@x.com"}, expect=401)
        self.call("POST", "/login/request", {"email": BOSS}, expect=403)


if __name__ == "__main__":
    unittest.main()
