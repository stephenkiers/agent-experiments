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


class MyTrips(Base):
    def mine(self, name):
        return self.call("GET", "/me/trips", who=self.sessions[name], expect=200)["trips"]

    def test_lists_own_upcoming_trips_soonest_first(self):
        self.add("a", "b", "c")
        later = self.trip(1, START + timedelta(days=3))
        sooner = self.trip(1, START)
        other = self.trip(1, START + timedelta(days=1))
        self.call("PATCH", f"/trips/{sooner}", {"meeting_point": "Station"}, self.boss, 200)
        self.post(later, "signup", "a")
        self.post(sooner, "signup", "a")
        self.post(later, "signup", "b")
        self.post(other, "signup", "c")
        mine = self.mine("a")
        self.assertEqual([t["id"] for t in mine], [sooner, later])
        self.assertEqual(mine[0], {"id": sooner, "title": "Ridge walk", "meeting_point": "Station",
                                   "starts_at": self.view(sooner)["starts_at"], "status": "going"})
        self.assertEqual(mine[1]["status"], "going")
        self.assertNotIn("position", mine[1])
        self.assertEqual(self.mine("b"), [dict(mine[1], status="waiting", position=1)])
        self.assertEqual(self.mine("a")[0]["starts_at"], self.view(sooner)["starts_at"])

    def test_offered_cancelled_started_and_dropped_are_handled(self):
        self.add("a", "b", "c", "d")
        trip = self.trip(1)
        self.post(trip, "signup", "a")
        self.post(trip, "signup", "b", {"guest_name": "Gil"})
        self.post(trip, "signup", "c", {"guest_name": "Hal"})
        self.post(trip, "dropout", "a")
        self.assertEqual(self.mine("a"), [])
        entry = self.mine("b")[0]
        self.assertEqual((entry["status"], entry["position"]), ("offered", 1))
        entry = self.mine("c")[0]
        self.assertEqual((entry["status"], entry["position"]), ("waiting", 2))
        self.assertEqual(self.mine("d"), [])
        self.call("POST", f"/trips/{trip}/cancel", {}, self.boss, 200)
        self.assertEqual((self.mine("b"), self.mine("c")), ([], []))
        started = self.trip(2, START + timedelta(days=1))
        self.post(started, "signup", "c")
        self.assertEqual(len(self.mine("c")), 1)
        self.tick(START + timedelta(days=1))
        self.assertEqual(self.mine("c"), [])

    def test_needs_a_login(self):
        self.call("GET", "/me/trips", expect=401)


class Reopen(Base):
    def cancel(self, trip):
        self.call("POST", f"/trips/{trip}/cancel", {}, self.boss, 200)

    def reopen(self, trip, who=None, expect=200):
        return self.call("POST", f"/trips/{trip}/reopen", {}, who or self.boss, expect)

    def test_bookings_return_as_they_were_and_each_is_mailed_once(self):
        self.add("a", "b", "c", "d")
        trip = self.trip(2)
        for name in "abcd":
            self.post(trip, "signup", name)
        self.cancel(trip)
        self.assertTrue(self.view(trip)["cancelled"])
        before = len(self.mails(kind="reopened"))
        self.reopen(trip)
        shown = self.view(trip)
        self.assertFalse(shown["cancelled"])
        self.assertEqual([p["member_id"] for p in shown["going"]], [self.ids["a"], self.ids["b"]])
        self.assertEqual([p["member_id"] for p in shown["waiting"]], [self.ids["c"], self.ids["d"]])
        self.assertEqual(shown["places_taken"], 2)
        self.assertEqual(len(self.mails(kind="reopened")) - before, 4)
        for name in "abcd":
            self.assertEqual(len(self.mails(to=name, kind="reopened")), 1)
        self.post(trip, "dropout", "a")
        self.assertEqual(self.status(trip, "c"), "going")

    def test_reopening_an_open_trip_does_nothing(self):
        self.add("a")
        trip = self.trip(2)
        self.post(trip, "signup", "a")
        self.reopen(trip)
        self.assertEqual(self.mails(kind="reopened"), [])
        self.assertEqual(self.status(trip, "a"), "going")

    def test_only_organisers_and_not_after_the_start(self):
        self.add("a")
        trip = self.trip(2)
        self.post(trip, "signup", "a")
        self.cancel(trip)
        self.reopen(trip, self.sessions["a"], 403)
        self.assertTrue(self.view(trip)["cancelled"])
        self.tick(START + timedelta(hours=1))
        self.reopen(trip, expect=409)
        self.assertTrue(self.view(trip)["cancelled"])
        self.assertEqual(self.mails(kind="reopened"), [])

    def test_member_removed_while_cancelled_is_not_brought_back(self):
        self.add("a", "b")
        trip = self.trip(1)
        self.post(trip, "signup", "a")
        self.post(trip, "signup", "b")
        self.cancel(trip)
        self.call("DELETE", f"/members/{self.ids['a']}", None, self.boss, 200)
        self.reopen(trip)
        self.assertEqual(self.mails(to="a", kind="reopened"), [])
        self.assertEqual(self.status(trip, "b"), "going")


