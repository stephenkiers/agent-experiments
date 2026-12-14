"""End-to-end tests: python3 -m unittest discover tests"""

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
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ORGANISER = "olive@example.org"
START = "2027-05-08T10:00:00Z"  # reminder due 2027-05-06 09:00 BST = 08:00Z


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class ServiceTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data = Path(temp.name) / "data"
        self.data.mkdir()
        self.clock("2027-05-01T12:00:00Z")
        self.url = f"http://127.0.0.1:{(port := free_port())}"
        env = {**os.environ, "PORT": str(port), "DATA_DIR": str(self.data),
               "ORGANISER_EMAIL": ORGANISER}
        server = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env)
        self.addCleanup(server.wait)
        self.addCleanup(server.terminate)
        for _ in range(100):
            try:
                self.call("GET", "/health")
                break
            except urllib.error.URLError:
                time.sleep(0.05)
        self.boss = self.login(ORGANISER)

    # helpers

    def clock(self, now):
        (self.data / "now.txt").write_text(now)

    def call(self, method, path, body=None, session=None, expect=None):
        request = urllib.request.Request(
            self.url + path, method=method,
            data=None if body is None else json.dumps(body).encode(),
        )
        if session:
            request.add_header("Authorization", f"Bearer {session}")
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                status, reply = response.status, json.load(response)
        except urllib.error.HTTPError as error:
            status, reply = error.code, json.load(error)
        if expect is None:
            self.assertLess(status, 300, reply)
        else:
            self.assertEqual(status, expect, reply)
        return reply

    def mail(self, kind, to=None):
        messages = [json.loads(p.read_text()) for p in (self.data / "outbox").glob("*.json")]
        return [m for m in messages if m["kind"] == kind and to in (None, m["to"])]

    def login(self, email):
        self.call("POST", "/login/request", {"email": email})
        link = self.mail("login", email)[-1]["body"]
        token = link.split("token=")[1].split()[0]
        return self.call("POST", "/login", {"token": token})["session"]

    def member(self, name):
        email = f"{name.split()[0].lower()}@example.org"
        made = self.call("POST", "/members", {"email": email, "name": name, "phone": "07700"},
                         self.boss)
        return {"id": made["id"], "email": email, "session": self.login(email)}

    def trip(self, places):
        body = {"title": "Ridge walk", "starts_at": START, "places": places}
        return self.call("POST", "/trips", body, self.boss)["id"]

    def act(self, action, trip, member, expect=None, **body):
        return self.call("POST", f"/trips/{trip}/{action}", body, member["session"], expect)

    def show(self, trip, session=None):
        return self.call("GET", f"/trips/{trip}", session=session or self.boss)

    def ids(self, trip, key):
        return [p["member_id"] for p in self.show(trip)[key]]

    # tests

    def test_waiting_list_moves_up_automatically(self):
        ann, bob = self.member("Ann Archer"), self.member("Bob Baker")
        trip = self.trip(1)
        self.assertEqual(self.act("signup", trip, ann), {"status": "going"})
        self.assertEqual(self.act("signup", trip, bob), {"status": "waiting", "position": 1})
        self.act("dropout", trip, ann)
        self.assertEqual(self.ids(trip, "going"), [bob["id"]])
        self.assertEqual(len(self.mail("promoted", bob["email"])), 1)

    def test_single_is_moved_past_a_pair_which_keeps_its_place(self):
        ann, bob, cat = map(self.member, ["Ann Archer", "Bob Baker", "Cat Cole"])
        trip = self.trip(2)
        self.act("signup", trip, ann)
        self.act("signup", trip, self.member("Dee Dunn"))
        self.act("signup", trip, bob, guest_name="Gus Gray")
        self.act("signup", trip, cat)
        self.act("dropout", trip, ann)
        self.assertIn(cat["id"], self.ids(trip, "going"))
        self.assertEqual(self.ids(trip, "waiting"), [bob["id"]])

    def test_late_window_offers_the_place_to_everyone(self):
        ann, bob, cat, dee = map(self.member, ["Ann A", "Bob B", "Cat C", "Dee D"])
        trip = self.trip(1)
        for person in (ann, bob, cat):
            self.act("signup", trip, person)
        self.clock("2027-05-08T00:00:00Z")
        self.act("dropout", trip, ann)
        self.assertEqual(self.ids(trip, "going"), [])
        self.assertEqual(len(self.mail("place-free")), 2)
        self.assertEqual(self.act("signup", trip, dee)["status"], "waiting")
        self.act("accept", trip, cat)
        self.act("accept", trip, bob, expect=409)
        self.assertEqual(self.ids(trip, "going"), [cat["id"]])

    def test_removing_a_guest_late_on_offers_the_waiting_member_the_place(self):
        ann, bob, cat = map(self.member, ["Ann A", "Bob B", "Cat C"])
        trip = self.trip(2)
        self.act("signup", trip, ann)
        self.act("signup", trip, bob)
        self.act("signup", trip, cat, guest_name="Gus Gray")
        self.clock("2027-05-08T00:00:00Z")
        self.act("dropout", trip, ann)
        self.act("signup", trip, cat, guest_name=None)
        self.assertEqual(len(self.mail("place-free", cat["email"])), 2)
        self.assertEqual(self.act("accept", trip, cat), {"status": "going"})

    def test_guests_count_and_cannot_be_added_to_a_full_trip(self):
        ann, bob = self.member("Ann Archer"), self.member("Bob Baker")
        trip = self.trip(3)
        self.act("signup", trip, ann)
        self.act("signup", trip, ann, guest_name="Gus Gray")
        self.act("signup", trip, bob)
        self.assertEqual(self.show(trip)["places_taken"], 3)
        self.act("signup", trip, bob, expect=409, guest_name="Hal Hill")
        self.assertEqual(self.show(trip)["places_taken"], 3)
        self.assertEqual(self.show(trip, bob["session"])["going"],
                         [{"name": "Ann A."}, {"name": "Gus G."}])
        self.act("signup", trip, ann, guest_name=None)
        self.assertEqual(self.show(trip)["places_taken"], 2)

    def test_shrinking_a_trip_removes_nobody(self):
        ann, bob = self.member("Ann A"), self.member("Bob B")
        trip = self.trip(2)
        self.act("signup", trip, ann)
        self.act("signup", trip, bob)
        self.call("PATCH", f"/trips/{trip}", {"places": 1}, self.boss)
        self.assertEqual(self.show(trip)["places_taken"], 2)

    def test_reminders_are_sent_once_at_nine_club_time(self):
        ann, bob = self.member("Ann A"), self.member("Bob B")
        trip = self.trip(5)
        self.act("signup", trip, ann)
        self.clock("2027-05-06T07:59:00Z")
        time.sleep(1)
        self.assertEqual(self.mail("reminder"), [])
        self.clock("2027-05-06T08:00:00Z")
        time.sleep(1.5)
        self.assertEqual(len(self.mail("reminder", ann["email"])), 1)
        self.act("signup", trip, bob)
        time.sleep(1.5)
        self.assertEqual(len(self.mail("reminder", bob["email"])), 1)
        self.assertEqual(len(self.mail("reminder")), 2)

    def test_organiser_acts_for_a_member_and_cancels(self):
        ann, bob = self.member("Ann A"), self.member("Bob B")
        trip = self.trip(1)
        for person in (ann, bob):
            self.call("POST", f"/trips/{trip}/signup", {"member_id": person["id"]}, self.boss)
        self.assertEqual(len(self.mail("booked", ann["email"])), 1)
        self.act("dropout", trip, bob, expect=403, member_id=ann["id"])
        self.call("POST", f"/trips/{trip}/cancel", {}, self.boss)
        self.assertEqual(len(self.mail("cancelled")), 2)
        self.assertTrue(self.call("GET", "/trips", session=self.boss)["trips"][0]["cancelled"])

    def test_removed_member_is_switched_off_quietly(self):
        ann, bob = self.member("Ann A"), self.member("Bob B")
        trip = self.trip(1)
        self.act("signup", trip, ann)
        self.act("signup", trip, bob)
        before = len(self.mail("booked", ann["email"]))
        self.call("DELETE", f"/members/{ann['id']}", session=self.boss)
        self.assertEqual(self.ids(trip, "going"), [bob["id"]])
        self.assertEqual(len(self.mail("booked", ann["email"])), before)
        self.assertEqual(self.mail("dropped-out"), [])
        self.call("GET", "/trips", session=ann["session"], expect=401)

    def test_duplicate_addresses_and_bad_requests_are_refused(self):
        self.member("Ann A")
        again = {"email": " ANN@Example.org ", "name": "Other", "phone": ""}
        self.call("POST", "/members", again, self.boss, expect=409)
        self.call("POST", "/trips", {"title": "x"}, self.boss, expect=400)
        self.call("GET", "/trips", expect=401)
        self.call("PUT", "/trips", expect=501)


if __name__ == "__main__":
    unittest.main()
