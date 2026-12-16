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


class ClosingSignups(Base):
    config = {"signup_closes_hours": 48}

    def test_closes_before_start(self):
        self.add("ann", "bob", "cat")
        t = self.trip(1)
        self.post(t, "signup", "ann")
        self.tick(START - timedelta(hours=49))
        self.post(t, "signup", "bob", expect=200)
        self.tick(START - timedelta(hours=47))
        self.post(t, "signup", "cat", expect=409)
        self.assertEqual(self.status(t, "cat"), "none")
        self.post(t, "signup", "ann", {"guest_name": "Gus"}, expect=409)
        self.post(t, "signup", "ann", expect=200)  # repeat changes nothing
        self.post(t, "dropout", "ann")
        self.assertEqual(self.status(t, "bob"), "going")


class ClosingDefault(Base):
    def test_open_until_start(self):
        self.add("ann")
        t = self.trip(2)
        self.tick(START - timedelta(minutes=5))
        self.post(t, "signup", "ann")


class ClosingBad(Base):
    def test_bad_values_stop_start(self):
        for bad in ('"2"', "-1", "null", "true", "NaN"):
            self.write("config.json", '{"signup_closes_hours": %s}' % bad)
            with self.assertRaises(SetupError):
                App(self.data, ROOT, BOSS, **self.options)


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

    def test_change_member(self):
        self.add("a", "b")
        a = self.ids["a"]
        self.call("POST", "/login/request", {"email": "a@x.com"}, expect=200)
        old_token = re.search(r"token=([\w-]+)", self.mails("a", "login")[-1]["body"]).group(1)
        trip = self.trip(2)
        self.post(trip, "signup", "a")
        self.call("PATCH", f"/members/{a}", {"name": "Ann"}, self.sessions["a"], 403)
        self.call("PATCH", f"/members/{a}", {"email": "B@x.com"}, self.boss, 409)
        self.call("PATCH", f"/members/{a}", {"email": "bad"}, self.boss, 400)
        self.call("PATCH", f"/members/{a}", {"name": ""}, self.boss, 400)
        self.call("PATCH", f"/members/{a}", {"name": "Ann", "phone": "99"}, self.boss, 200)
        going = self.view(trip)["going"]
        self.assertEqual((going[0]["name"], going[0]["phone"]), ("Ann", "99"))
        self.call("PATCH", f"/members/{a}", {"email": " A@X.com "}, self.boss, 200)  # own, recased
        self.call("POST", "/login", {"token": old_token}, expect=200)
        self.call("PATCH", f"/members/{a}", {"email": "new@x.com"}, self.boss, 200)
        self.call("POST", "/login", {"token": old_token}, expect=401)
        before = len(self.mails("a", "login"))
        self.call("POST", "/login/request", {"email": "a@x.com"}, expect=200)
        self.assertEqual(len(self.mails("a", "login")), before)
        self.call("POST", "/login/request", {"email": "NEW@x.com"}, expect=200)
        self.assertEqual(len(self.mails("new", "login")), 1)
        self.assertEqual(self.status(trip, "a"), "going")
        self.call("POST", "/members", {"email": "a@x.com", "name": "Z"}, self.boss, 201)
        self.call("PATCH", "/members/9999", {"name": "Q"}, self.boss, 404)
        self.call("DELETE", f"/members/{self.ids['b']}", expect=None, who=self.boss)
        self.call("PATCH", f"/members/{self.ids['b']}", {"name": "Q"}, self.boss, 404)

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


