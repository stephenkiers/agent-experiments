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


class ChangeMember(Base):
    def patch(self, name, body, expect=200, who=None):
        return self.call("PATCH", f"/members/{self.ids[name]}", body, who or self.boss, expect)

    def test_details_and_address_change(self):
        self.add("a", "b")
        trip = self.trip(2)
        self.post(trip, "signup", "a")
        old_link = self.mails("a", "login")[-1]["body"]
        token = re.search(r"token=([\w-]+)", old_link).group(1)
        self.patch("a", {"name": " Ann  Lee ", "phone": "555"})
        going = self.view(trip)["going"][0]
        self.assertEqual((going["name"], going["phone"]), ("Ann Lee", "555"))
        self.patch("a", {"email": " A2@X.com "})
        self.call("POST", "/login", {"token": token}, expect=401)
        self.call("POST", "/login/request", {"email": "a@x.com"}, expect=200)
        self.call("POST", "/login/request", {"email": "a2@x.com"}, expect=200)
        sent = [m["to"] for m in self.mails(kind="login") if m["to"].lower().startswith("a")]
        self.assertEqual(sent.count("A2@X.com"), 1)
        self.assertEqual(sum(1 for t in sent if t == "a@x.com"), 1)
        self.sessions["a"] = self.login("a2@x.com")
        self.assertEqual(self.status(trip, "a"), "going")
        self.assertIn(("changed member", BOSS, "A2@X.com"), [
            (e["action"], e["by"], e["member"])
            for e in self.call("GET", "/log", who=self.boss)["log"]])

    def test_own_address_other_case_and_clashes(self):
        self.add("a", "b")
        self.patch("a", {"email": "A@X.COM"})
        self.patch("a", {"email": " b@x.com"}, 409)
        self.patch("a", {"email": "nonsense"}, 400)
        self.patch("a", {"name": ""}, 400)
        self.patch("a", {}, 400)
        self.call("DELETE", f"/members/{self.ids['b']}", who=self.boss, expect=200)
        self.patch("a", {"email": "b@x.com"}, 409)

    def test_access(self):
        self.add("a", "b")
        self.patch("a", {"name": "X"}, 403, self.sessions["b"])
        self.patch("a", {"name": "X"}, 401, "nope")
        self.call("PATCH", "/members/999", {"name": "X"}, self.boss, 404)
        self.call("DELETE", f"/members/{self.ids['b']}", who=self.boss, expect=200)
        self.patch("b", {"name": "X"}, 404)


class MyTrips(Base):
    def mine(self, name):
        return self.call("GET", "/me/trips", who=self.sessions[name], expect=200)["trips"]

    def test_my_trips(self):
        self.add("a", "b", "c")
        later = self.trip(1, START + timedelta(days=5))
        soon = self.trip(1)
        other = self.trip(1, START + timedelta(days=9))
        self.assertEqual(self.mine("a"), [])
        self.post(later, "signup", "a")
        self.post(soon, "signup", "b")
        self.post(soon, "signup", "a")
        self.post(other, "signup", "c")
        mine = self.mine("a")
        self.assertEqual([t["id"] for t in mine], [soon, later])
        self.assertEqual(mine[0]["status"], "waiting")
        self.assertEqual(mine[0]["position"], 1)
        self.assertEqual(mine[1]["status"], "going")
        self.assertNotIn("position", mine[1])
        self.assertEqual(set(mine[0]), {"id", "title", "starts_at", "meeting_point",
                                        "status", "position"})
        self.assertEqual([t["id"] for t in self.mine("c")], [other])

    def test_offered_cancelled_and_started_are_handled(self):
        self.add("a", "b")
        offered = self.trip(1, START + timedelta(days=5))
        gone = self.trip(1, START + timedelta(days=6))
        started = self.trip(1)
        self.post(offered, "signup", "b")
        self.post(offered, "signup", "a")
        self.post(gone, "signup", "a")
        self.post(started, "signup", "a")
        self.tick(START + timedelta(days=5) - timedelta(hours=2))
        self.post(offered, "dropout", "b")  # inside the late window: offered, not moved up
        self.call("POST", f"/trips/{gone}/cancel", {}, self.boss, 200)
        found = {t["id"]: t for t in self.mine("a")}
        self.assertNotIn(started, found)  # it has started
        self.assertNotIn(gone, found)  # it is cancelled
        self.assertEqual(found[offered]["status"], "offered")
        self.assertEqual(found[offered]["position"], 1)

    def test_needs_login(self):
        self.call("GET", "/me/trips", expect=401)