class MeetingPoint(Base):
    def make(self, **extra):
        return self.call("POST", "/trips", {
            "title": "Ridge walk", "starts_at": START.isoformat(), "places": 2, **extra},
            self.boss, 201)["id"]

    def test_set_change_clear_and_show(self):
        self.add("a")
        self.assertEqual(self.view(self.trip(2))["meeting_point"], "")
        trip = self.make(meeting_point="Car park by the church")
        self.assertEqual(self.view(trip)["meeting_point"], "Car park by the church")
        self.assertEqual(self.view(trip, "a")["meeting_point"], "Car park by the church")
        listed = self.call("GET", "/trips", who=self.sessions["a"], expect=200)["trips"]
        self.assertEqual({t["id"]: t["meeting_point"] for t in listed}[trip],
                         "Car park by the church")
        self.call("PATCH", f"/trips/{trip}", {"title": "Other"}, self.boss, 200)
        self.assertEqual(self.view(trip)["meeting_point"], "Car park by the church")
        self.call("PATCH", f"/trips/{trip}", {"meeting_point": "Station"}, self.boss, 200)
        self.assertEqual(self.view(trip)["meeting_point"], "Station")
        self.call("PATCH", f"/trips/{trip}", {"meeting_point": ""}, self.boss, 200)
        self.assertEqual(self.view(trip)["meeting_point"], "")

    def test_bad_values_are_refused(self):
        trip = self.make(meeting_point="x" * 200)
        for bad in (5, None, ["a"], "x" * 201):
            for reply in (
                self.call("POST", "/trips", {"title": "T", "starts_at": START.isoformat(),
                                             "places": 2, "meeting_point": bad},
                          self.boss),
                self.call("PATCH", f"/trips/{trip}", {"meeting_point": bad}, self.boss),
            ):
                self.assertIn("meeting point", reply["message"])
        self.assertEqual(self.view(trip)["meeting_point"], "x" * 200)

    def test_export_carries_it_and_old_exports_load(self):
        trip = self.make(meeting_point="Car park by the church")
        document = self.call("GET", "/export", who=self.boss, expect=200)
        self.assertEqual(document["trips"][0]["meeting_point"], "Car park by the church")
        for row in document["trips"]:
            del row["meeting_point"]
        self.write("old.json", json.dumps(document))
        other = os.path.join(self.data, "copy")
        self.app = App(other, ROOT, BOSS, import_file=os.path.join(self.data, "old.json"))
        self.data = other
        self.write("now.txt", "2027-04-11T08:00:00Z")
        self.app.mail.start()
        self.boss = self.login(BOSS)
        self.assertEqual(self.view(trip)["meeting_point"], "")

    def test_database_from_before_the_change_is_upgraded(self):
        trip = self.make()
        self.app.store.db.execute("ALTER TABLE trips DROP COLUMN meeting_point")
        self.app.store.db.close()
        self.app = App(self.data, ROOT, BOSS)
        self.app.mail.start()
        self.assertEqual(self.view(trip)["meeting_point"], "")


