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


class Correcting(Base):
    def patch(self, name, body, expect=200, who=None):
        return self.call("PATCH", f"/members/{self.ids[name]}", body, who or self.boss, expect)

    def test_change_details_and_organisers_only(self):
        self.add("a", "b")
        self.patch("a", {"name": "Ann Lee", "phone": "99"})
        self.patch("a", {"phone": ""})
        self.patch("a", {"name": "Ann"}, 403, self.sessions["b"])
        self.patch("a", {}, 400)
        self.patch("a", {"name": ""}, 400)
        self.patch("a", {"email": "nonsense"}, 400)
        trip = self.trip(2)
        self.post(trip, "signup", "a")
        going = self.view(trip)["going"][0]
        self.assertEqual((going["name"], going["phone"]), ("Ann Lee", ""))

    def test_duplicate_address_and_own_address(self):
        self.add("a", "b")
        self.patch("a", {"email": " B@X.com"}, 409)
        self.patch("a", {"email": " A@X.COM "})
        self.call("POST", "/login/request", {"email": "a@x.com"}, expect=200)

    def test_missing_or_removed_member(self):
        self.add("a")
        self.call("PATCH", "/members/9999", {"name": "X"}, self.boss, 404)
        self.call("DELETE", f"/members/{self.ids['a']}", who=self.boss, expect=200)
        self.patch("a", {"name": "X"}, 404)

    def test_new_address_gets_links_old_does_not(self):
        self.add("a")
        trip = self.trip(2)
        self.post(trip, "signup", "a")
        self.call("POST", "/login/request", {"email": "a@x.com"}, expect=200)
        old_link = self.mails("a", "login")[-1]["body"]
        self.patch("a", {"email": "new@x.com"})
        before = len(self.mails("a", "login"))
        self.call("POST", "/login/request", {"email": "a@x.com"}, expect=200)
        self.assertEqual(len(self.mails("a", "login")), before)
        token = re.search(r"token=([\w-]+)", old_link).group(1)
        self.call("POST", "/login", {"token": token}, expect=401)
        session = self.login("new@x.com")
        self.assertEqual(len(self.mails("new", "login")), 1)
        me = self.call("GET", f"/trips/{trip}", who=session, expect=200)["me"]
        self.assertEqual(me["status"], "going")

    def test_address_of_removed_member_can_be_taken(self):
        self.add("a", "b")
        self.call("DELETE", f"/members/{self.ids['b']}", who=self.boss, expect=200)
        self.patch("a", {"email": "b@x.com"})
        self.login("b@x.com")


