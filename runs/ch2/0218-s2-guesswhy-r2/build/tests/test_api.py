"""End-to-end tests: start the real server on a free port and talk HTTP to it.

Run with:  python3 -m unittest discover tests
"""
import glob
import json
import os
import re
import tempfile
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from club import api, members  # noqa: E402
from club.app import App  # noqa: E402
from club.errors import ApiError  # noqa: E402

BOSS = "boss@example.org"


class ServerCase(unittest.TestCase):
    """Drives club.api.dispatch in-process (same code path as HTTP, minus the socket)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = os.path.join(self.tmp.name, "data")
        os.makedirs(self.dir)
        with open(os.path.join(self.dir, "now.txt"), "w") as handle:
            handle.write("2027-04-01T08:00:00Z")
        self.ctx = App(self.dir, BOSS)
        members.seed_first_organiser(self.ctx)
        self.boss = self.login(BOSS)

    def tearDown(self):
        self.tmp.cleanup()

    def set_clock(self, text):
        with open(os.path.join(self.dir, "now.txt"), "w") as handle:
            handle.write(text)
        self.ctx.tick()  # what the worker thread does every half second

    def call(self, method, path, body=None, session=None):
        header = "Bearer " + session if session else None
        try:
            status, payload = api.dispatch(self.ctx, method, path, lambda: dict(body or {}), header)
            self.ctx.tick()
        except ApiError as error:
            status, payload = error.status, {"error": error.message}
        return status, json.loads(json.dumps(payload))

    def mails(self, kind=None, to=None):
        found = []
        for path in sorted(glob.glob(os.path.join(self.dir, "outbox", "*.json"))):
            with open(path) as handle:
                mail = json.load(handle)
            if (kind is None or mail["kind"] == kind) and (to is None or mail["to"] == to):
                found.append(mail)
        return found

    def login(self, email):
        before = len(self.mails("login", email))
        self.assertEqual(self.call("POST", "/login/request", {"email": email})[0], 200)
        mail = self.mails("login", email)[before]
        token = re.search(r"token=(\S+)", mail["body"]).group(1)
        status, reply = self.call("POST", "/login", {"token": token})
        self.assertEqual(status, 200)
        return reply["session"]

    def member(self, name, email=None, phone="0123"):
        email = email or name.lower().replace(" ", ".") + "@example.org"
        status, reply = self.call("POST", "/members", {
            "email": email, "name": name, "phone": phone, "organiser": False}, self.boss)
        self.assertEqual(status, 201)
        return reply["id"], self.login(email)

    def trip(self, places=2, starts="2027-05-01T08:00:00Z"):
        status, reply = self.call("POST", "/trips", {
            "title": "Ben Nevis", "starts_at": starts, "places": places}, self.boss)
        self.assertEqual(status, 201)
        return reply["id"]


class TestBookings(ServerCase):
    def test_signup_waiting_and_automatic_promotion(self):
        trip = self.trip(places=1)
        a, sa = self.member("Ann Able")
        b, sb = self.member("Bob Baker")
        self.assertEqual(self.call("POST", "/trips/%d/signup" % trip, {}, sa)[1], {"status": "going"})
        self.assertEqual(self.call("POST", "/trips/%d/signup" % trip, {}, sb)[1],
                         {"status": "waiting", "position": 1})
        self.call("POST", "/trips/%d/dropout" % trip, {}, sa)
        status, view = self.call("GET", "/trips/%d" % trip, session=self.boss)
        self.assertEqual([p["member_id"] for p in view["going"]], [b])
        self.assertEqual(len(self.mails("promoted", "bob.baker@example.org")), 1)
        # dropping out again is not an error
        self.assertEqual(self.call("POST", "/trips/%d/dropout" % trip, {}, sa)[0], 200)

    def test_members_see_initials_only_when_going(self):
        trip = self.trip(places=3)
        _, sa = self.member("Mary O'Neill")
        _, sb = self.member("Bob Baker")
        self.call("POST", "/trips/%d/signup" % trip, {}, sa)
        view = self.call("GET", "/trips/%d" % trip, session=sb)[1]
        self.assertNotIn("going", view)
        self.assertEqual(view["places_taken"], 1)
        view = self.call("GET", "/trips/%d" % trip, session=sa)[1]
        self.assertEqual(view["going"], ["Mary O."])
        self.assertEqual(view["me"]["status"], "going")

    def test_guest_waits_with_member_and_is_passed_over(self):
        trip = self.trip(places=2)
        _, s1 = self.member("Ann Able")
        _, s2 = self.member("Bob Baker")
        _, s3 = self.member("Cy Cook")
        self.call("POST", "/trips/%d/signup" % trip, {}, s1)
        self.call("POST", "/trips/%d/signup" % trip, {}, s2)
        self.assertEqual(self.call("POST", "/trips/%d/signup" % trip, {"guest_name": "Pat"}, s3)[1],
                         {"status": "waiting", "position": 1, "guest_name": "Pat"})
        status, reply = self.call("POST", "/trips/%d/signup" % trip, {"guest_name": "X"}, s1)
        self.assertEqual(status, 409)
        self.call("POST", "/trips/%d/dropout" % trip, {}, s1)
        view = self.call("GET", "/trips/%d" % trip, session=self.boss)[1]
        self.assertEqual(len(view["waiting"]), 1)  # one free place: the couple is passed over
        self.call("POST", "/trips/%d/dropout" % trip, {}, s2)
        view = self.call("GET", "/trips/%d" % trip, session=self.boss)[1]
        self.assertEqual(view["places_taken"], 2)

    def test_late_window_accept(self):
        trip = self.trip(places=1, starts="2027-04-10T08:00:00Z")
        _, sa = self.member("Ann Able")
        _, sb = self.member("Bob Baker")
        _, sc = self.member("Cy Cook")
        self.call("POST", "/trips/%d/signup" % trip, {}, sa)
        self.call("POST", "/trips/%d/signup" % trip, {}, sb)
        self.call("POST", "/trips/%d/signup" % trip, {}, sc)
        self.set_clock("2027-04-09T12:00:00Z")
        self.call("POST", "/trips/%d/dropout" % trip, {}, sa)
        self.assertEqual(len(self.mails("late_place", "bob.baker@example.org")), 1)
        self.assertEqual(len(self.mails("late_place", "cy.cook@example.org")), 1)
        view = self.call("GET", "/trips/%d" % trip, session=sc)[1]
        self.assertEqual(view["me"]["status"], "offered")
        self.assertEqual(self.call("POST", "/trips/%d/accept" % trip, {}, sc)[0], 200)
        self.assertEqual(self.call("POST", "/trips/%d/accept" % trip, {}, sb)[0], 409)

    def test_started_trip_refuses_signup(self):
        trip = self.trip()
        _, sa = self.member("Ann Able")
        self.set_clock("2027-05-01T08:00:01Z")
        status, reply = self.call("POST", "/trips/%d/signup" % trip, {}, sa)
        self.assertEqual(status, 409)
        self.assertIn("started", reply["error"])

    def test_reminder_sent_once_at_nine_club_time(self):
        trip = self.trip(starts="2027-05-01T08:00:00Z")  # 09:00 BST
        _, sa = self.member("Ann Able")
        self.call("POST", "/trips/%d/signup" % trip, {}, sa)
        self.set_clock("2027-04-29T07:59:00Z")  # 08:59 BST on 29 April
        self.assertEqual(self.mails("reminder"), [])
        self.set_clock("2027-04-29T08:00:00Z")
        self.assertEqual(len(self.mails("reminder")), 1)
        self.assertEqual(len(self.mails("reminder")), 1)

    def test_organiser_acts_for_member_and_log(self):
        trip = self.trip()
        a, sa = self.member("Ann Able")
        self.call("POST", "/trips/%d/signup" % trip, {"member_id": a}, self.boss)
        self.assertEqual(self.call("POST", "/trips/%d/signup" % trip, {"member_id": a}, sa)[1],
                         {"status": "going"})
        self.call("POST", "/trips/%d/dropout" % trip, {"member_id": a}, self.boss)
        self.assertEqual(len(self.mails("removed_by_organiser", "ann.able@example.org")), 1)
        actions = [e["action"] for e in self.call("GET", "/log", session=self.boss)[1]["log"]]
        self.assertEqual(actions[0], "dropped_out")
        self.assertEqual(self.call("GET", "/log", session=sa)[0], 403)

    def test_remove_member_frees_place_and_blocks_login(self):
        trip = self.trip(places=1)
        a, sa = self.member("Ann Able")
        b, sb = self.member("Bob Baker")
        self.call("POST", "/trips/%d/signup" % trip, {}, sa)
        self.call("POST", "/trips/%d/signup" % trip, {}, sb)
        self.assertEqual(self.call("DELETE", "/members/%d" % a, session=self.boss)[0], 200)
        self.assertEqual(self.call("GET", "/trips", session=sa)[0], 401)
        view = self.call("GET", "/trips/%d" % trip, session=self.boss)[1]
        self.assertEqual([p["member_id"] for p in view["going"]], [b])
        self.assertEqual(self.call("DELETE", "/members/1", session=self.boss)[0], 409)

    def test_login_is_private_and_rate_limited(self):
        for _ in range(5):
            self.assertEqual(self.call("POST", "/login/request", {"email": "nobody@example.org"})[1],
                             {"status": "ok"})
        self.assertEqual(self.mails("login", "nobody@example.org"), [])
        for _ in range(4):
            self.call("POST", "/login/request", {"email": " BOSS@example.org "})
        self.assertEqual(len(self.mails("login", BOSS)), 1 + 3 - 1)  # setUp used one of the three

    def test_duplicate_email_refused(self):
        self.member("Ann Able", "ann@example.org")
        status, _ = self.call("POST", "/members", {"email": "ANN@example.org", "name": "Other",
                                                   "phone": "", "organiser": False}, self.boss)
        self.assertEqual(status, 409)

    def test_cancel_lists_and_mails_once(self):
        trip = self.trip()
        _, sa = self.member("Ann Able")
        self.call("POST", "/trips/%d/signup" % trip, {}, sa)
        self.call("POST", "/trips/%d/cancel" % trip, {}, self.boss)
        self.call("POST", "/trips/%d/cancel" % trip, {}, self.boss)
        self.assertEqual(len(self.mails("cancelled")), 1)
        listed = self.call("GET", "/trips", session=sa)[1]["trips"]
        self.assertTrue(listed[0]["cancelled"])


if __name__ == "__main__":
    unittest.main()
