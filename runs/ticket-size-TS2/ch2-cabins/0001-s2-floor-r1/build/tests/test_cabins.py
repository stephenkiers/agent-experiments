"""Rooms, end to end over HTTP against a real server, and the sorter on its own."""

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
sys.path.insert(0, str(ROOT))

from club.rooming import Party, sort_into_rooms  # noqa: E402


class SorterTest(unittest.TestCase):
    def test_friends_share(self):
        parties = (Party(1, 1, frozenset({3})), Party(2, 1, frozenset({4})), Party(3, 1), Party(4, 1))
        plan = dict(sort_into_rooms((("a", 2), ("b", 2)), parties))
        self.assertEqual(plan[1], plan[3])
        self.assertEqual(plan[2], plan[4])

    def test_people_shuffle_so_a_pair_fits(self):
        parties = (Party(1, 1, current="a"), Party(2, 1, current="b"), Party(3, 2))
        plan = dict(sort_into_rooms((("a", 2), ("b", 2)), parties))
        self.assertEqual(len(plan), 3)

    def test_nobody_loses_a_bed_to_a_newcomer(self):
        parties = (Party(1, 1, current="a"), Party(2, 2))
        self.assertEqual(dict(sort_into_rooms((("a", 2),), parties)), {1: "a"})

    def test_a_large_trip_is_quick(self):
        parties = tuple(Party(n, 1 + (n % 7 == 0), frozenset({(n * 7) % 40 + 1})) for n in range(1, 41))
        start = time.monotonic()
        sort_into_rooms(tuple((str(n), 6) for n in range(8)), parties)
        self.assertLess(time.monotonic() - start, 5)


class ServiceTest(unittest.TestCase):
    def setUp(self):
        self.data = Path(tempfile.mkdtemp())
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        env = {**os.environ, "PORT": str(self.port), "DATA_DIR": str(self.data), "ORGANISER_EMAIL": "org@x.test"}
        self.server = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env)
        for _ in range(100):
            try:
                self.call("GET", "/health")
                break
            except OSError:
                time.sleep(0.05)
        self.boss = self.log_in("org@x.test")
        self.ids, self.sessions = {}, {}
        for name in ("ann", "bob", "cat", "dan"):
            body = {"email": f"{name}@x.test", "name": f"{name.title()} Smith", "phone": "1"}
            self.ids[name] = self.call("POST", "/members", body, self.boss)[1]["id"]
            self.sessions[name] = self.log_in(f"{name}@x.test")
        self.trip = self.call("POST", "/trips", {"title": "Hut", "starts_at": "2090-05-01T08:00:00Z",
                                                 "places": 4}, self.boss)[1]["id"]

    def tearDown(self):
        self.server.terminate()
        self.server.wait()

    def call(self, method, path, body=None, session=None):
        request = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", method=method,
                                         data=None if body is None else json.dumps(body).encode())
        if session:
            request.add_header("Authorization", f"Bearer {session}")
        try:
            with urllib.request.urlopen(request, timeout=10) as reply:
                return reply.status, json.load(reply)
        except urllib.error.HTTPError as refused:
            return refused.code, json.load(refused)

    def mail(self, kind, name=None):
        letters = [json.loads(path.read_text()) for path in sorted((self.data / "outbox").glob("*.json"))]
        return [m for m in letters if m["kind"] == kind and (name is None or m["to"] == f"{name}@x.test")]

    def log_in(self, email):
        self.call("POST", "/login/request", {"email": email})
        link = [m for m in self.mail("login") if m["to"] == email][-1]
        token = link["body"].split("token=")[1].split()[0]
        return self.call("POST", "/login", {"token": token})[1]["session"]

    def room_of(self, name):
        return self.call("GET", f"/trips/{self.trip}/cabins", session=self.sessions[name])[1]["room"]

    def set_rooms(self, *rooms):
        body = {"rooms": [{"name": name, "beds": beds} for name, beds in rooms]}
        return self.call("PUT", f"/trips/{self.trip}/rooms", body, self.boss)

    def sign_up_all(self):
        for name in self.ids:
            self.call("POST", f"/trips/{self.trip}/signup", {}, self.sessions[name])

    def move(self, name, room):
        return self.call("PUT", f"/trips/{self.trip}/cabins/{self.ids[name]}", {"room": room}, self.boss)

    def test_sorted_and_told(self):
        self.set_rooms(("Oak", 2), ("Elm", 2))
        self.sign_up_all()
        self.call("POST", f"/trips/{self.trip}/bunkmates", {"with": ["cat@x.test"]}, self.sessions["ann"])
        self.assertEqual(self.room_of("ann"), self.room_of("cat"))
        for name in self.ids:
            self.assertIn(self.room_of(name), self.mail("room", name)[-1]["body"])
        view = self.call("GET", f"/trips/{self.trip}/cabins", session=self.sessions["ann"])[1]
        self.assertEqual(view["mates"], [{"name": "Cat S."}])

    def test_organiser_move_sticks_and_mails_once(self):
        self.set_rooms(("Oak", 2), ("Elm", 2))
        self.sign_up_all()
        self.call("POST", f"/trips/{self.trip}/bunkmates", {"with": ["bob@x.test"]}, self.sessions["ann"])
        sent = len(self.mail("room", "ann"))
        other = "Elm" if self.room_of("ann") == "Oak" else "Oak"
        self.assertEqual(self.move("ann", other)[0], 200)
        self.assertEqual(self.room_of("ann"), other)
        self.assertEqual(len(self.mail("room", "ann")), sent + 1)
        self.assertEqual(self.room_of("bob"), other)

    def test_too_few_beds_and_refusals(self):
        self.sign_up_all()
        self.set_rooms(("Oak", 3))
        view = self.call("GET", f"/trips/{self.trip}/cabins", session=self.boss)[1]
        self.assertEqual(len(view["rooms"][0]["occupants"]), 3)
        self.assertEqual([p["member_id"] for p in view["unplaced"]], [self.ids["dan"]])
        self.assertEqual(self.move("dan", "Oak")[0], 409)
        self.assertEqual(self.set_rooms(("A", 1), ("a", 1))[0], 400)
        self.assertEqual(self.set_rooms(("A", 0))[0], 400)
        self.set_rooms()
        self.assertEqual(len(self.mail("noroom")), 3)


if __name__ == "__main__":
    unittest.main()