class MeetingPoint(Base):
    def test_set_change_clear_and_refuse(self):
        self.add("a")
        trip = self.trip(2)
        self.assertEqual(self.view(trip)["meeting_point"], "")
        made = self.call("POST", "/trips", {
            "title": "Hill", "starts_at": START.isoformat(), "places": 2,
            "meeting_point": "Car park by the church"}, self.boss, 201)["id"]
        self.assertEqual(self.view(made)["meeting_point"], "Car park by the church")
        listed = self.call("GET", "/trips", who=self.sessions["a"], expect=200)["trips"]
        self.assertEqual({t["id"]: t["meeting_point"] for t in listed},
                         {trip: "", made: "Car park by the church"})
        self.call("PATCH", f"/trips/{made}", {"meeting_point": "Station"}, self.boss, 200)
        self.assertEqual(self.view(made)["meeting_point"], "Station")
        self.call("PATCH", f"/trips/{made}", {"title": "Other"}, self.boss, 200)
        self.assertEqual(self.view(made)["meeting_point"], "Station")
        self.call("PATCH", f"/trips/{made}", {"meeting_point": ""}, self.boss, 200)
        self.assertEqual(self.view(made)["meeting_point"], "")
        for bad in (5, None, ["x"], "x" * 201):
            self.call("PATCH", f"/trips/{made}", {"meeting_point": "Gate"}, self.boss, 200)
            reply = self.call("PATCH", f"/trips/{made}", {"meeting_point": bad}, self.boss)
            self.assertIn("message", reply)
            self.assertEqual(self.view(made)["meeting_point"], "Gate")
            self.call("POST", "/trips", {"title": "T", "starts_at": START.isoformat(),
                                         "places": 1, "meeting_point": bad}, self.boss)
        self.call("PATCH", f"/trips/{made}", {"meeting_point": "x" * 200}, self.boss, 200)

    def test_old_export_still_loads(self):
        trip = self.trip(1)
        old = self.call("GET", "/export", who=self.boss, expect=200)
        for row in old["trips"]:
            self.assertIn("meeting_point", row)
            del row["meeting_point"]
        self.write("old.json", json.dumps(old))
        other = os.path.join(self.data, "copy")
        self.app = App(other, ROOT, BOSS, import_file=os.path.join(self.data, "old.json"))
        self.data = other
        self.write("now.txt", "2027-04-11T08:00:00Z")
        self.app.mail.start()
        self.boss = self.login(BOSS)
        self.assertEqual(self.view(trip)["meeting_point"], "")


class CopyTrip(Base):
    def test_copy(self):
        self.add("a", "b")
        other = self.call("POST", "/members", {"email": "o@x.com", "name": "Oz O", "phone": "1",
                                               "organiser": True}, self.boss, 201)["id"]
        old = self.call("POST", "/trips", {
            "title": "Ridge walk", "starts_at": START.isoformat(), "places": 3,
            "meeting_point": "Station", "contacts": [other]}, self.boss, 201)["id"]
        self.post(old, "signup", "a")
        self.call("POST", f"/trips/{old}/cancel", {}, self.boss, 200)
        when = (START + timedelta(days=7)).isoformat()
        new = self.call("POST", f"/trips/{old}/copy", {"starts_at": when}, self.boss, 201)["id"]
        self.assertNotEqual(new, old)
        shown = self.view(new)
        self.assertEqual((shown["title"], shown["places"], shown["meeting_point"]),
                         ("Ridge walk", 3, "Station"))
        self.assertEqual(shown["contacts"], [other])
        self.assertEqual(shown["places_taken"], 0)
        self.assertFalse(shown["cancelled"])
        self.assertEqual(shown["going"] + shown["waiting"], [])
        self.assertTrue(self.view(old)["cancelled"])
        self.assertEqual(self.post(new, "signup", "b")["status"], "going")

    def test_refusals(self):
        self.add("a")
        trip = self.trip(2)
        path = f"/trips/{trip}/copy"
        self.call("POST", path, {}, self.boss, 400)
        self.call("POST", path, {"starts_at": "soon"}, self.boss, 400)
        self.call("POST", path, {"starts_at": (START - timedelta(days=30)).isoformat()},
                  self.boss, 400)
        self.call("POST", path, {"starts_at": START.isoformat()}, self.sessions["a"], 403)
        self.call("POST", "/trips/9999/copy", {"starts_at": START.isoformat()}, self.boss, 404)
        self.assertEqual(len(self.call("GET", "/trips", who=self.boss)["trips"]), 1)