class MeetingPoint(Base):
    def make(self, **extra):
        body = {"title": "Walk", "starts_at": START.isoformat(), "places": 2, **extra}
        return self.call("POST", "/trips", body, self.boss)

    def test_set_change_clear_and_list(self):
        self.add("a")
        trip = self.make(meeting_point="Car park by the church")["id"]
        self.assertEqual(self.view(trip)["meeting_point"], "Car park by the church")
        self.assertEqual(self.view(trip, "a")["meeting_point"], "Car park by the church")
        self.call("PATCH", f"/trips/{trip}", {"meeting_point": "Station"}, self.boss, 200)
        listed = self.call("GET", "/trips", who=self.sessions["a"], expect=200)["trips"]
        self.assertEqual(listed[0]["meeting_point"], "Station")
        self.call("PATCH", f"/trips/{trip}", {"title": "Other"}, self.boss, 200)
        self.assertEqual(self.view(trip)["meeting_point"], "Station")
        self.call("PATCH", f"/trips/{trip}", {"meeting_point": ""}, self.boss, 200)
        self.assertEqual(self.view(trip)["meeting_point"], "")
        self.assertEqual(self.view(self.make()["id"])["meeting_point"], "")

    def test_bad_values_are_refused(self):
        trip = self.make()["id"]
        for bad in (5, None, ["x"], "x" * 201):
            self.call("PATCH", f"/trips/{trip}", {"meeting_point": bad}, self.boss, 400)
            self.call("POST", "/trips", {"title": "W", "starts_at": START.isoformat(),
                                         "places": 2, "meeting_point": bad}, self.boss, 400)
        self.assertEqual(self.view(trip)["meeting_point"], "")
        self.call("PATCH", f"/trips/{trip}", {"meeting_point": "x" * 200}, self.boss, 200)

    def test_export_carries_it_and_old_exports_load(self):
        trip = self.make(meeting_point="Gate")["id"]
        before = self.call("GET", "/export", who=self.boss, expect=200)
        self.assertEqual(before["trips"][0]["meeting_point"], "Gate")
        old = json.loads(json.dumps(before))
        for row in old["trips"]:
            del row["meeting_point"]
        for name, document in (("new.json", before), ("old.json", old)):
            self.write(name, json.dumps(document))
            other = os.path.join(self.data, "copy" + name)
            app = App(other, ROOT, BOSS, import_file=os.path.join(self.data, name))
            rows = app.store.all("SELECT meeting_point FROM trips")
            self.assertEqual([r["meeting_point"] for r in rows],
                             ["Gate"] if name == "new.json" else [""])

    def test_database_from_before_the_change_is_upgraded(self):
        import sqlite3
        from club.store import Store
        path = os.path.join(self.data, "olddb")
        os.makedirs(path)
        db = sqlite3.connect(os.path.join(path, "club.db"))
        db.execute("CREATE TABLE trips (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,"
                   " starts_at INTEGER NOT NULL, places INTEGER NOT NULL,"
                   " cancelled INTEGER NOT NULL DEFAULT 0, alerted_for INTEGER)")
        db.execute("INSERT INTO trips (title, starts_at, places) VALUES ('t', 1, 1)")
        db.commit()
        db.close()
        store = Store(path)
        self.assertEqual(store.one("SELECT meeting_point FROM trips")["meeting_point"], "")


class MyTrips(Base):
    def mine(self, name):
        return self.call("GET", "/me/trips", who=self.sessions[name], expect=200)["trips"]

    def test_lists_own_upcoming_trips_soonest_first(self):
        self.add("a", "b")
        later = self.trip(1, START + timedelta(days=3))
        sooner = self.trip(1, START)
        other = self.trip(1, START + timedelta(days=1))
        self.call("PATCH", f"/trips/{sooner}", {"meeting_point": "Gate"}, self.boss, 200)
        self.post(later, "signup", "a")
        self.post(sooner, "signup", "a")
        self.post(sooner, "signup", "b")
        self.post(other, "signup", "b")
        got = self.mine("a")
        self.assertEqual([t["id"] for t in got], [sooner, later])
        self.assertEqual(got[0], {"id": sooner, "title": "Ridge walk", "meeting_point": "Gate",
                                  "starts_at": self.view(sooner)["starts_at"], "status": "going"})
        self.assertEqual(self.mine("b")[0]["status"], "waiting")
        self.assertEqual(self.mine("b")[0]["position"], 1)
        self.assertEqual(self.mine("b")[1]["status"], "going")
        self.assertNotIn("position", self.mine("b")[1])

    def test_offered_cancelled_started_and_none(self):
        self.add("a", "b")
        self.assertEqual(self.mine("a"), [])
        late = self.trip(1)
        gone = self.trip(1, START + timedelta(days=1))
        self.post(late, "signup", "a")
        self.post(late, "signup", "b")
        self.post(gone, "signup", "a")
        self.tick(START - timedelta(hours=2))
        self.post(late, "dropout", "a")
        self.assertEqual(self.mine("b")[0]["status"], "offered")
        self.call("POST", f"/trips/{gone}/cancel", {}, self.boss, 200)
        self.assertEqual([t["id"] for t in self.mine("a")], [])
        self.assertEqual([t["id"] for t in self.mine("b")], [late])
        self.tick(START + timedelta(hours=1))
        self.assertEqual(self.mine("b"), [])

    def test_offered_has_position(self):
        self.add("a", "b")
        trip = self.trip(1)
        self.post(trip, "signup", "a")
        self.post(trip, "signup", "b", {"guest_name": "Pat"})
        self.tick(START - timedelta(hours=2))
        self.post(trip, "dropout", "a")
        got = self.mine("b")
        self.assertEqual(got[0]["status"], self.status(trip, "b"))
        self.assertEqual(got[0]["position"], 1)

    def test_needs_login(self):
        self.call("GET", "/me/trips", expect=401)