class MeetingPoint(Base):
    def make(self, **extra):
        body = {"title": "Ridge walk", "starts_at": START.isoformat(), "places": 2, **extra}
        return self.call("POST", "/trips", body, self.boss, 201)

    def test_default_set_clear_and_listing(self):
        trip = self.make()["id"]
        self.assertEqual(self.view(trip)["meeting_point"], "")
        self.call("PATCH", f"/trips/{trip}", {"meeting_point": "Car park by the church"},
                  self.boss, 200)
        self.assertEqual(self.view(trip)["meeting_point"], "Car park by the church")
        listed = self.call("GET", "/trips", who=self.boss, expect=200)["trips"]
        self.assertEqual(listed[0]["meeting_point"], "Car park by the church")
        self.call("PATCH", f"/trips/{trip}", {"title": "Other"}, self.boss, 200)
        self.assertEqual(self.view(trip)["meeting_point"], "Car park by the church")
        self.call("PATCH", f"/trips/{trip}", {"meeting_point": ""}, self.boss, 200)
        self.assertEqual(self.view(trip)["meeting_point"], "")

    def test_set_on_create_and_member_sees_it(self):
        self.add("a")
        trip = self.make(meeting_point="  Village hall ")["id"]
        self.assertEqual(self.view(trip, "a")["meeting_point"], "Village hall")

    def test_bad_values_refused(self):
        trip = self.make()["id"]
        for bad in (5, None, ["x"], "x" * 201):
            self.call("PATCH", f"/trips/{trip}", {"meeting_point": bad}, self.boss, 400)
            self.call("POST", "/trips", {"title": "T", "starts_at": START.isoformat(),
                                         "places": 2, "meeting_point": bad}, self.boss, 400)
        self.call("PATCH", f"/trips/{trip}", {"meeting_point": "x" * 200}, self.boss, 200)
        self.assertEqual(self.view(trip)["meeting_point"], "x" * 200)

    def test_export_carries_it_and_old_export_loads(self):
        trip = self.make(meeting_point="Stile")["id"]
        document = self.call("GET", "/export", who=self.boss, expect=200)
        self.assertEqual(document["trips"][0]["meeting_point"], "Stile")
        for item in document["trips"]:
            del item["meeting_point"]
        self.write("old.json", json.dumps(document))
        other = os.path.join(self.data, "copy")
        self.app = App(other, ROOT, BOSS, import_file=os.path.join(self.data, "old.json"))
        self.data = other
        self.write("now.txt", "2027-04-11T08:00:00Z")
        self.app.mail.start()
        self.assertEqual(
            self.call("GET", f"/trips/{trip}", who=self.login(BOSS))["meeting_point"], "")

    def test_old_database_is_upgraded(self):
        import sqlite3
        from club.store import Store
        folder = os.path.join(self.data, "old")
        os.makedirs(folder)
        db = sqlite3.connect(os.path.join(folder, "club.db"))
        db.execute("CREATE TABLE trips (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,"
                   " starts_at INTEGER NOT NULL, places INTEGER NOT NULL,"
                   " cancelled INTEGER NOT NULL DEFAULT 0, alerted_for INTEGER)")
        db.execute("INSERT INTO trips (title, starts_at, places) VALUES ('Old', 1, 2)")
        db.commit()
        db.close()
        store = Store(folder)
        self.assertEqual(store.one("SELECT meeting_point FROM trips")["meeting_point"], "")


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


class CopyTrip(Base):
    def test_copy_keeps_details_and_nobody_is_booked(self):
        self.add("a", "o2", organiser=True)
        trip = self.call("POST", "/trips", {
            "title": "Ridge walk", "starts_at": START.isoformat(), "places": 3,
            "meeting_point": "Car park", "contacts": [self.ids["o2"]]}, self.boss, 201)["id"]
        self.post(trip, "signup", "a")
        later = (START + timedelta(days=7)).isoformat()
        new = self.call("POST", f"/trips/{trip}/copy", {"starts_at": later}, self.boss, 201)["id"]
        self.assertNotEqual(new, trip)
        copy = self.view(new)
        self.assertEqual((copy["title"], copy["places"], copy["meeting_point"]),
                         ("Ridge walk", 3, "Car park"))
        self.assertEqual(copy["contacts"], [self.ids["o2"]])
        self.assertEqual((copy["places_taken"], copy["going"], copy["waiting"]), (0, [], []))
        self.assertTrue(copy["starts_at"].startswith((START + timedelta(days=7)).strftime("%Y-%m-%d")))
        self.assertEqual(self.view(trip)["places_taken"], 1)

    def test_copy_of_cancelled_trip_is_not_cancelled(self):
        trip = self.trip(2)
        self.call("POST", f"/trips/{trip}/cancel", {}, self.boss, 200)
        new = self.call("POST", f"/trips/{trip}/copy",
                        {"starts_at": (START + timedelta(days=7)).isoformat()}, self.boss, 201)["id"]
        self.assertFalse(self.view(new)["cancelled"])
        self.assertTrue(self.view(trip)["cancelled"])

    def test_copy_refusals(self):
        self.add("a")
        trip = self.trip(2)
        for body in ({}, {"starts_at": None}, {"starts_at": "soon"},
                     {"starts_at": (START - timedelta(days=30)).isoformat()}):
            self.call("POST", f"/trips/{trip}/copy", body, self.boss, 400)
        self.call("POST", "/trips/999/copy", {"starts_at": START.isoformat()}, self.boss, 404)
        self.call("POST", f"/trips/{trip}/copy", {"starts_at": START.isoformat()},
                  self.sessions["a"], 403)
        self.assertEqual(len(self.call("GET", "/trips", who=self.boss)["trips"]), 1)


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


