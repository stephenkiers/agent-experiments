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

    def test_correct_member_details(self):
        self.add("a", "b")
        a = self.ids["a"]
        old_link = self.call("POST", "/login/request", {"email": "a@x.com"}, expect=200)
        old_token = re.search(r"token=([\w-]+)", self.mails("a", "login")[-1]["body"]).group(1)
        trip = self.trip(2)
        self.post(trip, "signup", "a")
        self.call("PATCH", f"/members/{a}", {"name": "Al"}, self.sessions["a"], 403)
        self.call("PATCH", f"/members/{a}", {"email": "b@x.com"}, self.boss, 409)
        self.call("PATCH", f"/members/{a}", {"email": " B@X.com "}, self.boss, 409)
        self.call("PATCH", f"/members/{a}", {"name": "Al", "email": "bad"}, self.boss, 400)
        self.call("PATCH", f"/members/{a}", {"phone": 5}, self.boss, 400)
        self.assertEqual(self.view(trip)["going"][0]["name"], "A Van Oak")
        self.call("PATCH", f"/members/{a}", {"name": "Al Oak", "phone": "99"}, self.boss, 200)
        going = self.view(trip)["going"][0]
        self.assertEqual((going["name"], going["phone"]), ("Al Oak", "99"))
        self.call("PATCH", f"/members/{a}", {"email": " A@X.com "}, self.boss, 200)  # own address
        self.call("PATCH", f"/members/{a}", {"email": "new@x.com"}, self.boss, 200)
        self.call("POST", "/login", {"token": old_token}, expect=401)
        self.call("POST", "/login/request", {"email": "a@x.com"}, expect=200)
        self.assertEqual(len(self.mails("a", "login")), 2)
        self.call("POST", "/login/request", {"email": "new@x.com"}, expect=200)
        self.assertEqual(len(self.mails("new", "login")), 1)
        self.assertEqual(self.status(trip, "a"), "going")
        self.call("PATCH", f"/members/{a}", {"email": "a@x.com"}, self.boss, 200)
        self.call("PATCH", "/members/999", {"name": "Z"}, self.boss, 404)
        self.call("DELETE", f"/members/{a}", who=self.boss, expect=200)
        self.call("PATCH", f"/members/{a}", {"name": "Z"}, self.boss, 404)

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


class SignupCloses(Base):
    config = {"signup_closes_hours": 48}

    def test_closed_inside_window_but_dropout_and_accept_work(self):
        self.add("a", "b", "c")
        trip = self.trip(1)
        self.post(trip, "signup", "a")
        self.post(trip, "signup", "b")  # waiting, before the window
        self.clock(START - timedelta(hours=47))
        reply = self.post(trip, "signup", "c", expect=409)
        self.assertIn("message", reply)
        self.post(trip, "signup", "b")  # repeat changes nothing
        self.post(trip, "signup", "a", {"guest_name": "Gus"}, expect=409)
        self.tick(START - timedelta(hours=10))  # inside the last 24 hours: offers
        self.post(trip, "dropout", "a")
        self.assertEqual(self.status(trip, "b"), "offered")
        self.post(trip, "accept", "b")
        self.assertEqual(self.status(trip, "b"), "going")

    def test_open_before_window(self):
        self.add("a")
        trip = self.trip(1)
        self.clock(START - timedelta(hours=49))
        self.post(trip, "signup", "a")

    def test_default_stays_open(self):
        self.write("config.json", "{}")
        self.app = App(self.data, ROOT, BOSS)
        self.app.mail.start()
        self.boss = self.login(BOSS)
        self.add("a")
        trip = self.trip(1)
        self.clock(START - timedelta(minutes=5))
        self.post(trip, "signup", "a")

    def test_bad_values_stop_start(self):
        for value in ("2", -1, None, True, [1]):
            self.write("config.json", json.dumps({"signup_closes_hours": value}))
            with self.assertRaises(SetupError):
                App(self.data, ROOT, BOSS)