class Copying(Base):
    later = START + timedelta(days=7)

    def copy(self, trip, starts=None, who=None, expect=201):
        body = {"starts_at": (starts or self.later).isoformat()}
        return self.call("POST", f"/trips/{trip}/copy", body, who or self.boss, expect)

    def test_copy_has_same_details_and_nobody_booked(self):
        self.add("a", "b")
        self.add("org", organiser=True)
        trip = self.call("POST", "/trips", {
            "title": "Ridge walk", "starts_at": START.isoformat(), "places": 1,
            "meeting_point": "Gate", "contacts": [self.ids["org"]]}, self.boss, 201)["id"]
        self.post(trip, "signup", "a")
        self.post(trip, "signup", "b")
        new = self.copy(trip)["id"]
        self.assertNotEqual(new, trip)
        shown = self.view(new)
        self.assertEqual(shown["title"], "Ridge walk")
        self.assertEqual(shown["places"], 1)
        self.assertEqual(shown["places_taken"], 0)
        self.assertEqual(shown["meeting_point"], "Gate")
        self.assertEqual(shown["contacts"], [self.ids["org"]])
        self.assertEqual(shown["starts_at"][:10], self.later.strftime("%Y-%m-%d")[:10])
        self.assertEqual((shown["going"], shown["waiting"]), ([], []))
        self.assertEqual(self.view(trip)["places_taken"], 1)
        self.post(new, "signup", "b")

    def test_copy_of_cancelled_trip_is_not_cancelled(self):
        trip = self.trip(2)
        self.call("POST", f"/trips/{trip}/cancel", {}, self.boss, 200)
        new = self.copy(trip)["id"]
        self.assertFalse(self.view(new)["cancelled"])
        self.assertTrue(self.view(trip)["cancelled"])

    def test_bad_times_and_missing_trip(self):
        trip = self.trip(2)
        for bad in (None, "", "soon", 5, (START - timedelta(days=30)).isoformat()):
            self.call("POST", f"/trips/{trip}/copy", {"starts_at": bad}, self.boss, 400)
        self.call("POST", f"/trips/{trip}/copy", {}, self.boss, 400)
        self.call("POST", "/trips/999/copy", {"starts_at": self.later.isoformat()}, self.boss, 404)
        self.assertEqual(len(self.call("GET", "/trips", who=self.boss)["trips"]), 1)

    def test_only_organisers_copy(self):
        self.add("a")
        trip = self.trip(2)
        self.copy(trip, who=self.sessions["a"], expect=403)

    def test_copy_is_in_the_log(self):
        new = self.copy(self.trip(2))["id"]
        log = self.call("GET", "/log", who=self.boss, expect=200)["log"]
        self.assertTrue(any(e["trip_id"] == new and "copied" in e["action"] for e in log))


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
    config = {"signup_closes_hours": 48, "late_window_hours": 72}

    def test_closed_inside_window_but_dropout_and_accept_work(self):
        self.add("a", "b", "c")
        trip = self.trip(1)
        self.post(trip, "signup", "a")
        self.post(trip, "signup", "b")
        self.tick(START - timedelta(hours=48))  # exactly 48 h: still open
        self.assertEqual(self.post(trip, "signup", "c")["status"], "waiting")
        self.tick(START - timedelta(hours=47, minutes=59))
        self.add("d")
        reply = self.post(trip, "signup", "d", expect=409)
        self.assertIn("closed", reply["message"])
        self.assertEqual(self.post(trip, "signup", "a")["status"], "going")  # repeat
        self.post(trip, "signup", "a", {"guest_name": "Gil"}, expect=409)
        self.post(trip, "dropout", "a")
        self.assertEqual(self.status(trip, "b"), "offered")
        self.post(trip, "accept", "b")
        self.assertEqual(self.status(trip, "b"), "going")

    def test_open_before_window(self):
        self.add("a")
        trip = self.trip(2, START + timedelta(days=10))
        self.assertEqual(self.post(trip, "signup", "a")["status"], "going")


