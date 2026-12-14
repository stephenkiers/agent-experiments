"""End-to-end tests: a real server, driven over HTTP, with the clock in now.txt."""

import json
import os
import shutil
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
BOSS = "boss@club.example"
START = "2027-05-20T08:00:00Z"  # a Thursday; 09:00 in London


class ServerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.data = self.tmp / "data"
        self.data.mkdir()
        self.clock("2027-05-01T10:00:00Z")
        self.start_server()
        self.boss = self.login(BOSS)

    def start_server(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=str(self.data), ORGANISER_EMAIL=BOSS)
        self.server = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env)
        self.addCleanup(self.stop_server, self.server)
        for _ in range(100):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        self.fail("server did not start")

    def stop_server(self, process):
        process.terminate()
        process.wait()

    # Helpers

    def clock(self, moment):
        (self.data / "now.txt").write_text(moment)

    def call(self, method, path, body=None, session=None, raw=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            method=method,
            data=raw if raw is not None else None if body is None else json.dumps(body).encode(),
        )
        if session:
            request.add_header("Authorization", f"Bearer {session}")
        try:
            with urllib.request.urlopen(request, timeout=5) as reply:
                return reply.status, json.load(reply)
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.load(error)

    def ok(self, method, path, body=None, session=None):
        status, reply = self.call(method, path, body, session or self.boss)
        self.assertIn(status, (200, 201), reply)
        return reply

    def mail(self, kind=None, to=None):
        files = sorted((self.data / "outbox").glob("*.json"))
        emails = [json.loads(f.read_text()) for f in files]
        return [
            e for e in emails
            if (kind is None or e["kind"] == kind) and (to is None or e["to"] == to)
        ]

    def token(self, email, typed=None):
        self.call("POST", "/login/request", {"email": typed or email})
        return self.mail("login", email)[-1]["body"].split("?token=")[1].split()[0]

    def login(self, email):
        return self.call("POST", "/login", {"token": self.token(email)})[1]["session"]

    def member(self, name, organiser=False):
        email = f"{name.split()[0].lower()}@club.example"
        body = {"email": email, "name": name, "phone": "07700 900000", "organiser": organiser}
        member_id = self.ok("POST", "/members", body)["id"]
        return {"id": member_id, "email": email, "session": self.login(email)}

    def trip(self, places=1, starts_at=START):
        body = {"title": "Ridge walk", "starts_at": starts_at, "places": places}
        return self.ok("POST", "/trips", body)["id"]

    def signup(self, trip, who, **body):
        return self.call("POST", f"/trips/{trip}/signup", body, who["session"])

    def drop(self, trip, who):
        return self.call("POST", f"/trips/{trip}/dropout", {}, who["session"])

    def view(self, trip, session=None):
        return self.ok("GET", f"/trips/{trip}", session=session)


class LoginAndMembers(ServerTest):
    def test_link_is_reusable_for_seven_days_and_session_lasts_ninety(self):
        token = self.token(BOSS, typed=" BOSS@Club.Example ")
        self.clock("2027-05-08T09:59:00Z")
        for _ in range(2):
            status, reply = self.call("POST", "/login", {"token": token})
            self.assertEqual((status, reply["organiser"]), (200, True))
        self.clock("2027-05-08T10:00:00Z")
        self.assertEqual(self.call("POST", "/login", {"token": token})[0], 401)
        self.clock("2027-07-29T10:00:00Z")
        self.assertEqual(self.call("GET", "/trips", session=self.boss)[0], 200)
        self.clock("2027-08-07T10:00:00Z")
        self.assertEqual(self.call("GET", "/trips", session=self.boss)[0], 401)

    def test_unknown_address_gets_no_mail_and_the_same_reply(self):
        before = len(self.mail())
        self.assertEqual(self.call("POST", "/login/request", {"email": "x@y.example"}), (200, {}))
        self.assertEqual(len(self.mail()), before)

    def test_permissions_duplicates_and_bad_input(self):
        ann = self.member("Ann Ash")
        body = {"email": " ANN@club.example ", "name": "Other", "phone": ""}
        self.assertEqual(self.call("POST", "/members", body, self.boss)[0], 409)
        self.assertEqual(self.call("POST", "/members", body, ann["session"])[0], 403)
        self.assertEqual(self.call("GET", "/trips")[0], 401)
        self.assertEqual(self.call("POST", "/trips", session=self.boss, raw=b"{no")[0], 400)
        self.assertEqual(self.call("GET", "/trips/999", session=self.boss)[0], 404)
        for bad in ({"places": 0}, {"places": True}, {"starts_at": "tomorrow"}, {"title": " "},
                    {"starts_at": "2020-01-01T00:00:00Z"}):
            trip = {"title": "T", "starts_at": START, "places": 2, **bad}
            self.assertEqual(self.call("POST", "/trips", trip, self.boss)[0], 400, bad)
        self.assertEqual(self.call("DELETE", "/members/1", session=self.boss)[0], 409)

    def test_removing_a_member_frees_future_places_and_keeps_past_ones(self):
        ann, bob = self.member("Ann Ash"), self.member("Bob Birch")
        past = self.trip(starts_at="2027-05-02T08:00:00Z")
        future = self.trip()
        for trip in (past, future):
            self.signup(trip, ann)
        self.signup(future, bob)
        self.clock("2027-05-03T08:00:00Z")
        sent = len(self.mail(to=ann["email"]))
        self.ok("DELETE", f"/members/{ann['id']}")
        self.assertEqual(self.call("GET", "/trips", session=ann["session"])[0], 401)
        self.assertEqual(len(self.mail(to=ann["email"])), sent)
        self.assertEqual([p["name"] for p in self.view(past)["going"]], ["Ann Ash"])
        self.assertEqual([p["name"] for p in self.view(future)["going"]], ["Bob Birch"])
        self.assertEqual(len(self.mail("promoted", bob["email"])), 1)


