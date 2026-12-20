"""Drives the application in a temporary folder, without opening a network port.

Requests go through the real HTTP handler over an in-memory connection, and the timer is
run by hand (`tick`) whenever the clock is moved.
"""
import glob
import io
import json
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from club import api, main  # noqa: E402

BOSS = "boss@example.org"


class Connection:
    """Just enough of a socket for the request handler."""

    def __init__(self, request):
        self.request = request
        self.reply = bytearray()

    def makefile(self, *args, **kwargs):
        return io.BytesIO(self.request)

    def sendall(self, data):
        self.reply += data

    def settimeout(self, seconds):
        pass


class ServerTest(unittest.TestCase):
    config = {}
    sender = None

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.data = os.path.join(self.tmp, "data")
        os.makedirs(self.data)
        if self.config:
            self.write("config.json", json.dumps(self.config))
        self.clock("2027-05-01T08:00:00Z")
        self.app = None
        self.addCleanup(self.stop)
        self.start()
        self.boss = self.login(BOSS)

    def start(self):
        self.app = main.build(self.data, BOSS, self.sender)
        self.handler = api.make_handler(self.app)
        self.tick()

    def stop(self):
        if self.app:
            self.app.db.close()
            self.app = None

    def tick(self):
        """One turn of the timer."""
        main.tick(self.app)
        self.app.mailer.flush()

    def write(self, name, text):
        with open(os.path.join(self.data, name), "w") as f:
            f.write(text)

    def clock(self, when):
        self.write("now.txt", when)
        if getattr(self, "app", None):
            self.tick()

    def call(self, method, path, body=None, session=None):
        data = b"" if body is None else json.dumps(body).encode()
        head = f"{method} {path} HTTP/1.0\r\nContent-Length: {len(data)}\r\n"
        if session:
            head += f"Authorization: Bearer {session}\r\n"
        connection = Connection(head.encode() + b"\r\n" + data)
        self.handler(connection, ("127.0.0.1", 0), None)
        if self.sender:  # no background thread here: deliver as it would
            self.app.mailer.flush()
        status_line, _, rest = bytes(connection.reply).partition(b"\r\n")
        return int(status_line.split()[1]), json.loads(rest.split(b"\r\n\r\n", 1)[1])

    def ok(self, method, path, body=None, session=None):
        status, reply = self.call(method, path, body, session)
        self.assertLess(status, 300, f"{method} {path}: {status} {reply}")
        return reply

    def refused(self, code, method, path, body=None, session=None):
        status, reply = self.call(method, path, body, session)
        self.assertTrue(400 <= status < 500, f"{status} {reply}")
        self.assertEqual(reply["error"], code, reply)

    def mail(self, kind=None, to=None):
        found = []
        for path in glob.glob(os.path.join(self.data, "outbox", "*.json")):
            with open(path) as f:
                message = json.load(f)
            if kind in (None, message["kind"]) and to in (None, message["to"]):
                found.append(message)
        return found

    def login(self, email):
        before = [m["body"] for m in self.mail("login", email)]
        self.ok("POST", "/login/request", {"email": email})
        body = next(m["body"] for m in self.mail("login", email) if m["body"] not in before)
        token = body.split("/login?token=")[1].split()[0]
        return self.ok("POST", "/login", {"token": token})["session"]

    def member(self, name, login=True):
        """Add a member and return (id, session)."""
        email = f"{name.split()[0].lower()}@example.org"
        member_id = self.ok("POST", "/members", {"email": email, "name": name, "phone": "0700"},
                            self.boss)["id"]
        return member_id, self.login(email) if login else None

    def trip(self, places=1, starts_at="2027-05-10T08:00:00Z"):
        return self.ok("POST", "/trips", {"title": "Hill walk", "starts_at": starts_at,
                                          "places": places}, self.boss)["id"]

    def signup(self, trip, session, **body):
        return self.ok("POST", f"/trips/{trip}/signup", body, session)

    def dropout(self, trip, session, **body):
        return self.ok("POST", f"/trips/{trip}/dropout", body, session)

    def show(self, trip, session):
        return self.ok("GET", f"/trips/{trip}", session=session)