class SignupDefault(Base):
    def test_zero_means_open_until_start(self):
        self.add("a")
        trip = self.trip(2)
        self.tick(START - timedelta(minutes=5))
        self.assertEqual(self.post(trip, "signup", "a")["status"], "going")

    def test_bad_values_stop_start(self):
        for bad in (-1, "12", None, True):
            self.write("config.json", json.dumps({"signup_closes_hours": bad}))
            with self.assertRaises(SetupError):
                App(self.data, ROOT, BOSS)


class HeaderLogin(Base):
    options = {"auth_method": "header"}

    def login(self, email):
        return None

    def test_header(self):
        self.call("GET", "/trips", headers={"x-member-email": BOSS.upper()}, expect=200)
        self.call("GET", "/trips", headers={"x-member-email": "no@x.com"}, expect=401)
        self.call("POST", "/login/request", {"email": BOSS}, expect=403)


class ReserveLimit(Base):
    def make(self, places=1, **extra):
        body = {"title": "Walk", "starts_at": START.isoformat(), "places": places, **extra}
        return self.call("POST", "/trips", body, self.boss, 201)["id"]

    def test_default_is_no_limit_and_shown_everywhere(self):
        self.add("a", "b", "c")
        trip = self.make()
        self.assertIsNone(self.view(trip)["reserve_limit"])
        self.assertIsNone(self.view(trip, "a")["reserve_limit"])
        listed = self.call("GET", "/trips", who=self.sessions["a"], expect=200)["trips"]
        self.assertIsNone(listed[0]["reserve_limit"])
        for name in "abc":
            self.post(trip, "signup", name)
        self.assertEqual(self.status(trip, "c"), "waiting")

    def test_bad_values_are_refused(self):
        trip = self.make(reserve_limit=2)
        for bad in (-1, 1.5, "2", True, [1]):
            self.call("PATCH", f"/trips/{trip}", {"reserve_limit": bad}, self.boss, 400)
            self.call("POST", "/trips", {"title": "W", "starts_at": START.isoformat(),
                                         "places": 2, "reserve_limit": bad}, self.boss, 400)
        self.assertEqual(self.view(trip)["reserve_limit"], 2)
        self.call("PATCH", f"/trips/{trip}", {"reserve_limit": None}, self.boss, 200)
        self.assertIsNone(self.view(trip)["reserve_limit"])
        self.call("PATCH", f"/trips/{trip}", {"title": "Other"}, self.boss, 200)
        self.assertIsNone(self.view(trip)["reserve_limit"])

    def test_full_waiting_list_refuses_and_zero_means_none(self):
        self.add("a", "b", "c", "d")
        trip = self.make(reserve_limit=1)
        self.post(trip, "signup", "a")
        self.assertEqual(self.post(trip, "signup", "b")["status"], "waiting")
        self.post(trip, "signup", "c", expect=409)
        self.assertEqual(self.status(trip, "c"), "none")
        self.assertEqual(self.post(trip, "signup", "b")["position"], 1)  # repeat is fine
        self.post(trip, "dropout", "a")  # b moves up, room to wait again
        self.assertEqual(self.post(trip, "signup", "c")["status"], "waiting")
        none = self.make(reserve_limit=0)
        self.assertEqual(self.post(none, "signup", "a")["status"], "going")
        self.post(none, "signup", "b", expect=409)
        self.call("POST", f"/trips/{none}/signup", {"member_id": self.ids["c"]}, self.boss, 409)

    def test_lowering_keeps_those_waiting(self):
        self.add("a", "b", "c", "d")
        trip = self.make(reserve_limit=5)
        for name in "abcd":
            self.post(trip, "signup", name)
        self.call("PATCH", f"/trips/{trip}", {"reserve_limit": 0}, self.boss, 200)
        self.assertEqual(len(self.view(trip)["waiting"]), 3)
        self.assertEqual(self.status(trip, "d"), "waiting")

    def test_copy_and_export(self):
        trip = self.make(reserve_limit=3)
        new = self.call("POST", f"/trips/{trip}/copy",
                        {"starts_at": (START + timedelta(days=7)).isoformat()}, self.boss, 201)
        self.assertEqual(self.view(new["id"])["reserve_limit"], 3)
        document = self.call("GET", "/export", who=self.boss, expect=200)
        self.assertEqual([t["reserve_limit"] for t in document["trips"]], [3, 3])
        old = json.loads(json.dumps(document))
        for row in old["trips"]:
            del row["reserve_limit"]
        for name, doc, want in (("new.json", document, [3, 3]), ("old.json", old, [None, None])):
            self.write(name, json.dumps(doc))
            app = App(os.path.join(self.data, "copy" + name), ROOT, BOSS,
                      import_file=os.path.join(self.data, name))
            rows = app.store.all("SELECT reserve_limit FROM trips ORDER BY id")
            self.assertEqual([r["reserve_limit"] for r in rows], want)

    def test_database_from_before_the_change_is_upgraded(self):
        import sqlite3
        from club.store import Store
        path = os.path.join(self.data, "olddb2")
        os.makedirs(path)
        db = sqlite3.connect(os.path.join(path, "club.db"))
        db.execute("CREATE TABLE trips (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,"
                   " starts_at INTEGER NOT NULL, places INTEGER NOT NULL,"
                   " cancelled INTEGER NOT NULL DEFAULT 0, alerted_for INTEGER,"
                   " meeting_point TEXT NOT NULL DEFAULT '')")
        db.execute("INSERT INTO trips (title, starts_at, places) VALUES ('t', 1, 1)")
        db.commit()
        db.close()
        self.assertIsNone(Store(path).one("SELECT reserve_limit FROM trips")["reserve_limit"])