class CopyTrip(Base):
    def test_copy_keeps_details_and_starts_empty(self):
        self.add("a", "b")
        self.add("org", organiser=True)
        source = self.call("POST", "/trips", {
            "title": "Ridge walk", "starts_at": START.isoformat(), "places": 3,
            "meeting_point": "Station", "contacts": [self.ids["org"]]}, self.boss, 201)["id"]
        self.post(source, "signup", "a")
        self.call("POST", f"/trips/{source}/cancel", {}, self.boss, 200)
        later = (START + timedelta(days=7)).isoformat()
        new = self.call("POST", f"/trips/{source}/copy", {"starts_at": later}, self.boss, 201)["id"]
        self.assertNotEqual(new, source)
        copy = self.view(new)
        self.assertEqual((copy["title"], copy["places"], copy["meeting_point"]),
                         ("Ridge walk", 3, "Station"))
        self.assertEqual(copy["contacts"], [self.ids["org"]])
        self.assertEqual(copy["places_taken"], 0)
        self.assertFalse(copy["cancelled"])
        self.assertEqual((copy["going"], copy["waiting"]), ([], []))
        self.assertTrue(self.view(source)["cancelled"])
        self.assertEqual(self.view(source)["places_taken"], 1)
        self.post(new, "signup", "b")
        self.assertEqual(self.view(new)["places_taken"], 1)
        self.assertEqual(self.view(source)["places_taken"], 1)

    def test_copy_refusals_and_access(self):
        self.add("a")
        trip = self.trip(2)
        path = f"/trips/{trip}/copy"
        self.call("POST", path, {}, self.boss, 400)
        self.call("POST", path, {"starts_at": "soon"}, self.boss, 400)
        self.call("POST", path, {"starts_at": (START - timedelta(days=30)).isoformat()},
                  self.boss, 400)
        self.call("POST", path, {"starts_at": (START + timedelta(days=1)).isoformat()},
                  self.sessions["a"], 403)
        self.call("POST", "/trips/9999/copy", {"starts_at": START.isoformat()}, self.boss, 404)
        self.assertEqual(len(self.call("GET", "/trips", who=self.boss, expect=200)["trips"]), 1)


class ChangeMember(Base):
    def patch(self, name, body, expect=200, who=None):
        return self.call("PATCH", f"/members/{self.ids[name]}", body, who or self.boss, expect)

    def test_details_change_and_are_checked(self):
        self.add("a", "b")
        self.patch("a", {"name": "Ann New", "phone": "999"})
        trip = self.trip(2)
        self.post(trip, "signup", "a")
        going = self.view(trip)["going"][0]
        self.assertEqual((going["name"], going["phone"]), ("Ann New", "999"))
        self.patch("a", {"phone": ""})
        self.patch("a", {}, 400)
        self.patch("a", {"name": "  "}, 400)
        self.patch("a", {"email": "nonsense"}, 400)
        self.patch("a", {"name": "Kept", "email": "bad"}, 400)
        self.assertEqual(self.view(trip)["going"][0]["name"], "Ann New")
        self.assertEqual(self.view(trip, "a")["me"]["status"], "going")

    def test_address_clash_and_own_address(self):
        self.add("a", "b")
        self.patch("a", {"email": " B@X.com "}, 409)
        self.patch("a", {"email": " A@X.COM ", "name": "Ann"})
        self.call("POST", "/members", {"email": "A@x.com", "name": "Other"}, self.boss, 409)

    def test_missing_removed_and_not_organiser(self):
        self.add("a", "b")
        self.patch("a", {"name": "X"}, 403, self.sessions["b"])
        self.call("PATCH", f"/members/{self.ids['a']}", {"name": "X"}, expect=401)
        self.call("PATCH", "/members/9999", {"name": "X"}, self.boss, 404)
        self.call("DELETE", f"/members/{self.ids['a']}", who=self.boss, expect=200)
        self.patch("a", {"name": "X"}, 404)

    def test_new_address_takes_over_login(self):
        self.add("a")
        trip = self.trip(2)
        self.post(trip, "signup", "a")
        self.call("POST", "/login/request", {"email": "a@x.com"}, expect=200)
        old_link = re.search(r"token=([\w-]+)", self.mails("a", "login")[-1]["body"]).group(1)
        self.patch("a", {"email": "new@x.com"})
        self.call("POST", "/login", {"token": old_link}, expect=401)
        before = len(self.mails("a", "login"))
        self.call("POST", "/login/request", {"email": "a@x.com"}, expect=200)
        self.assertEqual(len(self.mails("a", "login")), before)
        self.call("POST", "/login/request", {"email": "New@x.com"}, expect=200)
        self.assertEqual(len(self.mails("new", "login")), 1)
        token = re.search(r"token=([\w-]+)", self.mails("new", "login")[0]["body"]).group(1)
        reply = self.call("POST", "/login", {"token": token}, expect=200)
        self.assertEqual(reply["member_id"], self.ids["a"])
        self.assertEqual(self.call("GET", f"/trips/{trip}", who=reply["session"])["me"]["status"],
                         "going")
        self.assertEqual(self.view(trip)["places_taken"], 1)


