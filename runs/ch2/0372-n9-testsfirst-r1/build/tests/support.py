"""A club to test against.

Requests are raw HTTP fed to the real request handler through an in-memory
socket, so the tests need no free port. Time is moved with DATA_DIR/now.txt.
"""
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from club.app import App          # noqa: E402
from club.http import make_handler  # noqa: E402

ORGANISER = "olive@club.example"
START = "2027-04-01T12:00:00Z"
# The usual trip is at 09:00 British Summer Time on Saturday 1 May.
TRIP = "2027-05-01T08:00:00Z"
REMINDER_DUE = "2027-04-29T08:00:00Z"   # 09:00 club time, two days before
LATE = "2027-04-30T09:00:00Z"           # inside the last 24 hours


class _Socket:
    def __init__(self, data):
        self.data, self.sent = data, b""

    def makefile(self, *args, **kwargs):
        return io.BytesIO(self.data)

    def settimeout(self, seconds):
        pass

    def sendall(self, data):
        self.sent += bytes(data)


class ClubTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.data = os.path.join(self.tmp, "data")   # does not exist yet
        os.makedirs(self.data)
        self._write_now(START)
        self.boot()
        self.org = self.login(ORGANISER)

    # -- plumbing
    def boot(self, **kwargs):
        self.app = App(self.data, organiser_email=ORGANISER, **kwargs)
        self.handler = make_handler(self.app)
        self.addCleanup(self.app.stop)

    def _write_now(self, when):
        with open(os.path.join(self.data, "now.txt"), "w") as f:
            f.write(when)

    def at(self, when):
        """Move the clock and let the timed work run."""
        self._write_now(when)
        self.app.tick()

    def config(self, **values):
        with open(os.path.join(self.data, "config.json"), "w") as f:
            json.dump(values, f)

    def call(self, method, path, body=None, session=None):
        payload = b"" if body is None else json.dumps(body).encode()
        head = f"{method} {path} HTTP/1.1\r\nContent-Length: {len(payload)}\r\n"
        if session:
            head += f"Authorization: Bearer {session}\r\n"
        sock = _Socket((head + "Connection: close\r\n\r\n").encode() + payload)
        self.handler(sock, ("127.0.0.1", 0), None)
        status = int(sock.sent.split(b" ", 2)[1])
        return status, json.loads(sock.sent.split(b"\r\n\r\n", 1)[1])

    def ok(self, method, path, body=None, session=None, status=200):
        got, reply = self.call(method, path, body, session)
        self.assertEqual(got, status, reply)
        return reply

    def refused(self, status, method, path, body=None, session=None):
        got, reply = self.call(method, path, body, session)
        self.assertEqual(got, status, reply)
        self.assertTrue(reply["message"].endswith("."), reply)
        return reply["message"]

    # -- mail
    def mail(self, to=None, kind=None):
        box = os.path.join(self.data, "outbox")
        found = []
        for name in sorted(os.listdir(box)) if os.path.isdir(box) else []:
            if name.endswith(".json"):
                with open(os.path.join(box, name)) as f:
                    found.append(json.load(f))
        return [m for m in found
                if (to is None or m["to"] == to) and (kind is None or m["kind"] == kind)]

    def clear_mail(self):
        shutil.rmtree(os.path.join(self.data, "outbox"), True)

    # -- the club
    def login(self, email):
        self.ok("POST", "/login/request", {"email": email})
        body = self.mail(email, "login")[-1]["body"]
        token = re.search(r"https://club\.example/login\?token=([\w-]+)", body).group(1)
        return self.ok("POST", "/login", {"token": token})["session"]

    def member(self, first, last="Smith", organiser=False):
        """Add a member and log them in."""
        email = f"{first.lower()}@club.example"
        mid = self.ok("POST", "/members",
                      {"email": email, "name": f"{first} {last}", "phone": "0700 " + first,
                       "organiser": organiser}, self.org, status=201)["id"]
        person = Person(mid, email, self.login(email))
        return person

    def trip(self, places=1, starts_at=TRIP, title="Peak walk"):
        return self.ok("POST", "/trips", {"title": title, "starts_at": starts_at, "places": places},
                       self.org, status=201)["id"]

    def signup(self, trip, person, guest=None):
        body = {"guest_name": guest} if guest else {}
        return self.ok("POST", f"/trips/{trip}/signup", body, person.session)

    def dropout(self, trip, person):
        return self.ok("POST", f"/trips/{trip}/dropout", {}, person.session)

    def accept(self, trip, person):
        return self.ok("POST", f"/trips/{trip}/accept", {}, person.session)

    def view(self, trip, person=None):
        return self.ok("GET", f"/trips/{trip}", session=person.session if person else self.org)

    def me(self, trip, person):
        return self.view(trip, person)["me"]


class Person:
    def __init__(self, mid, email, session):
        self.id, self.email, self.session = mid, email, session