class SignupCloses(Base):
    config = {"signup_closes_hours": 12}

    def test_closed_sign_up_refused_but_other_things_work(self):
        self.add("ann", "bob", "cat")
        trip = self.trip(1)
        self.post(trip, "signup", "ann", expect=200)
        self.post(trip, "signup", "bob", expect=200)  # waiting
        self.tick(START - timedelta(hours=12, minutes=1))
        self.post(trip, "signup", "cat", expect=200)  # still open
        self.tick(START - timedelta(hours=11, minutes=59))
        self.post(trip, "signup", "ann", expect=200)  # repeat: no change
        self.post(trip, "dropout", "cat", expect=200)
        other = self.trip(2)
        reply = self.post(other, "signup", "ann", expect=409)
        self.assertIn("closed", reply["message"])
        self.assertEqual(self.status(other, "ann"), "none")
        self.post(other, "signup", "ann", {"guest_name": "Zed"}, expect=409)
        # a held or open offer can still be accepted, and drop-out still moves people up
        self.post(trip, "dropout", "ann", expect=200)
        self.assertEqual(self.status(trip, "bob"), "offered")
        self.post(trip, "accept", "bob", expect=200)
        self.assertEqual(self.status(trip, "bob"), "going")

    def test_default_is_always_open(self):
        self.app.config.signup_closes_hours = 0
        self.add("ann")
        trip = self.trip(1)
        self.tick(START - timedelta(minutes=1))
        self.post(trip, "signup", "ann", expect=200)


class SignupClosesConfig(Base):
    def test_bad_values_stop_the_server(self):
        for bad in ['"soon"', "-1", "true", "null", "[1]"]:
            self.write("config.json", '{"signup_closes_hours": %s}' % bad)
            with self.assertRaises(SetupError):
                App(self.data, ROOT, BOSS)
        self.write("config.json", '{"signup_closes_hours": 1.5}')
        App(self.data, ROOT, BOSS)


