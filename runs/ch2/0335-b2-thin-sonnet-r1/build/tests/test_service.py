"""End-to-end tests over HTTP against a real server.

    python3 -m unittest discover tests
"""
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOSS = "boss@example.org"
# A Saturday in summer: 08:00Z is 09:00 in London.
START = "2027-05-08T08:00:00Z"


class ServiceTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name) / "data"  # the server must create it
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.data.mkdir()
        self.clock("2027-05-01T12:00:00Z")
        self.start_server()
        self.boss = self.login(BOSS)

    def start_server(self):
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=str(self.data),
                   ORGANISER_EMAIL=BOSS)
        self.process = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT,
                                        env=env, stdout=subprocess.DEVNULL)
        self.addCleanup(self.stop_server, self.process)
        for _ in range(100):
            try:
                return self.call("GET", "/health")
            except OSError:
                time.sleep(0.05)
        self.fail("server did not start")

    def stop_server(self, process):
        process.terminate()
        process.wait()

    # helpers

    def clock(self, moment):
        (self.data / "now.txt").write_text(moment)

    def call(self, method, path, body=None, session=None, expect=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=None if body is None else json.dumps(body).encode())
        if session:
            request.add_header("Authorization", f"Bearer {session}")
        try:
            with urllib.request.urlopen(request, timeout=5) as reply:
                status, result = reply.status, json.load(reply)
        except urllib.error.HTTPError as error:
            status, result = error.code, json.load(error)
        if expect:
            self.assertEqual(status, expect, result)
        else:
            self.assertLess(status, 300, result)
        return result

    def mail(self, kind=None, to=None):
        messages = [json.loads(p.read_text())
                    for p in sorted((self.data / "outbox").glob("*.json"))]
        return [m for m in messages
                if kind in (None, m["kind"]) and to in (None, m["to"])]

    def login(self, email):
        self.call("POST", "/login/request", {"email": email})
        token = re.search(r"token=(\S+)", self.mail("login", email)[-1]["body"])[1]
        return self.call("POST", "/login", {"token": token})["session"]

    def member(self, name):
        email = f"{name.split()[0].lower()}@example.org"
        member_id = self.call("POST", "/members", {
            "email": email, "name": name, "phone": "07000 000000"},
            self.boss, expect=201)["id"]
        return member_id, self.login(email), email

    def trip(self, places=1, starts_at=START):
        return self.call("POST", "/trips", {
            "title": "Ridge walk", "starts_at": starts_at, "places": places},
            self.boss, expect=201)["id"]

    def signup(self, trip, who, **body):
        return self.call("POST", f"/trips/{trip}/signup", body, who[1])

    def dropout(self, trip, who):
        return self.call("POST", f"/trips/{trip}/dropout", {}, who[1])

    def view(self, trip, session):
        return self.call("GET", f"/trips/{trip}", session=session)

    def wait_for(self, kind, count):
        deadline = time.time() + 2
        while len(self.mail(kind)) < count and time.time() < deadline:
            time.sleep(0.05)
        time.sleep(0.4)  # a further tick must not add more
        self.assertEqual(len(self.mail(kind)), count)

    # tests

    def test_waiting_list_moves_up(self):
        ann, bob = self.member("Ann Archer"), self.member("Bob Brown")
        trip = self.trip()
        self.assertEqual(self.signup(trip, ann), {"status": "going"})
        self.assertEqual(self.signup(trip, bob), {"status": "waiting", "position": 1})
        self.dropout(trip, ann)
        self.assertEqual(self.view(trip, bob[1])["you"]["status"], "going")
        self.assertEqual(len(self.mail("promoted", bob[2])), 1)

    def test_late_place_is_offered_to_all_and_first_to_accept_gets_it(self):
        ann, bob, cat = (self.member(n) for n in ("Ann A", "Bob B", "Cat C"))
        trip = self.trip()
        for who in (ann, bob, cat):
            self.signup(trip, who)
        self.clock("2027-05-07T12:00:00Z")
        self.dropout(trip, ann)
        self.assertEqual(self.view(trip, self.boss)["places_taken"], 0)
        self.assertEqual({m["to"] for m in self.mail("offer")}, {bob[2], cat[2]})
        self.call("POST", f"/trips/{trip}/accept", {}, cat[1])
        self.call("POST", f"/trips/{trip}/accept", {}, bob[1], expect=409)

    def test_late_newcomer_does_not_jump_the_queue(self):
        ann, bob, cat = (self.member(n) for n in ("Ann A", "Bob B", "Cat C"))
        trip = self.trip()
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.clock("2027-05-07T12:00:00Z")
        self.dropout(trip, ann)
        self.assertEqual(self.signup(trip, cat), {"status": "waiting", "position": 2})

    def test_guest_pair_waits_together_and_a_single_takes_the_odd_place(self):
        ann, bob, cat, dee = (self.member(n) for n in ("Ann A", "Bob B", "Cat C", "Dee D"))
        trip = self.trip(places=2)
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.assertEqual(self.signup(trip, cat, guest_name="Gus Green")["position"], 1)
        self.signup(trip, dee)
        self.dropout(trip, ann)
        seen = self.view(trip, self.boss)
        self.assertEqual([p["name"] for p in seen["going"]], ["Bob B", "Dee D"])
        self.assertEqual([p["name"] for p in seen["waiting"]], ["Cat C"])
        self.call("POST", f"/trips/{trip}/signup", {"guest_name": "Hal"}, bob[1],
                  expect=409)
        self.assertEqual(self.view(trip, bob[1])["you"]["status"], "going")

    def test_waiting_member_who_drops_the_guest_is_moved_up_without_being_asked(self):
        ann, bob = self.member("Ann A"), self.member("Bob B")
        trip = self.trip(places=2)
        self.signup(trip, ann)
        self.signup(trip, bob, guest_name="Gus")
        self.assertEqual(self.signup(trip, bob, guest_name=None), {"status": "going"})
        self.assertFalse([m for m in self.mail(to=bob[2]) if "accept" in m["body"]])

    def test_members_see_only_short_names_and_only_with_a_place(self):
        ann, bob = self.member("Ann Archer"), self.member("Bob Brown")
        trip = self.trip()
        self.signup(trip, ann, guest_name="Gus Green")
        self.assertNotIn("going", self.view(trip, bob[1]))
        self.dropout(trip, ann)
        self.call("PATCH", f"/trips/{trip}", {"places": 3}, self.boss)
        self.signup(trip, ann, guest_name="Gus Green")
        self.signup(trip, bob)
        self.assertEqual(self.view(trip, bob[1])["going"],
                         [{"name": "Ann A."}, {"name": "Gus G."}])

    def test_reminder_at_nine_club_time_once_and_at_once_for_latecomers(self):
        ann, bob = self.member("Ann A"), self.member("Bob B")
        trip = self.trip(places=5)
        self.signup(trip, ann)
        self.clock("2027-05-06T07:59:59Z")
        self.wait_for("reminder", 0)
        self.clock("2027-05-06T08:00:00Z")
        self.wait_for("reminder", 1)
        self.signup(trip, bob)
        self.assertEqual(len(self.mail("reminder", bob[2])), 1)
        self.dropout(trip, bob)
        self.signup(trip, bob)
        self.wait_for("reminder", 2)

    def test_empty_place_alert_goes_once_to_contacts(self):
        self.trip()
        self.clock("2027-05-08T02:00:00Z")
        self.wait_for("empty", 1)
        self.assertEqual(self.mail("empty")[0]["to"], BOSS)

    def test_cancelling_tells_everyone_and_keeps_the_trip_listed(self):
        ann, bob = self.member("Ann A"), self.member("Bob B")
        trip = self.trip()
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.call("POST", f"/trips/{trip}/cancel", {}, self.boss)
        self.assertEqual(len(self.mail("cancelled")), 2)
        self.assertTrue(self.call("GET", "/trips", session=ann[1])["trips"][0]["cancelled"])

    def test_removed_member_is_logged_out_and_their_place_passed_on(self):
        ann, bob = self.member("Ann A"), self.member("Bob B")
        trip = self.trip()
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.call("DELETE", f"/members/{ann[0]}", session=self.boss)
        self.call("GET", "/trips", session=ann[1], expect=401)
        self.assertEqual(self.view(trip, bob[1])["you"]["status"], "going")

    def test_refusals(self):
        ann = self.member("Ann A")
        trip = self.trip()
        self.call("GET", "/trips", expect=401)
        self.call("POST", "/trips", {}, ann[1], expect=403)
        self.call("POST", "/trips", {"title": "x", "starts_at": "soon", "places": 1},
                  self.boss, expect=400)
        self.call("GET", "/trips/999", session=ann[1], expect=404)
        self.call("POST", f"/trips/{trip}/signup", {"member_id": 1}, ann[1], expect=403)
        self.clock(START)
        self.call("POST", f"/trips/{trip}/signup", {}, ann[1], expect=409)

    def test_data_survives_a_restart(self):
        ann = self.member("Ann A")
        trip = self.trip()
        self.signup(trip, ann)
        self.stop_server(self.process)
        self.start_server()
        self.assertEqual(self.view(trip, ann[1])["you"]["status"], "going")


if __name__ == "__main__":
    unittest.main()