class SignupCloses(Base):
    config = {"signup_closes_hours": 48}

    def test_closed_sign_up_refused_but_dropout_and_accept_work(self):
        self.add("a", "b", "c", "d")
        trip = self.trip(1)
        self.post(trip, "signup", "a")
        self.post(trip, "signup", "b")
        self.clock(START - timedelta(hours=48))  # exactly 48 hours: still open
        self.assertEqual(self.post(trip, "signup", "c")["status"], "waiting")
        self.clock(START - timedelta(hours=47))
        self.assertIn("closed", self.post(trip, "signup", "d", expect=409)["message"])
        self.assertEqual(self.status(trip, "d"), "none")
        self.assertEqual(self.post(trip, "signup", "a")["status"], "going")  # repeat
        self.post(trip, "signup", "a", {"guest_name": "Gil"}, expect=409)
        self.clock(START - timedelta(hours=20))  # inside the late window too
        self.post(trip, "dropout", "a")  # b and c are offered the place
        self.assertEqual(self.post(trip, "accept", "c"), {"status": "going"})
        self.post(trip, "dropout", "c")

    def test_default_and_bad_values(self):
        for value in ("soon", -1, None, True):
            self.write("config.json", json.dumps({"signup_closes_hours": value}))
            with self.assertRaises(SetupError):
                App(self.data, ROOT, BOSS)
        self.write("config.json", "{}")
        self.app = App(self.data, ROOT, BOSS)
        self.app.mail.start()
        self.boss = self.login(BOSS)
        self.add("a")
        trip = self.trip(1)
        self.clock(START - timedelta(hours=1))
        self.assertEqual(self.post(trip, "signup", "a")["status"], "going")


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
        return self.call("POST", "/trips", {
            "title": "Ridge walk", "starts_at": START.isoformat(), "places": places, **extra},
            self.boss, 201)["id"]

    def test_default_is_no_limit_and_values_are_checked(self):
        self.add("a")
        trip = self.trip(1)
        self.assertIsNone(self.view(trip)["reserve_limit"])
        listed = self.call("GET", "/trips", who=self.sessions["a"], expect=200)["trips"]
        self.assertIsNone(listed[0]["reserve_limit"])
        for bad in (-1, 1.5, "2", True, [1]):
            for reply in (
                self.call("POST", "/trips", {"title": "T", "starts_at": START.isoformat(),
                                             "places": 2, "reserve_limit": bad}, self.boss),
                self.call("PATCH", f"/trips/{trip}", {"reserve_limit": bad}, self.boss),
            ):
                self.assertIn("waiting list", reply["message"])
        self.call("PATCH", f"/trips/{trip}", {"reserve_limit": 2}, self.boss, 200)
        self.assertEqual(self.view(trip, "a")["reserve_limit"], 2)
        self.call("PATCH", f"/trips/{trip}", {"reserve_limit": None}, self.boss, 200)
        self.assertIsNone(self.view(trip)["reserve_limit"])

    def test_full_waiting_list_refuses_and_zero_means_none(self):
        self.add("a", "b", "c", "d")
        trip = self.make(1, reserve_limit=1)
        self.post(trip, "signup", "a")
        self.assertEqual(self.post(trip, "signup", "b")["status"], "waiting")
        reply = self.post(trip, "signup", "c", expect=409)
        self.assertIn("message", reply)
        self.assertEqual(self.status(trip, "c"), "none")
        # a repeat sign-up by someone already waiting is unchanged
        self.assertEqual(self.post(trip, "signup", "b")["position"], 1)
        # dropping out makes room again
        self.post(trip, "dropout", "b")
        self.assertEqual(self.post(trip, "signup", "c")["status"], "waiting")
        none = self.make(1, reserve_limit=0)
        self.post(none, "signup", "a")
        self.post(none, "signup", "b", expect=409)
        self.assertEqual(self.post(none, "dropout", "a")["status"], "none")
        self.assertEqual(self.post(none, "signup", "b")["status"], "going")

    def test_lowering_keeps_those_waiting(self):
        self.add("a", "b", "c")
        trip = self.make(1)
        for name in "abc":
            self.post(trip, "signup", name)
        self.call("PATCH", f"/trips/{trip}", {"reserve_limit": 0}, self.boss, 200)
        self.assertEqual(len(self.view(trip)["waiting"]), 2)
        self.add("d")
        self.post(trip, "signup", "d", expect=409)

    def test_late_window_and_copy_and_export(self):
        self.add("a", "b")
        trip = self.make(1, reserve_limit=0)
        self.post(trip, "signup", "a")
        self.clock(START - timedelta(hours=5))
        self.post(trip, "signup", "b", expect=409)
        copy = self.call("POST", f"/trips/{trip}/copy",
                         {"starts_at": (START + timedelta(days=7)).isoformat()}, self.boss, 201)
        self.assertEqual(self.view(copy["id"])["reserve_limit"], 0)
        document = self.call("GET", "/export", who=self.boss, expect=200)
        self.assertEqual([t["reserve_limit"] for t in document["trips"]], [0, 0])

    def test_old_export_and_old_database_load(self):
        trip = self.make(2, reserve_limit=3)
        document = self.call("GET", "/export", who=self.boss, expect=200)
        for row in document["trips"]:
            del row["reserve_limit"]
        self.write("old.json", json.dumps(document))
        other = os.path.join(self.data, "copy")
        self.app = App(other, ROOT, BOSS, import_file=os.path.join(self.data, "old.json"))
        self.data = other
        self.write("now.txt", "2027-04-11T08:00:00Z")
        self.app.mail.start()
        self.boss = self.login(BOSS)
        self.assertIsNone(self.view(trip)["reserve_limit"])
        self.app.store.db.execute("ALTER TABLE trips DROP COLUMN reserve_limit")
        self.app.store.db.close()
        self.app = App(self.data, ROOT, BOSS)
        self.app.mail.start()
        self.assertIsNone(self.view(trip)["reserve_limit"])