class MeetingPoint(Base):
    def test_set_change_clear_and_refuse(self):
        trip = self.trip(2)
        self.assertEqual(self.view(trip)["meeting_point"], "")
        made = self.call("POST", "/trips", {
            "title": "Hill", "starts_at": START.isoformat(), "places": 2,
            "meeting_point": "Car park by the church"}, self.boss, 201)["id"]
        self.assertEqual(self.view(made)["meeting_point"], "Car park by the church")
        listed = self.call("GET", "/trips", who=self.boss, expect=200)["trips"]
        self.assertEqual({t["id"]: t["meeting_point"] for t in listed},
                         {trip: "", made: "Car park by the church"})
        self.call("PATCH", f"/trips/{made}", {"meeting_point": "Station"}, self.boss, 200)
        self.assertEqual(self.view(made)["meeting_point"], "Station")
        self.call("PATCH", f"/trips/{made}", {"title": "Other"}, self.boss, 200)
        self.assertEqual(self.view(made)["meeting_point"], "Station")
        self.call("PATCH", f"/trips/{made}", {"meeting_point": ""}, self.boss, 200)
        self.assertEqual(self.view(made)["meeting_point"], "")
        for bad in (5, None, ["x"], "x" * 201):
            self.call("PATCH", f"/trips/{trip}", {"meeting_point": bad}, self.boss, 400)
            self.call("POST", "/trips", {"title": "T", "starts_at": START.isoformat(),
                                         "places": 1, "meeting_point": bad}, self.boss, 400)
        self.call("PATCH", f"/trips/{trip}", {"meeting_point": "x" * 200}, self.boss, 200)
        self.assertEqual(self.view(trip)["meeting_point"], "x" * 200)
        self.add("a")
        self.assertEqual(self.view(trip, "a")["meeting_point"], "x" * 200)

    def test_refused_patch_changes_nothing(self):
        trip = self.trip(2)
        self.call("PATCH", f"/trips/{trip}", {"title": "New", "meeting_point": 3}, self.boss, 400)
        self.assertEqual(self.view(trip)["title"], "Ridge walk")

    def test_export_and_old_export(self):
        trip = self.trip(2)
        self.call("PATCH", f"/trips/{trip}", {"meeting_point": "Gate"}, self.boss, 200)
        document = self.call("GET", "/export", who=self.boss, expect=200)
        self.assertEqual(document["trips"][0]["meeting_point"], "Gate")
        for item in document["trips"]:
            del item["meeting_point"]
        self.write("old.json", json.dumps(document))
        other = os.path.join(self.data, "copy")
        self.app = App(other, ROOT, BOSS, import_file=os.path.join(self.data, "old.json"))
        self.data = other
        self.write("now.txt", "2027-04-11T08:00:00Z")
        self.app.mail.start()
        reply = self.call("GET", f"/trips/{trip}", who=self.login(BOSS), expect=200)
        self.assertEqual(reply["meeting_point"], "")

    def test_old_database_is_upgraded(self):
        import sqlite3
        folder = os.path.join(self.data, "old")
        os.makedirs(folder)
        db = sqlite3.connect(os.path.join(folder, "club.db"))
        db.execute("CREATE TABLE trips (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,"
                   " starts_at INTEGER NOT NULL, places INTEGER NOT NULL,"
                   " cancelled INTEGER NOT NULL DEFAULT 0, alerted_for INTEGER)")
        db.execute("INSERT INTO trips (title, starts_at, places) VALUES ('Old', 1900000000, 3)")
        db.commit()
        db.close()
        from club.store import Store
        store = Store(folder)
        self.assertEqual(store.one("SELECT meeting_point FROM trips")["meeting_point"], "")
        Store(folder)  # a second start is harmless