class Reopening(Base):
    def cancel(self, trip):
        self.call("POST", f"/trips/{trip}/cancel", {}, self.boss, 200)

    def reopen(self, trip, who=None, expect=200):
        return self.call("POST", f"/trips/{trip}/reopen", {}, who or self.boss, expect)

    def test_bookings_come_back_as_they_were(self):
        self.add("a", "b", "c", "d")
        trip = self.trip(2)
        self.post(trip, "signup", "a", {"guest_name": "Gil"})
        self.post(trip, "signup", "b")
        self.post(trip, "signup", "c")
        self.post(trip, "signup", "d")
        before = self.view(trip)
        self.cancel(trip)
        self.assertTrue(self.view(trip)["cancelled"])
        self.reopen(trip)
        after = self.view(trip)
        self.assertFalse(after["cancelled"])
        for key in ("going", "waiting", "places_taken"):
            self.assertEqual(after[key], before[key])
        self.assertEqual(self.status(trip, "c"), "waiting")
        self.assertEqual(self.view(trip, "d")["me"]["position"], 3)
        self.assertEqual(self.post(trip, "signup", "a")["status"], "going")

    def test_everyone_booked_gets_one_reopened_mail(self):
        self.add("a", "b", "c")
        trip = self.trip(1)
        self.post(trip, "signup", "a")
        self.post(trip, "signup", "b")
        self.cancel(trip)
        self.reopen(trip)
        for name, count in (("a", 1), ("b", 1), ("c", 0)):
            self.assertEqual(len(self.mails(name, "reopened")), count)
        mail = self.mails("a", "reopened")[0]
        self.assertIn("Ridge walk", mail["body"])
        self.assertIn(BOSS, mail["reply_to"])

    def test_not_cancelled_changes_nothing(self):
        self.add("a")
        trip = self.trip(1)
        self.post(trip, "signup", "a")
        self.reopen(trip)
        self.assertEqual(self.mails(kind="reopened"), [])
        self.assertEqual(self.status(trip, "a"), "going")
        self.cancel(trip)
        self.reopen(trip)
        self.reopen(trip)  # again
        self.assertEqual(len(self.mails("a", "reopened")), 1)

    def test_started_trip_cannot_be_reopened(self):
        self.add("a")
        trip = self.trip(1)
        self.post(trip, "signup", "a")
        self.cancel(trip)
        self.tick(START + timedelta(minutes=1))
        self.reopen(trip, expect=409)
        self.assertTrue(self.view(trip)["cancelled"])
        self.assertEqual(self.mails(kind="reopened"), [])

    def test_only_organisers(self):
        self.add("a")
        trip = self.trip(1)
        self.cancel(trip)
        self.reopen(trip, self.sessions["a"], 403)
        self.assertTrue(self.view(trip)["cancelled"])
        self.call("POST", "/trips/999/reopen", {}, self.boss, 404)

    def test_works_again_after_reopening(self):
        self.add("a", "b")
        trip = self.trip(1)
        self.post(trip, "signup", "a")
        self.post(trip, "signup", "b")
        self.cancel(trip)
        self.reopen(trip)
        self.post(trip, "dropout", "a")
        self.assertEqual(self.status(trip, "b"), "going")
        self.call("PATCH", f"/trips/{trip}", {"title": "New"}, self.boss, 200)

    def test_removed_member_loses_place_and_next_moves_up(self):
        self.add("a", "b")
        trip = self.trip(1)
        self.post(trip, "signup", "a")
        self.post(trip, "signup", "b")
        self.cancel(trip)
        self.call("DELETE", f"/members/{self.ids['a']}", None, self.boss, 200)
        self.reopen(trip)
        self.assertEqual(self.status(trip, "b"), "going")
        self.assertEqual(self.mails("a", "reopened"), [])
        self.assertEqual(len(self.mails("b", "reopened")), 1)

    def test_reopen_is_logged(self):
        trip = self.trip(1)
        self.cancel(trip)
        self.reopen(trip)
        log = self.call("GET", "/log", who=self.boss, expect=200)["log"]
        self.assertTrue(any(e["trip_id"] == trip and "reopened" in e["action"] for e in log))