class ReserveLimit(Base):
    def make(self, **extra):
        body = {"title": "Ridge walk", "starts_at": START.isoformat(), "places": 1, **extra}
        return self.call("POST", "/trips", body, self.boss, 201)["id"]

    def test_default_is_no_limit_and_shown_everywhere(self):
        self.add("a", "b", "c")
        trip = self.make()
        self.assertIsNone(self.view(trip)["reserve_limit"])
        self.assertIsNone(self.view(trip, "a")["reserve_limit"])
        self.assertIsNone(self.call("GET", "/trips", who=self.sessions["a"])["trips"][0]["reserve_limit"])
        for name in "abc":
            self.post(trip, "signup", name)
        self.assertEqual(self.status(trip, "c"), "waiting")

    def test_full_waiting_list_refuses_new_waiters_only(self):
        self.add("a", "b", "c", "d")
        trip = self.make(reserve_limit=1)
        self.post(trip, "signup", "a")
        self.assertEqual(self.post(trip, "signup", "b"), {"status": "waiting", "position": 1})
        self.post(trip, "signup", "c", expect=409)
        self.assertEqual(self.status(trip, "c"), "none")
        self.assertEqual(self.post(trip, "signup", "b"), {"status": "waiting", "position": 1})
        self.post(trip, "signup", "a")  # repeat is fine
        self.post(trip, "dropout", "a")  # b moves up, the list has room again
        self.assertEqual(self.status(trip, "b"), "going")
        self.assertEqual(self.post(trip, "signup", "c"), {"status": "waiting", "position": 1})
        self.post(trip, "signup", "d", expect=409)

    def test_zero_means_no_waiting_list_but_free_places_work(self):
        self.add("a", "b")
        trip = self.make(reserve_limit=0)
        self.post(trip, "signup", "a")
        self.post(trip, "signup", "b", expect=409)
        self.call("POST", f"/trips/{trip}/signup", {"member_id": self.ids["b"]},
                  self.boss, 409)

    def test_lowering_keeps_those_waiting(self):
        self.add("a", "b", "c", "d")
        trip = self.make(reserve_limit=5)
        for name in "abc":
            self.post(trip, "signup", name)
        self.call("PATCH", f"/trips/{trip}", {"reserve_limit": 0}, self.boss, 200)
        self.assertEqual(self.view(trip)["reserve_limit"], 0)
        self.assertEqual([w["member_id"] for w in self.view(trip)["waiting"]],
                         [self.ids["b"], self.ids["c"]])
        self.post(trip, "signup", "d", expect=409)
        self.call("PATCH", f"/trips/{trip}", {"reserve_limit": None}, self.boss, 200)
        self.assertIsNone(self.view(trip)["reserve_limit"])
        self.post(trip, "signup", "d")

    def test_pair_that_would_wait_is_refused(self):
        self.add("a", "b")
        trip = self.make(places=2, reserve_limit=0)
        self.post(trip, "signup", "a")
        self.post(trip, "signup", "b", {"guest_name": "Gil"}, 409)

    def test_bad_values_refused_and_other_changes_keep_it(self):
        trip = self.make(reserve_limit=3)
        for bad in (-1, 1.5, "2", True, [1]):
            self.call("PATCH", f"/trips/{trip}", {"reserve_limit": bad}, self.boss, 400)
            self.call("POST", "/trips", {"title": "T", "starts_at": START.isoformat(),
                                         "places": 2, "reserve_limit": bad}, self.boss, 400)
        self.call("PATCH", f"/trips/{trip}", {"title": "Other"}, self.boss, 200)
        self.assertEqual(self.view(trip)["reserve_limit"], 3)

    def test_copy_and_export_carry_it_and_old_export_loads(self):
        trip = self.make(reserve_limit=2)
        new = self.call("POST", f"/trips/{trip}/copy",
                        {"starts_at": (START + timedelta(days=7)).isoformat()}, self.boss, 201)["id"]
        self.assertEqual(self.view(new)["reserve_limit"], 2)
        document = self.call("GET", "/export", who=self.boss, expect=200)
        self.assertEqual([t["reserve_limit"] for t in document["trips"]], [2, 2])
        for item in document["trips"]:
            del item["reserve_limit"]
        self.write("old.json", json.dumps(document))
        other = os.path.join(self.data, "copy")
        self.app = App(other, ROOT, BOSS, import_file=os.path.join(self.data, "old.json"))
        self.data = other
        self.write("now.txt", "2027-04-11T08:00:00Z")
        self.app.mail.start()
        self.assertIsNone(self.call("GET", f"/trips/{trip}", who=self.login(BOSS))["reserve_limit"])

    def test_old_database_is_upgraded(self):
        import sqlite3
        from club.store import Store
        folder = os.path.join(self.data, "old2")
        os.makedirs(folder)
        db = sqlite3.connect(os.path.join(folder, "club.db"))
        db.execute("CREATE TABLE trips (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,"
                   " starts_at INTEGER NOT NULL, places INTEGER NOT NULL,"
                   " cancelled INTEGER NOT NULL DEFAULT 0, alerted_for INTEGER)")
        db.execute("INSERT INTO trips (title, starts_at, places) VALUES ('Old', 1, 2)")
        db.commit()
        db.close()
        self.assertIsNone(Store(folder).one("SELECT reserve_limit FROM trips")["reserve_limit"])