class Booking(ServerTest):
    def test_waiting_list_promotes_in_order_and_guests_count_two(self):
        ann, bob, cat, dan = (
            self.member(n) for n in ("Ann Ash", "Bob Birch", "Cat Cole", "Dan Dale"))
        trip = self.trip(places=2)
        self.assertEqual(self.signup(trip, ann, guest_name="Gus")[1], {"status": "going"})
        self.assertEqual(self.signup(trip, bob, guest_name="Hal")[1],
                         {"status": "waiting", "position": 1})
        self.assertEqual(self.signup(trip, cat)[1], {"status": "waiting", "position": 2})
        self.assertEqual(self.view(trip)["places_taken"], 2)
        # Ann's guest leaves: Bob needs two, so Cat gets the single place and Bob keeps his turn.
        self.assertEqual(self.signup(trip, ann, guest_name=None)[1], {"status": "going"})
        self.assertEqual(self.view(trip, cat["session"])["my_status"], "going")
        self.assertEqual(self.view(trip, bob["session"])["my_position"], 1)
        self.assertEqual(self.signup(trip, dan)[1]["position"], 2)
        self.drop(trip, ann)
        self.assertEqual(self.view(trip, dan["session"])["my_status"], "going")
        self.drop(trip, cat)
        self.assertEqual(self.view(trip, bob["session"])["my_status"], "waiting")
        self.drop(trip, dan)
        self.assertEqual(self.view(trip, bob["session"])["my_status"], "going")

    def test_guest_needs_room(self):
        ann, bob = self.member("Ann Ash"), self.member("Bob Birch")
        trip = self.trip(places=2)
        self.signup(trip, ann)
        self.assertEqual(self.signup(trip, bob, guest_name="Gus")[0], 409)
        self.signup(trip, bob)
        self.assertEqual(self.signup(trip, bob, guest_name="Gus")[0], 409)
        self.assertEqual(self.view(trip)["places_taken"], 2)

    def test_what_members_see_of_each_other(self):
        ann, mary = self.member("Ann Ash"), self.member("Mary Jane Oakes")
        cat = self.member("Cat Cole")
        trip = self.trip(places=3)
        self.signup(trip, ann)
        self.signup(trip, mary, guest_name="Gus")
        self.assertEqual(self.view(trip, ann["session"])["going"],
                         [{"name": "Mary O."}, {"name": "guest of Mary O."}])
        outsider = self.view(trip, cat["session"])
        self.assertEqual(outsider["places_taken"], 3)
        self.assertNotIn("going", outsider)
        self.assertNotIn("07700", json.dumps(self.view(trip, ann["session"])))

    def test_late_window_offers_and_holds_the_place(self):
        ann, bob, cat, dan = (
            self.member(n) for n in ("Ann Ash", "Bob Birch", "Cat Cole", "Dan Dale"))
        trip = self.trip()
        for who in (ann, bob, cat):
            self.signup(trip, who)
        self.clock("2027-05-19T09:00:00Z")
        self.drop(trip, ann)
        self.assertEqual({e["to"] for e in self.mail("offer")}, {bob["email"], cat["email"]})
        self.assertEqual(self.view(trip)["places_taken"], 0)
        self.assertEqual(self.signup(trip, dan)[1]["status"], "waiting")
        self.assertEqual(self.call("POST", f"/trips/{trip}/accept", {}, dan["session"])[0], 409)
        self.assertEqual(self.ok("POST", f"/trips/{trip}/accept", session=cat["session"]),
                         {"status": "going"})
        self.assertEqual(self.call("POST", f"/trips/{trip}/accept", {}, bob["session"])[0], 409)

    def test_nothing_changes_after_the_start(self):
        ann = self.member("Ann Ash")
        trip = self.trip()
        self.signup(trip, ann)
        self.clock(START)
        status, reply = self.drop(trip, ann)
        self.assertEqual(status, 409)
        self.assertIn("started", reply["error"])
        self.assertEqual(self.view(trip)["places_taken"], 1)
        body = {"member_id": ann["id"]}
        self.assertEqual(self.call("POST", f"/trips/{trip}/signup", body, self.boss)[0], 409)
        self.assertEqual(self.ok("GET", "/trips")["trips"], [])
        self.assertEqual(len(self.ok("GET", "/trips?past=true")["trips"]), 1)

    def test_organiser_acts_for_a_member_who_is_told(self):
        ann, bob = self.member("Ann Ash"), self.member("Bob Birch")
        trip = self.trip()
        self.ok("POST", f"/trips/{trip}/signup", {"member_id": ann["id"]})
        self.ok("POST", f"/trips/{trip}/dropout", {"member_id": ann["id"]})
        self.assertEqual(len(self.mail("signed_up", ann["email"])), 1)
        self.assertEqual(len(self.mail("dropped_out", ann["email"])), 1)
        body = {"member_id": ann["id"]}
        self.assertEqual(self.call("POST", f"/trips/{trip}/signup", body, bob["session"])[0], 403)

    def test_places_and_cancellation(self):
        ann, bob, cat = (self.member(n) for n in ("Ann Ash", "Bob Birch", "Cat Cole"))
        trip = self.trip(places=1)
        for who in (ann, bob, cat):
            self.signup(trip, who)
        self.ok("PATCH", f"/trips/{trip}", {"places": 2})
        self.assertEqual(len(self.mail("promoted", bob["email"])), 1)
        self.ok("PATCH", f"/trips/{trip}", {"places": 1})
        self.assertEqual(self.view(trip)["places_taken"], 2)
        self.ok("POST", f"/trips/{trip}/cancel")
        self.ok("POST", f"/trips/{trip}/cancel")
        self.assertEqual(len(self.mail("cancelled")), 3)
        self.assertTrue(self.ok("GET", "/trips")["trips"][0]["cancelled"])
        self.assertEqual(self.signup(trip, ann)[0], 409)


