"""End-to-end tests over HTTP. Run with: python3 -m unittest discover tests"""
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
BOSS = "boss@example.org"


class Server(unittest.TestCase):
    config = None

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name) / "data"
        self.data.mkdir()
        self.clock("2027-05-01T08:00:00Z")
        if self.config is not None:
            (self.data / "config.json").write_text(json.dumps(self.config))
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.start()
        self.boss = self.log_in(BOSS)

    def start(self):
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=str(self.data), ORGANISER_EMAIL=BOSS)
        self.process = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env,
                                        stdout=subprocess.DEVNULL)
        for _ in range(100):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        self.fail("server did not start")

    def stop(self):
        self.process.terminate()
        self.process.wait()

    def tearDown(self):
        self.stop()
        self.tmp.cleanup()

    def clock(self, text):
        (self.data / "now.txt").write_text(text)

    def call(self, method, path, body=None, session=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=None if body is None else json.dumps(body).encode(),
            headers={"Authorization": f"Bearer {session}"} if session else {})
        try:
            with urllib.request.urlopen(request) as reply:
                return reply.status, json.load(reply)
        except urllib.error.HTTPError as error:
            return error.code, json.load(error)

    def mail(self, kind=None, to=None):
        files = sorted((self.data / "outbox").glob("*.json"))
        found = [json.loads(f.read_text()) for f in files]
        return [m for m in found if kind in (None, m["kind"]) and to in (None, m["to"])]

    def log_in(self, email):
        self.call("POST", "/login/request", {"email": email})
        token = self.mail("login", email)[-1]["body"].split("token=")[1].split()[0]
        return self.call("POST", "/login", {"token": token})[1]["session"]

    def member(self, name):
        email = f"{name.split()[0].lower()}@example.org"
        status, reply = self.call("POST", "/members", {"email": email, "name": name, "phone": "0700"},
                                  self.boss)
        self.assertEqual(status, 201, reply)
        return {"id": reply["id"], "email": email, "session": self.log_in(email)}

    def trip(self, places=2, starts_at="2027-05-10T09:00:00Z"):
        return self.call("POST", "/trips", {"title": "Peak walk", "starts_at": starts_at,
                                            "places": places}, self.boss)[1]["id"]

    def act(self, who, trip, action="signup", **body):
        return self.call("POST", f"/trips/{trip}/{action}", body, who["session"])

    def show(self, trip, session=None):
        return self.call("GET", f"/trips/{trip}", session=session or self.boss)[1]

    def waiting_ids(self, trip):
        return [p["member_id"] for p in self.show(trip)["waiting"]]


class Places(Server):
    def test_waiting_list_and_pairs(self):
        ann, bob, cat, dan = (self.member(n) for n in ("Ann Ash", "Bob Bell", "Cat Cole", "Dan Dale"))
        trip = self.trip(places=2)
        self.assertEqual(self.act(ann, trip)[1], {"status": "going"})
        self.assertEqual(self.act(bob, trip)[1], {"status": "going"})
        self.assertEqual(self.act(cat, trip, guest_name="Gus")[1], {"status": "waiting", "position": 1})
        self.assertEqual(self.act(dan, trip)[1], {"status": "waiting", "position": 2})
        self.assertEqual(self.act(ann, trip, guest_name="Al")[0], 409)
        self.act(ann, trip, "dropout")
        # One place: the pair is passed over but stays first.
        self.assertEqual(self.waiting_ids(trip), [cat["id"]])
        self.assertEqual(len(self.mail("moved_up", dan["email"])), 1)
        self.act(dan, trip, "dropout")
        self.act(bob, trip, "dropout")
        self.assertEqual(self.show(trip)["places_taken"], 2)
        self.assertEqual(self.waiting_ids(trip), [])

    def test_late_window(self):
        ann, bob, cat = (self.member(n) for n in ("Ann Ash", "Bob Bell", "Cat Cole"))
        trip = self.trip(places=1)
        for who in (ann, bob, cat):
            self.act(who, trip)
        self.clock("2027-05-09T10:00:00Z")
        self.act(ann, trip, "dropout")
        self.assertEqual(len(self.mail("offer")), 2)
        self.assertEqual(self.waiting_ids(trip), [bob["id"], cat["id"]])
        self.assertEqual(self.act(cat, trip, "accept")[1], {"status": "going"})
        self.assertEqual(self.act(bob, trip, "accept")[0], 409)
        self.clock("2027-05-10T09:00:00Z")
        self.assertEqual(self.act(cat, trip, "dropout")[0], 409)

    def test_cut_places_and_removal(self):
        ann, bob, cat = (self.member(n) for n in ("Ann Ash", "Bob Bell", "Cat Cole"))
        trip = self.trip(places=2)
        for who in (ann, bob, cat):
            self.act(who, trip)
        self.call("PATCH", f"/trips/{trip}", {"places": 1}, self.boss)
        self.assertEqual(self.show(trip)["places_taken"], 2)
        self.call("DELETE", f"/members/{ann['id']}", session=self.boss)
        self.assertEqual(self.waiting_ids(trip), [cat["id"]])
        self.assertEqual(self.call("GET", "/trips", session=ann["session"])[0], 401)
        self.call("PATCH", f"/trips/{trip}", {"places": 3}, self.boss)
        self.assertEqual(self.waiting_ids(trip), [])