class MyTrips(Base):
    def mine(self, name):
        return self.call("GET", "/me/trips", who=self.sessions[name], expect=200)["trips"]

    def test_my_trips(self):
        self.add("a", "b")
        later = self.trip(1, START + timedelta(days=5))
        first = self.trip(1, START)
        full = self.trip(1, START + timedelta(days=1))
        gone = self.trip(2, START + timedelta(days=2))
        other = self.trip(2, START + timedelta(days=3))
        self.call("PATCH", f"/trips/{first}", {"meeting_point": "Station"}, self.boss, 200)
        self.assertEqual(self.mine("a"), [])
        for trip in (later, first, full, gone):
            self.post(trip, "signup", "a")
        self.post(full, "signup", "b")
        self.post(later, "signup", "b")
        self.call("POST", f"/trips/{gone}/cancel", {}, self.boss, 200)
        rows = self.mine("b")
        self.assertEqual([(r["id"], r["status"], r["position"]) for r in rows],
                         [(full, "waiting", 1), (later, "waiting", 1)])
        rows = self.mine("a")
        self.assertEqual([r["id"] for r in rows], [first, full, later])
        self.assertEqual(rows[0], {"id": first, "title": "Ridge walk", "meeting_point": "Station",
                                   "starts_at": rows[0]["starts_at"], "status": "going"})
        self.assertNotIn(other, [r["id"] for r in rows])

    def test_offered_and_started(self):
        self.add("a", "b")
        trip = self.trip(1)
        self.post(trip, "signup", "a")
        self.post(trip, "signup", "b")
        self.tick(START - timedelta(hours=10))
        self.post(trip, "dropout", "a")
        self.assertEqual(self.mine("b")[0]["status"], "offered")
        self.assertEqual(self.mine("b")[0]["position"], 1)
        self.tick(START + timedelta(hours=1))
        self.assertEqual(self.mine("b"), [])
        self.call("GET", "/me/trips", expect=401)


class ReserveLimit(Base):
    def test_limit_refuses_waiters_and_keeps_existing(self):
        self.add("a", "b", "c", "d")
        trip = self.trip(1)
        self.assertIsNone(self.view(trip)["reserve_limit"])
        self.call("PATCH", f"/trips/{trip}", {"reserve_limit": 1}, self.boss, 200)
        self.assertEqual(self.view(trip, "a")["reserve_limit"], 1)
        self.assertEqual(self.post(trip, "signup", "a")["status"], "going")
        self.assertEqual(self.post(trip, "signup", "b")["position"], 1)
        self.post(trip, "signup", "c", expect=409)
        self.assertEqual(self.status(trip, "c"), "none")
        self.assertEqual(self.post(trip, "signup", "b")["position"], 1)  # repeat is fine
        self.call("PATCH", f"/trips/{trip}", {"reserve_limit": 0}, self.boss, 200)
        self.assertEqual(self.status(trip, "b"), "waiting")  # stays when lowered
        self.post(trip, "signup", "d", expect=409)
        self.call("PATCH", f"/trips/{trip}", {"reserve_limit": None}, self.boss, 200)
        self.assertEqual(self.post(trip, "signup", "d")["position"], 2)
        listed = self.call("GET", "/trips", who=self.boss)["trips"]
        self.assertIsNone(listed[0]["reserve_limit"])

    def test_zero_means_no_waiting_list(self):
        self.add("a", "b")
        trip = self.call("POST", "/trips", {"title": "T", "starts_at": START.isoformat(),
                                            "places": 1, "reserve_limit": 0}, self.boss, 201)["id"]
        self.post(trip, "signup", "a")
        self.post(trip, "signup", "b", expect=409)

    def test_bad_values(self):
        trip = self.trip(1)
        for bad in (-1, 1.5, "2", True, [], {}):
            self.call("PATCH", f"/trips/{trip}", {"reserve_limit": bad}, self.boss, 400)
            self.call("POST", "/trips", {"title": "T", "starts_at": START.isoformat(),
                                         "places": 1, "reserve_limit": bad}, self.boss, 400)
        self.assertIsNone(self.view(trip)["reserve_limit"])

    def test_copy_and_export(self):
        trip = self.trip(1)
        self.call("PATCH", f"/trips/{trip}", {"reserve_limit": 3}, self.boss, 200)
        when = (START + timedelta(days=7)).isoformat()
        new = self.call("POST", f"/trips/{trip}/copy", {"starts_at": when}, self.boss, 201)["id"]
        self.assertEqual(self.view(new)["reserve_limit"], 3)
        document = self.call("GET", "/export", who=self.boss, expect=200)
        self.assertEqual([t["reserve_limit"] for t in document["trips"]], [3, 3])
        self.write("export.json", json.dumps(document))
        other = os.path.join(self.data, "copy")
        self.app = App(other, ROOT, BOSS, import_file=os.path.join(self.data, "export.json"))
        self.data = other
        self.write("now.txt", "2027-04-11T08:00:00Z")
        self.app.mail.start()
        self.boss = self.login(BOSS)
        self.assertEqual(self.view(new)["reserve_limit"], 3)

    def test_old_export_without_limit_loads(self):
        trip = self.trip(1)
        old = self.call("GET", "/export", who=self.boss, expect=200)
        for row in old["trips"]:
            del row["reserve_limit"]
        self.write("old.json", json.dumps(old))
        other = os.path.join(self.data, "copy")
        self.app = App(other, ROOT, BOSS, import_file=os.path.join(self.data, "old.json"))
        self.data = other
        self.write("now.txt", "2027-04-11T08:00:00Z")
        self.app.mail.start()
        self.boss = self.login(BOSS)
        self.assertIsNone(self.view(trip)["reserve_limit"])