class Stats(Base):
    def stats(self, who=None, expect=200):
        return self.call("GET", "/stats", who=who or self.boss, expect=expect)

    def test_members_only_refused(self):
        self.add("a")
        self.stats(self.sessions["a"], 403)

    def test_empty_club(self):
        self.assertEqual(self.stats(), {"members": 1, "upcoming_trips": 0, "places": 0,
                                        "places_taken": 0, "waiting": 0})

    def test_counts(self):
        self.add("a", "b", "c", "d")
        one, two = self.trip(2), self.trip(3, START + timedelta(days=1))
        self.post(one, "signup", "a", {"guest_name": "Gil"})
        self.post(one, "signup", "b")
        self.post(one, "signup", "c")
        self.post(two, "signup", "d")
        self.assertEqual(self.stats(), {"members": 5, "upcoming_trips": 2, "places": 5,
                                        "places_taken": 3, "waiting": 2})

    def test_removed_cancelled_and_started_are_left_out(self):
        self.add("a", "b")
        gone, started, live = self.trip(2), self.trip(4, START - timedelta(days=1)), self.trip(5)
        self.post(gone, "signup", "a")
        self.post(started, "signup", "a")
        self.post(live, "signup", "b")
        self.call("POST", f"/trips/{gone}/cancel", {}, self.boss, 200)
        self.call("DELETE", f"/members/{self.ids['a']}", None, self.boss, 200)
        self.tick(START - timedelta(hours=12))
        self.assertEqual(self.stats(), {"members": 2, "upcoming_trips": 1, "places": 5,
                                        "places_taken": 1, "waiting": 0})


if __name__ == "__main__":
    unittest.main()