class Stats(Base):
    def stats(self, who=None, expect=200):
        return self.call("GET", "/stats", who=who or self.boss, expect=expect)

    def test_members_cannot_read_stats(self):
        self.add("a")
        self.call("GET", "/stats", who=self.sessions["a"], expect=403)

    def test_empty_club(self):
        self.assertEqual(self.stats(), {
            "members": 1, "upcoming_trips": 0, "places": 0, "places_taken": 0, "waiting": 0})

    def test_counts_upcoming_trips_only(self):
        self.add("a", "b", "c", "d")
        trip = self.trip(3)
        self.post(trip, "signup", "a", {"guest_name": "Guest"})
        self.post(trip, "signup", "b")
        self.post(trip, "signup", "c")
        self.post(trip, "signup", "d")
        cancelled = self.trip(5, START + timedelta(days=1))
        self.post(cancelled, "signup", "a")
        self.call("POST", f"/trips/{cancelled}/cancel", {}, self.boss, 200)
        self.call("DELETE", f"/members/{self.ids['d']}", None, self.boss, 200)
        self.assertEqual(self.stats(), {
            "members": 4, "upcoming_trips": 1, "places": 3, "places_taken": 3, "waiting": 1})
        self.clock(START + timedelta(hours=1))
        self.assertEqual(self.stats(), {
            "members": 4, "upcoming_trips": 0, "places": 0, "places_taken": 0, "waiting": 0})


if __name__ == "__main__":
    unittest.main()
