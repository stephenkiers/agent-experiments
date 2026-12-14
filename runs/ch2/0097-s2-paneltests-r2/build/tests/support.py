"""Test harness: a club server on a temporary DATA_DIR, driven over HTTP with a movable clock.

Where local ports may be opened, this runs `python3 server.py` as its own process. In a sandbox
that forbids listening, the same application runs inside the test process and HTTP goes over a
socket pair.
"""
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
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORGANISER = "org@club.test"
LONDON = ZoneInfo("Europe/London")


def _can_listen():
    try:
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            s.listen()
        return True
    except PermissionError:
        return False


CAN_LISTEN = _can_listen()


def london(month, day, hour=0, minute=0):
    """A 2027 UK wall-clock time as the UTC string the API takes."""
    local = datetime(2027, month, day, hour, minute, tzinfo=LONDON)
    return local.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Server:
    def __init__(self, env):
        self.env = env
        if CAN_LISTEN:
            with socket.socket() as s:
                s.bind(("127.0.0.1", 0))
                self.port = s.getsockname()[1]
            self.process = subprocess.Popen(
                [sys.executable, "server.py"], cwd=ROOT,
                env={**os.environ, **env, "PORT": str(self.port)})
            deadline = time.time() + 10
            while True:
                try:
                    if self.request("GET", "/health")[0] == 200:
                        return
                except OSError:
                    pass
                if time.time() > deadline:
                    self.stop()
                    raise RuntimeError("server did not start")
                time.sleep(0.05)
        else:
            from club.app import App
            self.app = App(env)
            self.app.start()

    def request(self, method, path, body=None, session=None):
        headers = {"Connection": "close"}
        if session:
            headers["Authorization"] = "Bearer " + session
        payload = None if body is None else json.dumps(body)
        thread = None
        if CAN_LISTEN:
            conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        else:
            from club.api import make_handler
            ours, theirs = socket.socketpair()
            handler = make_handler(self.app)

            def serve():
                with theirs:
                    handler(theirs, ("127.0.0.1", 0), None)

            thread = threading.Thread(target=serve, daemon=True)
            thread.start()
            conn = http.client.HTTPConnection("127.0.0.1", 1, timeout=10)
            conn.sock = ours
        try:
            conn.request(method, path, body=payload, headers=headers)
            response = conn.getresponse()
            data = response.read()
            return response.status, json.loads(data) if data else {}
        finally:
            conn.close()
            if thread:
                thread.join(5)

    def stop(self):
        if CAN_LISTEN:
            self.process.terminate()
            self.process.wait(10)
        else:
            self.app.stop()


class Person:
    def __init__(self, case, email, member_id=None):
        self.case, self.email, self.id = case, email, member_id
        self._session = None

    @property
    def session(self):
        if self._session is None:
            self._session = self.case.log_in(self.email)["session"]
        return self._session

    def call(self, method, path, body=None):
        return self.case.server.request(method, path, body, self.session)


