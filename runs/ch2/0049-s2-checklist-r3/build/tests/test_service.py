"""End-to-end tests: a real server, driven over HTTP, with the clock in now.txt.

Run with:  python3 -m unittest
"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRIP_START = "2027-05-08T08:00:00Z"  # reminder: 6 May 09:00 BST = 08:00Z


class ServiceTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = os.path.join(folder.name, "data")
        os.makedirs(self.data)
        self.set_time("2027-05-01T12:00:00Z")
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=self.data, ORGANISER_EMAIL="olive@example.org")
        server = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(server.wait)
        self.addCleanup(server.kill)
        for _ in range(100):
            try:
                self.call("GET", "/health")
                break
            except OSError:
                time.sleep(0.05)
        self.org = self.login("olive@example.org")

    # helpers

    def set_time(self, text):
        path = os.path.join(self.data, "now.txt")
        with open(path + ".part", "w") as file:
            file.write(text)
        os.replace(path + ".part", path)

    def call(self, method, path, body=None, who=None, expect=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=None if body is None else json.dumps(body).encode())
        if who:
            request.add_header("Authorization", "Bearer " + who["session"])
        try:
            with urllib.request.urlopen(request, timeout=5) as reply:
                status, data = reply.status, json.load(reply)
        except urllib.error.HTTPError as error:
            status, data = error.code, json.load(error)
        if expect is None:
            self.assertLess(status, 300, data)
        else:
            self.assertEqual(status, expect, data)
        return data

    def mail(self, kind=None, to=None):
        folder = os.path.join(self.data, "outbox")
        messages = []
        for name in sorted(os.listdir(folder)):
            if name.endswith(".json"):
                with open(os.path.join(folder, name)) as file:
                    messages.append(json.load(file))
        return [m for m in messages
                if (kind is None or m["kind"] == kind) and (to is None or m["to"] == to["email"])]

    def login(self, email):
        self.call("POST", "/login/request", {"email": email})
        token = self.mail("login")[-1]["body"].split("token=")[1].split()[0]
        return dict(self.call("POST", "/login", {"token": token}), email=email)

    def member(self, name):
        email = name.split()[0].lower() + "@example.org"
        self.call("POST", "/members", {"email": email, "name": name, "phone": "0700"}, self.org, 201)
        return self.login(email)

    def trip(self, places=1, starts_at=TRIP_START):
        body = {"title": "Ridge walk", "starts_at": starts_at, "places": places}
        return self.call("POST", "/trips", body, self.org, 201)["id"]

    def act(self, who, trip, action="signup", expect=None, **body):
        return self.call("POST", f"/trips/{trip}/{action}", body, who, expect)

    def view(self, who, trip):
        return self.call("GET", f"/trips/{trip}", who=who)

    # tests

    def test_waiting_list_moves_up_automatically(self):
        ann, bob = self.member("Ann Ash"), self.member("Bob Birch")
        trip = self.trip()
        self.assertEqual(self.act(ann, trip), {"status": "going"})
        self.assertEqual(self.act(bob, trip), {"status": "waiting", "position": 1})
        self.act(ann, trip, "dropout")
        self.assertEqual(self.view(bob, trip)["my_status"], "going")
        self.assertEqual(len(self.mail("place", bob)), 1)

    def test_late_window_offers_and_first_to_accept_wins(self):
        ann, bob, cat, dan = (self.member(n) for n in ("Ann Ash", "Bob Birch", "Cat Cole", "Dan Dale"))
        trip = self.trip()
        for who in (ann, bob, cat):
            self.act(who, trip)
        self.set_time("2027-05-07T09:00:00Z")
        self.act(ann, trip, "dropout")
        self.assertEqual((len(self.mail("offer", bob)), len(self.mail("offer", cat))), (1, 1))
        self.assertEqual(len(self.mail("organiser")), 1)
        # A newcomer cannot take the place held for those already waiting.
        self.assertEqual(self.act(dan, trip)["status"], "waiting")
        self.act(dan, trip, "accept", expect=409)
        self.assertEqual(self.act(cat, trip, "accept"), {"status": "going"})
        self.act(bob, trip, "accept", expect=409)
        self.assertEqual(len(self.mail("reminder", cat)), 1)

    def test_pair_keeps_its_turn_while_a_single_goes(self):
        ann, bob, cat, dan = (self.member(n) for n in ("Ann Ash", "Bob Birch", "Cat Cole", "Dan Dale"))
        trip = self.trip(places=2)
        self.act(ann, trip)
        self.act(dan, trip)
        self.assertEqual(self.act(bob, trip, guest_name="Gil Gray")["position"], 1)
        self.act(cat, trip)
        self.act(ann, trip, "dropout")
        self.assertEqual(self.view(cat, trip)["my_status"], "going")
        self.assertEqual(self.view(bob, trip)["my_position"], 1)
        self.act(cat, trip, "dropout")
        self.act(dan, trip, "dropout")
        self.assertEqual(self.view(bob, trip)["places_taken"], 2)

    def test_guest_is_refused_when_full(self):
        ann = self.member("Ann Ash")
        trip = self.trip()
        self.act(ann, trip)
        self.act(ann, trip, guest_name="Gil Gray", expect=409)
        self.assertEqual(self.view(ann, trip)["places_taken"], 1)

    def test_reminder_is_timed_and_sent_once(self):
        ann, bob = self.member("Ann Ash"), self.member("Bob Birch")
        trip = self.trip()
        self.act(ann, trip)
        self.act(bob, trip)
        self.set_time("2027-05-06T07:59:59Z")
        time.sleep(1.2)
        self.assertEqual(self.mail("reminder"), [])
        self.set_time("2027-05-06T08:00:00Z")
        time.sleep(1.5)
        self.assertEqual([m["to"] for m in self.mail("reminder")], [ann["email"]])
        self.assertIn("drop out", self.mail("reminder")[0]["body"])
        # A new date earns a new reminder.
        self.call("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-07T08:00:00Z"}, self.org)
        self.assertEqual(len(self.mail("reminder", ann)), 2)
        self.assertEqual(len(self.mail("change")), 2)

    def test_what_members_and_organisers_see(self):
        ann, bob, cat = self.member("Ann Ash"), self.member("Mary Olsen"), self.member("Cat Cole")
        trip = self.trip(places=5)
        self.act(ann, trip)
        self.act(bob, trip, guest_name="Gil Gray")
        self.assertEqual(self.view(ann, trip)["going"], [{"name": "Mary O."}, {"name": "Gil G."}])
        self.assertNotIn("going", self.view(cat, trip))
        self.assertNotIn("0700", json.dumps(self.view(ann, trip)))
        full = self.view(self.org, trip)
        self.assertEqual(full["going"][1], {"member_id": bob["member_id"], "name": "Mary Olsen",
                                            "phone": "0700", "guest_name": "Gil Gray"})
        self.assertEqual(full["starts_at_local"], "2027-05-08T09:00:00+01:00")

    def test_fewer_places_removes_nobody_and_cancel_tells_everyone(self):
        ann, bob = self.member("Ann Ash"), self.member("Bob Birch")
        trip = self.trip(places=2)
        self.act(ann, trip)
        self.act(bob, trip)
        self.call("PATCH", f"/trips/{trip}", {"places": 1}, self.org)
        self.assertEqual(self.view(ann, trip)["places_taken"], 2)
        self.call("POST", f"/trips/{trip}/cancel", {}, self.org)
        self.assertEqual(len(self.mail("cancellation")), 2)
        self.assertTrue(self.call("GET", "/trips", who=ann)["trips"][0]["cancelled"])
        self.act(ann, trip, "dropout", expect=409)

    def test_removed_member_loses_access_but_stays_in_history(self):
        ann, bob = self.member("Ann Ash"), self.member("Bob Birch")
        past = self.trip(starts_at="2027-05-02T08:00:00Z")
        future = self.trip()
        for trip in (past, future):
            self.act(ann, trip)
        self.act(bob, future)
        self.set_time("2027-05-03T08:00:00Z")
        self.call("DELETE", f"/members/{ann['member_id']}", who=self.org)
        self.call("GET", "/trips", who=ann, expect=401)
        self.assertEqual(self.view(self.org, past)["going"][0]["name"], "Ann Ash")
        self.assertEqual(self.view(bob, future)["my_status"], "going")
        self.assertEqual([t["id"] for t in self.call("GET", "/trips", who=bob)["trips"]], [future])
        self.assertEqual(len(self.call("GET", "/trips?include_past=true", who=bob)["trips"]), 2)

    def test_late_place_is_offered_again_if_those_told_have_left(self):
        ann, bob, cat = (self.member(n) for n in ("Ann Ash", "Bob Birch", "Cat Cole"))
        trip = self.trip()
        self.act(ann, trip)
        self.act(bob, trip)
        self.set_time("2027-05-07T09:00:00Z")
        self.act(ann, trip, "dropout")
        self.act(cat, trip)
        self.act(bob, trip, "dropout")
        self.assertEqual(len(self.mail("offer", cat)), 1)
        self.assertEqual(self.act(cat, trip, "accept"), {"status": "going"})

    def test_removing_a_guest_and_an_organiser(self):
        ann, bob = self.member("Ann Ash"), self.member("Bob Birch")
        trip = self.trip(places=2)
        self.act(ann, trip, guest_name="Gil Gray")
        self.act(bob, trip)
        self.act(ann, trip, "dropout", guest=True)
        self.assertEqual(self.view(bob, trip)["my_status"], "going")
        self.call("PATCH", f"/members/{bob['member_id']}", {"organiser": True}, self.org)
        self.call("PATCH", f"/trips/{trip}", {"contacts": [bob["member_id"]]}, self.org)
        self.assertEqual(self.view(ann, trip)["contacts"], [bob["member_id"]])
        self.call("DELETE", f"/members/{bob['member_id']}", who=self.org)
        self.assertEqual(self.view(ann, trip)["contacts"], [self.org["member_id"]])
        self.call("POST", "/members", {"email": "bob@example.org", "name": "Bob Birch"}, self.org, 201)
        self.assertEqual(len(self.call("GET", "/members", who=self.org)["members"]), 3)

    def test_access_rules_and_bad_input(self):
        ann = self.member("Ann Ash")
        before = len(self.mail())
        self.call("POST", "/login/request", {"email": "stranger@example.org"})
        self.assertEqual(len(self.mail()), before)
        self.call("POST", "/members", {"email": " ANN@example.org ", "name": "A"}, self.org, 409)
        self.call("POST", "/members", {"email": "x@example.org", "name": "X"}, ann, 403)
        self.call("GET", "/trips", expect=401)
        self.call("POST", "/trips", {"title": "T", "starts_at": "soon", "places": 1}, self.org, 400)
        self.call("POST", "/trips", {"title": "T", "starts_at": TRIP_START, "places": True}, self.org, 400)
        self.call("DELETE", f"/members/{self.org['member_id']}", who=self.org, expect=409)
        self.call("GET", "/nothing", expect=404)
        trip = self.trip()
        self.act(ann, trip, member_id=self.org["member_id"], expect=403)
        self.act(self.org, trip, member_id=ann["member_id"])
        self.assertEqual(len(self.mail("booking", ann)), 1)


if __name__ == "__main__":
    unittest.main()