class Privacy(Server):
    def test_who_sees_what(self):
        mary, bob, cat = (self.member(n) for n in ("Mary O'Brien", "Bob Bell", "Cat Cole"))
        trip = self.trip(places=3)
        self.act(mary, trip, guest_name="Gus")
        self.act(bob, trip)
        self.assertEqual(self.show(trip, bob["session"])["going"], ["Mary O. + guest"])
        outsider = self.show(trip, cat["session"])
        self.assertNotIn("going", outsider)
        self.assertNotIn("0700", json.dumps(outsider))
        self.assertEqual(self.show(trip)["going"][0]["phone"], "0700")
        self.assertEqual(self.call("GET", "/log", session=cat["session"])[0], 403)

    def test_login_limit_and_last_organiser(self):
        replies = [self.call("POST", "/login/request", {"email": " BOSS@example.org"}) for _ in range(4)]
        self.assertEqual({r[0] for r in replies}, {200})
        self.assertEqual(len(self.mail("login")), 3)  # one of the three was setUp's
        self.assertEqual(self.call("DELETE", "/members/1", session=self.boss)[0], 409)


class Reminders(Server):
    def test_once_each_even_across_restarts(self):
        ann, bob = (self.member(n) for n in ("Ann Ash", "Bob Bell"))
        trip = self.trip()
        self.act(ann, trip)
        self.stop()
        self.clock("2027-05-08T08:00:00Z")  # 09:00 in London, two days before
        self.start()
        time.sleep(1.2)
        self.assertEqual(len(self.mail("reminder")), 1)
        self.act(bob, trip)
        self.assertEqual(len(self.mail("reminder", bob["email"])), 1)
        self.act(bob, trip, "dropout")
        self.act(bob, trip)
        self.assertEqual(len(self.mail("reminder")), 2)
        self.call("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-09T09:00:00Z"}, self.boss)
        self.assertEqual(len(self.mail("reminder")), 4)
        self.call("POST", f"/trips/{trip}/cancel", {"reason": "Floods"}, self.boss)
        self.assertEqual(len(self.mail("cancelled")), 2)


class Failures(Server):
    def test_mail_trouble_does_not_lose_signups(self):
        trip = self.trip()
        outbox = self.data / "outbox"
        outbox.rename(self.data / "kept")
        outbox.write_text("in the way")
        self.assertEqual(self.call("POST", f"/trips/{trip}/signup", {}, self.boss)[0], 200)
        failures = self.call("GET", "/mail/failures", session=self.boss)[1]["failures"]
        self.assertEqual(failures[0]["kind"], "going")
        outbox.unlink()
        self.clock("2027-05-01T09:00:01Z")
        time.sleep(1.2)
        self.assertEqual(len(self.mail("going")), 1)
        self.assertEqual(self.call("GET", "/mail/failures", session=self.boss)[1]["failures"], [])


if __name__ == "__main__":
    unittest.main()