class TimedWork(ServerTest):
    def wait_for(self, kind, count):
        deadline = time.time() + 2
        while len(self.mail(kind)) < count and time.time() < deadline:
            time.sleep(0.05)
        self.assertEqual(len(self.mail(kind)), count)

    def test_reminder_goes_once_at_nine_club_time_without_a_request(self):
        ann, bob = self.member("Ann Ash"), self.member("Bob Birch")
        trip = self.trip(places=2)
        self.signup(trip, ann)
        self.clock("2027-05-18T07:59:00Z")
        time.sleep(1)
        self.assertEqual(self.mail("reminder"), [])
        self.clock("2027-05-18T08:00:00Z")  # 09:00 in London
        self.wait_for("reminder", 1)
        self.assertIn("Thursday 20 May 2027 at 09:00", self.mail("reminder")[0]["body"])
        self.signup(trip, bob)  # late sign-up: reminded at once
        self.wait_for("reminder", 2)
        self.stop_server(self.server)
        self.start_server()
        time.sleep(1)
        self.assertEqual(len(self.mail("reminder")), 2)

    def test_moving_a_trip_tells_people_and_reminds_them_again(self):
        ann = self.member("Ann Ash")
        trip = self.trip()
        self.signup(trip, ann)
        self.clock("2027-05-18T12:00:00Z")
        self.wait_for("reminder", 1)
        self.ok("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-27T08:00:00Z"})
        self.assertEqual(len(self.mail("changed", ann["email"])), 1)
        self.clock("2027-05-25T08:00:00Z")
        self.wait_for("reminder", 2)

    def test_empty_place_alert_goes_to_contacts_once(self):
        self.trip()
        self.clock("2027-05-20T01:59:00Z")
        time.sleep(1)
        self.assertEqual(self.mail("empty_place"), [])
        self.clock("2027-05-20T02:00:00Z")
        self.wait_for("empty_place", 1)
        time.sleep(1)
        self.assertEqual([e["to"] for e in self.mail("empty_place")], [BOSS])


if __name__ == "__main__":
    unittest.main()