class Stats(Base):
    def test_stats(self):
        self.call("GET", "/stats", expect=401)
        self.add("a", "b", "c", "d")
        self.call("GET", "/stats", who=self.sessions["a"], expect=403)
        empty = self.call("GET", "/stats", who=self.boss, expect=200)
        self.assertEqual(empty, {"members": 5, "upcoming_trips": 0, "places": 0,
                                 "places_taken": 0, "waiting": 0})
        one, two, gone = self.trip(2), self.trip(5), self.trip(3)
        self.post(one, "signup", "a", {"guest_name": "Guy"})
        self.post(one, "signup", "b")
        self.post(one, "signup", "c")
        self.post(two, "signup", "a")
        self.post(gone, "signup", "d")
        self.call("POST", f"/trips/{gone}/cancel", {}, self.boss, 200)
        self.call("DELETE", f"/members/{self.ids['d']}", None, self.boss, 200)
        past = self.trip(4, starts=START - timedelta(days=19))
        self.post(past, "signup", "b")
        self.tick(START - timedelta(days=19, hours=-1))
        self.assertEqual(self.call("GET", "/stats", who=self.boss, expect=200), {
            "members": 4, "upcoming_trips": 2, "places": 7, "places_taken": 3, "waiting": 2})


class HeaderLogin(Base):
    options = {"auth_method": "header"}

    def login(self, email):
        return None

    def test_header(self):
        self.call("GET", "/trips", headers={"x-member-email": BOSS.upper()}, expect=200)
        self.call("GET", "/trips", headers={"x-member-email": "no@x.com"}, expect=401)
        self.call("POST", "/login/request", {"email": BOSS}, expect=403)


class ReopenTrip(Base):
    def test_reopen_keeps_bookings_and_mails(self):
        self.add("a", "b", "c")
        trip = self.trip(1)
        self.post(trip, "signup", "a")
        self.post(trip, "signup", "b")
        self.post(trip, "signup", "c")
        self.call("POST", f"/trips/{trip}/cancel", {}, self.boss, 200)
        self.call("POST", f"/trips/{trip}/reopen", {}, self.sessions["a"], 403)
        self.call("POST", f"/trips/{trip}/reopen", {}, self.boss, 200)
        shown = self.view(trip)
        self.assertFalse(shown["cancelled"])
        self.assertEqual(len(shown["going"]), 1)
        self.assertEqual(len(shown["waiting"]), 2)
        self.assertEqual(self.status(trip, "a"), "going")
        self.assertEqual(self.view(trip, "c")["me"]["position"], 2)
        self.app.mail.start()
        for name in "abc":
            self.assertEqual(len(self.mails(name, "reopened")), 1)
        self.assertEqual(self.post(trip, "signup", "a")["status"], "going")

    def test_reopen_when_not_cancelled_or_started(self):
        self.add("a")
        trip = self.trip(2)
        self.post(trip, "signup", "a")
        self.call("POST", f"/trips/{trip}/reopen", {}, self.boss, 200)
        self.assertEqual(self.mails(kind="reopened"), [])
        self.call("POST", f"/trips/{trip}/cancel", {}, self.boss, 200)
        self.tick(START + timedelta(hours=1))
        reply = self.call("POST", f"/trips/{trip}/reopen", {}, self.boss, 409)
        self.assertIn("message", reply)
        self.assertTrue(self.view(trip)["cancelled"])
        self.call("POST", "/trips/9999/reopen", {}, self.boss, 404)

    def test_removed_member_loses_place(self):
        self.add("a", "b")
        trip = self.trip(1)
        self.post(trip, "signup", "a")
        self.post(trip, "signup", "b")
        self.call("POST", f"/trips/{trip}/cancel", {}, self.boss, 200)
        a_id = self.view(trip)["going"][0]["member_id"]
        self.call("DELETE", f"/members/{a_id}", None, self.boss, 200)
        self.call("POST", f"/trips/{trip}/reopen", {}, self.boss, 200)
        self.assertEqual(self.status(trip, "b"), "going")
        self.assertEqual(self.mails("a", "reopened"), [])


if __name__ == "__main__":
    unittest.main()