class ClubTest(unittest.TestCase):
    env = {}
    config = None

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.data = os.path.join(self.tmp, "data")
        os.makedirs(self.data)
        if self.config is not None:
            with open(os.path.join(self.data, "config.json"), "w") as f:
                json.dump(self.config, f)
        self.set_time(london(5, 1, 9), settle=False)
        self.seen = set()
        self.server = None
        self.start()
        self.org = Person(self, ORGANISER)
        self.org.id = self.log_in(ORGANISER)["member_id"]
        self.mark()

    def tearDown(self):
        if self.server:
            self.server.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    # -- server and clock
    def start(self, **env):
        self.server = Server({"DATA_DIR": self.data, "ORGANISER_EMAIL": ORGANISER,
                              **self.env, **env})

    def stop(self):
        self.server.stop()
        self.server = None

    def set_time(self, when, settle=True):
        path = os.path.join(self.data, "now.txt")
        with open(path + ".tmp", "w") as f:
            f.write(when)
        os.replace(path + ".tmp", path)
        if settle:
            self.settle()

    def settle(self):
        time.sleep(0.6)

    def mail_down(self, down=True):
        path = os.path.join(self.data, "mail_down")
        if down:
            open(path, "w").close()
        else:
            os.remove(path)
            # Move the clock on a little, as time would have, so a retry is due.
            with open(os.path.join(self.data, "now.txt")) as f:
                now = datetime.fromisoformat(f.read().strip().replace("Z", "+00:00"))
            self.set_time((now + timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ"))

    # -- mail
    def outbox(self):
        folder = os.path.join(self.data, "outbox")
        if not os.path.isdir(folder):
            return []
        result = []
        for name in sorted(os.listdir(folder)):
            if name.endswith(".json"):
                with open(os.path.join(folder, name)) as f:
                    result.append((name, json.load(f)))
        return result

    def mark(self):
        self.seen = {name for name, _ in self.outbox()}

    def mail(self, person=None, kind=None):
        """Mail written since the last mark()."""
        return [m for name, m in self.outbox() if name not in self.seen
                and (person is None or m["to"] == getattr(person, "email", person))
                and (kind is None or m["kind"] == kind)]

    def kinds(self, person):
        return [m["kind"] for m in self.mail(person)]

    def one(self, person, kind):
        found = self.mail(person, kind)
        self.assertEqual(1, len(found), f"{kind} to {person.email}: {self.mail(person)}")
        return found[0]

    # -- actions
    def token_from(self, message):
        return re.search(r"https://club\.example/login\?token=([\w-]+)", message["body"]).group(1)

    def request_link(self, email):
        return self.server.request("POST", "/login/request", {"email": email})

    def log_in(self, email):
        before = {name for name, _ in self.outbox()}
        self.assertEqual(200, self.request_link(email)[0])
        deadline = time.time() + 3
        while True:
            links = [m for n, m in self.outbox() if n not in before and m["kind"] == "login"]
            if links:
                break
            self.assertLess(time.time(), deadline, "no login mail for " + email)
            time.sleep(0.05)
        status, reply = self.server.request("POST", "/login", {"token": self.token_from(links[-1])})
        self.assertEqual(200, status, reply)
        return reply

    def ok(self, person, method, path, body=None):
        status, reply = person.call(method, path, body)
        self.assertIn(status, (200, 201), f"{method} {path}: {reply}")
        return reply

    def refused(self, person, method, path, body=None):
        status, reply = person.call(method, path, body)
        self.assertTrue(400 <= status < 500, f"{method} {path}: {status} {reply}")
        return reply.get("error", "")

    def add(self, name, email=None, organiser=False, phone="07700 900000", by=None):
        email = email or re.sub(r"\W+", ".", name.lower()) + "@club.test"
        reply = self.ok(by or self.org, "POST", "/members",
                        {"email": email, "name": name, "phone": phone, "organiser": organiser})
        return Person(self, email, reply["id"])

    def trip(self, title="Malham", starts=None, places=1, by=None):
        return self.ok(by or self.org, "POST", "/trips",
                       {"title": title, "starts_at": starts or london(6, 12, 9),
                        "places": places})["id"]

    def join(self, person, trip, guest=None):
        body = {"guest_name": guest} if guest else {}
        return self.ok(person, "POST", f"/trips/{trip}/signup", body)

    def put(self, person, trip, guest=None):
        """The organiser signs `person` up."""
        body = {"member_id": person.id}
        if guest:
            body["guest_name"] = guest
        return self.ok(self.org, "POST", f"/trips/{trip}/signup", body)

    def leave(self, person, trip, **body):
        return self.ok(person, "POST", f"/trips/{trip}/dropout", body)

    def accept(self, person, trip):
        return self.ok(person, "POST", f"/trips/{trip}/accept", {})

    def fill(self, trip, count, prefix="Filler"):
        people = [self.add(f"{prefix} {chr(65 + i)}son") for i in range(count)]
        for person in people:
            self.put(person, trip)
        return people

    def view(self, trip, person=None):
        return self.ok(person or self.org, "GET", f"/trips/{trip}")

    def going(self, trip):
        return [p["member_id"] for p in self.view(trip)["going"]]

    def waiting(self, trip):
        return [p["member_id"] for p in self.view(trip)["waiting"]]

    def guest_of(self, trip, person):
        view = self.view(trip)
        for entry in view["going"] + view["waiting"]:
            if entry["member_id"] == person.id:
                return entry.get("guest_name")
        self.fail("not on the trip")

    def failures(self):
        return self.ok(self.org, "GET", "/mail/failures")["failures"]