class Reopen(Base):
    def cancelled_trip(self, places=1):
        self.add("a", "b", "c")
        trip = self.trip(places)
        self.post(trip, "signup", "a")
        self.post(trip, "signup", "b")
        self.post(trip, "signup", "c")
        self.call("POST", f"/trips/{trip}/cancel", {}, self.boss, 200)
        return trip

    def test_reopen_restores_everyone_in_order_and_mails_them(self):
        trip = self.cancelled_trip()
        before = len(self.mails("a", "moved_up")) + len(self.mails("b", "moved_up"))
        self.call("POST", f"/trips/{trip}/reopen", {}, self.boss, 200)
        shown = self.view(trip)
        self.assertFalse(shown["cancelled"])
        self.assertEqual([p["member_id"] for p in shown["going"]], [self.ids["a"]])
        self.assertEqual([p["member_id"] for p in shown["waiting"]],
                         [self.ids["b"], self.ids["c"]])
        self.assertEqual(self.view(trip, "c")["me"], {"status": "waiting", "position": 2})
        for name in "abc":
            self.assertEqual(len(self.mails(name, "reopened")), 1)
        self.assertEqual(len(self.mails("a", "moved_up")) + len(self.mails("b", "moved_up")),
                         before)
        self.assertEqual(self.mails("a", "reopened")[0]["reply_to"], [BOSS])

    def test_reopen_not_cancelled_does_nothing(self):
        self.add("a")
        trip = self.trip(2)
        self.post(trip, "signup", "a")
        self.call("POST", f"/trips/{trip}/reopen", {}, self.boss, 200)
        self.assertEqual(self.mails(kind="reopened"), [])
        self.assertEqual(self.status(trip, "a"), "going")
        self.call("POST", f"/trips/{trip}/cancel", {}, self.boss, 200)
        self.call("POST", f"/trips/{trip}/reopen", {}, self.boss, 200)
        self.call("POST", f"/trips/{trip}/reopen", {}, self.boss, 200)
        self.assertEqual(len(self.mails("a", "reopened")), 1)

    def test_reopen_after_start_is_refused(self):
        trip = self.cancelled_trip()
        self.tick(START + timedelta(hours=1))
        reply = self.call("POST", f"/trips/{trip}/reopen", {}, self.boss, 409)
        self.assertIn("message", reply)
        self.assertTrue(self.view(trip)["cancelled"])
        self.assertEqual(self.mails(kind="reopened"), [])

    def test_reopen_is_for_organisers_only(self):
        trip = self.cancelled_trip()
        self.call("POST", f"/trips/{trip}/reopen", {}, self.sessions["a"], 403)
        self.call("POST", f"/trips/{trip}/reopen", {}, None, 401)
        self.call("POST", "/trips/999/reopen", {}, self.boss, 404)
        self.assertTrue(self.view(trip)["cancelled"])

    def test_member_removed_while_cancelled_is_not_mailed_and_place_passes_on(self):
        trip = self.cancelled_trip()
        self.call("DELETE", f"/members/{self.ids['a']}", None, self.boss, 200)
        self.call("POST", f"/trips/{trip}/reopen", {}, self.boss, 200)
        self.assertEqual(self.mails("a", "reopened"), [])
        self.assertEqual(self.status(trip, "b"), "going")
        self.assertEqual(self.view(trip, "c")["me"], {"status": "waiting", "position": 1})

    def test_reopened_trip_takes_signups_and_reminds_once(self):
        trip = self.cancelled_trip()
        self.add("d")
        self.call("POST", f"/trips/{trip}/reopen", {}, self.boss, 200)
        self.assertEqual(self.post(trip, "signup", "d"), {"status": "waiting", "position": 3})
        self.tick(START - timedelta(days=1))
        self.assertEqual(len(self.mails("a", "reminder")), 1)
        self.tick(START - timedelta(hours=3))
        self.assertEqual(len(self.mails("a", "reminder")), 1)


class Stats(Base):
    def stats(self, who=None, expect=200):
        return self.call("GET", "/stats", None, who or self.boss, expect)

    def test_members_only_get_403(self):
        self.add("a")
        self.call("GET", "/stats", None, self.sessions["a"], 403)
        self.call("GET", "/stats", None, None, 401)

    def test_empty_club(self):
        self.assertEqual(self.stats(), {"members": 1, "upcoming_trips": 0, "places": 0,
                                        "places_taken": 0, "waiting": 0})

    def test_counts_upcoming_trips_only(self):
        self.add("a", "b", "c", "d")
        trip = self.trip(2)
        self.post(trip, "signup", "a", {"guest_name": "Guest"})
        self.post(trip, "signup", "b")
        self.post(trip, "signup", "c")
        other = self.trip(5)
        self.post(other, "signup", "d")
        cancelled = self.trip(7)
        self.post(cancelled, "signup", "a")
        self.call("POST", f"/trips/{cancelled}/cancel", {}, self.boss, 200)
        self.call("DELETE", f"/members/{self.ids['d']}", None, self.boss, 200)
        self.assertEqual(self.stats(), {"members": 4, "upcoming_trips": 2, "places": 7,
                                        "places_taken": 2, "waiting": 2})

    def test_started_trips_are_left_out(self):
        self.add("a")
        trip = self.trip(3)
        self.post(trip, "signup", "a")
        self.tick(START + timedelta(hours=1))
        self.assertEqual(self.stats(), {"members": 2, "upcoming_trips": 0, "places": 0,
                                        "places_taken": 0, "waiting": 0})
