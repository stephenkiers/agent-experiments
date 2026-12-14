"""Runs the real server in a temporary folder and talks to it over HTTP."""
import http.client
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JO = "jo@example.org"


class Person:
    def __init__(self, member_id, email, session=None):
        self.id = member_id
        self.email = email
        self.session = session


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def can_listen():
    """Some sandboxes forbid listening on a port at all."""
    try:
        free_port()
        return True
    except PermissionError:
        return False


class ServerProcess:
    """`python3 server.py`, as CONTRACT.md describes it."""

    def __init__(self, data_dir):
        self.port = free_port()
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=data_dir, ORGANISER_EMAIL=JO)
        env.pop("MAIL_SENDER", None)
        self.process = subprocess.Popen(
            [sys.executable, os.path.join(ROOT, "server.py")], cwd=ROOT, env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def connection(self):
        return http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)

    def stop(self):
        self.process.terminate()
        self.process.wait(10)


class InProcessServer:
    """The same app and HTTP handler, joined to the test by a socket pair."""

    def __init__(self, data_dir):
        from club.api import Handler
        from club.app import App

        self.handler = Handler
        self.app = App(data_dir, {"ORGANISER_EMAIL": JO})
        self.app.start()

    def connection(self):
        ours, theirs = socket.socketpair()
        ours.settimeout(10)

        def serve():
            with theirs:
                self.handler(theirs, ("in-process", 0), self)

        threading.Thread(target=serve, daemon=True).start()
        connection = http.client.HTTPConnection("in-process")
        connection.sock = ours
        return connection

    def stop(self):
        self.app.stop()


SERVER = ServerProcess if can_listen() else InProcessServer


class ClubTest(unittest.TestCase):
    START = "2027-05-01T09:00:00Z"

    def setUp(self):
        self.data = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.data, True)
        self.server = None
        self.addCleanup(self.stop)
        self.now(self.START)
        self.start()
        self.jo = self.login(JO)
        self.count = 0

    # -- server and clock -------------------------------------------------
    def start(self):
        self.server = SERVER(self.data)
        deadline = time.time() + 10
        while time.time() < deadline:
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        self.fail("server did not start")

    def stop(self):
        if self.server:
            self.server.stop()
            self.server = None

    def now(self, value):
        path = os.path.join(self.data, "now.txt")
        with open(path + ".tmp", "w") as handle:
            handle.write(value)
        os.replace(path + ".tmp", path)

    # -- HTTP --------------------------------------------------------------
    def call(self, method, path, body=None, who=None):
        headers = {"Authorization": "Bearer " + who.session} if who else {}
        connection = self.server.connection()
        try:
            connection.request(
                method, path, None if body is None else json.dumps(body).encode(), headers)
            reply = connection.getresponse()
            return reply.status, json.loads(reply.read())
        finally:
            connection.close()

    def ok(self, method, path, body=None, who=None):
        status, reply = self.call(method, path, body, who)
        self.assertIn(status, (200, 201), reply)
        return reply

    def refused(self, method, path, body=None, who=None):
        status, reply = self.call(method, path, body, who)
        self.assertTrue(400 <= status < 500, (status, reply))
        return reply["error"]

    # -- mail --------------------------------------------------------------
    def mails(self, to=None, kind=None):
        folder = os.path.join(self.data, "outbox")
        found = []
        if os.path.isdir(folder):
            for name in sorted(os.listdir(folder)):
                if name.endswith(".json"):
                    with open(os.path.join(folder, name)) as handle:
                        found.append(json.load(handle))
        return [m for m in found
                if (to is None or m["to"] == getattr(to, "email", to))
                and (kind is None or m["kind"] == kind)]

    def kinds(self, to, since=0):
        return [m["kind"] for m in self.mails(to)[since:]]

    def seen(self, to):
        return len(self.mails(to))

    def wait_mail(self, to, kind, count=1):
        """Waits, making no requests, as timed work must happen by itself."""
        deadline = time.time() + 2
        while len(self.mails(to, kind)) < count and time.time() < deadline:
            time.sleep(0.05)
        found = self.mails(to, kind)
        self.assertEqual(len(found), count, (kind, self.kinds(to)))
        return found[-1]

    def settle(self):
        """Lets any timed work run before asserting that something did not happen."""
        time.sleep(0.6)

    def break_mail(self):
        outbox = os.path.join(self.data, "outbox")
        os.rename(outbox, outbox + ".saved")
        open(outbox, "w").close()

    def mend_mail(self):
        outbox = os.path.join(self.data, "outbox")
        os.remove(outbox)
        os.rename(outbox + ".saved", outbox)

    # -- people and trips --------------------------------------------------
    def login(self, email):
        self.ok("POST", "/login/request", {"email": email})
        body = self.mails(email, "login")[-1]["body"]
        token = re.search(r"https://club\.example/login\?token=([\w-]+)", body).group(1)
        reply = self.ok("POST", "/login", {"token": token})
        return Person(reply["member_id"], email, reply["session"])

    def add(self, name, email=None, organiser=False, login=True):
        self.count += 1
        email = email or "m%d@example.org" % self.count
        reply = self.ok("POST", "/members", {
            "email": email, "name": name, "phone": "07700 %06d" % self.count,
            "organiser": organiser}, self.jo)
        return self.login(email) if login else Person(reply["id"], email)

    def trip(self, places=10, starts="2027-05-20T10:00:00Z", title="Lake Walk"):
        return self.ok("POST", "/trips",
                       {"title": title, "starts_at": starts, "places": places}, self.jo)["id"]

    def signup(self, who, trip, guest=None):
        body = {"guest_name": guest} if guest else {}
        return self.ok("POST", "/trips/%s/signup" % trip, body, who)

    def dropout(self, who, trip):
        return self.ok("POST", "/trips/%s/dropout" % trip, {}, who)

    def accept(self, who, trip):
        return self.ok("POST", "/trips/%s/accept" % trip, {}, who)

    def patch(self, trip, **changes):
        return self.ok("PATCH", "/trips/%s" % trip, changes, self.jo)

    def view(self, trip, who=None):
        return self.ok("GET", "/trips/%s" % trip, who=who or self.jo)

    def ids(self, trip, which):
        return [entry["member_id"] for entry in self.view(trip)[which]]

    def fill(self, trip, number):
        people = [self.add("Filler %d" % i) for i in range(number)]
        for person in people:
            self.signup(person, trip)
        return people
