"""End-to-end tests of the rules, through the same entry point as HTTP requests.

Run with: python3 -m unittest discover tests
"""
import json
import tempfile
import unittest
from pathlib import Path

from club import config, members, web
from club.app import Context
from club.clock import Clock
from club.db import Database
from club.errors import Refused

START = "2027-06-12T08:00:00Z"   # Saturday, 09:00 in London
EARLY = "2027-06-01T12:00:00Z"
LATE = "2027-06-11T12:00:00Z"    # inside the last 24 hours


class ServiceTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        self.at(EARLY)
        self.ctx = Context(config.Config(), Clock(self.data),
                           Database(self.data / "club.db"), self.data)
        self.addCleanup(self.ctx.db.close)
        self.ctx.run(lambda conn: members.ensure_first_organiser(conn, "boss@example.org"))
        self.boss = self.log_in("boss@example.org")

    def at(self, moment):
        (self.data / "now.txt").write_text(moment)

    def tick(self):
        self.ctx.run(lambda conn: None)

    def call(self, method, path, session=None, body=None):
        auth = f"Bearer {session}" if session else None
        return web.handle(self.ctx, method, path, auth, json.dumps(body or {}).encode())[1]

    def refused(self, status, *args, **kwargs):
        with self.assertRaises(Refused) as caught:
            self.call(*args, **kwargs)
        self.assertEqual(caught.exception.status, status)

    def mail(self, kind=None, to=None):
        files = sorted((self.data / "outbox").glob("*.json"))
        messages = [json.loads(f.read_text()) for f in files]
        return [m for m in messages
                if kind in (None, m["kind"]) and to in (None, m["to"].split("@")[0])]

    def log_in(self, email):
        self.call("POST", "/login/request", body={"email": email})
        token = self.mail("login")[-1]["body"].split("token=")[1].split()[0]
        return self.call("POST", "/login", body={"token": token})["session"]

    def member(self, first):
        email = f"{first}@example.org"
        self.call("POST", "/members", self.boss,
                  {"email": email, "name": f"{first.title()} Olsen", "phone": "1"})
        return self.log_in(email)

    def trip(self, places):
        return "/trips/%d" % self.call("POST", "/trips", self.boss,
                                       {"title": "Ridge", "starts_at": START,
                                        "places": places})["id"]

    def join(self, trip, session, **body):
        return self.call("POST", trip + "/signup", session, body)["status"]

    def leave(self, trip, session, **body):
        self.call("POST", trip + "/dropout", session, body)

    def status(self, trip, session):
        return self.call("GET", trip, session)["my_status"]

    def test_freed_place_goes_to_first_waiting(self):
        trip, a, b = self.trip(1), self.member("ann"), self.member("bob")
        self.assertEqual((self.join(trip, a), self.join(trip, b)), ("going", "waiting"))
        self.leave(trip, a)
        self.assertEqual(self.status(trip, b), "going")
        self.assertTrue(self.mail("going", "bob"))

    def test_single_passes_a_pair_that_does_not_fit(self):
        trip = self.trip(2)
        a, b, pair, c = (self.member(n) for n in ("ann", "bob", "pam", "cat"))
        self.join(trip, a)
        self.join(trip, b)
        self.join(trip, pair, guest_name="Gus")
        self.join(trip, c)
        self.leave(trip, a)
        self.assertEqual((self.status(trip, pair), self.status(trip, c)), ("waiting", "going"))

    def test_late_place_is_offered_and_kept_for_those_waiting(self):
        trip, a, b, c = self.trip(1), self.member("ann"), self.member("bob"), self.member("cat")
        self.join(trip, a)
        self.join(trip, b)
        self.at(LATE)
        self.leave(trip, a)
        self.assertEqual(self.status(trip, b), "waiting")
        self.assertEqual(len(self.mail("offer", "bob")), 1)
        self.assertEqual(len(self.mail("late-dropout", "boss")), 1)
        self.assertEqual(self.join(trip, c), "waiting")
        self.call("POST", trip + "/accept", b)
        self.refused(409, "POST", trip + "/accept", c)

    def test_reducing_places_keeps_everyone(self):
        trip, a, b = self.trip(2), self.member("ann"), self.member("bob")
        self.join(trip, a)
        self.join(trip, b)
        self.call("PATCH", trip, self.boss, {"places": 1})
        self.assertEqual(self.call("GET", trip, a)["places_taken"], 2)

    def test_guest_added_and_removed_later(self):
        trip, a, b = self.trip(1), self.member("ann"), self.member("bob")
        self.join(trip, a)
        self.refused(409, "POST", trip + "/signup", a, {"guest_name": "Gus"})
        self.call("PATCH", trip, self.boss, {"places": 2})
        self.join(trip, a, guest_name="Gus")
        self.join(trip, b)
        self.leave(trip, a, guest_only=True)
        self.assertEqual((self.status(trip, a), self.status(trip, b)), ("going", "going"))

    def test_reminder_at_nine_club_time_and_again_if_moved(self):
        trip, a = self.trip(5), self.member("ann")
        self.join(trip, a)
        self.at("2027-06-10T07:59:59Z")
        self.tick()
        self.assertEqual(self.mail("reminder"), [])
        self.at("2027-06-10T08:00:00Z")
        self.tick()
        self.tick()
        self.assertEqual(len(self.mail("reminder", "ann")), 1)
        self.assertIn("at 09:00", self.mail("reminder")[0]["body"])
        self.join(trip, self.member("bob"))  # late sign-up is reminded at once
        self.assertEqual(len(self.mail("reminder", "bob")), 1)
        self.call("PATCH", trip, self.boss, {"starts_at": "2027-06-19T08:00:00Z"})
        self.at("2027-06-17T08:00:00Z")
        self.tick()
        self.assertEqual(len(self.mail("reminder", "ann")), 2)

    def test_who_sees_what(self):
        trip, a, b = self.trip(1), self.member("ann"), self.member("bob")
        self.join(trip, a)
        self.join(trip, b)
        self.assertEqual(self.call("GET", trip, a)["going"], [])
        self.assertNotIn("going", self.call("GET", trip, b))
        self.assertEqual(self.call("GET", trip, self.boss)["waiting"][0]["name"], "Bob Olsen")

    def test_removed_member_frees_place_and_can_return(self):
        trip, a, b = self.trip(1), self.member("ann"), self.member("bob")
        self.join(trip, a)
        self.join(trip, b)
        ann = self.call("GET", trip, self.boss)["going"][0]["member_id"]
        before = len(self.mail(to="ann"))
        self.call("DELETE", f"/members/{ann}", self.boss)
        self.assertEqual(self.status(trip, b), "going")
        self.assertEqual(len(self.mail(to="ann")), before)
        self.refused(401, "GET", "/trips", a)
        again = self.call("POST", "/members", self.boss,
                          {"email": " ANN@example.org", "name": "Ann", "phone": ""})
        self.assertEqual(again["id"], ann)

    def test_refusals(self):
        a = self.member("ann")
        self.refused(403, "POST", "/trips", a, {})
        self.refused(401, "GET", "/trips")
        self.refused(409, "DELETE", "/members/1", self.boss)
        self.refused(409, "POST", "/members", self.boss,
                     {"email": "A nn@Example.org", "name": "x", "phone": ""})
        trip = self.trip(3)
        self.at("2027-06-12T08:00:00Z")
        self.refused(409, "POST", trip + "/signup", a)
        self.assertEqual(self.call("GET", "/trips", a)["trips"], [])
        self.assertEqual(len(self.call("GET", "/trips?past=true", a)["trips"]), 1)


if __name__ == "__main__":
    unittest.main()