class ReserveLimit(Base):
    def limited(self, places, limit):
        return self.call("POST", "/trips", {
            "title": "Hill", "starts_at": START.isoformat(), "places": places,
            "reserve_limit": limit}, self.boss, 201)["id"]

    def test_default_is_no_limit(self):
        trip = self.trip(1)
        self.assertIsNone(self.view(trip)["reserve_limit"])
        listed = self.call("GET", "/trips", who=self.boss, expect=200)["trips"]
        self.assertIsNone(listed[0]["reserve_limit"])
        self.add("a", "b", "c", "d")
        for name in "abcd":
            self.post(trip, "signup", name)
        self.assertEqual(self.status(trip, "d"), "waiting")

    def test_full_waiting_list_refuses(self):
        self.add("a", "b", "c", "d")
        trip = self.limited(1, 2)
        self.assertEqual(self.post(trip, "signup", "a")["status"], "going")
        self.post(trip, "signup", "b")
        self.post(trip, "signup", "c")
        self.post(trip, "signup", "d", expect=409)
        self.assertEqual(self.status(trip, "d"), "none")
        self.post(trip, "signup", "c")  # repeat still fine
        self.post(trip, "dropout", "b")  # c moves up the list, room again
        self.assertEqual(self.post(trip, "signup", "d")["status"], "waiting")
        listed = self.call("GET", "/trips", who=self.sessions["a"], expect=200)["trips"]
        self.assertEqual(listed[0]["reserve_limit"], 2)

    def test_zero_means_no_waiting_list(self):
        self.add("a", "b", "c")
        trip = self.limited(2, 0)
        self.post(trip, "signup", "a")
        self.post(trip, "signup", "b", {"guest_name": "Gus"}, expect=409)  # a pair cannot fit
        self.assertEqual(self.status(trip, "b"), "none")
        self.post(trip, "signup", "b")
        self.post(trip, "signup", "c", expect=409)
        self.post(trip, "signup", "a", {"guest_name": "Gus"}, expect=409)
        self.assertEqual(self.view(trip)["places_taken"], 2)

    def test_lowering_keeps_those_waiting(self):
        self.add("a", "b", "c", "d")
        trip = self.limited(1, 5)
        for name in "abc":
            self.post(trip, "signup", name)
        self.call("PATCH", f"/trips/{trip}", {"reserve_limit": 1}, self.boss, 200)
        self.assertEqual(len(self.view(trip)["waiting"]), 2)
        self.post(trip, "signup", "d", expect=409)
        self.call("PATCH", f"/trips/{trip}", {"reserve_limit": None}, self.boss, 200)
        self.assertIsNone(self.view(trip)["reserve_limit"])
        self.post(trip, "signup", "d")

    def test_organiser_signup_for_member_is_refused_too(self):
        self.add("a", "b")
        trip = self.limited(1, 0)
        self.post(trip, "signup", "a")
        self.call("POST", f"/trips/{trip}/signup", {"member_id": self.ids["b"]}, self.boss, 409)

    def test_bad_values(self):
        trip = self.trip(1)
        for bad in (-1, 1.5, "2", True, [1], {}):
            self.call("PATCH", f"/trips/{trip}", {"title": "New", "reserve_limit": bad},
                      self.boss, 400)
            self.call("POST", "/trips", {"title": "T", "starts_at": START.isoformat(),
                                         "places": 1, "reserve_limit": bad}, self.boss, 400)
        self.assertEqual(self.view(trip)["title"], "Ridge walk")
        self.assertEqual(len(self.call("GET", "/trips", who=self.boss)["trips"]), 1)

    def test_copy_and_export(self):
        trip = self.limited(1, 3)
        later = (START + timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
        new = self.call("POST", f"/trips/{trip}/copy", {"starts_at": later}, self.boss, 201)["id"]
        self.assertEqual(self.view(new)["reserve_limit"], 3)
        document = self.call("GET", "/export", who=self.boss, expect=200)
        self.assertEqual([t["reserve_limit"] for t in document["trips"]], [3, 3])
        self.write("full.json", json.dumps(document))
        for item in document["trips"]:
            del item["reserve_limit"]
        self.write("old.json", json.dumps(document))
        base = self.data
        for name, expected in (("full.json", 3), ("old.json", None)):
            other = os.path.join(base, "copy-" + name)
            self.app = App(other, ROOT, BOSS, import_file=os.path.join(base, name))
            self.data = other
            self.write("now.txt", "2027-04-11T08:00:00Z")
            self.app.mail.start()
            reply = self.call("GET", f"/trips/{trip}", who=self.login(BOSS), expect=200)
            self.assertEqual(reply["reserve_limit"], expected)

    def test_old_database_is_upgraded(self):
        import sqlite3
        folder = os.path.join(self.data, "old")
        os.makedirs(folder)
        db = sqlite3.connect(os.path.join(folder, "club.db"))
        db.execute("CREATE TABLE trips (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,"
                   " starts_at INTEGER NOT NULL, places INTEGER NOT NULL,"
                   " cancelled INTEGER NOT NULL DEFAULT 0, alerted_for INTEGER,"
                   " meeting_point TEXT NOT NULL DEFAULT '')")
        db.execute("INSERT INTO trips (title, starts_at, places) VALUES ('Old', 1900000000, 3)")
        db.commit()
        db.close()
        from club.store import Store
        self.assertIsNone(Store(folder).one("SELECT reserve_limit FROM trips")["reserve_limit"])


class CopyTrip(Base):
    def test_copy(self):
        self.add("a", "b", organiser=False)
        self.add("org", organiser=True)
        trip = self.call("POST", "/trips", {
            "title": "Hill", "starts_at": START.isoformat(), "places": 1,
            "meeting_point": "Station", "contacts": [self.ids["org"]]}, self.boss, 201)["id"]
        self.post(trip, "signup", "a")
        self.post(trip, "signup", "b")
        self.call("POST", f"/trips/{trip}/cancel", {}, self.boss, 200)
        later = (START + timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
        new = self.call("POST", f"/trips/{trip}/copy", {"starts_at": later}, self.boss, 201)["id"]
        self.assertNotEqual(new, trip)
        copied = self.view(new)
        self.assertEqual((copied["title"], copied["places"], copied["meeting_point"]),
                         ("Hill", 1, "Station"))
        self.assertEqual(copied["contacts"], [self.ids["org"]])
        self.assertEqual(copied["places_taken"], 0)
        self.assertFalse(copied["cancelled"])
        self.assertEqual((copied["going"], copied["waiting"]), ([], []))
        self.assertTrue(copied["starts_at"].startswith("2027-05-08"))
        self.assertTrue(self.view(trip)["cancelled"])
        self.assertEqual(self.status(new, "a"), "none")

    def test_refusals(self):
        self.add("a")
        trip = self.trip(2)
        for body in ({}, {"starts_at": None}, {"starts_at": "soon"}, {"starts_at": 5},
                     {"starts_at": (START - timedelta(days=30)).isoformat()}):
            self.call("POST", f"/trips/{trip}/copy", body, self.boss, 400)
        self.call("POST", "/trips/999/copy", {"starts_at": START.isoformat()}, self.boss, 404)
        self.call("POST", f"/trips/{trip}/copy", {"starts_at": START.isoformat()},
                  self.sessions["a"], 403)
        self.assertEqual(len(self.call("GET", "/trips", who=self.boss)["trips"]), 1)


class MyTrips(Base):
    def mine(self, name):
        return self.call("GET", "/me/trips", who=self.sessions[name], expect=200)["trips"]

    def test_my_trips(self):
        self.add("a", "b", "c")
        later = self.trip(1, START + timedelta(days=3))
        soon = self.trip(1)
        other = self.trip(1, START + timedelta(days=5))
        gone = self.trip(5, START + timedelta(days=7))
        self.call("PATCH", f"/trips/{soon}", {"meeting_point": "Station"}, self.boss, 200)
        for trip in (later, soon, gone):
            self.post(trip, "signup", "a")
        self.post(soon, "signup", "b")
        self.post(later, "signup", "b")
        self.post(later, "signup", "c")
        self.call("POST", f"/trips/{gone}/cancel", {}, self.boss, 200)
        listed = self.mine("a")
        self.assertEqual([t["id"] for t in listed], [soon, later])
        self.assertEqual(listed[0], {"id": soon, "title": "Ridge walk", "status": "going",
                                     "starts_at": self.view(soon)["starts_at"],
                                     "meeting_point": "Station"})
        self.assertEqual([(t["id"], t["status"], t.get("position")) for t in self.mine("b")],
                         [(soon, "waiting", 1), (later, "waiting", 1)])
        self.assertEqual(self.mine("c")[0]["position"], 2)
        self.assertNotIn(other, [t["id"] for t in self.mine("a")])

    def test_started_trips_and_nobody(self):
        self.add("a", "b")
        trip = self.trip(2)
        self.post(trip, "signup", "a")
        self.assertEqual(self.mine("b"), [])
        self.tick(START + timedelta(minutes=1))
        self.assertEqual(self.mine("a"), [])
        self.call("GET", "/me/trips", expect=401)


class Stats(Base):
    def stats(self, who=None, expect=200):
        return self.call("GET", "/stats", who=who or self.boss, expect=expect)

    def test_numbers(self):
        self.add("a", "b", "c", "d")
        full = self.trip(2)
        other = self.trip(3, START + timedelta(days=3))
        gone = self.trip(5, START + timedelta(days=4))
        self.post(full, "signup", "a", {"guest_name": "Gil"})
        self.post(full, "signup", "b")
        self.post(full, "signup", "c", {"guest_name": "Hal"})
        self.post(other, "signup", "a")
        self.post(gone, "signup", "d")
        self.call("POST", f"/trips/{gone}/cancel", {}, self.boss, 200)
        self.assertEqual(self.stats(), {"members": 5, "upcoming_trips": 2, "places": 5,
                                        "places_taken": 3, "waiting": 2})
        self.call("DELETE", f"/members/{self.ids['d']}", None, self.boss, 200)
        self.tick(START - timedelta(days=1))
        self.assertEqual(self.stats()["members"], 4)
        self.tick(START + timedelta(days=1))
        self.assertEqual(self.stats(), {"members": 4, "upcoming_trips": 1, "places": 3,
                                        "places_taken": 1, "waiting": 0})

    def test_empty_and_access(self):
        self.add("a")
        self.assertEqual(self.stats(), {"members": 2, "upcoming_trips": 0, "places": 0,
                                        "places_taken": 0, "waiting": 0})
        self.stats(self.sessions["a"], 403)
        self.call("GET", "/stats", expect=401)


class ReopenTrip(Base):
    def booked(self):
        self.add("a", "b", "c", "d")
        trip = self.trip(2)
        for name in "abcd":
            self.post(trip, "signup", name)
        return trip

    def test_reopen_restores_everyone(self):
        trip = self.booked()
        before = self.view(trip)
        self.call("POST", f"/trips/{trip}/cancel", {}, self.boss, 200)
        self.assertTrue(self.view(trip)["cancelled"])
        self.call("POST", f"/trips/{trip}/reopen", {}, self.boss, 200)
        after = self.view(trip)
        self.assertFalse(after["cancelled"])
        self.assertEqual(after["going"], before["going"])
        self.assertEqual(after["waiting"], before["waiting"])
        self.assertEqual(after["places_taken"], 2)
        self.assertEqual([self.status(trip, n) for n in "abcd"],
                         ["going", "going", "waiting", "waiting"])
        self.assertEqual(self.view(trip, "d")["me"]["position"], 2)
        for name in "abcd":
            self.assertEqual(len(self.mails(name, "reopened")), 1)
        self.assertEqual(self.mails(kind="reopened")[0]["reply_to"], [BOSS])
        self.post(trip, "signup", "a")  # members can use the trip again
        self.post(trip, "dropout", "a")
        self.assertEqual(self.status(trip, "c"), "going")

    def test_not_cancelled_changes_nothing(self):
        trip = self.booked()
        self.call("POST", f"/trips/{trip}/reopen", {}, self.boss, 200)
        self.assertEqual(self.mails(kind="reopened"), [])
        self.assertEqual(self.view(trip)["places_taken"], 2)

    def test_second_reopen_sends_nothing_more(self):
        trip = self.booked()
        self.call("POST", f"/trips/{trip}/cancel", {}, self.boss, 200)
        self.call("POST", f"/trips/{trip}/reopen", {}, self.boss, 200)
        self.call("POST", f"/trips/{trip}/reopen", {}, self.boss, 200)
        self.assertEqual(len(self.mails(kind="reopened")), 4)

    def test_started_trip_cannot_be_reopened(self):
        trip = self.booked()
        self.call("POST", f"/trips/{trip}/cancel", {}, self.boss, 200)
        self.tick(START + timedelta(minutes=1))
        self.call("POST", f"/trips/{trip}/reopen", {}, self.boss, 409)
        self.assertTrue(self.view(trip)["cancelled"])
        self.assertEqual(self.mails(kind="reopened"), [])

    def test_organisers_only_and_unknown_trip(self):
        trip = self.booked()
        self.call("POST", f"/trips/{trip}/cancel", {}, self.boss, 200)
        self.call("POST", f"/trips/{trip}/reopen", {}, self.sessions["a"], 403)
        self.call("POST", "/trips/999/reopen", {}, self.boss, 404)
        self.assertTrue(self.view(trip)["cancelled"])

    def test_member_removed_while_cancelled_is_not_restored(self):
        trip = self.booked()
        self.call("POST", f"/trips/{trip}/cancel", {}, self.boss, 200)
        self.call("DELETE", f"/members/{self.ids['a']}", None, self.boss, 200)
        self.call("POST", f"/trips/{trip}/reopen", {}, self.boss, 200)
        self.assertEqual(self.mails("a", "reopened"), [])
        self.assertEqual(self.status(trip, "c"), "going")
        self.assertEqual(self.view(trip)["places_taken"], 2)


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
