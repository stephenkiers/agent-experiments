"""Starts the real server on a spare port, with its clock set by the test."""
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
import types
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHIEF = "chief@example.org"
TRIP_STARTS = "2027-05-10T08:00:00Z"
EARLY = "2027-05-01T12:00:00Z"
LATE = "2027-05-09T12:00:00Z"  # inside the last 24 hours
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from club import members  # noqa: E402
from club.app import App  # noqa: E402
from club.web import Handler  # noqa: E402


class ServerTest(unittest.TestCase):
    """Real HTTP through the request handler, over a socket pair rather than a port,
    with the real background threads. test_startup.py covers server.py itself."""

    def setUp(self):
        self.data = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.data, True)
        self.clock(EARLY)
        self.start()
        self.addCleanup(lambda: self.stop())
        self.chief = self.login(CHIEF)

    def start(self):
        self.app = App(self.data)
        with self.app.work() as ctx:
            members.ensure_first_organiser(ctx, CHIEF)
        self.app.start_background()

    def stop(self):
        self.app.stop_background()

    def clock(self, when):
        path = os.path.join(self.data, "now.txt")
        with open(path + ".new", "w") as handle:
            handle.write(when)
        os.replace(path + ".new", path)

    def call(self, method, path, session=None, body=None):
        data = b"" if body is None else json.dumps(body).encode()
        head = [f"{method} {path} HTTP/1.0", f"Content-Length: {len(data)}"]
        if session:
            head.append(f"Authorization: Bearer {session}")
        ours, theirs = socket.socketpair()
        server = types.SimpleNamespace(app=self.app)
        with ours, theirs:
            worker = threading.Thread(target=Handler, args=(theirs, ("test", 0), server))
            worker.start()
            ours.settimeout(10)
            ours.sendall(("\r\n".join(head) + "\r\n\r\n").encode() + data)
            reply = b""
            with ours.makefile("rb") as stream:
                status = int(stream.readline().split()[1])
                length = 0
                for line in iter(stream.readline, b"\r\n"):
                    name, _, value = line.partition(b":")
                    if name.lower() == b"content-length":
                        length = int(value)
                reply = stream.read(length)
            worker.join()
        return status, json.loads(reply)

    def ok(self, method, path, session=None, body=None):
        status, reply = self.call(method, path, session, body)
        self.assertIn(status, (200, 201), f"{method} {path}: {reply}")
        return reply

    def mail(self, kind=None, to=None):
        folder = os.path.join(self.data, "outbox")
        found = []
        for name in sorted(os.listdir(folder)):
            if name.endswith(".json"):
                with open(os.path.join(folder, name)) as handle:
                    message = json.load(handle)
                if kind in (None, message["kind"]) and to in (None, message["to"]):
                    found.append(message)
        return found

    def wait_for_mail(self, kind, to, count=1):
        deadline = time.time() + 3
        while len(self.mail(kind, to)) < count and time.time() < deadline:
            time.sleep(0.05)
        self.assertEqual(len(self.mail(kind, to)), count, f"{kind} to {to}")
        return self.mail(kind, to)

    def token(self, address):
        self.ok("POST", "/login/request", body={"email": address})
        return self.mail("login", address)[-1]["body"].split("token=")[1].split()[0]

    def login(self, address):
        return self.ok("POST", "/login", body={"token": self.token(address)})["session"]

    def member(self, name, organiser=False):
        """Add a member and log them in: returns (id, session, address)."""
        address = name.split()[0].lower() + "@example.org"
        member_id = self.ok("POST", "/members", self.chief, {
            "email": address, "name": name, "phone": "07700 900000",
            "organiser": organiser})["id"]
        return member_id, self.login(address), address

    def trip(self, places=1, starts_at=TRIP_STARTS):
        return self.ok("POST", "/trips", self.chief,
                       {"title": "Ridge walk", "starts_at": starts_at, "places": places})["id"]

    def signup(self, trip, who, guest=None):
        body = {} if guest is None else {"guest_name": guest}
        return self.ok("POST", f"/trips/{trip}/signup", who[1], body)

    def drop(self, trip, who):
        return self.ok("POST", f"/trips/{trip}/dropout", who[1], {})

    def view(self, trip, who):
        return self.ok("GET", f"/trips/{trip}", who[1])

    def status(self, trip, who):
        return self.view(trip, who)["me"]["status"]
